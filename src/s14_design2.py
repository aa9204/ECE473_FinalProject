"""Step 14 - Design 2: skill from a PRE-PERIOD, tested on the whole sample.

Design 2 was specified AFTER seeing the Milestone II results. It is a second
design, not a replacement: s10/s11 outputs are not changed.

Why: Design 1 splits the 134 sample markets by date, so skill is estimated on
33-67 markets and tested on the rest, and wallets that only arrive later can
only enter late. Design 2 estimates skill on a separate, earlier set of markets
(s13: same filters, resolving Jan-Apr 2026) and tests on ALL 134 markets.

DESIGN
  Labels (pre-period markets only, wallets with >= 5 complete positions):
    pri  skill_t terciles (mean ROI / SE)                 <- primary
    alt  skill_t >= 1.645 vs <= -1.645
    roi  pooled ROI (pnl / capital) terciles
  Test sample: positions / taker trades in the 134 sample markets by High or
    Low wallets, restricted to markets that OPENED AFTER the wallet's first
    trade in our data (pre-period + sample fills), so every wallet could have
    entered at any point of the market's life.
  Controls: s11's observation controls + the wallet's first active date
    (days); market FE in the primary spec; s11's market liquidity controls in R1.
  Inference: SEs clustered by event (event_slug) - primary - and, reported
    alongside, by election / release date (calendar date of the scheduled end).

SPECIFICATIONS (same for every test)
  baseline  pri, no controls, no FE (reference)
  PRIMARY   pri, controls + market FE
  R1        pri, controls + market liquidity controls, no FE
  R2        alt label, controls + FE
  R3        pooled-ROI label, controls + FE
  R4        pri, controls + FE, markets weighted equally
  H1-H7     pri, controls + FE within politics / economics, liquidity terciles,
            first / second half of the sample period

DECISION RULE (s10/s11's): SUPPORTED if the pre-named coefficient has the
predicted sign with one-sided p < 0.05 in the PRIMARY spec (event-clustered)
AND the predicted sign in >= 3 of R1-R4. OPPOSITE if the same holds for the
opposite sign; otherwise NOT SUPPORTED. The verdict is also reported with
date clustering. SYSTEMATIC: predicted sign in >= 5 of 7 subsamples, none
significantly opposite.

TESTS
  Q1  persistence: pre-period skill_t vs sample-period skill_t (Spearman > 0,
      one-sided p < 0.05) AND High - Low sample-period ROI > 0 (s10's rule)
  A1  y = log hours before resolution at entry; High predicted < 0 (later).
      Secondary: entry_life (share of market life), predicted > 0.
  A2  z_res = High + Late + High x Late (+ controls); High x Late predicted > 0
  B   build_hhi = High + log size + taker share (+ ...); High predicted < 0
  C   z_24h (primary) and z_1h = High + Late (+ controls); High predicted > 0

Outputs: data/processed/{fills,executions,positions}_pre.csv.gz,
         output/design2_results.md, output/table_16_design2_*.csv
"""
from __future__ import annotations

import math
import sys

import numpy as np
import pandas as pd

from common import load_config, write_table
from s05_build_fills import build_market
from s06_build_positions import build_executions, position_stats
from s07_build_measures import skill_table
from s09_descriptives import md_table
from s10_skill_and_informativeness import p_one_sided, spearman
from s11_milestone2 import (MKT_CTRL, POS_CTRL, TRADE_CTRL, build_trades, label, market_controls,
                            trade_sample, verdict)
from position_accounting import (
    SCHEMA_VERSION,
    require_raw_trade_cache,
    write_phase1b_sample,
)

