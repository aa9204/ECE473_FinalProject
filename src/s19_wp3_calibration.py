"""Step 19 - WP3 (secondary, context only): are prices calibrated?

Pre-registered in PREREGISTRATION.md (WP3; Addendum 1 for non-US).
Observations: market x horizon h in {30d, 7d, 1d, 6h, 1h}: the last price-history
price at or before resolution - h (only if the market was open then) and outcome0.
Calibration table: price buckets of 0.1 x horizons (mean price, outcome frequency,
event-clustered 95% CI).
H3.1 favorite-longshot bias: outcome0 = a + b p pooled over horizons; statistic b - 1 > 0
  (event-clustered). R1 US: + the 22 pre-period markets; non-US: election markets only.
  R2 logit model, outcome on logit(p), slope - 1 > 0. R3 1-day horizon only. R4 price =
  taker VWAP in the hour before the horizon time.

Output: output/wp3_calibration.md, table_21_wp3_*.csv, fig15_wp3_calibration.png
"""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import load_config
from s09_descriptives import INK, MUTED, TERCILE, md_table
from s10_skill_and_informativeness import p_one_sided
from wp_common import (K_MDE, SAMPLES, asof, compare, finish, fmt_specs, load_samples, loo_event, mean_stat,
                       reg_stat, summary_row, verdict)

HORIZONS = {"30d": 30 * 86400, "7d": 7 * 86400, "1d": 86400, "6h": 6 * 3600, "1h": 3600}
EDGES = np.linspace(0, 1, 11)
COLORS = {"US": TERCILE["high"], "Non-US": TERCILE["low"]}


def snapshots(mk, prices, ex):
    rows = []
    for h, sec in HORIZONS.items():
        d = mk[["condition_id", "event", "res_date", "econ", "outcome0", "start_ts", "resolution_ts"]].copy()
        d["t"] = d["resolution_ts"] - sec
        d = d[d["t"] >= d["start_ts"]].copy()
        d["horizon"] = h
        rows.append(d)
    s = pd.concat(rows, ignore_index=True)
    s = asof(s, prices, "t", "p")
    if ex is not None:  # R4: taker VWAP in [t - 1h, t]
        tk = ex[ex["role"] == "taker"][["condition_id", "timestamp", "p0", "usdc"]].sort_values("timestamp")
        vw = []
        for cid, g in s.groupby("condition_id"):
            e = tk[tk["condition_id"] == cid]
            ts, p, u = e["timestamp"].to_numpy(), e["p0"].to_numpy(), e["usdc"].to_numpy()
            cu, cpu = np.r_[0, np.cumsum(u)], np.r_[0, np.cumsum(p * u)]
            lo = np.searchsorted(ts, g["t"].to_numpy() - 3600, "left")
            hi = np.searchsorted(ts, g["t"].to_numpy(), "right")
            num, den = cpu[hi] - cpu[lo], cu[hi] - cu[lo]
            vw.append(pd.Series(np.where(den > 0, num / np.where(den > 0, den, 1), np.nan), index=g.index))
        s["p_vwap"] = pd.concat(vw)
    return s.dropna(subset=["p"])


def logit_slope(d, xcol="p"):
    """Logit of outcome0 on logit(p): slope with event- and date-clustered SEs (CR1 sandwich)."""
    d = d.dropna(subset=[xcol])
    p = d[xcol].clip(0.005, 0.995).to_numpy()
    X = np.column_stack([np.ones(len(d)), np.log(p / (1 - p))])
    y = d["outcome0"].to_numpy(float)
    b = np.zeros(2)
    for _ in range(50):
        mu = 1 / (1 + np.exp(-X @ b))
        H = (X * (mu * (1 - mu))[:, None]).T @ X
        step = np.linalg.solve(H, X.T @ (y - mu))
        b += step
        if np.abs(step).max() < 1e-10:
            break
    mu = 1 / (1 + np.exp(-X @ b))
    Hi = np.linalg.inv((X * (mu * (1 - mu))[:, None]).T @ X)
    sc = X * (y - mu)[:, None]
    out = {"coef": b[1] - 1}
    for cl, key in [("event", "t"), ("res_date", "t (date cl.)")]:
        codes, _ = pd.factorize(d[cl])
        G = codes.max() + 1
        S = np.column_stack([np.bincount(codes, weights=sc[:, j], minlength=G) for j in range(2)])
        se = math.sqrt((G / (G - 1) * Hi @ (S.T @ S) @ Hi)[1, 1])
        if cl == "event":
            out["se"] = se
        out[key] = (b[1] - 1) / se
    out.update(obs=len(d), markets=d["condition_id"].nunique(), events=d["event"].nunique(), dates=d["res_date"].nunique())
    return out


