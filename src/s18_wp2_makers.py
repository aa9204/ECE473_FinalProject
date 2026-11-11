"""Step 18 - WP2 (main): do resting orders act as the market maker?

Pre-registered in PREREGISTRATION.md (WP2; Addendum 1 for the non-US sample).
One row per maker fill (each resting order filled): taker direction d = -(maker dir0),
fill price p = p0, reference m_t = last price-history price at or before t.
  ES     = d (p - m_t)                      effective half-spread paid by the taker
  AS_h   = d (m_{t+h} - m_t)                adverse selection (h = 1h, 24h, resolution)
  RS_h   = d (p - m_{t+h}) = ES - AS_h      the maker's per-share profit at horizon h
  (m at or after resolution = outcome0)
H2.1 mean AS_24h > 0; H2.2 mean RS_1h > 0; H2.3 mean RS_res > 0 (share-weighted, event-clustered).
  R1 equal weights per fill; R2 equal weight per market; R3 reference = last taker trade price
  (strictly before the fill; at or before t+h); R4 fills with p0 in [0.05, 0.95].
H2.4 role-specific skill persistence (taker H2.4a, maker H2.4b): per wallet x market x role,
  PnL = sum (token paid - price) x size for buys, (price - token paid) x size for sells; ROI =
  PnL / USDC traded. skill_t = mean ROI / SE over >= 5 estimation markets. s10 rule: Spearman
  (estimation vs test skill_t, >= 3 test markets) > 0 with one-sided p < 0.05 AND High - Low
  test ROI > 0; Spearman > 0 in >= 3 of R1 ROI = PnL / USDC bought, R2 pooled ROI, R3 Design 2
  split (US: Jan-Apr pre-period estimation; non-US: 50% estimation share), R4 >= 3 markets.

Output: output/wp2_makers.md, table_20_wp2_*.csv, fig14_wp2_spread_decomposition.png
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
from s10_skill_and_informativeness import p_one_sided, spearman
from wp_common import (K_MDE, SAMPLES, asof, attach, compare, finish, fmt_specs, load_samples, loo_event,
                       mean_stat, summary_row, verdict)

HOURS = {"1h": 3600, "24h": 86400}
COLORS = {"US": TERCILE["high"], "Non-US": TERCILE["low"]}


# --------------------------------------------------------------------------
# H2.1-H2.3: spread decomposition on maker fills
# --------------------------------------------------------------------------
def maker_fills(S):
    mk, f = S["markets"], S["fills"]
    mf = attach(f[f["role"] == "maker"].copy(), mk)
    mf = mf[mf["timestamp"] <= mf["resolution_ts"]].copy()
    mf["d"] = -mf["dir0"]
    taker_px = S["ex"][S["ex"]["role"] == "taker"][["condition_id", "timestamp", "p0"]].rename(
        columns={"timestamp": "t", "p0": "p"})
    for ref, src, exact0 in [("ph", S["prices"], True), ("tr", taker_px, False)]:
        mf = asof(mf, src, "timestamp", f"m0_{ref}", exact=exact0)
        for h, sec in HOURS.items():
            mf["_th"] = mf["timestamp"] + sec
            mf = asof(mf, src, "_th", f"m{h}_{ref}")
            past = mf["_th"] >= mf["resolution_ts"]
            mf.loc[past, f"m{h}_{ref}"] = mf.loc[past, "outcome0"]
        mf[f"mres_{ref}"] = mf["outcome0"].astype(float)
        mf[f"ES_{ref}"] = mf["d"] * (mf["p0"] - mf[f"m0_{ref}"])
        for h in ["1h", "24h", "res"]:
            mf[f"AS_{h}_{ref}"] = mf["d"] * (mf[f"m{h}_{ref}"] - mf[f"m0_{ref}"])
            mf[f"RS_{h}_{ref}"] = mf["d"] * (mf["p0"] - mf[f"m{h}_{ref}"])
    mf["w_mkt"] = mf["size"] / mf.groupby("condition_id")["size"].transform("sum")
    return mf.drop(columns="_th")


def spread_specs(mf, stat):
    y = f"{stat}_ph"
    rows = []
    for name, role, d, col, w in [
            ("PRIMARY: share-weighted, price-history reference", "primary", mf, y, "size"),
            ("R1: each fill weighted equally", "robustness", mf, y, None),
            ("R2: each market weighted equally", "robustness", mf, y, "w_mkt"),
            ("R3: reference = last taker trade price", "robustness", mf, f"{stat}_tr", "size"),
            ("R4: fills with p0 in [0.05, 0.95]", "robustness", mf[mf["p0"].between(0.05, 0.95)], y, "size")]:
        r = mean_stat(d, col, w) or {"coef": np.nan, "se": np.nan, "t": np.nan, "t (date cl.)": np.nan}
        rows.append({"specification": name, "role": role, **r})
    return finish(rows, +1)


# --------------------------------------------------------------------------
# H2.4: role-specific skill persistence
# --------------------------------------------------------------------------
def role_table(f, mk):
    f = attach(f.copy(), mk, cols=("event", "res_date", "resolution_ts", "set"))
    f = f[f["timestamp"] <= f["resolution_ts"]]
    buy = f["side"].eq("BUY")
    f["pnl"] = np.where(buy, f["token_won"] - f["price"], f["price"] - f["token_won"]) * f["size"]
    f["buy_usdc"] = np.where(buy, f["usdc"], 0.0)
    g = f.groupby(["wallet", "condition_id", "role", "event", "set"], as_index=False)[["pnl", "usdc", "buy_usdc"]].sum()
    g["roi"] = g["pnl"] / g["usdc"]
    g["roi_cap"] = g["pnl"] / g["buy_usdc"].where(g["buy_usdc"] > 0)
    return g


def wallet_skill(rows, col, min_n):
    r = rows.dropna(subset=[col])
    w = r.groupby("wallet").agg(n=("condition_id", "nunique"), m=(col, "mean"), sd=(col, "std"),
                                pnl=("pnl", "sum"), usdc=("usdc", "sum"))
    w = w[w["n"] >= min_n]
    w["skill_t"] = w["m"] / (w["sd"].where(w["sd"] > 0) / np.sqrt(w["n"]))
    w["pooled"] = w["pnl"] / w["usdc"]
    return w


def persistence(est, test, role, col="roi", min_n=5, measure="skill_t"):
    e = wallet_skill(est[est["role"] == role], col, min_n).dropna(subset=[measure])
    if len(e) < 9:
        return None
    lab = pd.qcut(e[measure].rank(method="first"), 3, labels=["low", "mid", "high"]).astype(str)
    tt = test[test["role"] == role]
    t3 = wallet_skill(tt, col, 3).dropna(subset=[measure])
    both = e[[measure]].join(t3[[measure]], rsuffix="_t", how="inner")
    if len(both) < 10:
        return None
    r, p = spearman(both[measure], both[measure + "_t"])
    w = tt.groupby("wallet")[["pnl", "usdc"]].sum()
    w["roi"] = (w["pnl"] / w["usdc"]).clip(-1, 5)
    w["grp"] = lab.reindex(w.index)
    hi, lo = w.loc[w["grp"] == "high", "roi"], w.loc[w["grp"] == "low", "roi"]
    gap = hi.mean() - lo.mean()
    se = math.sqrt(hi.var() / len(hi) + lo.var() / len(lo)) if len(hi) > 1 and len(lo) > 1 else np.nan
    return {"spearman": r, "p": p, "n": len(both), "gap": gap, "gap_se": se, "high": len(hi), "low": len(lo)}


def role_specs(S, cfg, role):
    mk = S["markets"]
    g = role_table(S["fills"], mk)
    est, test = g[g["set"] == "estimation"], g[g["set"] == "test"]
    rows = [("PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets", "primary", est, test, "roi", 5, "skill_t"),
            ("R1: ROI = PnL / USDC bought", "robustness", est, test, "roi_cap", 5, "skill_t"),
            ("R2: pooled role ROI", "robustness", est, test, "roi", 5, "pooled")]
    if S["name"] == "US":
        pre = cfg["paths"]["processed"] / "fills_pre.csv.gz"
        if pre.exists():
            fp = pd.read_csv(pre, dtype={"token_id": str})
            mp = pd.read_csv(cfg["paths"]["interim"] / "markets_pre.csv")
            mp["event"] = mp["event_slug"].fillna(mp["condition_id"]) if "event_slug" in mp else mp["condition_id"]
            mp["res_date"] = ""
            mp["set"] = "estimation"
            rows.append(("R3: Design 2 split (Jan-Apr pre-period estimation)", "robustness",
                         role_table(fp[fp["self_trade"] == 0], mp), g.assign(set="test"), "roi", 5, "skill_t"))
    else:
        mk2 = mk.assign(set=np.where(mk["resolution_ts"] <= mk["resolution_ts"].quantile(0.5), "estimation", "test"))
        g2 = role_table(S["fills"], mk2)
        rows.append(("R3: estimation share 50%", "robustness", g2[g2["set"] == "estimation"], g2[g2["set"] == "test"],
                     "roi", 5, "skill_t"))
    rows.append(("R4: >= 3 markets per role", "robustness", est, test, "roi", 3, "skill_t"))
    out = []
    for name, rl, e, t, col, n, meas in rows:
        r = persistence(e, t, role, col, n, meas)
        out.append({"specification": name, "role": rl, **(r or {})})
    tab = pd.DataFrame(out)
    pr = tab[tab["role"] == "primary"].iloc[0]
    rob = tab[tab["role"] == "robustness"]
    n_pos, n_neg = int((rob["spearman"] > 0).sum()), int((rob["spearman"] < 0).sum())
    if pr["spearman"] > 0 and pr["p"] < 0.05 and pr["gap"] > 0 and n_pos >= 3:
        v = "SUPPORTED"
    elif pr["spearman"] < 0 and p_one_sided(-pr["spearman"] * math.sqrt((pr["n"] - 2) / (1 - pr["spearman"] ** 2))) < 0.05 \
            and pr["gap"] < 0 and n_neg >= 3:
        v = "OPPOSITE"
    else:
        v = "NOT SUPPORTED"

    def loo_fn(d):
        r = persistence(d[d["set"] == "estimation"], d[d["set"] == "test"], role)
        return r["spearman"] if r else None

    loo = loo_event(g, loo_fn)
    return tab, {"verdict": v, "coef": pr["spearman"], "se": 1 / math.sqrt(pr["n"] - 2), "p": pr["p"],
                 "gap": pr["gap"], "gap_se": pr["gap_se"], "n_rob": n_pos, "n": pr["n"],
                 "mde": K_MDE / math.sqrt(pr["n"] - 2), "mde_gap": K_MDE * pr["gap_se"]}, loo


# --------------------------------------------------------------------------
def main():
    cfg = load_config()
    O = cfg["paths"]["output"]
    data = load_samples(cfg)
    for k, S in data.items():
        S["name"] = k
    H = [("H2.1", "AS_24h", "adverse selection: prices move toward takers within 24h"),
         ("H2.2", "RS_1h", "makers earn a spread at 1h"),
         ("H2.3", "RS_res", "makers profit net of adverse selection, to resolution")]
    L = ["# WP2: do resting orders act as the market maker? Maker vs taker profits", "",
         "Pre-registered in `PREREGISTRATION.md` (WP2) and Addendum 1 (non-US sample). The hypotheses, measures,",
         "specifications and decision rule below are copied from there; nothing was changed after seeing results.", "",
         "## Pre-registered hypotheses and rule", "",
         "One observation per maker fill (a resting order being filled). Taker direction d = -(maker dir0), fill",
         "price p = p0, reference m_t = last 10-minute price-history price at or before the fill:",
         "ES = d (p - m_t), AS_h = d (m_{t+h} - m_t), RS_h = d (p - m_{t+h}) = ES - AS_h, with m = outcome0 at or after",
         "resolution. RS_res is the maker's per-share profit to resolution. Means are share-weighted, SEs clustered",
         "by event (date-clustered t alongside).", "",
         "| id | hypothesis | statistic | predicted |", "|---|---|---|---|",
         "| H2.1 | adverse selection | mean AS_24h | > 0 |", "| H2.2 | makers earn a spread at 1h | mean RS_1h | > 0 |",
         "| H2.3 | makers profit to resolution | mean RS_res | > 0 |",
         "| H2.4a / b | taker- / maker-side skill persists | Spearman and High - Low test ROI | > 0 and > 0 |", "",
         "**Rule (s10 / s14).** SUPPORTED: predicted sign with one-sided p < 0.05 in the primary spec AND the same sign",
         "in >= 3 of 4 robustness specs (H2.1-H2.3: R1 equal weights, R2 equal market weights, R3 taker-trade reference,",
         "R4 p0 in [0.05, 0.95]; H2.4: R1 ROI on USDC bought, R2 pooled ROI, R3 Design 2 split / non-US 50% split, R4",
         ">= 3 markets). OPPOSITE if mirrored. MDE = 2.487 x primary SE (Spearman: 2.487 / sqrt(n - 2)).", "",
         "**Simulated check.** On `sim/` data, `simulate.py` already plants a known answer: takers pay 0.2-1.0 cents",
         "over the price path (a maker spread) and informed takers trade toward the outcome (adverse selection).",
         "The script was run there first; see `sim/output/wp2_makers.md` (not a result).", ""]

    summ, comp_rows, dec_rows, all_tabs = [], [], [], []
    prim = {s: {} for s in SAMPLES}
    MF = {s: maker_fills(data[s]) for s in data}
    for s, mf in MF.items():
        for stat in ["ES", "AS_1h", "AS_24h", "AS_res", "RS_1h", "RS_24h", "RS_res"]:
            r = mean_stat(mf, f"{stat}_ph", "size")
            dec_rows.append({"sample": s, "statistic": stat, "mean": r["coef"], "±95%": 1.96 * r["se"], "t": r["t"]})
    dec = pd.DataFrame(dec_rows)
    dec.to_csv(O / "table_20a_wp2_decomposition.csv", index=False)
    L += ["## Spread decomposition (descriptive, primary weighting)", "",
          md_table(dec.set_index("sample"), "{:,.4f}"), "",
          f"Maker fills: " + ", ".join(f"{s} {len(mf):,} in {mf['condition_id'].nunique()} markets" for s, mf in MF.items())
          + ". Units: dollars per share.", ""]

    for hid, stat, what in H:
        L += [f"## {hid}: {what}", ""]
        for s, mf in MF.items():
            tab = spread_specs(mf, stat)
            v = verdict(tab, +1)
            loo = loo_event(mf, lambda d: (mean_stat(d, f"{stat}_ph", "size") or {}).get("coef"))
            prim[s][hid] = v
            all_tabs.append(tab.assign(sample=s, hypothesis=hid))
            summ.append(summary_row(s, f"{hid} mean {stat} > 0", v, loo))
            L += [f"**{s}**", "", fmt_specs(tab), "",
                  f"Leave one event out: {loo['min']:+.4f} to {loo['max']:+.4f} (same sign in {loo['same sign']:.0%}; "
                  f"most influential *{loo['event']}*). MDE {v['mde']:.4f} dollars per share.", "",
                  f"Verdict ({s}): **{v['verdict']}** (date-clustered: {v['verdict_date']}).", ""]
        c = compare(prim.get("US", {}).get(hid), prim.get("Non-US", {}).get(hid))
        comp_rows.append({"hypothesis": hid, **c})

    for hid, role, what in [("H2.4a", "taker", "taker-side skill persists"), ("H2.4b", "maker", "maker-side skill persists")]:
        L += [f"## {hid}: {what}", ""]
        for s in data:
            tab, v, loo = role_specs(data[s], cfg, role)
            prim[s][hid] = v
            all_tabs.append(tab.assign(sample=s, hypothesis=hid))
            summ.append({"sample": s, "hypothesis": f"{hid} {role} skill persists", "primary": v["coef"],
                         "t (event)": np.nan, "t (date)": np.nan, "robust same sign": f"{v['n_rob']}/4", "MDE": v["mde"],
                         "leave-one-event-out range": f"{loo['min']:+.3f} to {loo['max']:+.3f}",
                         "verdict": v["verdict"]})
            show = tab.set_index("specification")[["spearman", "p", "n", "gap", "gap_se", "high", "low"]]
            L += [f"**{s}**", "", md_table(show, "{:,.3f}"), "",
                  f"Spearman {v['coef']:.3f} (p = {v['p']:.3g}, n = {v['n']}), High - Low test ROI {v['gap']:+.3f}. "
                  f"Leave one event out: Spearman {loo['min']:+.3f} to {loo['max']:+.3f}. MDE rho = {v['mde']:.3f}; "
                  f"ROI gap MDE {v['mde_gap']:.3f}.", "", f"Verdict ({s}): **{v['verdict']}**.", ""]
        comp_rows.append({"hypothesis": hid, **compare(prim.get("US", {}).get(hid), prim.get("Non-US", {}).get(hid))})

    pd.concat(all_tabs, ignore_index=True).to_csv(O / "table_20b_wp2_specs.csv", index=False)
    summ = pd.DataFrame(summ)
    summ.to_csv(O / "table_20c_wp2_summary.csv", index=False)
    comp = pd.DataFrame(comp_rows).set_index("hypothesis")
    L += ["## Summary: US and non-US side by side", "", md_table(summ.set_index("sample"), "{:,.4f}"), "",
          "## US vs non-US (secondary, Addendum 1)", "",
          "Difference in the primary statistic (US - non-US), z on independent samples with event-clustered SEs",
          "(Spearman SE ~ 1/sqrt(n - 2)). Descriptive; does not affect any verdict.", "",
          md_table(comp, "{:,.4f}"), "",
          "Limitation (pre-registered): maker rebates and liquidity rewards are paid off-book and are not in the fills.", ""]

    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.grid(axis="x", visible=False)
    stats = ["ES", "AS_1h", "AS_24h", "AS_res", "RS_1h", "RS_24h", "RS_res"]
    x = np.arange(len(stats))
    for k, s in enumerate([s for s in SAMPLES if s in MF]):
        d = dec[dec["sample"] == s].set_index("statistic").reindex(stats)
        ax.bar(x + (k - 0.5) * 0.38, d["mean"], width=0.36, color=COLORS[s], label=s,
               yerr=d["±95%"], ecolor=INK, capsize=3, error_kw={"elinewidth": 1})
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xticks(x, ["eff. spread", "AS 1h", "AS 24h", "AS res.", "RS 1h", "RS 24h", "RS res."])
    ax.set_ylabel("Dollars per share (share-weighted)")
    ax.set_title("Maker fills: spread, adverse selection, realized spread (95% CI)")
    ax.legend(loc="upper left", fontsize=8)
    fig.savefig(O / "fig14_wp2_spread_decomposition.png")
    plt.close(fig)
    (O / "wp2_makers.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
