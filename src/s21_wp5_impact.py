"""Step 21 - WP5: price impact (Kyle lambda) over market life.

Pre-registered in PREREGISTRATION.md (WP5; Addendum 1 for non-US).
Intervals on the 10-minute price-history grid. For interval k of market m:
dp_k = p_{k+1} - p_k and Q_k = sum of d x USDC over taker executions in (t_k, t_{k+1}],
in thousands of USDC; intervals with p_k outside [0.02, 0.98] dropped.
lambda_{m,b} = OLS slope of dp on Q (with intercept) within market m and life bin b
(0-50, 50-75, 75-90, 90-97, 97-100% of life), only with >= 30 intervals with Q != 0;
winsorized at 1% / 99%. lambda_m = the same slope over the whole life.
H5.1 lambda_{m,b} = market FE + beta Late_b (last 10% of life), beta > 0, event-clustered.
H5.2 lambda_m = a + gamma log(taker USDC volume) + delta econ, gamma < 0.
  R1 1-hour intervals; R2 dp / sqrt(p (1 - p)); R3 taker-VWAP prices per 10 minutes;
  R4 one-step pooled (dp on Q and Q x Late with market x bin FE; Q and Q x log volume,
  Q x econ with market FE).

Output: output/wp5_impact.md, table_23_wp5_*.csv, fig17_wp5_lambda_by_life.png
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import load_config
from s09_descriptives import INK, MUTED, TERCILE, md_table
from s20_wp4_events import vwap_series
from wp_common import SAMPLES, compare, finish, fmt_specs, load_samples, loo_event, mean_stat, reg_stat, summary_row, verdict

EDGES = [0.0, 0.5, 0.75, 0.9, 0.97, 1.0001]
BINS = ["0-50%", "50-75%", "75-90%", "90-97%", "97-100%"]
COLORS = {"US": TERCILE["high"], "Non-US": TERCILE["low"]}


def intervals(mk, prices, ex, step=600, standardize=False):
    """One row per interval: condition_id, dp, Q (k USDC), life bin, plus market fields."""
    tk = ex[ex["role"] == "taker"][["condition_id", "timestamp", "dir0", "usdc"]]
    tk = tk.assign(q=tk["dir0"] * tk["usdc"] / 1000).sort_values("timestamp")
    by_m = {c: g for c, g in tk.groupby("condition_id")}
    info = mk.set_index("condition_id")
    out = []
    for cid, g in prices.groupby("condition_id"):
        if cid not in info.index:
            continue
        g = g.sort_values("t")
        if step != 600:
            g = g.assign(h=g["t"] // step).groupby("h", as_index=False).last()
        t, p = g["t"].to_numpy(np.int64), g["p"].to_numpy(float)
        if len(t) < 3:
            continue
        x = by_m.get(cid)
        if x is not None:
            cq = np.r_[0.0, np.cumsum(x["q"].to_numpy())]
            pos = np.searchsorted(x["timestamp"].to_numpy(), t, side="right")
            Q = cq[pos[1:]] - cq[pos[:-1]]
        else:
            Q = np.zeros(len(t) - 1)
        dp = np.diff(p)
        if standardize:
            dp = dp / np.sqrt(np.clip(p[:-1] * (1 - p[:-1]), 1e-6, None))
        r = info.loc[cid]
        life = (t[:-1] - r["start_ts"]) / (r["resolution_ts"] - r["start_ts"])
        keep = (p[:-1] >= 0.02) & (p[:-1] <= 0.98) & (life >= 0) & (life <= 1)
        out.append(pd.DataFrame({"condition_id": cid, "dp": dp[keep], "Q": Q[keep], "life": life[keep]}))
    iv = pd.concat(out, ignore_index=True)
    iv["bin"] = pd.cut(iv["life"], EDGES, labels=BINS, right=False).astype(str)
    return iv.merge(mk[["condition_id", "event", "res_date", "econ"]], on="condition_id")


def slopes(iv, keys):
    """OLS slope of dp on Q per group via sums; NaN unless >= 30 nonzero-Q intervals."""
    g = iv.assign(qq=iv["Q"] ** 2, qd=iv["Q"] * iv["dp"], nz=(iv["Q"] != 0).astype(int)).groupby(keys)
    s = g.agg(n=("dp", "size"), sq=("Q", "sum"), sd=("dp", "sum"), sqq=("qq", "sum"), sqd=("qd", "sum"), nz=("nz", "sum"))
    var = s["sqq"] - s["sq"] ** 2 / s["n"]
    lam = (s["sqd"] - s["sq"] * s["sd"] / s["n"]) / var.where(var > 0)
    return lam.where(s["nz"] >= 30).rename("lam").reset_index()


def winsor(s):
    lo, hi = s.quantile([0.01, 0.99])
    return s.clip(lo, hi)


def two_step(iv, mk, vol):
    cell = slopes(iv, ["condition_id", "bin"]).dropna()
    cell["lam"] = winsor(cell["lam"])
    cell["late"] = cell["bin"].isin(["90-97%", "97-100%"]).astype(float)
    cell = cell.merge(mk[["condition_id", "event", "res_date", "econ"]], on="condition_id")
    mkt = slopes(iv, ["condition_id"]).dropna()
    mkt["lam"] = winsor(mkt["lam"])
    mkt = mkt.merge(mk[["condition_id", "event", "res_date", "econ"]], on="condition_id")
    mkt["log_vol"] = np.log(mkt["condition_id"].map(vol).clip(lower=1))
    return cell, mkt


def h51(cell):
    return reg_stat(cell, "lam", ["late"], "late", fe=True)


def h52(mkt):
    xs = ["log_vol"] + (["econ"] if mkt["econ"].nunique() > 1 else [])
    return reg_stat(mkt, "lam", xs, "log_vol", fe=False)


def one_step(iv, vol):
    d = iv.copy()
    d["late"] = d["bin"].isin(["90-97%", "97-100%"]).astype(float)
    d["q_late"] = d["Q"] * d["late"]
    d["log_vol"] = np.log(d["condition_id"].map(vol).clip(lower=1))
    d["q_lv"] = d["Q"] * d["log_vol"]
    d["q_econ"] = d["Q"] * d["econ"]
    r1 = reg_stat(d.assign(condition_id=d["condition_id"] + "|" + d["bin"]), "dp", ["Q", "q_late"], "q_late", fe=True)
    xs = ["Q", "q_lv"] + (["q_econ"] if d["econ"].nunique() > 1 else [])
    r2 = reg_stat(d, "dp", xs, "q_lv", fe=True)
    return r1, r2


def main():
    cfg = load_config()
    O = cfg["paths"]["output"]
    data = load_samples(cfg, need=("ex", "prices"))
    L = ["# WP5: price impact (Kyle lambda) over market life", "",
         "Pre-registered in `PREREGISTRATION.md` (WP5) and Addendum 1; copied, not changed.", "",
         "## Pre-registered hypotheses and rule", "",
         "10-minute intervals on the price-history grid: dp = change in the outcome-0 price, Q = signed taker USDC",
         "(thousands) in the interval (p outside [0.02, 0.98] dropped). lambda_{m,b} = OLS slope of dp on Q within",
         "market x life bin (>= 30 intervals with Q != 0), winsorized 1/99. lambda is the price change per $1,000 of",
         "net taker buying. SEs clustered by event (date-clustered t alongside).", "",
         "| id | hypothesis | specification | predicted |", "|---|---|---|---|",
         "| H5.1 | impact rises near resolution | lambda_{m,b} = market FE + beta Late (last 10% of life) | beta > 0 |",
         "| H5.2 | impact falls with liquidity | lambda_m = a + gamma log(taker volume) + delta econ | gamma < 0 |", "",
         "**Rule.** SUPPORTED: predicted sign with one-sided p < 0.05 in the primary spec AND the same sign in >= 3 of",
         "R1 1-hour intervals, R2 standardized dp / sqrt(p(1-p)), R3 taker-VWAP prices, R4 one-step pooled regression.",
         "OPPOSITE if mirrored. Theory note (pre-registered): shrinking uncertainty near resolution lowers raw-price",
         "impact, so R2 separates informed trading from that scale effect.", ""]
    summ, comp, allt, binmeans = [], [], [], []
    prim = {s: {} for s in SAMPLES}
    for s in [x for x in SAMPLES if x in data]:
        S = data[s]
        mk, ex = S["markets"], S["ex"]
        vol = ex[ex["role"] == "taker"].groupby("condition_id")["usdc"].sum()
        base = intervals(mk, S["prices"], ex)
        variants = {"R1": intervals(mk, S["prices"], ex, step=3600),
                    "R2": intervals(mk, S["prices"], ex, standardize=True),
                    "R3": intervals(mk, vwap_series(ex), ex)}
        cell, mkt = two_step(base, mk, vol)
        alt = {k: two_step(v, mk, vol) for k, v in variants.items()}
        os1, os2 = one_step(base, vol)
        names = {"R1": "R1: 1-hour intervals", "R2": "R2: standardized dp", "R3": "R3: taker-VWAP prices"}
        for hid, fn, idx, os_r, sign, what in [("H5.1", h51, 0, os1, +1, "impact rises near resolution"),
                                               ("H5.2", h52, 1, os2, -1, "impact falls with liquidity")]:
            rows = [{"specification": "PRIMARY: two-step, 10-minute price history", "role": "primary",
                     **(fn((cell, mkt)[idx]) or {})}]
            rows += [{"specification": names[k], "role": "robustness", **(fn(alt[k][idx]) or {})} for k in ["R1", "R2", "R3"]]
            rows.append({"specification": "R4: one-step pooled regression", "role": "robustness", **(os_r or {})})
            tab = finish(rows, sign)
            v = verdict(tab, sign)
            loo = loo_event((cell, mkt)[idx], lambda d: (fn(d) or {}).get("coef"))
            prim[s][hid] = v
            allt.append(tab.assign(sample=s, hypothesis=hid))
            summ.append(summary_row(s, f"{hid} {what}", v, loo))
            L += [f"## {s}: {hid} {what}", "", fmt_specs(tab), "",
                  f"Leave one event out: {loo['min']:+.4f} to {loo['max']:+.4f} (same sign in {loo['same sign']:.0%}; most "
                  f"influential *{loo['event']}*). MDE {v['mde']:.4f}.", "",
                  f"Verdict ({s}): **{v['verdict']}** (date-clustered: {v['verdict_date']}).", ""]
        for b in BINS:
            r = mean_stat(cell[cell["bin"] == b], "lam")
            binmeans.append({"sample": s, "life bin": b, "cells": int((cell["bin"] == b).sum()),
                             "mean lambda": r["coef"] if r else np.nan, "±95%": 1.96 * r["se"] if r else np.nan})
        L += [f"{s}: {len(base):,} intervals in {base['condition_id'].nunique()} markets; lambda estimated for "
              f"{len(cell):,} market x bin cells and {len(mkt)} markets.", ""]
    for hid in ["H5.1", "H5.2"]:
        comp.append({"hypothesis": hid, **compare(prim.get("US", {}).get(hid), prim.get("Non-US", {}).get(hid))})
    bm = pd.DataFrame(binmeans)
    pd.concat(allt).to_csv(O / "table_23a_wp5_specs.csv", index=False)
    bm.to_csv(O / "table_23b_wp5_lambda_by_bin.csv", index=False)
    summ = pd.DataFrame(summ)
    summ.to_csv(O / "table_23c_wp5_summary.csv", index=False)
    L += ["## Mean lambda by life bin (price change per $1,000 net taker buying)", "",
          md_table(bm.set_index("sample"), "{:,.4f}"), "",
          "## Summary: US and non-US side by side", "", md_table(summ.set_index("sample"), "{:,.4f}"), "",
          "## US vs non-US (secondary, Addendum 1)", "", md_table(pd.DataFrame(comp).set_index("hypothesis"), "{:,.4f}"), ""]

    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.grid(axis="x", visible=False)
    x = np.arange(len(BINS))
    for k, s in enumerate([s for s in SAMPLES if s in set(bm["sample"])]):
        b = bm[bm["sample"] == s].set_index("life bin").reindex(BINS)
        ax.errorbar(x + (k - 0.5) * 0.1, b["mean lambda"], yerr=b["±95%"], marker="o", markersize=6, linewidth=2,
                    capsize=4, color=COLORS[s], label=s)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xticks(x, BINS, fontsize=8)
    ax.set_xlabel("Share of market life elapsed")
    ax.set_ylabel("Kyle lambda (price per $1,000 net flow)")
    ax.set_title("Price impact over market life (95% CI)")
    ax.legend(loc="upper left", fontsize=8)
    fig.savefig(O / "fig17_wp5_lambda_by_life.png")
    plt.close(fig)
    (O / "wp5_impact.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
