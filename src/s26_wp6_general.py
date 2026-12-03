"""Step 26 - WP6: does skill persist into the November 3, 2026 general election?

Pre-registered in PREREGISTRATION.md, Addendum 2 (committed before any download).
Skill (overall, taker-side, maker-side) is estimated ONLY on the 134 May-Sep US markets;
tests run on the general-election (GE) markets built by s25_wp6_collect.py.
  Q1  s10 rule: Spearman(May-Sep skill_t, GE skill_t over >= 3 GE markets) > 0 (one-sided
      p < 0.05) AND High - Low GE ROI > 0.  Hypothesis: NOT supported (information is public).
  A1, A2, B, C  s14 specs and rule (Design 2 structure: markets opened after the wallet's first
      trade in our data; first-active control; market FE; R1-R4; H1/H2 statewide vs House,
      H3-H5 liquidity, H6/H7 resolved within 24h of the state's last poll closing vs later).
  WP2 H2.1 (mean AS_24h > 0, WP2's R1-R4) and H2.4a/b (role skill persists; R3 = estimation on
      the 134 + 22 pre-period markets).
Clustering by event (race); secondary by STATE (every market shares one election date).
Event = the state's last statewide poll closing on 2026-11-03 (Smart Politics 2014 statute
compilation, as in WP4).

Output: output/wp6_general.md, output/table_25_wp6_*.csv
"""
from __future__ import annotations

import math
import os

import numpy as np
import pandas as pd

from common import load_config
from event_times_table import STATES as US_CLOSE, utc
from s07_build_measures import skill_table
from s09_descriptives import md_table
from s10_skill_and_informativeness import p_one_sided
from s11_milestone2 import MKT_CTRL, POS_CTRL, TRADE_CTRL, build_trades, label, market_controls, trade_sample
from s14_design2 import DAY0, design2_tests, persistence, run_tests, terciles
from s17_nonus import build_fills_positions
from s18_wp2_makers import maker_fills, persistence as role_persistence, role_table, spread_specs
from s25_wp6_collect import ABBR, STATES
from wp_common import K_MDE, loo_event, mean_stat, verdict as wp_verdict, fmt_specs
from position_accounting import SCHEMA_VERSION

CHI, NY, DEN, LA = "America/Chicago", "America/New_York", "America/Denver", "America/Los_Angeles"
EXTRA_CLOSE = {  # Smart Politics (2014) "Close" values for GE states not in the WP4 table; latest zone
    "AL": ("19:00", CHI), "AR": ("19:30", CHI), "CA": ("20:00", LA), "IL": ("19:00", CHI), "IN": ("18:00", CHI),
    "MS": ("19:00", CHI), "MT": ("20:00", DEN), "NV": ("19:00", LA), "NC": ("19:30", NY), "VA": ("19:00", NY)}
GE_DATE = "2026-11-03"


def poll_close_utc(state):
    ab = ABBR[STATES.index(state)]
    if ab in US_CLOSE:
        _, t, zone, _, _ = US_CLOSE[ab]
    elif ab in EXTRA_CLOSE:
        t, zone = EXTRA_CLOSE[ab]
    else:
        return np.nan
    return utc(GE_DATE, t, zone).timestamp()