DAY0 = pd.Timestamp("2026-01-01", tz="UTC").timestamp()
CLUSTERS = ("event", "res_date")
SPECS = [  # name, role, design, subset, fe, market controls, weighting
    ("Baseline: no controls, no FE", "baseline", "pri", None, False, False, "base"),
    ("PRIMARY: controls + market FE", "primary", "pri", None, True, False, "base"),
    ("R1: market liquidity controls, no FE", "robustness", "pri", None, False, True, "base"),
    ("R2: alt skill (|skill_t| >= 1.645)", "robustness", "alt", None, True, False, "base"),
    ("R3: pooled-ROI terciles", "robustness", "roi", None, True, False, "base"),
    ("R4: markets weighted equally", "robustness", "pri", None, True, False, "market"),
    ("H1: politics markets", "heterogeneity", "pri", ("topic", "politics"), True, False, "base"),
    ("H2: economics markets", "heterogeneity", "pri", ("topic", "economics"), True, False, "base"),
    ("H3: low-liquidity tercile", "heterogeneity", "pri", ("liq", "low"), True, False, "base"),
    ("H4: mid-liquidity tercile", "heterogeneity", "pri", ("liq", "mid"), True, False, "base"),
    ("H5: high-liquidity tercile", "heterogeneity", "pri", ("liq", "high"), True, False, "base"),
    ("H6: first half of sample period", "heterogeneity", "pri", ("half", "first"), True, False, "base"),
    ("H7: second half of sample period", "heterogeneity", "pri", ("half", "second"), True, False, "base"),
]


# --------------------------------------------------------------------------
# Estimation: market FE, clustering on a separate variable
# --------------------------------------------------------------------------
def fe_wls(d, y, xs, w=None, fe=True, clusters=CLUSTERS):
    """Weighted OLS with optional market FE (within-market demeaning) and CR1
    SEs clustered on each variable in `clusters`. Returns {cluster: table}."""
    d = d.dropna(subset=[y] + xs)
    if len(d) < 10:
        return None
    m_codes, _ = pd.factorize(d["condition_id"])
    M = m_codes.max() + 1
    wt = np.ones(len(d)) if w is None else d[w].to_numpy(float)
    wt = wt / wt.mean()
    Y, X = d[y].to_numpy(float), d[xs].to_numpy(float)
    if fe:
        sw = np.bincount(m_codes, weights=wt, minlength=M)

        def dm(v):
            return v - (np.bincount(m_codes, weights=wt * v, minlength=M) / sw)[m_codes]

        Y = dm(Y)
        X = np.column_stack([dm(X[:, j]) for j in range(X.shape[1])])
        names = list(xs)
    else:
        X = np.column_stack([np.ones(len(d)), X])
        names = ["const"] + list(xs)
    mu = np.average(X, axis=0, weights=wt)
    var = np.average((X - mu) ** 2, axis=0, weights=wt)
    keep = [j for j, nm in enumerate(names) if nm == "const" or var[j] > 1e-12]
    X, names = X[:, keep], [names[j] for j in keep]
    n, k = X.shape
    if n <= k:
        return None
    s = np.sqrt(wt)
    Xs, Ys = X * s[:, None], Y * s
    XtX_inv = np.linalg.pinv(Xs.T @ Xs)
    beta = XtX_inv @ Xs.T @ Ys
    sc = Xs * (Ys - Xs @ beta)[:, None]
    out = {}
    for cl in clusters:
        codes, _ = pd.factorize(d[cl])
        G = codes.max() + 1
        if G < 2:
            continue
        S = np.column_stack([np.bincount(codes, weights=sc[:, j], minlength=G) for j in range(k)])
        V = G / (G - 1) * (n - 1) / (n - k) * XtX_inv @ (S.T @ S) @ XtX_inv
        se = np.sqrt(np.clip(np.diag(V), 0, None))
        r = pd.DataFrame({"coef": beta, "se": se, "t": beta / np.where(se > 0, se, np.nan)}, index=names)
        r.attrs.update(n=n, G=G)
        out[cl] = r
    return out


def prepare(data, spec, ctrl, base_w):
    name, role, design, subset, fe, mkt, wmode = spec
    d = data[design]
    if subset is not None:
        d = d[d[subset[0]] == subset[1]]
    d = d.copy()
    d["_w"] = 1.0 if base_w is None else d[base_w]
    if wmode == "market" and len(d):
        d["_w"] = d["_w"] / d.groupby("condition_id")["_w"].transform("sum")
    controls = [] if role == "baseline" else (ctrl + MKT_CTRL if mkt else ctrl)
    return d, fe, controls


