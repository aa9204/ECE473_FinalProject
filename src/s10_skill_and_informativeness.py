"""Step 10 - The two Milestone II tests, with decision rules fixed in advance.

Q1. Did we find high-skill traders?
    Skill is estimated on the EARLIER half of markets (s07). A label is only
    meaningful if it predicts performance on the LATER half, which the label
    never saw. We re-estimate skill_t on the evaluation markets the same way
    and test persistence two ways:
      (a) Spearman rank correlation between estimation and evaluation skill_t
      (b) high-minus-low tercile difference in evaluation ROI and hit rate
    DECISION: skill is "found" if the correlation in (a) is positive with
    one-sided p < 0.05 AND the high-minus-low ROI gap in (b) is positive.

Q2. Are high-skill traders' late trades more informative?
    Informativeness of a taker trade = how much better it predicted the
    outcome than the market price did at the moment it traded:
        excess accuracy  m = dir0 * (outcome0 - p0)
    m is the probability the trade was right minus the probability the price
    gave it; uninformed trades average 0 if prices are calibrated. Near
    resolution prices are close to 0 or 1, so |m| shrinks mechanically. To put
    early and late trades on the same scale we divide by the outcome's
    standard deviation at the trade price:
        z = m / sqrt(p0 * (1 - p0))
    For an uninformed trade z has mean 0 and variance 1 at ANY price, so a
    higher average z late means more information, not just a different scale.
    Trades at p0 outside [0.02, 0.98] are dropped (near-certain, z unstable)
    and z is winsorized at the 1st/99th percentiles.

    Primary specification (fixed before looking at results):
        z = a + b1*High + b2*Late + b3*High x Late
      * High vs Low skill tercile (mid and unlabeled wallets dropped)
      * Late = last 10% of market life
      * each wallet x market x (early/late) cell weighted equally, so a single
        wallet that trades 1,000 times does not dominate
      * standard errors clustered by market (all trades in a market share one
        outcome, so markets - not trades - are the independent units)
    DECISION: late trades of high-skill wallets are "more informative" if
    b3 > 0 with one-sided p < 0.05 in the primary specification AND b3 > 0
    in at least 3 of the 4 robustness specifications (late = last 5% / 25%,
    trade-weighted, USDC-weighted).

Outputs: output/skill_and_informativeness.md, table_6_*.csv, table_7_*.csv,
         fig7_informativeness_cells.png
"""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import load_config
from s07_build_measures import skill_table
from s09_descriptives import INK, MUTED, TERCILE, md_table


def p_one_sided(t: float) -> float:
    """P(T > t) under a standard normal (fine for 100+ clusters)."""
    return 0.5 * math.erfc(t / math.sqrt(2))


def spearman(x: pd.Series, y: pd.Series) -> tuple[float, float]:
    r = x.rank().corr(y.rank())
    n = len(x)
    t = r * math.sqrt((n - 2) / max(1 - r * r, 1e-12))
    return r, p_one_sided(t)


def mean_ci(s: pd.Series) -> tuple[float, float]:
    return s.mean(), 1.96 * s.std() / math.sqrt(max(len(s), 1))