def build_wp6(cfg, mk, prices, proc, accounting_schema="legacy"):
    """WP6 analysis data for a set of GE markets (also used by s27_wp6_robustness)."""
    if accounting_schema not in {"legacy", SCHEMA_VERSION}:
        raise ValueError(f"unsupported accounting schema: {accounting_schema}")
    P, M = cfg["paths"], cfg["measures"]
    late_cut = M["life_bins"][-3]
    mk = mk.copy()
    mk["event"] = mk["event_slug"].fillna(mk["condition_id"]) if "event_slug" in mk else mk["condition_id"]
    mk["res_date"] = mk["state"].fillna("unknown")  # secondary cluster = state
    mk["statewide"] = ~mk["question"].str.contains(r"House seat|-\d{2}\b|-AL\b", regex=True)
    mk["topic"] = np.where(mk["statewide"], "politics", "economics")  # H1 statewide, H2 House
    mk["poll_close"] = mk["state"].map(poll_close_utc)
    mk["outcome0"] = (mk["winning_index"] == 0).astype(int)
    mk["econ"] = 0.0
    mk["set"] = "sample"
    fills, ex, pos, blog = build_fills_positions(
        mk, P["raw"] / "trades", proc,
        accounting_schema=accounting_schema,
        corrected_sample="ge",
    )

    # ---- skill labels from the 134 May-Sep US markets only -------------------
    us_mk = pd.read_csv(P["interim"] / "markets.csv")
    us_mk["event"] = us_mk["event_slug"].fillna(us_mk["condition_id"]) if "event_slug" in us_mk else us_mk["condition_id"]
    us_mk["set"] = "estimation"
    us_pos = pd.read_csv(P["processed"] / "positions.csv.gz")
    sk = skill_table(us_pos, M["min_markets_for_skill"])
    sk["roi_tercile"] = terciles(sk["roi_pooled"])
    s_ = sk.set_index("wallet")
    lab = {"pri": s_["skill_tercile"],
           "alt": s_["skill_t"].map(lambda v: "high" if v >= 1.645 else ("low" if v <= -1.645 else "mid")),
           "roi": s_["roi_tercile"]}
    us_f = pd.read_csv(P["processed"] / "fills.csv.gz", dtype={"token_id": str})
    us_f = us_f[us_f["self_trade"] == 0]
    pre_f = pd.read_csv(P["processed"] / "fills_pre.csv.gz", dtype={"token_id": str}) \
        if (P["processed"] / "fills_pre.csv.gz").exists() else None
    firsts = [us_f[["wallet", "timestamp"]], fills[["wallet", "timestamp"]]]
    if pre_f is not None:
        firsts.append(pre_f[["wallet", "timestamp"]])
    first = pd.concat(firsts).groupby("wallet")["timestamp"].min()

    # ---- Design 2 style test samples ----------------------------------------
    mc = market_controls(dict(P, processed=proc), mk, ex)
    mc["half"] = np.where(mk.set_index("condition_id").loc[mc["condition_id"], "resolution_ts"].to_numpy()
                          - mk.set_index("condition_id").loc[mc["condition_id"], "poll_close"].to_numpy() <= 86400,
                          "first", "second")
    mcols = ["condition_id", "liq", "half", "topic"] + MKT_CTRL
    extra = mk[["condition_id", "event", "res_date", "start_ts"]]

    def restrict(df):
        df = df.merge(mc[mcols], on="condition_id").merge(extra, on="condition_id", suffixes=("", "_m"))
        df["first_trade"] = df["wallet"].map(first)
        df["first_active"] = (df["first_trade"] - DAY0) / 86400
        return df[df["start_ts_m"] > df["first_trade"]].copy()

    pp = pos[(pos["incomplete"] == 0) & (pos["entry_life"] <= 1)].copy().assign(set="sample")
    pp["entry_life"] = pp["entry_life"].clip(lower=0)
    pp["log_hours"] = np.log(((pp["resolution_ts"] - pp["entry_ts"]) / 3600).clip(lower=1 / 60))
    pp["log_size"] = np.log(pp["volume_usdc"].clip(lower=1))
    pp = restrict(pp)
    tr = restrict(build_trades(cfg, mk, ex, prices).assign(set="sample"))
    PD = {k: label(pp, "sample", lab[k]) for k in lab}
    TD = {k: trade_sample(tr, "sample", lab[k], late_cut) for k in lab}

    return dict(mk=mk, fills=fills, ex=ex, pos=pos, blog=blog, prices=prices, sk=sk, lab=lab, us_f=us_f,
                us_mk=us_mk, pre_f=pre_f, first=first, PD=PD, TD=TD)