def run_test(data, y, xs, coef, sign, ctrl, base_w=None):
    rows, primary = [], None
    for spec in SPECS:
        d, fe, controls = prepare(data, spec, ctrl, base_w)
        res = fe_wls(d, y, xs + controls, "_w", fe) if len(d) else None
        dd = d.dropna(subset=[y] + xs + controls)
        both = dd.groupby("condition_id")["high"].agg(["min", "max"])
        row = {"specification": spec[0], "role": spec[1], "outcome": y, "coefficient": coef,
               "predicted sign": "+" if sign > 0 else "-", "coef": np.nan, "se": np.nan, "t": np.nan,
               "p (predicted dir.)": np.nan, "t (date cl.)": np.nan, "p (date cl.)": np.nan,
               "obs": len(dd), "markets": dd["condition_id"].nunique(), "events": dd["event"].nunique(),
               "dates": dd["res_date"].nunique(), "markets w/ both groups": int((both["min"] < both["max"]).sum()),
               "high obs": int(dd["high"].sum()) if len(dd) else 0}
        if res and "event" in res and coef in res["event"].index:
            c, se, t = res["event"].loc[coef, ["coef", "se", "t"]]
            row.update(coef=c, se=se, t=t, **{"p (predicted dir.)": p_one_sided(sign * t)})
        if res and "res_date" in res and coef in res["res_date"].index:
            td = res["res_date"].loc[coef, "t"]
            row.update(**{"t (date cl.)": td, "p (date cl.)": p_one_sided(sign * td)})
        row["note"] = "small cell" if (row["markets w/ both groups"] < 15 or row["high obs"] < 100) else ""
        rows.append(row)
        if spec[1] == "primary":
            primary = (res, dd, xs + controls, fe)
    return pd.DataFrame(rows), primary


def verdicts(tab, sign):
    v = verdict(tab, sign)
    tab_d = tab.assign(t=tab["t (date cl.)"], **{"p (predicted dir.)": tab["p (date cl.)"]})
    v["verdict_date"] = verdict(tab_d, sign)["verdict"]
    v["t_date"] = tab.loc[tab["role"] == "primary", "t (date cl.)"].iloc[0]
    return v


def leave_one_event_out(primary, y, coef):
    res, d, xs, fe = primary
    full = res["event"].loc[coef, "coef"]
    out = []
    for e in d["event"].unique():
        r = fe_wls(d[d["event"] != e], y, xs, "_w", fe, clusters=("event",))
        if r and "event" in r and coef in r["event"].index:
            out.append({"event": e, "coef": r["event"].loc[coef, "coef"], "t": r["event"].loc[coef, "t"]})
    o = pd.DataFrame(out)
    top = o.loc[(o["coef"] - full).abs().idxmax()]
    return {"full": full, "min": o["coef"].min(), "max": o["coef"].max(),
            "same sign": float((np.sign(o["coef"]) == np.sign(full)).mean()),
            "event": top["event"], "coef without": top["coef"], "t without": top["t"]}


def fmt_tab(tab):
    d = tab.set_index("specification")[["coef", "se", "t", "p (predicted dir.)", "t (date cl.)", "obs",
                                         "markets", "events", "dates", "high obs", "note"]].copy()
    d["p (predicted dir.)"] = d["p (predicted dir.)"].map(lambda v: "" if pd.isna(v) else f"{v:.3g}")
    for c in ["obs", "markets", "events", "dates", "high obs"]:
        d[c] = d[c].map(lambda v: f"{int(v):,}")
    return md_table(d)


def verdict_block(v, what, loo):
    sysw = "SYSTEMATIC across subsamples" if v["systematic"] else "NOT systematic across subsamples"
    return [f"Leave one event out: coefficient ranges {loo['min']:+.4f} to {loo['max']:+.4f} (full {loo['full']:+.4f}); "
            f"same sign in {loo['same sign']:.0%} of drops; most influential event *{loo['event']}* "
            f"(without it {loo['coef without']:+.4f}, t = {loo['t without']:.2f}).", "",
            f"- Primary {v['coef']:+.4f}: t = {v['t']:.2f} clustered by event, t = {v['t_date']:.2f} by date; "
            f"predicted sign in {v['n_rob']} of 4 robustness specs and {v['n_het']} of {v['n_het_total']} subsamples "
            f"({v['het_sig_opp']} significantly opposite).", "",
            f"**Verdict: {v['verdict']}** (event-clustered; with date clustering: {v['verdict_date']}). "
            f"Hypothesis: {what}. Heterogeneity: {sysw}.", ""]