# --------------------------------------------------------------------------
# Q1: skill persistence
# --------------------------------------------------------------------------
def q1(cfg, P, L):
    markets = pd.read_csv(P["interim"] / "markets.csv")
    pos = pd.read_csv(P["processed"] / "positions.csv.gz")
    est = pd.read_csv(P["processed"] / "wallet_skill.csv")
    cut = markets["resolution_ts"].quantile(cfg["measures"]["skill_split_quantile"])
    ev_ids = set(markets.loc[markets["resolution_ts"] > cut, "condition_id"])
    pe = pos[pos["condition_id"].isin(ev_ids)]

    ev = skill_table(pe, min_n=3).rename(columns=lambda c: c if c == "wallet" else c + "_ev")
    both = est.merge(ev[["wallet", "skill_t_ev"]], on="wallet")
    r, p_r = spearman(both["skill_t"], both["skill_t_ev"])

    # Wallet-level evaluation performance by estimation tercile.
    pc = pe[(pe["incomplete"] == 0) & (pe["capital"] > 0)]
    w = pc.groupby("wallet").agg(roi_ev=("pnl", "sum"), cap=("capital", "sum"), hit_ev=("correct", "mean"),
                                 n_ev=("condition_id", "nunique")).reset_index()
    w["roi_ev"] = w["roi_ev"] / w["cap"]
    w = w.merge(est[["wallet", "skill_t", "skill_tercile", "n_markets_est", "hit_rate", "roi_pooled"]], on="wallet")
    rows = []
    for t in TERCILE:
        g = w[w["skill_tercile"] == t]
        m_roi, ci_roi = mean_ci(g["roi_ev"].clip(-1, 5))
        m_hit, ci_hit = mean_ci(g["hit_ev"])
        rows.append({"tercile": t, "wallets": len(g), "est_skill_t (median)": g["skill_t"].median(),
                     "est_ROI": g["roi_pooled"].mean(), "est_hit": g["hit_rate"].mean(),
                     "eval_ROI": m_roi, "eval_ROI ±95%": ci_roi, "eval_hit": m_hit, "eval_hit ±95%": ci_hit})
    t6 = pd.DataFrame(rows).set_index("tercile")
    t6.to_csv(P["output"] / "table_6_skill_persistence.csv")

    hi, lo = w[w.skill_tercile == "high"], w[w.skill_tercile == "low"]
    gap = hi["roi_ev"].clip(-1, 5).mean() - lo["roi_ev"].clip(-1, 5).mean()
    se = math.sqrt(hi["roi_ev"].clip(-1, 5).var() / len(hi) + lo["roi_ev"].clip(-1, 5).var() / len(lo))
    p_gap = p_one_sided(gap / se) if se > 0 else float("nan")
    found = (r > 0) and (p_r < 0.05) and (gap > 0)

    L += ["## Q1. Did we identify high-skill traders?", "",
          "**Method.** Markets are split by resolution date: skill is estimated only on the earlier half",
          f"({len(markets) - len(ev_ids)} markets) and tested on the later half ({len(ev_ids)} markets). For each wallet",
          "with at least 5 complete positions in the earlier half, skill_t = mean per-market ROI divided by",
          "its standard error (a t-statistic: high when a wallet earns consistently, not from one lucky bet).",
          f"Wallets are ranked into terciles. {len(est):,} wallets received a label.", "",
          "**Persistence test (decision rule fixed in advance):** skill is identified if estimation-period",
          "skill_t predicts evaluation-period skill_t (Spearman correlation > 0, one-sided p < 0.05) and",
          "high-tercile wallets earn more than low-tercile wallets in the evaluation markets.", "",
          f"- Spearman correlation, estimation vs. evaluation skill_t: **{r:.3f}** (one-sided p = {p_r:.3g}, "
          f"{len(both):,} wallets with at least 3 evaluation markets)",
          f"- High minus low evaluation ROI: **{gap:+.3f}** (one-sided p = {p_gap:.3g})", "",
          md_table(t6), "",
          f"**Verdict: {'skill IS identified - the label persists out of sample' if found else 'skill is NOT reliably identified - the label does not clearly persist out of sample'}.**", ""]
    return found


# --------------------------------------------------------------------------
# Q2: informativeness of late trades
# --------------------------------------------------------------------------
def prep_trades(P):
    tr = pd.read_csv(P["processed"] / "trades_eval.csv.gz", dtype={"token_id": str})
    tr = tr[tr["skill_tercile"].isin(["high", "low"])].copy()
    tr = tr[tr["p0"].between(0.02, 0.98)]
    tr["m"] = tr["dir0"] * (tr["outcome0"] - tr["p0"])
    z = tr["m"] / np.sqrt(tr["p0"] * (1 - tr["p0"]))
    lo, hi = z.quantile([0.01, 0.99])
    tr["z"] = z.clip(lo, hi)
    tr["high"] = (tr["skill_tercile"] == "high").astype(float)
    return tr


def run_spec(tr, late_cut, weight):
    d = tr.copy()
    d["late"] = (d["life"] >= late_cut).astype(float)
    d["hxl"] = d["high"] * d["late"]
    if weight == "cell":
        w = 1.0 / d.groupby(["wallet", "condition_id", "late"])["z"].transform("size")
    elif weight == "usdc":
        w = d["usdc"]
    else:
        w = pd.Series(1.0, index=d.index)
    # Weighted least squares = OLS on rows scaled by sqrt(weight), constant included.
    sw = np.sqrt((w / w.mean()).to_numpy())
    Xc = np.column_stack([np.ones(len(d)), d[["high", "late", "hxl"]].to_numpy()]) * sw[:, None]
    y = d["z"].to_numpy() * sw
    beta = np.linalg.lstsq(Xc, y, rcond=None)[0]
    XtX_inv = np.linalg.pinv(Xc.T @ Xc)
    u = y - Xc @ beta
    groups = d["condition_id"].to_numpy()
    meat = np.zeros((4, 4))
    G = 0
    for g in np.unique(groups):
        idx = groups == g
        s = Xc[idx].T @ u[idx]
        meat += np.outer(s, s)
        G += 1
    n, k = Xc.shape
    V = G / (G - 1) * (n - 1) / (n - k) * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.diag(V))
    out = pd.DataFrame({"coef": beta, "se": se, "t": beta / se},
                       index=["const", "high", "late", "high_x_late"])
    return out, n, G, d, w


