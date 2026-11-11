"""Step 12 - EXPLORATORY: does the skill measure make test A1 mechanical?

Not a pre-registered test. Nothing here changes any specification or verdict
in s10/s11; it is a diagnostic written after seeing the US-only results.

Hypothesis: skill_t = mean ROI / SE rewards LOW VARIANCE, so the high tercile
may be wallets that buy near-certain outcomes late in a market's life. If so,
"high-skill wallets enter later" (A1) is mechanical, not strategic.

  1. By skill_t tercile (and pooled-ROI tercile), ESTIMATION-period positions:
     median entry_life, share entered in the last 10% of life, mean price of
     the side bought, share of buys at price >= 0.90, mean / SD of ROI.
  2. Re-label skill with pooled ROI (pnl_est / capital_est) terciles, which does
     not reward low variance. Rerun A1 and Q1 with the same specs. R2 (the
     |skill_t| >= 1.645 cut) has no pooled-ROI analog; it becomes top vs bottom
     quintile of pooled ROI.
  3. Rerun A1 with the entry price (price paid for the side bought) as a
     control, continuous and as price buckets, and within each bucket.
  4. Wisconsin Democratic governor primary: high-tercile wallets on the losing
     side late, and the prices they paid.

Output: output/exploratory_skill_measure.md, table_15_exploratory_*.csv
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from common import load_config
from s07_build_measures import skill_table
from s09_descriptives import md_table
from s10_skill_and_informativeness import p_one_sided, spearman
from s11_milestone2 import (POS_CTRL, fe_wls, fmt_tab, label, market_controls, run_test, verdict,
                            verdict_lines)

BUCKETS = [0, 0.1, 0.3, 0.7, 0.9, 1.0001]
BUCKET_NAMES = ["<0.10", "0.10-0.30", "0.30-0.70", "0.70-0.90", ">=0.90"]
BASE_BUCKET = "0.30-0.70"


def terciles(s: pd.Series) -> pd.Series:
    return pd.qcut(s.rank(method="first"), 3, labels=["low", "mid", "high"]).astype(str)


def quintile_ends(s: pd.Series) -> pd.Series:
    q = pd.qcut(s.rank(method="first"), 5, labels=False)
    return pd.Series(np.select([q == 4, q == 0], ["high", "low"], "mid"), index=s.index)


def price_paid(ex, pos):
    """Share-weighted price of the side bet on, over the executions that built
    the position (as in s11's Q1 reconciliation)."""
    b = ex.merge(pos[["wallet", "condition_id", "direction"]], on=["wallet", "condition_id"])
    b = b[np.sign(b["signed0"]) == b["direction"]]
    b["cost"] = np.where(b["direction"] == 1, b["p0"], 1 - b["p0"]) * b["size"]
    c = b.groupby(["wallet", "condition_id"])[["cost", "size"]].sum()
    return (c["cost"] / c["size"]).rename("price_paid").reset_index()


def profile(pos_est, buys, lab, late_cut, sk):
    rows = []
    for t in ["low", "mid", "high"]:
        w = lab[lab == t].index
        p = pos_est[pos_est["wallet"].isin(w)]
        b = buys[buys["wallet"].isin(w)]
        rows.append({"tercile": t, "wallets": len(w), "positions": len(p),
                     "median entry_life": p["entry_life"].median(),
                     "share entered last 10%": (p["entry_life"] >= late_cut).mean(),
                     "mean price paid": p["price_paid"].mean(),
                     "share of buys >= 0.90": (b["price"] >= 0.9).mean(),
                     "USDC share of buys >= 0.90": b.loc[b["price"] >= 0.9, "usdc"].sum() / b["usdc"].sum(),
                     "mean ROI": p["roi"].clip(-1, 5).mean(), "SD ROI (all positions)": p["roi"].clip(-1, 5).std(),
                     "median within-wallet ROI SD": sk.loc[sk["wallet"].isin(w), "roi_sd"].median()})
    return pd.DataFrame(rows).set_index("tercile")


def persistence(pos, est_lab, est_val, min_ev=3):
    """s10's Q1 with an arbitrary label: Spearman of the estimation measure vs
    the same measure on the evaluation markets, and High - Low evaluation ROI."""
    pe = pos[pos["set"] == "evaluation"]
    ev = skill_table(pe, min_n=min_ev)
    out = {}
    for name, col in [("skill_t", "skill_t"), ("pooled ROI", "roi_pooled")]:
        both = est_val[["wallet", col]].merge(ev[["wallet", col]], on="wallet", suffixes=("", "_ev"))
        out[f"Spearman est vs eval {name}"] = spearman(both[col], both[col + "_ev"])
    pc = pe[(pe["incomplete"] == 0) & (pe["capital"] > 0)]
    w = pc.groupby("wallet").agg(pnl=("pnl", "sum"), cap=("capital", "sum"), hit=("correct", "mean")).reset_index()
    w["roi_ev"] = (w["pnl"] / w["cap"]).clip(-1, 5)
    w["grp"] = w["wallet"].map(est_lab)
    hi, lo = w[w["grp"] == "high"], w[w["grp"] == "low"]
    gap = hi["roi_ev"].mean() - lo["roi_ev"].mean()
    se = math.sqrt(hi["roi_ev"].var() / len(hi) + lo["roi_ev"].var() / len(lo))
    tab = w[w["grp"].isin(["low", "mid", "high"])].groupby("grp").agg(
        wallets=("wallet", "size"), eval_ROI=("roi_ev", "mean"), eval_hit=("hit", "mean")).reindex(["low", "mid", "high"])
    return out, gap, p_one_sided(gap / se), tab


def main():
    cfg = load_config()
    P, M = cfg["paths"], cfg["measures"]
    O = P["output"]
    late_cut = M["life_bins"][-3]
    markets = pd.read_csv(P["interim"] / "markets.csv")
    if "topic" not in markets:  # simulated data
        markets["topic"] = "all"
    if "question" not in markets:
        markets["question"] = markets["condition_id"]
    cut = markets["resolution_ts"].quantile(M["skill_split_quantile"])
    markets["set"] = np.where(markets["resolution_ts"] <= cut, "estimation", "evaluation")
    ex = pd.read_csv(P["processed"] / "executions.csv.gz", dtype={"token_id": str})
    pos = pd.read_csv(P["processed"] / "positions.csv.gz").merge(markets[["condition_id", "set"]], on="condition_id")
    sk = pd.read_csv(P["processed"] / "wallet_skill.csv")
    sk_rev = skill_table(pos[pos["set"] == "evaluation"], M["min_markets_for_skill"])

    # Labels. Pooled-ROI labels use the same eligible wallets as skill_t.
    lab_t = sk.set_index("wallet")["skill_tercile"]
    lab_roi = {"fwd": terciles(sk.set_index("wallet")["roi_pooled"]),
               "alt": quintile_ends(sk.set_index("wallet")["roi_pooled"]),
               "rev": terciles(sk_rev.set_index("wallet")["roi_pooled"])}
    lab_orig = {"fwd": lab_t,
                "alt": sk.set_index("wallet")["skill_t"].map(lambda v: "high" if v >= 1.645 else ("low" if v <= -1.645 else "mid")),
                "rev": sk_rev.set_index("wallet")["skill_tercile"]}
    test_set = {"fwd": "evaluation", "alt": "evaluation", "rev": "estimation"}

    # Position data, as in s11, plus the price paid and price buckets.
    mc = market_controls(P, markets, ex)
    pos = pos.merge(price_paid(ex, pos), on=["wallet", "condition_id"], how="left")
    pp = pos[(pos["incomplete"] == 0) & (pos["entry_life"] <= 1)].copy()
    pp["entry_life"] = pp["entry_life"].clip(lower=0)
    pp["log_size"] = np.log(pp["volume_usdc"].clip(lower=1))
    pp["bucket"] = pd.cut(pp["price_paid"], BUCKETS, labels=BUCKET_NAMES, right=False).astype(str)
    bcols = []
    for b in BUCKET_NAMES:
        if b != BASE_BUCKET:
            c = "pb_" + b
            pp[c] = (pp["bucket"] == b).astype(float)
            bcols.append(c)
    pp = pp.merge(mc[["condition_id", "liq", "half", "topic", "mk_log_vol", "mk_log_wallets",
                      "mk_log_med_trade", "mk_roll", "mk_econ"]], on="condition_id")

    L = ["# EXPLORATORY: is test A1 an artifact of the skill measure?", "",
         "**EXPLORATORY.** Written after seeing the US-only Milestone II results. It does not change any",
         "specification or verdict in `skill_and_informativeness.md` or `milestone2_results.md`. Treat every",
         "number here as hypothesis-generating.", "",
         "**Hypothesis.** skill_t = mean ROI / SE rewards low variance. Buying near-certain outcomes late",
         "(e.g. at 0.95) earns a small, steady return, so it scores a high skill_t. If the high tercile is",
         "dominated by that strategy, \"high-skill wallets enter later\" (A1) is mechanical.", "",
         "**What would support it:** (1) the skill_t high tercile enters late and pays high prices in the",
         "estimation markets; (2) the A1 gap shrinks or vanishes with a label that does not reward low",
         "variance (pooled ROI = pnl / capital); (3) the A1 gap shrinks with entry price held fixed.", ""]

    # ---- 1. profiles -----------------------------------------------------
    pe = pos[(pos["set"] == "estimation") & (pos["incomplete"] == 0) & (pos["capital"] > 0)].copy()
    est_ids = set(markets.loc[markets["set"] == "estimation", "condition_id"])
    buys = ex[(ex["side"] == "BUY") & ex["condition_id"].isin(est_ids)]
    prof_t = profile(pe, buys, lab_t, late_cut, sk)
    prof_r = profile(pe, buys, lab_roi["fwd"], late_cut, sk)
    pd.concat([prof_t.assign(label="skill_t"), prof_r.assign(label="pooled ROI")]).to_csv(
        O / "table_15a_exploratory_profiles.csv")
    order = ["low", "mid", "high"]
    overlap = pd.crosstab(lab_t.rename("skill_t tercile"), lab_roi["fwd"].rename("pooled ROI tercile")).reindex(
        index=order, columns=order)
    L += ["## 1. Who is in the high tercile? (estimation-period positions)", "",
          "Complete positions with capital > 0 (the positions skill is estimated on). Price paid = share-weighted",
          "price of the side bet on. Buys = BUY executions (taker and maker) in estimation markets.", "",
          "By **skill_t** tercile (the label used in s10/s11):", "", md_table(prof_t), "",
          "By **pooled ROI** tercile:", "", md_table(prof_r), "",
          "How the two labels overlap (wallets):", "", md_table(overlap.rename_axis("skill_t \\ pooled ROI")), ""]

    # ---- 2. pooled-ROI label: A1 and Q1 ----------------------------------
    PD_roi = {k: label(pp, test_set[k], lab_roi[k]) for k in lab_roi}
    PD_orig = {k: label(pp, test_set[k], lab_orig[k]) for k in lab_orig}
    tA_roi, _ = run_test(PD_roi, "entry_life", ["high"], "high", +1, POS_CTRL)
    tA_roi["specification"] = tA_roi["specification"].str.replace(
        "alt skill (|skill_t| >= 1.645)", "alt: top vs bottom quintile of pooled ROI", regex=False)
    vA_roi = verdict(tA_roi, +1)
    q_out, gap, p_gap, q_tab = persistence(pos, lab_roi["fwd"], sk)
    r_roi, p_roi = q_out["Spearman est vs eval pooled ROI"]
    r_t, p_t = q_out["Spearman est vs eval skill_t"]
    found = r_roi > 0 and p_roi < 0.05 and gap > 0
    tA_roi.to_csv(O / "table_15b_exploratory_a1_pooled_roi.csv", index=False)
    L += ["## 2. Re-label skill by pooled ROI", "",
          "Pooled ROI = pnl_est / capital_est over the same eligible wallets (>= 5 complete estimation",
          "markets), cut into terciles. Same s11 specs, except R2 becomes top vs bottom quintile of pooled ROI",
          "and R3 uses pooled-ROI terciles estimated on the later markets.", "",
          "**Q1 persistence (s10 rule: Spearman > 0 with one-sided p < 0.05 AND High - Low eval ROI > 0):**", "",
          f"- Spearman, estimation vs evaluation pooled ROI: **{r_roi:.3f}** (one-sided p = {p_roi:.3g})",
          f"- For comparison, skill_t: {r_t:.3f} (p = {p_t:.3g})",
          f"- High - Low evaluation ROI (pooled-ROI terciles): **{gap:+.3f}** (one-sided p = {p_gap:.3g})", "",
          md_table(q_tab.rename_axis("pooled ROI tercile")), "",
          f"Q1 with pooled ROI: **{'skill identified' if found else 'skill NOT identified'}**.", "",
          "**A1 with pooled-ROI labels** (y = entry_life, coefficient on High, predicted > 0):", "",
          fmt_tab(tA_roi), ""] + verdict_lines(vA_roi, "high pooled-ROI wallets enter later")

    # ---- 3. A1 controlling for entry price -------------------------------
    rows = []
    for nm, ctrl in [("s11 A1 (no price control)", POS_CTRL), ("+ price paid (linear)", POS_CTRL + ["price_paid"]),
                     ("+ price buckets", POS_CTRL + bcols)]:
        t, _ = run_test(PD_orig, "entry_life", ["high"], "high", +1, ctrl)
        v = verdict(t, +1)
        rows.append({"model": nm, "primary coef": v["coef"], "t": v["t"], "verdict": v["verdict"],
                     "robust same sign": f"{v['n_rob']}/4", "subsamples same sign": f"{v['n_het']}/{v['n_het_total']}"})
        if nm == "+ price buckets":
            t_bucket = t
    within = []
    d = PD_orig["fwd"]
    for b in BUCKET_NAMES:
        s = d[d["bucket"] == b]
        r = fe_wls(s, "entry_life", ["high"] + POS_CTRL, None, True)
        within.append({"price bucket": b, "positions": len(s), "high share": s["high"].mean(),
                       "mean entry_life": s["entry_life"].mean(),
                       "High - Low (FE)": r.loc["high", "coef"] if r is not None and "high" in r.index else np.nan,
                       "t": r.loc["high", "t"] if r is not None and "high" in r.index else np.nan})
    pc_tab = pd.DataFrame(rows).set_index("model")
    within = pd.DataFrame(within).set_index("price bucket")
    pc_tab.to_csv(O / "table_15c_exploratory_a1_price_controls.csv")
    within.to_csv(O / "table_15d_exploratory_a1_within_bucket.csv")
    L += ["## 3. A1 with entry price held fixed (skill_t labels)", "",
          "Adds the price paid for the side bought, linearly or as buckets (base 0.30-0.70), to the s11 A1",
          "specs. Caveat: prices drift toward 0 or 1 as markets age, so price is partly an outcome of timing;",
          "controlling for it can absorb some of a real timing difference.", "",
          md_table(pc_tab), "", "Primary spec (controls + market FE) within each price bucket, evaluation markets:", "",
          md_table(within), "", "Full spec table with bucket controls:", "", fmt_tab(t_bucket), ""]

    # ---- 4. Wisconsin --------------------------------------------------
    tr = pd.read_csv(P["processed"] / "trades_eval.csv.gz", dtype={"token_id": str})
    wi = markets.loc[markets["question"].str.contains("Wisconsin Governor Democratic primary", case=False), "condition_id"]
    t = tr[tr["condition_id"].isin(wi) & (tr["life"] >= late_cut)].copy()
    t["won"] = np.where(t["dir0"] == 1, t["outcome0"] == 1, t["outcome0"] == 0)
    t["side_price"] = np.where(t["dir0"] == 1, t["p0"], 1 - t["p0"])
    qn = markets.set_index("condition_id")["question"].str.extract(r"Will (.+?) win")[0]
    rows = []
    for grp in ["low", "mid", "high"]:
        g = t[t["skill_tercile"] == grp]
        lose = g[~g["won"]]
        rows.append({"tercile": grp, "wallets trading late": g["wallet"].nunique(),
                     "wallets on losing side": lose["wallet"].nunique(), "losing trades": len(lose),
                     "losing USDC": lose["usdc"].sum(), "median price paid (losing)": lose["side_price"].median(),
                     "p10 price": lose["side_price"].quantile(0.1), "p90 price": lose["side_price"].quantile(0.9),
                     "share losing buys >= 0.90": (lose["side_price"] >= 0.9).mean()})
    wt = pd.DataFrame(rows).set_index("tercile")
    if wt["wallets trading late"].sum() == 0:  # simulated data has no Wisconsin markets
        wt.loc[:, :] = 0
    hl = t[(t["skill_tercile"] == "high") & ~t["won"]]
    by_leg = hl.assign(leg=hl["condition_id"].map(qn), bet=np.where(hl["dir0"] == 1, "Yes", "No")).groupby(
        ["leg", "bet"]).agg(wallets=("wallet", "nunique"), trades=("usdc", "size"), usdc=("usdc", "sum"),
                            median_price=("side_price", "median"))
    wt.to_csv(O / "table_15e_exploratory_wisconsin.csv")
    L += ["## 4. Wisconsin Democratic governor primary, last 10% of market life", "",
          "Taker trades in the three Wisconsin legs (Crowley won). Losing side = the bought side paid 0.",
          "Price paid = price of the side bought.", "", md_table(wt), "",
          "High-tercile losing trades by leg and side bought:", "", md_table(by_leg.reset_index().set_index("leg")), ""]

    hi_t, lo_t = prof_t.loc["high"], prof_t.loc["low"]
    pb = pc_tab.loc["+ price buckets"]
    summary = [
        "## Summary", "",
        f"The profiles give mixed support for the low-variance story: in the estimation markets the skill_t high tercile "
        f"has somewhat lower within-wallet ROI SD (median {hi_t['median within-wallet ROI SD']:.2f} vs "
        f"{lo_t['median within-wallet ROI SD']:.2f} for low) and puts more of its buy USDC at prices >= 0.90 "
        f"({hi_t['USDC share of buys >= 0.90']:.0%} vs {lo_t['USDC share of buys >= 0.90']:.0%}), but makes a similar share of "
        f"its buys there by count ({hi_t['share of buys >= 0.90']:.0%} vs {lo_t['share of buys >= 0.90']:.0%}) and enters only "
        f"slightly later (median entry_life {hi_t['median entry_life']:.2f} vs {lo_t['median entry_life']:.2f}). "
        f"A1 is not an artifact of the variance penalty: with pooled-ROI labels it is {vA_roi['verdict']} and slightly larger "
        f"(+{vA_roi['coef']:.3f}, t = {vA_roi['t']:.1f}), but pooled ROI persists even less than skill_t "
        f"(Spearman {r_roi:+.3f}, evaluation ROI gap {gap:+.3f}), so neither label identifies skill. "
        f"Holding entry price fixed roughly halves the A1 gap ({pb['primary coef']:+.3f}, t = {pb['t']:.1f}), and the gap is "
        f"concentrated among positions bought at 0.70 or more, so part of A1 is late buying of favorites; in Wisconsin "
        f"{int(wt.loc['high', 'wallets on losing side'])} of {int(wt.loc['high', 'wallets trading late'])} high-tercile wallets "
        f"trading late were on the losing side, mostly buying Hong at a median {wt.loc['high', 'median price paid (losing)']:.2f}, "
        f"not near-certain prices.", ""]
    i = L.index("**Hypothesis.** skill_t = mean ROI / SE rewards low variance. Buying near-certain outcomes late")
    L[i:i] = summary
    (O / "exploratory_skill_measure.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