# --------------------------------------------------------------------------
# Pre-period build (same code paths as s05/s06)
# --------------------------------------------------------------------------
def build_pre(P, accounting_schema="legacy"):
    if accounting_schema not in {"legacy", SCHEMA_VERSION}:
        raise ValueError(f"unsupported accounting schema: {accounting_schema}")
    mp = pd.read_csv(P["interim"] / "markets_pre.csv", dtype={"token_0": str, "token_1": str})
    if accounting_schema == SCHEMA_VERSION:
        require_raw_trade_cache(mp, P["raw"] / "trades")
    log = {k: 0 for k in ["taker_rows", "all_rows", "maker_rows", "rows_unknown_token",
                          "rows_bad_price_or_size", "markets_without_trades"]}
    frames = [f for f in (build_market(m, P["raw"] / "trades", log) for m in mp.itertuples()) if f is not None]
    if not frames and accounting_schema != SCHEMA_VERSION:
        raise ValueError("no fills were reconstructed for the legacy pre-period build")
    fills = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if accounting_schema == SCHEMA_VERSION:
        tables, corrected_dir = write_phase1b_sample(mp, fills, P["processed"], "pre")
        print(f"{SCHEMA_VERSION} pre-period tables written to {corrected_dir}")
        return mp, fills, tables["positions"], log
    if accounting_schema != "legacy":
        raise ValueError(f"unsupported accounting schema: {accounting_schema}")
    ex = build_executions(fills[fills["self_trade"] == 0])
    mk = mp.set_index("condition_id")
    rows = []
    for (cid, w), g in ex.groupby(["condition_id", "wallet"], sort=False):
        r = position_stats(g, mk.at[cid, "resolution_ts"], int(mk.at[cid, "winning_index"]))
        r.update(condition_id=cid, wallet=w)
        rows.append(r)
    pos = pd.DataFrame(rows).merge(mp[["condition_id", "start_ts", "resolution_ts", "winning_index"]], on="condition_id")
    pos["outcome0"] = (pos["winning_index"] == 0).astype(int)
    pos["correct"] = ((pos["direction"] == 1) == (pos["outcome0"] == 1)).astype(int)
    pos["entry_life"] = (pos["entry_ts"] - pos["start_ts"]) / (pos["resolution_ts"] - pos["start_ts"])
    pos["roi"] = pos["pnl"] / pos["capital"].where(pos["capital"] > 0)
    write_table(fills, P["processed"] / "fills_pre.csv.gz")
    write_table(ex, P["processed"] / "executions_pre.csv.gz")
    write_table(pos, P["processed"] / "positions_pre.csv.gz")
    return mp, fills, pos, log


def terciles(s):
    return pd.qcut(s.rank(method="first"), 3, labels=["low", "mid", "high"]).astype(str)