def q2(cfg, P, L):
    tr = prep_trades(P)
    specs = [("Primary: late = last 10%, cell-weighted", 0.90, "cell"),
             ("Late = last 5%, cell-weighted", 0.95, "cell"),
             ("Late = last 25%, cell-weighted", 0.75, "cell"),
             ("Late = last 10%, trade-weighted", 0.90, "trade"),
             ("Late = last 10%, USDC-weighted", 0.90, "usdc")]
    rows, primary = [], None
    for name, cut, wt in specs:
        res, n, G, d, w = run_spec(tr, cut, wt)
        b3, t3 = res.loc["high_x_late", "coef"], res.loc["high_x_late", "t"]
        rows.append({"specification": name, "b3 (high x late)": b3, "se": res.loc["high_x_late", "se"],
                     "t": t3, "one-sided p": p_one_sided(t3), "trades": int(n), "markets": int(G)})
        if primary is None:
            primary = (res, n, G, d, w)
    t7 = pd.DataFrame(rows).set_index("specification")
    t7.to_csv(P["output"] / "table_7_informativeness_tests.csv")

    res, n, G, d, w = primary
    # Cell means (cell-weighted) with cluster-robust CIs via the regression.
    cells = []
    for hi_ in (0, 1):
        for la in (0, 1):
            m = (d["high"] == hi_) & (d["late"] == la)
            ww = w[m]
            mean = float((d.loc[m, "z"] * ww).sum() / ww.sum())
            # Cluster SE of a weighted mean.
            dm = d.loc[m].assign(_w=ww, _r=(d.loc[m, "z"] - mean) * ww)
            s = dm.groupby("condition_id")["_r"].sum()
            se = math.sqrt((s ** 2).sum()) / ww.sum()
            cells.append({"skill": "high" if hi_ else "low", "timing": "late (last 10%)" if la else "early",
                          "mean z": mean, "±95%": 1.96 * se, "trades": int(m.sum())})
    cells = pd.DataFrame(cells)
    cells.to_csv(P["output"] / "table_7b_informativeness_cells.csv", index=False)

    # Figure: 2x2 cell means.
    fig, ax = plt.subplots(figsize=(6, 3.8))
    ax.grid(axis="x", visible=False)
    x = np.array([0, 1])
    for k, t in enumerate(["low", "high"]):
        c = cells[cells.skill == t]
        ax.errorbar(x + (k - 0.5) * 0.08, c["mean z"], yerr=c["±95%"], marker="o", markersize=6,
                    linewidth=2, capsize=4, color=TERCILE[t], label=f"{t} skill")
        ax.annotate(f"{t} skill", (x[-1] + (k - 0.5) * 0.08, c["mean z"].iloc[-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=8, color=INK)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xticks(x, ["Early trades", "Late trades (last 10%)"])
    ax.set_xlim(-0.4, 1.6)
    ax.set_ylabel("Mean standardized excess accuracy (z)")
    ax.set_title("Trade informativeness by skill and timing (95% CI)")
    ax.legend(loc="upper left", fontsize=8)
    fig.savefig(P["output"] / "fig7_informativeness_cells.png")
    plt.close(fig)

    b3 = t7.iloc[0]["b3 (high x late)"]
    p3 = t7.iloc[0]["one-sided p"]
    n_rob = int((t7.iloc[1:]["b3 (high x late)"] > 0).sum())
    yes = (b3 > 0) and (p3 < 0.05) and (n_rob >= 3)
    hl = res.loc[["const", "high", "late", "high_x_late"], "coef"].sum()

    L += ["## Q2. Are high-skill traders' late trades more informative?", "",
          "**Measure.** For each taker trade, excess accuracy m = dir x (outcome - price): how much more",
          "likely the trade was to be right than the market price implied. Uninformed trades average zero.",
          "Because prices near resolution sit close to 0 or 1, m mechanically shrinks late, so we divide by",
          "the outcome's standard deviation at the trade price: z = m / sqrt(p(1-p)). For an uninformed",
          "trade z averages 0 with variance 1 at every price, so early and late trades are comparable.", "",
          "**Decision rule (fixed in advance):** late trades of high-skill wallets are more informative if the",
          "interaction b3 in z = a + b1 High + b2 Late + b3 High x Late is positive with one-sided p < 0.05",
          "in the primary specification and positive in at least 3 of 4 robustness specifications.", "",
          f"Primary sample: {n:,} taker trades by high- and low-tercile wallets in {G} evaluation markets.", "",
          md_table(res.rename_axis("z (primary)")), "",
          md_table(cells.set_index(["skill"]).rename_axis("skill")), "",
          md_table(t7), "",
          f"- High-skill late trades, mean z = {hl:+.3f} (are they informative at all: > 0?)",
          f"- Primary b3 = {b3:+.3f}, one-sided p = {p3:.3g}; b3 > 0 in {n_rob} of 4 robustness specs", "",
          f"**Verdict: {'YES - high-skill wallets' + chr(39) + ' late trades are more informative' if yes else 'NO - we do not find that high-skill wallets' + chr(39) + ' late trades are more informative'}.**", ""]
    return yes


def main():
    cfg = load_config()
    P = cfg["paths"]
    L = ["# Skill identification and late-trade informativeness", ""]
    q1(cfg, P, L)
    q2(cfg, P, L)
    (P["output"] / "skill_and_informativeness.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()