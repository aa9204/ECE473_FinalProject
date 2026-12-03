"""Step 17 - EXTENSION A: does skill persist where information is less public?

Specified after the Design 2 results. Adds outputs only; no existing output changes.

Hypothesis: skill persists in markets where information is less public
(non-US elections, non-US central banks), unlike US primaries / CPI.

SAMPLE (python src/s17_nonus.py --collect; no new Gamma query)
  Candidates: the two saved Gamma pulls (end dates Jan 1 - Sep 30, 2026).
  s01 filters (binary, clean 1/0 resolution, scheduled, >= 3 days, $50k-$3M),
  with topics
    nonus_elections      tags global-elections / world-elections
    nonus_central_banks  question names a non-US central bank
  excluding US-tagged markets and tweet/post markets, and EVERY condition_id
  from the old 229-market run (data/interim/old229_condition_ids.csv), so the
  test data are fresh. At most 3 markets per event (same seeded draw as s01).
  Trades with s02's pull() into the same raw folder; price history with s03's
  fetch_window() into data/raw/prices_nonus.csv. Both restartable.

DESIGN (Design 2 structure, forward in time only)
  Estimation: the earliest-resolving 40% of these markets. Skill_t terciles
  (>= 5 complete positions), plus the |skill_t| >= 1.645 and pooled-ROI labels.
  Test: the later-resolving 60%, positions / trades restricted to markets that
  opened after the wallet's first trade in these data; controls, specs, SEs
  (event- and date-clustered) and verdict rules exactly as s14.
  H1 / H2 (s14's "politics" / "economics") = non-US elections / central banks.

DECISION RULES
  Q1 (s10): skill identified if Spearman(estimation skill_t, test-period
  skill_t) > 0 with one-sided p < 0.05 AND High - Low test-period ROI > 0.
  GATE: A1, A2, B, C are run ONLY if Q1 identifies skill; otherwise stop.
  A1-C: s14's rule (primary one-sided p < 0.05, event-clustered, and the
  predicted sign in >= 3 of R1-R4; OPPOSITE if mirrored).

Output: output/extension_nonus.md, output/table_17_*.csv
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from common import load_config, write_table
from s01_collect_markets import apply_filters, to_row
from s02_collect_trades import pull
from s03_collect_prices import fetch_window
from s05_build_fills import build_market
from s06_build_positions import build_executions, position_stats
from s07_build_measures import skill_table
from position_accounting import (
    SCHEMA_VERSION,
    require_raw_trade_cache,
    write_phase1b_sample,
)
from s09_descriptives import md_table
from s11_milestone2 import MKT_CTRL, POS_CTRL, TRADE_CTRL, build_trades, label, market_controls, trade_sample
from s14_design2 import DAY0, design2_tests, persistence, run_tests, terciles

EST_SHARE = 0.40
TOPICS = {
    "nonus_elections": {"tags": ["global-elections", "global elections", "world-elections", "world elections"],
                        "keywords": []},
    "nonus_central_banks": {"tags": [], "keywords": [
        r"\bBank of (Mexico|Korea|Japan|England|Russia|Canada|Brazil|Israel)\b", r"\bECB\b", r"\bReserve Bank\b",
        r"\bBanxico\b", r"\bcentral bank\b"]},
}
US_TAGS = ["us election", "us-presidential-election", "primaries", "united states", "united-states"]
TOPIC_ALIAS = {"nonus_elections": "politics", "nonus_central_banks": "economics"}


# --------------------------------------------------------------------------
# Collection
# --------------------------------------------------------------------------
def collect(cfg):
    P, s = cfg["paths"], cfg["sample"]
    s["topics"] = TOPICS
    s["exclude_keywords"] = [r"\btweets?\b", r"\bpost \d"]
    s["exclude_tags"] = US_TAGS
    s["require_any_tags"] = []
    raw = []
    for f in ["markets_raw.jsonl", "markets_raw_pre.jsonl"]:
        raw += [json.loads(l) for l in open(P["raw"] / f) if l.strip()]
    df = pd.DataFrame([r for r in (to_row(m) for m in raw) if r]).drop_duplicates("condition_id")
    df = apply_filters(df, cfg)
    old = set(pd.read_csv(P["interim"] / "old229_condition_ids.csv")["condition_id"])
    df.loc[(df["drop_reason"] == "") & df["condition_id"].isin(old), "drop_reason"] = "in old 229-market run"
    pool = df[df["drop_reason"] == ""].sample(frac=1, random_state=s["seed"])
    ev = pool["event_slug"].fillna(pool["condition_id"])
    over = ev.groupby(ev).cumcount() >= s["max_per_event"]
    df.loc[pool.index[over.to_numpy()], "drop_reason"] = f"not drawn (over {s['max_per_event']} per event)"
    kept = df[df["drop_reason"] == ""].sort_values("resolution_ts").reset_index(drop=True)
    kept["winning_index"] = kept["winning_index"].astype(int)
    write_table(kept.drop(columns=["drop_reason"]), P["interim"] / "markets_nonus.csv")
    funnel = df["drop_reason"].replace("", "KEPT").value_counts().rename_axis("outcome").rename("markets")
    funnel.to_csv(P["interim"] / "funnel_nonus.csv")
    print(funnel.to_string(), "\n", kept["topic"].value_counts().to_string())

    out = P["raw"] / "trades"
    for i, cid in enumerate(kept["condition_id"], 1):
        if (out / f"{cid}.done").exists():
            continue
        try:
            nt = pull(cid, True, out / f"{cid}__taker.jsonl", cfg["collection"]["sleep"])
            na = pull(cid, False, out / f"{cid}__all.jsonl", cfg["collection"]["sleep"])
        except Exception as e:
            print(f"[{i}] {cid[:10]} trades FAILED: {e} (rerun to retry)", file=sys.stderr)
            continue
        (out / f"{cid}.done").touch()
        print(f"[{i}/{len(kept)}] {cid[:10]} taker={nt:,} all={na:,}")

    ppath = P["raw"] / "prices_nonus.csv"
    have = pd.read_csv(ppath) if ppath.exists() else pd.DataFrame(columns=["condition_id", "t", "p"])
    C = cfg["collection"]
    chunk = int(C.get("price_chunk_days", 7) * 86400)
    new = []
    for m in kept[~kept["condition_id"].isin(have["condition_id"])].itertuples():
        try:
            h = []
            for a in range(int(m.start_ts), int(m.resolution_ts) + 3600, chunk):
                h += fetch_window(str(m.token_0), a, min(a + chunk, int(m.resolution_ts) + 3600),
                                  C["price_fidelity_min"], C["sleep"])
        except Exception as e:
            print(f"{m.condition_id[:10]} prices FAILED: {e} (rerun to retry)", file=sys.stderr)
            continue
        h = pd.DataFrame(h)
        if len(h):
            h["condition_id"] = m.condition_id
            new.append(h[["condition_id", "t", "p"]].drop_duplicates("t"))
    allp = pd.concat([have] + new, ignore_index=True).sort_values(["condition_id", "t"])
    write_table(allp, ppath)
    print(f"prices for {allp['condition_id'].nunique()} of {len(kept)} markets")


# --------------------------------------------------------------------------
# Analysis data (mirrors s14.build_design2)
# --------------------------------------------------------------------------
def build_fills_positions(mk, raw_dir, out_dir, accounting_schema="legacy", corrected_sample="nonus"):
    if accounting_schema == SCHEMA_VERSION:
        require_raw_trade_cache(mk, raw_dir)
    elif accounting_schema != "legacy":
        raise ValueError(f"unsupported accounting schema: {accounting_schema}")
    log = {k: 0 for k in ["taker_rows", "all_rows", "maker_rows", "rows_unknown_token",
                          "rows_bad_price_or_size", "markets_without_trades"]}
    frames = [f for f in (build_market(m, raw_dir, log) for m in mk.itertuples()) if f is not None]
    if not frames and accounting_schema != SCHEMA_VERSION:
        raise ValueError("no fills were reconstructed for the legacy Non-US build")
    fills = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if accounting_schema == SCHEMA_VERSION:
        tables, corrected_dir = write_phase1b_sample(
            mk, fills, out_dir.parent, corrected_sample
        )
        print(f"{SCHEMA_VERSION} {corrected_sample} tables written to {corrected_dir}")
        return fills, tables["executions"], tables["positions"], log
    ex = build_executions(fills[fills["self_trade"] == 0])
    idx = mk.set_index("condition_id")
    rows = []
    for (cid, w), g in ex.groupby(["condition_id", "wallet"], sort=False):
        r = position_stats(g, idx.at[cid, "resolution_ts"], int(idx.at[cid, "winning_index"]))
        r.update(condition_id=cid, wallet=w)
        rows.append(r)
    pos = pd.DataFrame(rows).merge(mk[["condition_id", "start_ts", "resolution_ts", "winning_index"]], on="condition_id")
    pos["outcome0"] = (pos["winning_index"] == 0).astype(int)
    pos["correct"] = ((pos["direction"] == 1) == (pos["outcome0"] == 1)).astype(int)
    pos["entry_life"] = (pos["entry_ts"] - pos["start_ts"]) / (pos["resolution_ts"] - pos["start_ts"])
    pos["roi"] = pos["pnl"] / pos["capital"].where(pos["capital"] > 0)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_table(fills, out_dir / "fills.csv.gz")
    write_table(ex, out_dir / "executions.csv.gz")
    write_table(pos, out_dir / "positions.csv.gz")
    return fills, ex, pos, log


def build_nonus(cfg, accounting_schema="legacy"):
    P, M = cfg["paths"], cfg["measures"]
    late_cut = M["life_bins"][-3]
    mk = pd.read_csv(P["interim"] / "markets_nonus.csv", dtype={"token_0": str, "token_1": str})
    mk["topic_raw"] = mk["topic"] if "topic" in mk else "all"
    mk["topic"] = mk["topic_raw"].map(TOPIC_ALIAS).fillna("all")
    mk["event"] = mk["event_slug"].fillna(mk["condition_id"])
    mk["res_date"] = pd.to_datetime(mk["end_ts"], unit="s", utc=True).dt.strftime("%Y-%m-%d")
    cut = mk["resolution_ts"].quantile(EST_SHARE)
    mk["set"] = np.where(mk["resolution_ts"] <= cut, "estimation", "sample")
    Pn = dict(P, processed=P["processed"] / "nonus")  # market_controls reads Pn["processed"]/fills.csv.gz
    fills, ex, pos, blog = build_fills_positions(
        mk, P["raw"] / "trades", Pn["processed"], accounting_schema=accounting_schema
    )
    pos = pos.merge(mk[["condition_id", "set"]], on="condition_id")
    sk = skill_table(pos[pos["set"] == "estimation"], M["min_markets_for_skill"])
    sk["roi_tercile"] = terciles(sk["roi_pooled"])
    s_ = sk.set_index("wallet")
    lab = {"pri": s_["skill_tercile"],
           "alt": s_["skill_t"].map(lambda v: "high" if v >= 1.645 else ("low" if v <= -1.645 else "mid")),
           "roi": s_["roi_tercile"]}
    first = fills.groupby("wallet")["timestamp"].min()
    test = mk[mk["set"] == "sample"].copy()
    prices = pd.read_csv(P["raw"] / "prices_nonus.csv")
    mc = market_controls(Pn, test, ex)
    mcols = ["condition_id", "liq", "half", "topic"] + MKT_CTRL
    extra = test[["condition_id", "event", "res_date", "start_ts"]]

    def restrict(df):
        df = df.merge(mc[mcols], on="condition_id").merge(extra, on="condition_id", suffixes=("", "_m"))
        df["first_trade"] = df["wallet"].map(first)
        df["first_active"] = (df["first_trade"] - DAY0) / 86400
        return df[df["start_ts_m"] > df["first_trade"]].copy()

    pt = pos[pos["set"] == "sample"]
    pp = pt[(pt["incomplete"] == 0) & (pt["entry_life"] <= 1)].copy()
    pp["entry_life"] = pp["entry_life"].clip(lower=0)
    pp["log_hours"] = np.log(((pp["resolution_ts"] - pp["entry_ts"]) / 3600).clip(lower=1 / 60))
    pp["log_size"] = np.log(pp["volume_usdc"].clip(lower=1))
    pp = restrict(pp)
    tr = restrict(build_trades(cfg, test, ex, prices).assign(set="sample"))
    PD = {k: label(pp, "sample", lab[k]) for k in lab}
    TD = {k: trade_sample(tr, "sample", lab[k], late_cut) for k in lab}
    return dict(mk=mk, cut=cut, blog=blog, sk=sk, lab=lab, pos_test=pt, PD=PD, TD=TD, prices=prices,
                pctrl=POS_CTRL + ["first_active"], tctrl=TRADE_CTRL + ["first_active"])


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------
def main():
    cfg = load_config()
    if "--phase1b" in sys.argv:
        P = cfg["paths"]
        markets = pd.read_csv(P["interim"] / "markets_nonus.csv", dtype={"token_0": str, "token_1": str})
        require_raw_trade_cache(markets, P["raw"] / "trades")
        build_fills_positions(
            markets, P["raw"] / "trades", P["processed"] / "nonus",
            accounting_schema=SCHEMA_VERSION,
        )
        return
    if "--collect" in sys.argv:
        collect(cfg)
        return
    P = cfg["paths"]
    O = P["output"]
    L = ["# Extension A: does skill persist where information is less public?", "",
         "**Specified after the Design 2 results.** Adds outputs only; no earlier output changes.", "",
         "**Hypothesis.** Skill persists in markets where information is less public (non-US elections and",
         "non-US central-bank decisions), unlike US primaries and CPI.", "",
         "## Decision rules (fixed before the results below)", "",
         f"- **Sample.** s01 filters (binary, clean resolution, scheduled, >= 3 days, $50k-$3M) on both saved Gamma "
         "pulls (end dates Jan-Sep 2026), topics = non-US elections (global-elections / world-elections tags) and "
         "non-US central-bank decisions (central-bank names in the question); US-tagged markets dropped; every "
         "condition_id of the old 229-market run excluded; at most 3 markets per event.",
         f"- **Design (Design 2 structure, forward in time).** Skill from the earliest-resolving {EST_SHARE:.0%} of "
         "markets (skill_t terciles, >= 5 complete positions); tests on the later-resolving rest, restricted to "
         "markets that opened after the wallet's first trade here.",
         "- **Q1 (s10 rule).** Skill identified if Spearman(estimation skill_t, test-period skill_t) > 0 with "
         "one-sided p < 0.05 AND High - Low test-period ROI > 0.",
         "- **Gate.** A1, A2, B and C run only if Q1 identifies skill; otherwise the analysis stops at Q1.",
         "- **A1-C.** Exactly s14's specifications, controls, event- and date-clustered SEs and verdict rule "
         "(SUPPORTED: primary one-sided p < 0.05 and predicted sign in >= 3 of R1-R4; OPPOSITE if mirrored). "
         "H1 / H2 are non-US elections / central banks.", ""]

    funnel = pd.read_csv(P["interim"] / "funnel_nonus.csv").set_index("outcome")
    D = build_nonus(cfg)
    mk, sk, blog = D["mk"], D["sk"], D["blog"]
    L += ["## Sample", "", md_table(funnel), "",
          f"Kept {len(mk)} markets ({', '.join(f'{k}: {v}' for k, v in mk['topic_raw'].value_counts().items())}), "
          f"{mk['event'].nunique()} events. Estimation: {int((mk['set'] == 'estimation').sum())} markets resolving by "
          f"{pd.to_datetime(D['cut'], unit='s'):%Y-%m-%d}; test: {int((mk['set'] == 'sample').sum())}. "
          f"{blog['taker_rows']:,} taker / {blog['maker_rows']:,} maker fill rows; {blog['markets_without_trades']} "
          f"markets without trades; price history for {D['prices']['condition_id'].nunique()} markets. "
          f"Skill labels: {len(sk):,} wallets.", ""]

    q = persistence(D["pos_test"], sk, D["lab"]["pri"], "skill_t")
    q_roi = persistence(D["pos_test"], sk, D["lab"]["roi"], "roi_pooled")
    q["tab"].to_csv(O / "table_17a_nonus_q1.csv")
    L += ["## Q1. Does skill persist?", "",
          f"- Spearman, estimation vs test-period skill_t: **{q['r']:.3f}** (one-sided p = {q['p_r']:.3g}, "
          f"{q['n']:,} wallets with >= 3 test markets)",
          f"- High - Low test-period ROI: **{q['gap']:+.3f}** (one-sided p = {q['p_gap']:.3g})",
          f"- Pooled-ROI label (reported): Spearman {q_roi['r']:.3f} (p = {q_roi['p_r']:.3g}), "
          f"High - Low ROI {q_roi['gap']:+.3f}", "",
          md_table(q["tab"].rename_axis("estimation skill_t tercile")), "",
          f"**Verdict: {'skill IS identified' if q['found'] else 'skill is NOT identified'}.**", ""]

    V = {}
    if q["found"]:
        V, tabs, Lt, flags = run_tests(design2_tests(D["PD"], D["TD"], D["pctrl"], D["tctrl"]), D["TD"])
        pd.concat(tabs, ignore_index=True).to_csv(O / "table_17b_nonus_tests.csv", index=False)
        L += Lt + ["### Things to watch", ""] + ([f"- {f}" for f in flags] or ["- No flags."]) + [""]
    else:
        L += ["Per the gate, A1, A2, B and C are **not run**.", ""]

    comp = pd.read_csv(O / "table_16c_design2_vs_design1.csv").set_index("test")
    keys = {"Q1 persistence (Spearman; ROI gap)": None, "A1 timing: entry_life (High > Low)": "A1b",
            "A1 timing: log hours to resolution (High < Low), D2 only": "A1",
            "A2 late informativeness (High x Late > 0)": "A2", "B splitting: build_hhi (High < Low)": "B",
            "C short horizon 24h (High > Low)": "C", "C short horizon 1h (High > Low)": "C1h"}
    nonus, nonus_v = [], []
    for t, k in keys.items():
        if k is None:
            nonus.append(f"{q['r']:.3f}; {q['gap']:+.3f}")
            nonus_v.append("identified" if q["found"] else "not identified")
        elif k in V:
            v = V[k]
            nonus.append(f"{v['coef']:+.4f} (t {v['t']:.2f}; date-cl. {v['t_date']:.2f})")
            nonus_v.append(f"{v['verdict']} / {v['verdict_date']}")
        else:
            nonus.append("")
            nonus_v.append("not run (Q1 gate)")
    comp = comp.reindex(list(keys)).fillna("")
    comp["Non-US"], comp["Non-US verdict"] = nonus, nonus_v
    comp.to_csv(O / "table_17c_nonus_vs_us.csv")
    L += ["## Comparison with the US designs", "",
          "US Design 1: split-half on the 134 US markets. US Design 2: Jan-Apr 2026 pre-period skill. Non-US:",
          "this extension. Verdicts for Design 2 and non-US are event- / date-clustered.", "", md_table(comp), ""]
    (O / "extension_nonus.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