def persistence(pos_s, sk_pre, lab, col):
    """s10's Q1 with pre-period labels: Spearman of the pre-period measure vs the
    sample-period measure (>= 3 sample markets), High - Low sample ROI."""
    ev = skill_table(pos_s, min_n=3)
    both = sk_pre[["wallet", col]].merge(ev[["wallet", col]], on="wallet", suffixes=("", "_s"))
    r, p_r = spearman(both[col], both[col + "_s"])
    pc = pos_s[(pos_s["incomplete"] == 0) & (pos_s["capital"] > 0)]
    w = pc.groupby("wallet").agg(pnl=("pnl", "sum"), cap=("capital", "sum"), hit=("correct", "mean"),
                                 n=("condition_id", "nunique")).reset_index()
    w["roi"] = (w["pnl"] / w["cap"]).clip(-1, 5)
    w["grp"] = w["wallet"].map(lab)
    hi, lo = w[w["grp"] == "high"], w[w["grp"] == "low"]
    gap = hi["roi"].mean() - lo["roi"].mean()
    se = math.sqrt(hi["roi"].var() / len(hi) + lo["roi"].var() / len(lo)) if len(hi) > 1 and len(lo) > 1 else np.nan
    tab = w[w["grp"].isin(["low", "mid", "high"])].groupby("grp").agg(
        wallets=("wallet", "size"), sample_ROI=("roi", "mean"), sample_hit=("hit", "mean"),
        median_markets=("n", "median")).reindex(["low", "mid", "high"])
    found = r > 0 and p_r < 0.05 and gap > 0
    return {"r": r, "p_r": p_r, "n": len(both), "gap": gap, "p_gap": p_one_sided(gap / se) if se > 0 else np.nan,
            "found": found, "tab": tab}


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def build_design2(cfg):
    """Design 2 analysis data (also used by s16/s17): pre-period labels and
    restricted position / trade samples on the 134 sample markets."""
    P, M = cfg["paths"], cfg["measures"]
    O = P["output"]
    late_cut = M["life_bins"][-3]

    # ---- pre-period: build and label ----------------------------------------
    mp, fills_pre, pos_pre, blog = build_pre(P)
    sk_pre = skill_table(pos_pre, M["min_markets_for_skill"])
    sk_pre["roi_tercile"] = terciles(sk_pre["roi_pooled"])
    write_table(sk_pre, P["processed"] / "wallet_skill_pre.csv")
    s_ = sk_pre.set_index("wallet")
    lab = {"pri": s_["skill_tercile"],
           "alt": s_["skill_t"].map(lambda v: "high" if v >= 1.645 else ("low" if v <= -1.645 else "mid")),
           "roi": s_["roi_tercile"]}

    # ---- sample period (all 134 markets) ------------------------------------
    markets = pd.read_csv(P["interim"] / "markets.csv")
    if "topic" not in markets:
        markets["topic"] = "all"
    markets["set"] = "sample"
    markets["event"] = markets["event_slug"].fillna(markets["condition_id"])
    markets["res_date"] = pd.to_datetime(markets["end_ts"], unit="s", utc=True).dt.strftime("%Y-%m-%d")
    assert not set(markets["condition_id"]) & set(mp["condition_id"]), "pre-period overlaps the sample"
    ex = pd.read_csv(P["processed"] / "executions.csv.gz", dtype={"token_id": str})
    pos = pd.read_csv(P["processed"] / "positions.csv.gz").assign(set="sample")
    prices = pd.read_csv(P["raw"] / "prices.csv")
    fills_s = pd.read_csv(P["processed"] / "fills.csv.gz", usecols=["wallet", "timestamp"])
    first = pd.concat([fills_pre[["wallet", "timestamp"]], fills_s]).groupby("wallet")["timestamp"].min()

    mc = market_controls(P, markets, ex)
    mcols = ["condition_id", "liq", "half", "topic"] + MKT_CTRL
    mk_extra = markets[["condition_id", "event", "res_date", "start_ts"]]

    def restrict(df):
        df = df.merge(mc[mcols], on="condition_id").merge(mk_extra, on="condition_id", suffixes=("", "_m"))
        df["first_trade"] = df["wallet"].map(first)
        df["first_active"] = (df["first_trade"] - DAY0) / 86400
        return df[df["start_ts_m"] > df["first_trade"]].copy()

    pp = pos[(pos["incomplete"] == 0) & (pos["entry_life"] <= 1)].copy()
    pp["entry_life"] = pp["entry_life"].clip(lower=0)
    pp["log_hours"] = np.log(((pp["resolution_ts"] - pp["entry_ts"]) / 3600).clip(lower=1 / 60))
    pp["log_size"] = np.log(pp["volume_usdc"].clip(lower=1))
    pp["log_n_build"] = np.log(pp["n_build_exec"].clip(lower=1))
    n_pos_before = pp["wallet"].map(lab["pri"]).isin(["high", "low"]).sum()
    pp = restrict(pp)
    tr = build_trades(cfg, markets, ex, prices).assign(set="sample")
    tr = restrict(tr)
    PD = {k: label(pp, "sample", lab[k]) for k in lab}
    TD = {k: trade_sample(tr, "sample", lab[k], late_cut) for k in lab}
    pctrl, tctrl = POS_CTRL + ["first_active"], TRADE_CTRL + ["first_active"]

    return dict(P=P, M=M, O=O, late_cut=late_cut, mp=mp, blog=blog, sk_pre=sk_pre, lab=lab, markets=markets,
                pos=pos, n_pos_before=n_pos_before, PD=PD, TD=TD, pctrl=pctrl, tctrl=tctrl)