def main():
    cfg = load_config()
    P, M, O = cfg["paths"], cfg["measures"], cfg["paths"]["output"]
    late_cut = M["life_bins"][-3]
    sim = "sim" in os.environ.get("PM_DATA_ROOT", "")
    gpath = P["interim"] / ("markets_nonus.csv" if sim else "markets_ge.csv")  # sim: stand-in GE sample
    mk = pd.read_csv(gpath, dtype={"token_0": str, "token_1": str})
    if sim:
        mk["state"] = "Ohio"
    prices = pd.read_csv(P["raw"] / ("prices_nonus.csv" if sim else "prices_ge.csv"))
    D = build_wp6(cfg, mk, prices, P["processed"] / "ge")
    mk, fills, ex, pos, blog = D["mk"], D["fills"], D["ex"], D["pos"], D["blog"]
    sk, lab, us_f, us_mk, pre_f, PD, TD = D["sk"], D["lab"], D["us_f"], D["us_mk"], D["pre_f"], D["PD"], D["TD"]

    L = ["# WP6: does skill persist into the November 3, 2026 general election?", "",
         "Pre-registered in `PREREGISTRATION.md`, Addendum 2, committed before any general-election (GE) data were",
         "downloaded. Skill comes only from the 134 May-Sep US primary / CPI markets.", "",
         "## Pre-registered hypothesis and rules", "",
         "**Hypothesis:** information in a general election is public, so May-Sep skill does NOT persist. With a",
         "one-sided rule this means: Q1 NOT SUPPORTED, with an MDE small enough that a persistence like the non-US",
         "sample's (rho ~ 0.4) would have been detected. A1-C and WP2 tests run regardless (no gate).", "",
         "- **Q1 (s10 rule):** Spearman(May-Sep skill_t, GE skill_t over >= 3 GE markets) > 0, one-sided p < 0.05, AND",
         "  High - Low GE ROI > 0.",
         "- **A1, A2, B, C:** s14 specs and rule (Design 2 structure; R1 market controls, R2 |skill_t| >= 1.645, R3 pooled",
         "  ROI terciles, R4 equal market weights; H1 / H2 statewide vs House, H3-H5 liquidity, H6 / H7 resolved within",
         "  24h of the state's last poll closing vs later).",
         "- **WP2 H2.1** (mean AS_24h > 0) and **H2.4a / b** (taker / maker role skill persists; R3 estimation on the 134",
         "  + 22 pre-period markets): WP2's rules.",
         "- SEs clustered by race (event); secondary clustering by **state** (one election date for every market; the",
         "  tables' \"date cl.\" column is state-clustered). MDE = 2.487 x SE (Spearman 2.487 / sqrt(n - 2)).", ""]
    if sim:
        L += ["**Simulated test run:** the non-US simulated markets stand in for GE markets. Not a result.", ""]
    funnel = P["interim"] / "funnel_ge.csv"
    if funnel.exists() and not sim:
        L += ["## Sample", "", md_table(pd.read_csv(funnel).set_index("outcome")), "",
              f"Kept {len(mk)} markets ({int(mk['statewide'].sum())} statewide, {int((~mk['statewide']).sum())} House), "
              f"{mk['event'].nunique()} races, {mk['state'].nunique()} states; {blog['taker_rows']:,} taker / "
              f"{blog['maker_rows']:,} maker fill rows; price history for {prices['condition_id'].nunique()} markets.", "",
              "**Note.** Statewide Senate / governor markets almost all fail s01's \"scheduled\" filter through its",
              "by-date phrase rule (questions ending \"... in 2026?\"), not through timing (they closed on time). The",
              "pre-registered \"same filters\" are applied as written, so the GE sample is House-seat markets.", ""]
    tk = ex[ex["role"] == "taker"].merge(mk[["condition_id", "poll_close"]], on="condition_id")
    after = (tk.loc[tk["timestamp"] >= tk["poll_close"], "usdc"].sum() / tk["usdc"].sum()) if len(tk) else np.nan
    L += [f"Share of GE taker USDC traded after the state's last poll closing: **{after:.1%}**.", ""]

    # ---- Q1 -------------------------------------------------------------------
    q = persistence(pos, sk, lab["pri"], "skill_t")
    mde_r = K_MDE / math.sqrt(q["n"] - 2) if q["n"] > 2 else np.nan
    L += ["## Q1. Does May-Sep skill persist into the general election?", "",
          f"- Spearman, May-Sep vs GE skill_t: **{q['r']:.3f}** (one-sided p = {q['p_r']:.3g}, {q['n']:,} wallets with "
          f">= 3 GE markets); MDE rho = {mde_r:.3f}",
          f"- High - Low GE ROI: **{q['gap']:+.3f}** (one-sided p = {q['p_gap']:.3g})", "",
          md_table(q["tab"].rename_axis("May-Sep skill_t tercile")), "",
          f"**Verdict: {'skill IS identified (persists)' if q['found'] else 'skill is NOT identified (does not persist)'}.** "
          f"The pre-registered hypothesis (no persistence) is "
          f"{'consistent with the data' if not q['found'] else 'rejected'}; "
          f"{'a persistence of rho ~ 0.4 would have been detectable (MDE ' + format(mde_r, '.2f') + ')' if mde_r < 0.4 else 'but the MDE (' + format(mde_r, '.2f') + ') is too large to rule out rho ~ 0.4'}.", ""]

    # ---- A1-C (s14 machinery) -------------------------------------------------
    V, tabs, Lt, flags = run_tests(design2_tests(PD, TD, POS_CTRL + ["first_active"], TRADE_CTRL + ["first_active"]), TD)
    L += ["**Reading the A1-C tables:** rows reuse s14's labels. \"H1: politics markets\" = statewide races (none",
          "in this sample), \"H2: economics markets\" = House races, \"H6 / H7: first / second half\" = markets resolved",
          "within 24h of the state's last poll closing / later, and \"date cl.\" = clustered by state.", ""]
    L += Lt + ["### Things to watch (A1-C)", ""] + ([f"- {f}" for f in flags] or ["- No flags."]) + [""]

    # ---- WP2 on GE markets ----------------------------------------------------
    S = {"markets": mk.assign(set="test"), "fills": fills[fills["self_trade"] == 0], "ex": ex, "prices": prices,
         "name": "GE"}
    mf = maker_fills(S)
    tab = spread_specs(mf, "AS_24h")
    v21 = wp_verdict(tab, +1)
    loo21 = loo_event(mf, lambda d: (mean_stat(d, "AS_24h_ph", "size") or {}).get("coef"))
    L += ["## WP2 H2.1 on GE maker fills: adverse selection (mean AS_24h > 0)", "", fmt_specs(tab), "",
          f"Leave one race out: {loo21['min']:+.4f} to {loo21['max']:+.4f}. MDE {v21['mde']:.4f} dollars per share.", "",
          f"Verdict: **{v21['verdict']}** (state-clustered: {v21['verdict_date']}).", ""]
    est_roles = role_table(us_f, us_mk.assign(res_date="", set="estimation"))
    test_roles = role_table(fills[fills["self_trade"] == 0], mk.assign(set="test"))
    if pre_f is not None:
        mp = pd.read_csv(P["interim"] / "markets_pre.csv")
        mp["event"] = mp["event_slug"].fillna(mp["condition_id"]) if "event_slug" in mp else mp["condition_id"]
        est_pre = pd.concat([est_roles, role_table(pre_f[pre_f["self_trade"] == 0], mp.assign(res_date="", set="estimation"))])
    else:
        est_pre = est_roles
    role_rows, summ24 = [], []
    for hid, role in [("H2.4a", "taker"), ("H2.4b", "maker")]:
        specs = [("PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets", "primary", est_roles, "roi", 5, "skill_t"),
                 ("R1: ROI = PnL / USDC bought", "robustness", est_roles, "roi_cap", 5, "skill_t"),
                 ("R2: pooled role ROI", "robustness", est_roles, "roi", 5, "pooled"),
                 ("R3: estimation on the 134 + 22 pre-period markets", "robustness", est_pre, "roi", 5, "skill_t"),
                 ("R4: >= 3 markets per role", "robustness", est_roles, "roi", 3, "skill_t")]
        out = [{"specification": n, "role": r, **(role_persistence(e, test_roles, role, c, k, m) or {})}
               for n, r, e, c, k, m in specs]
        t = pd.DataFrame(out)
        pr = t[t["role"] == "primary"].iloc[0]
        rob = t[t["role"] == "robustness"]
        ok = pd.notna(pr.get("spearman"))
        n_pos = int((rob.get("spearman", pd.Series(dtype=float)) > 0).sum())
        v = ("SUPPORTED" if ok and pr["spearman"] > 0 and pr["p"] < 0.05 and pr["gap"] > 0 and n_pos >= 3 else
             "not estimable" if not ok else "NOT SUPPORTED")
        mde = K_MDE / math.sqrt(pr["n"] - 2) if ok else np.nan
        role_rows.append(t.assign(hypothesis=hid))
        summ24.append({"hypothesis": hid, "spearman": pr.get("spearman"), "n": pr.get("n"), "gap": pr.get("gap"),
                       "MDE rho": mde, "verdict": v})
        cols = [c for c in ["spearman", "p", "n", "gap", "gap_se", "high", "low"] if c in t]
        L += [f"## WP2 {hid}: {role}-side skill persists into the GE", "", md_table(t.set_index("specification")[cols], "{:,.3f}"),
              "", f"Verdict: **{v}** (MDE rho {mde:.3f}).", ""]

    # ---- summary ---------------------------------------------------------------
    rows = [{"test": "Q1 persistence", "estimate": q["r"], "t / p": f"p = {q['p_r']:.3g}", "MDE": mde_r,
             "verdict": "identified" if q["found"] else "not identified"}]
    for k, nm in [("A1", "A1 timing (log hours, High < Low)"), ("A1b", "A1 entry_life (High > Low)"),
                  ("A2", "A2 late informativeness"), ("B", "B splitting (build_hhi, High < Low)"),
                  ("C", "C 24h markout"), ("C1h", "C 1h markout")]:
        v = V[k]
        rows.append({"test": nm, "estimate": v["coef"], "t / p": f"t = {v['t']:.2f} (state-cl. {v['t_date']:.2f})",
                     "MDE": K_MDE * abs(v["coef"] / v["t"]) if v["t"] else np.nan,
                     "verdict": f"{v['verdict']} / {v['verdict_date']}"})
    rows.append({"test": "WP2 H2.1 adverse selection", "estimate": v21["coef"], "t / p": f"t = {v21['t']:.2f}",
                 "MDE": v21["mde"], "verdict": f"{v21['verdict']} / {v21['verdict_date']}"})
    for r in summ24:
        rows.append({"test": f"WP2 {r['hypothesis']}", "estimate": r["spearman"], "t / p": f"n = {r['n']}",
                     "MDE": r["MDE rho"], "verdict": r["verdict"]})
    summ = pd.DataFrame(rows).set_index("test")
    summ.to_csv(O / "table_25a_wp6_summary.csv")
    pd.concat(tabs).to_csv(O / "table_25b_wp6_tests.csv", index=False)
    pd.concat(role_rows).to_csv(O / "table_25c_wp6_role_skill.csv", index=False)
    L += ["## Summary", "", md_table(summ, "{:,.4f}"), ""]
    (O / "wp6_general.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