def slope_minus_one(d, xcol="p"):
    r = reg_stat(d.assign(_x=d[xcol]), "outcome0", ["_x"], "_x")
    if r is None:
        return None
    r["coef"] -= 1
    r["t"] = r["coef"] / r["se"]
    r["t (date cl.)"] = r["coef"] / r["se (date cl.)"]
    return r


def specs(s, extra, name):
    rows = []
    prim = slope_minus_one(s)
    rows.append({"specification": "PRIMARY: linear, all horizons, price history", "role": "primary", **prim})
    if name == "US":
        r1 = slope_minus_one(pd.concat([s, extra], ignore_index=True)) if extra is not None and len(extra) else None
        r1_name = "R1: + 22 pre-period markets"
    else:
        r1 = slope_minus_one(s[s["econ"] == 0])
        r1_name = "R1: election markets only"
    rows.append({"specification": r1_name, "role": "robustness", **(r1 or {})})
    rows.append({"specification": "R2: logit model, slope on logit(p) - 1", "role": "robustness", **logit_slope(s)})
    rows.append({"specification": "R3: 1-day horizon only", "role": "robustness",
                 **(slope_minus_one(s[s["horizon"] == "1d"]) or {})})
    rows.append({"specification": "R4: price = taker VWAP in the prior hour", "role": "robustness",
                 **(slope_minus_one(s.dropna(subset=["p_vwap"]), "p_vwap") or {})})
    return finish(rows, +1)