def design2_tests(PD, TD, pctrl, tctrl):
    """The A1-C test list shared by Design 2 and the non-US extension."""
    tests = [("A1", "A1 timing", PD, "log_hours", ["high"], "high", -1, pctrl, None,
              "high-skill wallets enter closer to resolution"),
             ("A1b", "A1 secondary (entry_life)", PD, "entry_life", ["high"], "high", +1, pctrl, None,
              "high-skill wallets enter later in market life"),
             ("A2", "A2 late informativeness", TD, "z_res", ["high", "late", "hxl"], "hxl", +1, tctrl, "cell_w",
              "high-skill wallets' late trades are more informative"),
             ("B", "B splitting", PD, "build_hhi", ["high"], "high", -1, pctrl, None,
              "high-skill wallets build positions in more, smaller slices"),
             ("C", "C short horizon (24h)", TD, "z_24h", ["high", "late"], "high", +1, tctrl, "cell_w",
              "high-skill trades predict 24h price moves"),
             ("C1h", "C short horizon (1h), secondary", TD, "z_1h", ["high", "late"], "high", +1, tctrl, "cell_w",
              "high-skill trades predict 1h price moves")]
    return tests


def run_tests(tests, TD):
    """Run each test across SPECS; returns verdicts, tables, markdown, flags."""
    L = []
    V, tabs, flags = {}, [], []
    for key, title, data, y, xs, coef, sign, ctrl, bw, what in tests:
        tab, prim = run_test(data, y, xs, coef, sign, ctrl, bw)
        v = verdicts(tab, sign)
        loo = leave_one_event_out(prim, y, coef)
        V[key] = v
        tabs.append(tab.assign(test=title))
        L += [f"## {title}", "",
              f"y = {y}; coefficient {coef}, predicted {'> 0' if sign > 0 else '< 0'}"
              + (" ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life." if data is TD else
                 " ; positions (incomplete positions dropped)."), "",
              fmt_tab(tab), ""] + verdict_block(v, what, loo)
        sm = tab[(tab["note"] != "") & (tab["role"] != "baseline")]
        if len(sm):
            flags.append(f"{title}: small cells in " + ", ".join(sm["specification"]) + ".")
        if loo["same sign"] < 1 or abs(loo["coef without"] - loo["full"]) > 0.5 * abs(loo["full"]):
            flags.append(f"{title}: dropping event *{loo['event']}* moves the primary estimate "
                         f"{loo['full']:+.4f} -> {loo['coef without']:+.4f}.")
        if v["verdict"] != v["verdict_date"]:
            flags.append(f"{title}: verdict changes with date clustering ({v['verdict']} -> {v['verdict_date']}).")
    return V, tabs, L, flags


def main():
    cfg = load_config()
    if "--phase1b" in sys.argv:
        build_pre(cfg["paths"], accounting_schema=SCHEMA_VERSION)
        return
    D = build_design2(cfg)
    P, M, O, late_cut = D["P"], D["M"], D["O"], D["late_cut"]
    mp, blog, sk_pre, lab, markets, pos = D["mp"], D["blog"], D["sk_pre"], D["lab"], D["markets"], D["pos"]
    n_pos_before, PD, TD, pctrl, tctrl = D["n_pos_before"], D["PD"], D["TD"], D["pctrl"], D["tctrl"]

    n_lab = {k: int(lab[k].isin(["high", "low"]).sum()) for k in lab}
    act = set(pos["wallet"])
    L = ["# Design 2: pre-period skill, tested on all 134 sample markets", "",
         "**Design 2, specified after seeing the Milestone II results.** It is an additional design; nothing in",
         "`skill_and_informativeness.md`, `milestone2_results.md` or `exploratory_skill_measure.md` changes.", "",
         "## Data", "",
         f"- Pre-period: {len(mp)} markets resolving 2026-01-01 to 2026-04-30 that pass the same s01 filters "
         f"({', '.join(f'{k}: {v}' for k, v in mp['topic'].value_counts().items()) if 'topic' in mp else 'simulated'}); "
         f"no overall or per-topic cap, at most 3 per event. {blog['taker_rows']:,} taker and {blog['maker_rows']:,} "
         f"maker fill rows; {blog['markets_without_trades']} markets without trades.",
         f"- Skill labels (>= {M['min_markets_for_skill']} complete pre-period positions): {len(sk_pre):,} wallets, of which "
         f"{len(act & set(sk_pre['wallet'])):,} trade in the sample markets. High/Low wallets: skill_t terciles "
         f"{n_lab['pri']:,}; |skill_t| >= 1.645 {n_lab['alt']:,}; pooled-ROI terciles {n_lab['roi']:,}.",
         f"- Test sample: {len(markets)} sample markets ({markets['event'].nunique()} events, "
         f"{markets['res_date'].nunique()} election/release dates). Restricting to markets that opened after the "
         f"wallet's first trade in our data keeps {int(PD['pri'].shape[0]):,} of {int(n_pos_before):,} High/Low "
         f"complete positions.", "",
         "## Design and decision rules (fixed before the results below)", "",
         "| spec | what it is |", "|---|---|",
         "| Baseline | skill_t terciles, no controls, no FE (reference only) |",
         "| PRIMARY | skill_t terciles, observation controls + first active date + market FE |",
         "| R1 | as primary, market liquidity controls instead of FE |",
         "| R2 | label: skill_t >= 1.645 vs <= -1.645 |",
         "| R3 | label: pooled-ROI terciles |",
         "| R4 | as primary, each market weighted equally |",
         "| H1-H7 | primary within politics / economics; low / mid / high liquidity tercile; first / second half of the sample period |",
         "",
         "Observation controls are s11's (positions: log size, taker share; trades: log trailing-24h volume,",
         "|p0 - 0.5|, log trade size) plus the wallet's first active date. SEs are clustered by **event**",
         "(primary) and, reported alongside, by **election/release date** (date of the scheduled end).", "",
         "**Decision rule (s10/s11's).** SUPPORTED if the pre-named coefficient has the predicted sign with",
         "one-sided p < 0.05 in the PRIMARY spec (event-clustered) AND the predicted sign in at least 3 of",
         "R1-R4; OPPOSITE if the same holds for the opposite sign; otherwise NOT SUPPORTED. The verdict is",
         "repeated with date clustering. SYSTEMATIC: predicted sign in at least 5 of 7 subsamples, none",
         "significantly opposite. Q1 uses s10's rule: Spearman(pre-period skill_t, sample-period skill_t) > 0",
         "with one-sided p < 0.05 AND High - Low sample-period ROI > 0.", "",
         "| test | outcome | coefficient | predicted |", "|---|---|---|---|",
         "| A1 timing | log hours before resolution at entry | High | < 0 (later) |",
         "| A1 secondary | entry_life | High | > 0 |",
         "| A2 late informativeness | z_res | High x Late | > 0 |",
         "| B splitting | build_hhi | High | < 0 |",
         "| C short horizon | z_24h (primary), z_1h | High | > 0 |", ""]

    # ---- Q1 -------------------------------------------------------------------
    q = persistence(pos, sk_pre, lab["pri"], "skill_t")
    q_roi = persistence(pos, sk_pre, lab["roi"], "roi_pooled")
    q["tab"].to_csv(O / "table_16a_design2_q1.csv")
    L += ["## Q1. Does pre-period skill persist into the sample period?", "",
          f"- Spearman, pre-period vs sample-period skill_t: **{q['r']:.3f}** (one-sided p = {q['p_r']:.3g}, "
          f"{q['n']:,} wallets with >= 3 sample markets)",
          f"- High - Low sample-period ROI (skill_t terciles): **{q['gap']:+.3f}** (one-sided p = {q['p_gap']:.3g})",
          f"- Pooled-ROI label (reported): Spearman {q_roi['r']:.3f} (p = {q_roi['p_r']:.3g}), High - Low ROI "
          f"{q_roi['gap']:+.3f} (p = {q_roi['p_gap']:.3g})", "",
          md_table(q["tab"].rename_axis("pre-period skill_t tercile")), "",
          f"**Verdict: {'skill IS identified' if q['found'] else 'skill is NOT identified'}** (pooled-ROI label: "
          f"{'identified' if q_roi['found'] else 'not identified'}).", ""]

    # ---- tests ---------------------------------------------------------------
    V, tabs, Lt, flags = run_tests(design2_tests(PD, TD, pctrl, tctrl), TD)
    L += Lt
    allt = pd.concat(tabs, ignore_index=True)
    allt.to_csv(O / "table_16b_design2_tests.csv", index=False)
    n_dates = markets["res_date"].nunique()
    if n_dates < 30:
        flags.append(f"Only {n_dates} election/release dates: date-clustered SEs rest on few clusters.")

    # ---- comparison with Design 1 ------------------------------------------
    comp = []

    def d1(path, outcome, coef, sign):
        try:
            t = pd.read_csv(O / path)
        except FileNotFoundError:
            return (np.nan, np.nan, "n/a")
        t = t[(t["outcome"] == outcome) & (t["coefficient"] == coef)]
        v = verdict(t, sign)
        return (v["coef"], v["t"], v["verdict"])

    # Design 1 Q1, recomputed exactly as s10 does (no files written).
    mk = pd.read_csv(P["interim"] / "markets.csv")
    cut = mk["resolution_ts"].quantile(M["skill_split_quantile"])
    pe = pos[pos["condition_id"].isin(mk.loc[mk["resolution_ts"] > cut, "condition_id"])]
    sk1 = pd.read_csv(P["processed"] / "wallet_skill.csv")
    q1 = persistence(pe, sk1, sk1.set_index("wallet")["skill_tercile"], "skill_t")
    comp.append({"test": "Q1 persistence (Spearman; ROI gap)",
                 "Design 1": f"{q1['r']:.3f}; {q1['gap']:+.3f}", "Design 1 verdict": "identified" if q1["found"] else "not identified",
                 "Design 2": f"{q['r']:.3f}; {q['gap']:+.3f}", "Design 2 verdict": "identified" if q["found"] else "not identified"})
    for key, nm, path, outcome, coef, sign in [
            ("A1b", "A1 timing: entry_life (High > Low)", "table_9_test_a_timing.csv", "entry_life", "high", +1),
            ("A1", "A1 timing: log hours to resolution (High < Low), D2 only", None, None, None, None),
            ("A2", "A2 late informativeness (High x Late > 0)", "table_10_test_a2_late_informativeness.csv", "z_res", "hxl", +1),
            ("B", "B splitting: build_hhi (High < Low)", "table_11_test_b_splitting.csv", "build_hhi", "high", -1),
            ("C", "C short horizon 24h (High > Low)", "table_12_test_c_short_horizon.csv", "z_24h", "high", +1),
            ("C1h", "C short horizon 1h (High > Low)", "table_12_test_c_short_horizon.csv", "z_1h", "high", +1)]:
        c1, t1, v1 = d1(path, outcome, coef, sign) if path else (np.nan, np.nan, "n/a")
        v = V[key]
        comp.append({"test": nm, "Design 1": "" if pd.isna(c1) else f"{c1:+.4f} (t {t1:.2f})", "Design 1 verdict": v1,
                     "Design 2": f"{v['coef']:+.4f} (t {v['t']:.2f}; date-cl. {v['t_date']:.2f})",
                     "Design 2 verdict": f"{v['verdict']} / {v['verdict_date']}"})
    comp = pd.DataFrame(comp).set_index("test")
    comp.to_csv(O / "table_16c_design2_vs_design1.csv")
    L += ["## Comparison with Design 1", "",
          "Design 1 = skill from the earlier half of the 134 markets, tested on the later half (s10/s11; market-",
          "clustered). Design 2 verdicts are shown event-clustered / date-clustered.", "",
          md_table(comp), "",
          "## Things to watch", ""] + ([f"- {f}" for f in flags] or ["- No small-cell, influence or clustering flags."]) + [""]
    (O / "design2_results.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