def main():
    cfg = load_config()
    P, O = cfg["paths"], cfg["paths"]["output"]
    data = load_samples(cfg, need=("ex", "prices"))
    snaps, pre = {}, None
    for s, S in data.items():
        snaps[s] = snapshots(S["markets"], S["prices"], S["ex"])
    if (P["interim"] / "markets_pre.csv").exists() and (P["raw"] / "prices_pre.csv").exists():
        mp = pd.read_csv(P["interim"] / "markets_pre.csv")
        mp["event"] = mp["event_slug"].fillna(mp["condition_id"]) if "event_slug" in mp else mp["condition_id"]
        mp["res_date"] = pd.to_datetime(mp["end_ts"], unit="s", utc=True).dt.strftime("%Y-%m-%d")
        mp["econ"] = (mp.get("topic", "") == "economics").astype(float) if "topic" in mp else 0.0
        mp["outcome0"] = (mp["winning_index"] == 0).astype(int)
        pre = snapshots(mp, pd.read_csv(P["raw"] / "prices_pre.csv"), None)

    L = ["# WP3 (secondary, context only): are prices calibrated?", "",
         "Pre-registered in `PREREGISTRATION.md` (WP3) and Addendum 1. Copied, not changed.", "",
         "## Pre-registered hypothesis and rule", "",
         "Observations: each market x horizon h in {30d, 7d, 1d, 6h, 1h} before resolution (if the market was open):",
         "the last 10-minute price-history price of outcome 0 and the realized outcome. Pooled regression",
         "outcome0 = a + b p, SEs clustered by event (date-clustered t alongside).", "",
         "| id | hypothesis | statistic | predicted |", "|---|---|---|---|",
         "| H3.1 | favorite-longshot bias (longshots overpriced, favorites underpriced) | b - 1 | > 0 |", "",
         "**Rule.** SUPPORTED if b - 1 > 0 with one-sided p < 0.05 in the primary spec AND > 0 in >= 3 of: R1 (US: + the",
         "22 Jan-Apr pre-period markets; non-US: election markets only), R2 logit model (slope on logit(p) - 1), R3 the",
         "1-day horizon only, R4 price = taker VWAP in the hour before. OPPOSITE (b < 1: prices overconfident) if",
         "mirrored. Context only: it tells us how much a trader can gain from direction alone.", ""]
    summ, prim, comp, allt, cal_all = [], {}, [], [], []
    for s in [x for x in SAMPLES if x in snaps]:
        sn = snaps[s]
        tab = specs(sn, pre if s == "US" else None, s)
        v = verdict(tab, +1)
        loo = loo_event(sn, lambda d: (slope_minus_one(d) or {}).get("coef"))
        prim[s] = v
        allt.append(tab.assign(sample=s))
        summ.append(summary_row(s, "H3.1 b - 1 > 0", v, loo))
        sn["bucket"] = pd.cut(sn["p"], EDGES, include_lowest=True, labels=[f"{a:.1f}-{b:.1f}" for a, b in zip(EDGES[:-1], EDGES[1:])])
        cal = []
        for (h, b), g in sn.groupby(["horizon", "bucket"], observed=True):
            r = mean_stat(g.assign(y=g["outcome0"].astype(float)), "y")
            cal.append({"sample": s, "horizon": h, "bucket": str(b), "n": len(g), "mean price": g["p"].mean(),
                        "outcome freq": g["outcome0"].mean(), "±95%": 1.96 * r["se"] if r else np.nan})
        pooled = []
        for b, g in sn.groupby("bucket", observed=True):
            r = mean_stat(g.assign(y=g["outcome0"].astype(float)), "y")
            pooled.append({"sample": s, "horizon": "all", "bucket": str(b), "n": len(g), "mean price": g["p"].mean(),
                           "outcome freq": g["outcome0"].mean(), "±95%": 1.96 * r["se"] if r else np.nan})
        cal_all += cal + pooled
        pt = pd.DataFrame(pooled).set_index("bucket")[["n", "mean price", "outcome freq", "±95%"]]
        bycell = pd.DataFrame(cal).pivot(index="bucket", columns="horizon", values="outcome freq")[list(HORIZONS)]
        L += [f"## {s}", "", f"{len(sn):,} market x horizon observations, {sn['condition_id'].nunique()} markets, "
              f"{sn['event'].nunique()} events.", "",
              "Calibration, all horizons pooled (outcome frequency vs mean price per bucket):", "", md_table(pt), "",
              "Outcome frequency by price bucket x horizon:", "", md_table(bycell), "",
              "H3.1 specifications (coef = b - 1):", "", fmt_specs(tab), "",
              f"Leave one event out: b - 1 from {loo['min']:+.3f} to {loo['max']:+.3f} (same sign in {loo['same sign']:.0%}; "
              f"most influential *{loo['event']}*). MDE for b: {v['mde']:.3f}.", "",
              f"Verdict ({s}): **{v['verdict']}** (date-clustered: {v['verdict_date']}). Slope b = {1 + v['coef']:.3f}.", ""]
    comp.append({"hypothesis": "H3.1 (b - 1)", **compare(prim.get("US"), prim.get("Non-US"))})
    pd.concat(allt).to_csv(O / "table_21a_wp3_specs.csv", index=False)
    pd.DataFrame(cal_all).to_csv(O / "table_21b_wp3_calibration.csv", index=False)
    summ = pd.DataFrame(summ)
    summ.to_csv(O / "table_21c_wp3_summary.csv", index=False)
    L += ["## Summary: US and non-US side by side", "", md_table(summ.set_index("sample"), "{:,.4f}"), "",
          "## US vs non-US (secondary, Addendum 1)", "", md_table(pd.DataFrame(comp).set_index("hypothesis"), "{:,.4f}"), ""]

    fig, ax = plt.subplots(figsize=(5.2, 5.0))
    ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle="--", label="perfect calibration")
    cal = pd.DataFrame(cal_all)
    for k, s in enumerate([x for x in SAMPLES if x in snaps]):
        c = cal[(cal["sample"] == s) & (cal["horizon"] == "all")]
        ax.errorbar(c["mean price"] + (k - 0.5) * 0.008, c["outcome freq"], yerr=c["±95%"], fmt="o", markersize=6,
                    color=COLORS[s], ecolor=COLORS[s], capsize=3, label=s)
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel("Mean price of outcome 0 (bucket)")
    ax.set_ylabel("Share of markets where outcome 0 won")
    ax.set_title("Calibration, all horizons pooled (95% CI)")
    ax.legend(loc="upper left", fontsize=8)
    fig.savefig(O / "fig15_wp3_calibration.png")
    plt.close(fig)
    (O / "wp3_calibration.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
