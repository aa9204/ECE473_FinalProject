"""Step 27 - POST HOC robustness for WP6 (general-election skill persistence).

Not pre-registered; output/wp6_general.md is unchanged. Writes output/wp6_robustness.md.
 1. Partisan exposure: party paid by outcome 0 of each GE market (from the question), each
    wallet's share of GE USDC on Democratic wins, and which party beat its pre-election price.
 2. Q1 re-tested (a) controlling for partisan share (partial Spearman; ROI regressions with
    share and share^2), (b) balanced bettors (share 0.3-0.7), (c) single-party bettors.
 3. Favorite style: partial Spearman controlling for mean price paid in the primaries and
    in the GE; Q1 within price-style terciles.
 4. Common-shock permutation: bets fixed, GE outcomes redrawn 1,000 times from pre-election
    prices with a shared national shock (latent correlation = mean pairwise correlation of
    daily Democratic-price changes across races before the election); rho recomputed.
 5. DEVIATION FROM ADDENDUM 2: add the statewide Senate / governor markets excluded only by
    s01's "... in 2026?" phrase rule but closed on schedule; rerun Q1, A1, C, WP2 H2.1.
"""
from __future__ import annotations

import math
import os
import re

import numpy as np
import pandas as pd

from common import load_config
from s07_build_measures import skill_table
from s09_descriptives import md_table
from s10_skill_and_informativeness import p_one_sided, spearman
from s14_design2 import design2_tests, persistence, run_tests
from s18_wp2_makers import maker_fills, spread_specs
from s26_wp6_general import build_wp6, poll_close_utc
from wp_common import K_MDE, fmt_specs, loo_event, mean_stat, verdict
from markout_inference import finite_permutation_pvalue

SIMS = 1000
SEED = 20261112
PHI = np.frompyfunc(lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2))), 1, 1)


def party_of(q):
    if re.match(r"Will (the )?Democrat", q):
        return "D"
    if re.match(r"Will (the )?Republican", q):
        return "R"
    return None


def load_ge(cfg, sim, which="house"):
    P = cfg["paths"]
    if sim:
        mk = pd.read_csv(P["interim"] / "markets_nonus.csv", dtype={"token_0": str, "token_1": str})
        mk["state"] = "Ohio"
        mk["question"] = np.where(np.arange(len(mk)) % 2 == 0, "Will the Democratic Party win X?",
                                  "Will the Republican Party win X?")  # sim only: synthetic parties
        return mk, pd.read_csv(P["raw"] / "prices_nonus.csv")
    mk = pd.read_csv(P["interim"] / "markets_ge.csv", dtype={"token_0": str, "token_1": str})
    pr = pd.read_csv(P["raw"] / "prices_ge.csv")
    if which == "plus":
        sw = pd.read_csv(P["interim"] / "markets_ge_statewide.csv", dtype={"token_0": str, "token_1": str})
        mk = pd.concat([mk, sw[[c for c in mk.columns if c in sw.columns]]], ignore_index=True)
        pr = pd.concat([pr, pd.read_csv(P["raw"] / "prices_ge_statewide.csv")], ignore_index=True)
        pr["condition_id"] = pr["condition_id"].astype(str)
    return mk, pr


def pre_price(mk, prices):
    """Last price of outcome 0 before the state's poll closing (else before resolution)."""
    out = {}
    for cid, e, r in zip(mk["condition_id"], mk["poll_close"], mk["resolution_ts"]):
        g = prices[prices["condition_id"] == cid]
        cut = e if pd.notna(e) else r
        g = g[g["t"] < cut]
        out[cid] = g.sort_values("t")["p"].iloc[-1] if len(g) else np.nan
    return pd.Series(out)


def bet_price_style(ex, pos):
    """Share-weighted price of the side bet on, per wallet (over build executions)."""
    b = ex.merge(pos[["wallet", "condition_id", "direction"]], on=["wallet", "condition_id"])
    b = b[np.sign(b["signed0"]) == b["direction"]]
    b = b.assign(c=np.where(b["direction"] == 1, b["p0"], 1 - b["p0"]) * b["size"])
    g = b.groupby("wallet")[["c", "size"]].sum()
    return g["c"] / g["size"]


def q1_frame(W, mask=None):
    d = W if mask is None else W[mask]
    both = d.dropna(subset=["skill_est", "skill_ge"])
    if len(both) < 10:
        return {"wallets": len(both), "rho": np.nan, "p": np.nan, "gap": np.nan, "high": 0, "low": 0}
    r, p = spearman(both["skill_est"], both["skill_ge"])
    g = d.dropna(subset=["roi_ge"])
    hi, lo = g.loc[g["tercile"] == "high", "roi_ge"], g.loc[g["tercile"] == "low", "roi_ge"]
    return {"wallets": len(both), "rho": r, "p": p, "gap": hi.mean() - lo.mean(), "high": len(hi), "low": len(lo)}


def partial_spearman(W, controls):
    d = W.dropna(subset=["skill_est", "skill_ge"] + controls)
    x, y = d["skill_est"].rank().to_numpy(), d["skill_ge"].rank().to_numpy()
    Z = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in controls])
    rx = x - Z @ np.linalg.lstsq(Z, x, rcond=None)[0]
    ry = y - Z @ np.linalg.lstsq(Z, y, rcond=None)[0]
    r = np.corrcoef(rx, ry)[0, 1]
    df = len(d) - 2 - len(controls)
    return {"wallets": len(d), "partial rho": r, "p": p_one_sided(r * math.sqrt(df / max(1 - r * r, 1e-12)))}


def ols_hc1(y, X, names):
    X = np.column_stack([np.ones(len(y)), X])
    XtXi = np.linalg.pinv(X.T @ X)
    b = XtXi @ X.T @ y
    u = y - X @ b
    n, k = X.shape
    V = n / (n - k) * XtXi @ (X.T * u ** 2) @ X @ XtXi
    se = np.sqrt(np.diag(V))
    return pd.DataFrame({"coef": b, "se": se, "t": b / se}, index=["const"] + names)


def wallet_stats(roi, w_code, nw, min_n=3):
    n = np.bincount(w_code, minlength=nw).astype(float)
    m = np.bincount(w_code, weights=roi, minlength=nw) / np.where(n > 0, n, 1)
    dev = np.bincount(w_code, weights=(roi - m[w_code]) ** 2, minlength=nw)
    with np.errstate(invalid="ignore", divide="ignore"):
        t = m / (np.sqrt(dev / (n - 1)) / np.sqrt(n))
    t[(n < min_n) | ~np.isfinite(t)] = np.nan
    return t


def main():
    cfg = load_config()
    P, O = cfg["paths"], cfg["paths"]["output"]
    sim = "sim" in os.environ.get("PM_DATA_ROOT", "")
    mk, prices = load_ge(cfg, sim)
    D = build_wp6(cfg, mk, prices, P["processed"] / "ge")
    mk, pos, ex, sk, lab = D["mk"], D["pos"], D["ex"], D["sk"], D["lab"]
    mk["party0"] = mk["question"].map(party_of)
    mk["p_pre"] = mk["condition_id"].map(pre_price(mk, prices))
    L = ["# WP6 robustness (POST HOC)", "",
         "**Post hoc, not pre-registered.** `wp6_general.md` (the pre-registered WP6) is unchanged. Section 5 is a",
         "**deviation from Addendum 2** (it adds markets the pre-registered filters excluded).", ""]

    # ---- 1. partisan exposure -------------------------------------------------
    amb = mk[mk["party0"].isna()]
    pm = mk.dropna(subset=["party0"]).copy()
    pm["pD"] = np.where(pm["party0"] == "D", pm["p_pre"], 1 - pm["p_pre"])
    pm["yD"] = np.where(pm["party0"] == "D", pm["outcome0"], 1 - pm["outcome0"])
    race = pm.groupby("event").agg(pD=("pD", "mean"), yD=("yD", "mean"), state=("state", "first")).dropna()
    race["surprise"] = race["yD"] - race["pD"]
    se_s = race["surprise"].std() / math.sqrt(len(race))
    pos = pos.merge(mk[["condition_id", "party0"]], on="condition_id")
    pos["betD"] = ((pos["party0"] == "D") & (pos["direction"] == 1)) | ((pos["party0"] == "R") & (pos["direction"] == -1))
    pk = pos.dropna(subset=["party0"])
    share = (pk["betD"] * pk["volume_usdc"]).groupby(pk["wallet"]).sum() / pk.groupby("wallet")["volume_usdc"].sum()
    L += ["## 1. Partisan exposure", "",
          f"Outcome 0 of each GE market pays on the party named in the question (\"Will the Democratic / Republican Party",
          f"win ...\"). {len(pm)} of {len(mk)} markets are coded; ambiguous (candidate-named) markets, excluded from the",
          f"partisan measures: {', '.join(amb['question']) if len(amb) else 'none'}.", "",
          f"**National result.** Across {len(race)} races, the Democratic side's realized outcome minus its pre-election "
          f"price (last price before the state's last poll closing) averages **{race['surprise'].mean():+.3f}** (SE "
          f"{se_s:.3f}). Democrats won {race['yD'].sum():.0f} races against {race['pD'].sum():.1f} implied by prices, so "
          f"**{'Democrats' if race['surprise'].mean() > 0 else 'Republicans'} beat their market-implied expectation**.", "",
          f"Wallet partisan share (share of GE USDC betting on Democratic wins): median {share.median():.2f}; "
          f"{(share >= 0.99).mean():.0%} of wallets bet only on Democrats, {(share <= 0.01).mean():.0%} only on Republicans.", ""]

    # ---- wallet frame -------------------------------------------------------------
    est = sk.set_index("wallet")["skill_t"]
    ge = skill_table(D["pos"], min_n=3).set_index("wallet")["skill_t"]
    pc = D["pos"][(D["pos"]["incomplete"] == 0) & (D["pos"]["capital"] > 0)]
    roi = (pc.groupby("wallet")["pnl"].sum() / pc.groupby("wallet")["capital"].sum()).clip(-1, 5)
    us_ex = pd.read_csv(P["processed"] / "executions.csv.gz", dtype={"token_id": str})
    us_pos = pd.read_csv(P["processed"] / "positions.csv.gz")
    W = pd.DataFrame({"skill_est": est}).join(ge.rename("skill_ge"), how="outer").join(roi.rename("roi_ge"), how="outer")
    W = W.join(lab["pri"].rename("tercile")).join(share.rename("share_D"))
    W = W.join(bet_price_style(us_ex, us_pos).rename("style_primary")).join(bet_price_style(ex, D["pos"]).rename("style_ge"))
    W["share_D2"] = W["share_D"] ** 2
    W = W[W["skill_est"].notna()]
    base = q1_frame(W)

    # ---- 2. partisan controls ----------------------------------------------------
    rows = [{"check": "WP6 primary (all wallets)", **base}]
    rows.append({"check": "(b) balanced partisan share 0.3-0.7", **q1_frame(W, W["share_D"].between(0.3, 0.7))})
    rows.append({"check": "(c) single-party bettors (share <= 0.01 or >= 0.99)",
                 **q1_frame(W, (W["share_D"] <= 0.01) | (W["share_D"] >= 0.99))})
    rows.append({"check": "(c) Democrat-only bettors", **q1_frame(W, W["share_D"] >= 0.99)})
    rows.append({"check": "(c) Republican-only bettors", **q1_frame(W, W["share_D"] <= 0.01)})
    t2 = pd.DataFrame(rows).set_index("check")
    ps = partial_spearman(W, ["share_D", "share_D2"])
    R = W.dropna(subset=["roi_ge", "share_D"])
    R = R.assign(z=(R["skill_est"].rank() - R["skill_est"].rank().mean()) / R["skill_est"].rank().std())
    reg1 = ols_hc1(R["roi_ge"].to_numpy(), R[["z", "share_D", "share_D2"]].to_numpy(), ["skill rank (z)", "share_D", "share_D^2"])
    HL = R[R["tercile"].isin(["high", "low"])].assign(high=lambda x: (x["tercile"] == "high").astype(float))
    reg2 = ols_hc1(HL["roi_ge"].to_numpy(), HL[["high", "share_D", "share_D2"]].to_numpy(), ["High (vs Low)", "share_D", "share_D^2"])
    L += ["## 2. Q1 net of partisan exposure", "",
          "Q1 rule as in WP6: Spearman(May-Sep skill_t, GE skill_t over >= 3 GE markets) and High - Low GE ROI.", "",
          md_table(t2, "{:,.3f}"), "",
          f"(a) Partial Spearman controlling for partisan share and its square: **{ps['partial rho']:+.3f}** (one-sided "
          f"p = {ps['p']:.3g}, {ps['wallets']} wallets).", "",
          "(a) GE ROI regressed on May-Sep skill rank (standardized), partisan share and its square (HC1 SEs):", "",
          md_table(reg1.rename_axis("GE ROI"), "{:,.4f}"), "",
          "(a) GE ROI on High (vs Low tercile), partisan share and its square:", "", md_table(reg2.rename_axis("GE ROI"), "{:,.4f}"), ""]

    # ---- 3. favorite style -------------------------------------------------------
    ps2 = partial_spearman(W, ["style_primary", "style_ge"])
    rows3 = []
    for col, nm in [("style_primary", "primary price style"), ("style_ge", "GE price style")]:
        d = W.dropna(subset=[col])
        terc = pd.qcut(d[col].rank(method="first"), 3, labels=["low (longshots)", "mid", "high (favorites)"])
        for t in terc.cat.categories:
            rows3.append({"check": f"{nm} tercile: {t}", "mean price": d.loc[terc == t, col].mean(),
                          **q1_frame(W.loc[terc[terc == t].index])})
    t3 = pd.DataFrame(rows3).set_index("check")
    L += ["## 3. Favorite style", "",
          "Price style = a wallet's share-weighted mean price paid for the side it bets on (primaries: the 134 May-Sep",
          "markets; GE: the general-election markets).", "",
          f"Partial Spearman controlling for both price styles: **{ps2['partial rho']:+.3f}** (one-sided p = {ps2['p']:.3g}, "
          f"{ps2['wallets']} wallets).", "", md_table(t3, "{:,.3f}"), ""]

    # ---- 4. common-shock permutation -------------------------------------------
    rng = np.random.default_rng(SEED)
    daily = prices.merge(pm[["condition_id", "event", "party0", "poll_close"]], on="condition_id")
    daily = daily[(daily["t"] < daily["poll_close"]) & (daily["t"] >= daily["poll_close"] - 35 * 86400)]
    daily = daily.assign(pD=np.where(daily["party0"] == "D", daily["p"], 1 - daily["p"]), day=daily["t"] // 86400)
    dser = daily.sort_values("t").groupby(["event", "day"])["pD"].last().unstack(0).diff()
    cm = dser.corr(min_periods=15).to_numpy()
    off = cm[~np.eye(len(cm), dtype=bool)]
    rho_c = float(np.clip(np.nanmean(off), 0, 0.99)) if np.isfinite(off).any() else 0.0
    exg = ex[(ex["self_trade"] == 0) if "self_trade" in ex else slice(None)]
    buy = exg["side"].eq("BUY")
    h = exg.assign(cash=np.where(buy, -exg["usdc"], exg["usdc"]), cap=np.where(buy, exg["usdc"], 0.0),
                   s0=np.where(exg["outcome_index"] == 0, np.where(buy, 1, -1) * exg["size"], 0.0),
                   s1=np.where(exg["outcome_index"] == 1, np.where(buy, 1, -1) * exg["size"], 0.0))
    hp = h.groupby(["wallet", "condition_id"])[["cash", "cap", "s0", "s1"]].sum().reset_index()
    hp = hp.merge(D["pos"][["wallet", "condition_id", "incomplete", "pnl"]], on=["wallet", "condition_id"])
    hp = hp.merge(mk[["condition_id", "outcome0", "event", "party0", "p_pre"]], on="condition_id")
    hp = hp[(hp["incomplete"] == 0) & (hp["cap"] > 0)].reset_index(drop=True)
    pnl_chk = float((hp["cash"] + hp["s0"] * hp["outcome0"] + hp["s1"] * (1 - hp["outcome0"]) - hp["pnl"]).abs().max())
    w_code, wallets = pd.factorize(hp["wallet"])
    est_v = est.reindex(wallets).to_numpy()

    def rho_for(y0):
        r = (hp["cash"].to_numpy() + hp["s0"].to_numpy() * y0 + hp["s1"].to_numpy() * (1 - y0)) / hp["cap"].to_numpy()
        t = wallet_stats(r, w_code, len(wallets))
        ok = np.isfinite(t) & np.isfinite(est_v)
        return pd.Series(est_v[ok]).rank().corr(pd.Series(t[ok]).rank())

    obs = rho_for(hp["outcome0"].to_numpy(float))
    ev_codes, evs = pd.factorize(mk["event"])
    m_ev = pd.Series(ev_codes, index=mk["condition_id"])
    pD_race = mk.assign(pD=np.where(mk["party0"] == "D", mk["p_pre"], np.where(mk["party0"] == "R", 1 - mk["p_pre"], np.nan)))
    pD_ev = pD_race.groupby("event")["pD"].mean().reindex(evs).to_numpy()
    hp_ev = m_ev.reindex(hp["condition_id"]).to_numpy()
    hp_party = hp["party0"].to_numpy()
    hp_p = hp["p_pre"].to_numpy(float)

    def draw(rc):
        z = math.sqrt(rc) * rng.standard_normal() + math.sqrt(1 - rc) * rng.standard_normal(len(evs))
        u = PHI(z).astype(float)
        d_win = (u < np.nan_to_num(pD_ev, nan=0.5)).astype(float)
        y = np.where(hp_party == "D", d_win[hp_ev], np.where(hp_party == "R", 1 - d_win[hp_ev],
                                                              (rng.random(len(hp)) < np.nan_to_num(hp_p, nan=0.5))))
        return rho_for(y.astype(float))

    sims = np.array([draw(rho_c) for _ in range(SIMS)])
    sims0 = np.array([draw(0.0) for _ in range(200)])
    p_greater = finite_permutation_pvalue(sims, obs, "greater")
    L += ["## 4. Common-shock permutation", "",
          "Wallets' bets are held fixed (cash and shares per position); GE outcomes are redrawn from pre-election prices.",
          "Each race's Democratic win is 1{Phi(z_r) < p_D,r} with z_r = sqrt(c) g + sqrt(1 - c) e_r, a shared national",
          f"shock g. c = {rho_c:.3f}, the mean pairwise correlation of daily Democratic-price changes across races in the 35",
          "days before polls closed. Legs of a race share its draw; candidate-named markets are drawn independently.",
          f"rho is recomputed {SIMS:,} times (and 200 times with c = 0). Check: holdings x actual outcomes reproduce stored",
          f"position PnL (max abs difference {pnl_chk:.2e}).", "",
          f"- Observed rho (same computation): **{obs:+.3f}**",
          f"- Simulated with the common shock: mean {sims.mean():+.3f}, 95% range [{np.quantile(sims, .025):+.3f}, "
          f"{np.quantile(sims, .975):+.3f}]; one-sided finite p "
          f"(rho >= observed) = **{p_greater:.3f}**",
          f"- Simulated without a common shock: mean {sims0.mean():+.3f}, 95% range [{np.quantile(sims0, .025):+.3f}, "
          f"{np.quantile(sims0, .975):+.3f}]", ""]

    # ---- 5. statewide sensitivity --------------------------------------------
    st = []
    sw_ok = False
    if not sim and (P["interim"] / "markets_ge_statewide.csv").exists() and (P["raw"] / "prices_ge_statewide.csv").exists():
        swm = pd.read_csv(P["interim"] / "markets_ge_statewide.csv")
        swp = pd.read_csv(P["raw"] / "prices_ge_statewide.csv")
        sw_ok = swm["condition_id"].isin(swp["condition_id"]).mean() >= 0.9
    if sw_ok:
        mk2, pr2 = load_ge(cfg, sim, "plus")
        D2 = build_wp6(cfg, mk2, pr2, P["processed"] / "ge_plus")
        q = persistence(D2["pos"], D2["sk"], D2["lab"]["pri"], "skill_t")
        tests = [t for t in design2_tests(D2["PD"], D2["TD"], ["log_size", "taker_share", "first_active"],
                                          ["log_vol24", "p0_dist", "log_trade", "first_active"]) if t[0] in ("A1", "A1b", "C")]
        V, _, _, _ = run_tests(tests, D2["TD"])
        S = {"markets": D2["mk"].assign(set="test"), "fills": D2["fills"][D2["fills"]["self_trade"] == 0], "ex": D2["ex"],
             "prices": pr2, "name": "GE+"}
        mf = maker_fills(S)
        v21 = verdict(spread_specs(mf, "AS_24h"), +1)
        n_sw = int(D2["mk"]["statewide"].sum())
        st = [{"test": "Q1 rho", "House only (WP6)": base["rho"], "House + statewide": q["r"],
               "verdict (House + statewide)": "identified" if q["found"] else "not identified"},
              {"test": "Q1 High - Low GE ROI", "House only (WP6)": base["gap"], "House + statewide": q["gap"], "verdict (House + statewide)": ""}]
        for k, nm in [("A1", "A1 log hours (High < Low)"), ("A1b", "A1 entry_life (High > Low)"), ("C", "C 24h markout")]:
            st.append({"test": nm, "House only (WP6)": np.nan, "House + statewide": V[k]["coef"],
                       "verdict (House + statewide)": f"{V[k]['verdict']} (t {V[k]['t']:.2f}; state-cl. {V[k]['t_date']:.2f})"})
        st.append({"test": "WP2 H2.1 AS_24h", "House only (WP6)": np.nan, "House + statewide": v21["coef"],
                   "verdict (House + statewide)": f"{v21['verdict']} (t {v21['t']:.2f})"})
        wp6 = pd.read_csv(O / "table_25a_wp6_summary.csv").set_index("test")
        for r, key in zip(st[2:], ["A1 timing (log hours, High < Low)", "A1 entry_life (High > Low)", "C 24h markout",
                                   "WP2 H2.1 adverse selection"]):
            r["House only (WP6)"] = wp6.loc[key, "estimate"] if key in wp6.index else np.nan
        L += ["## 5. Senate / governor sensitivity (DEVIATION FROM ADDENDUM 2)", "",
              f"Adds {n_sw} statewide markets (Senate and governor races) that s01 excluded only because the question ends",
              "\"... in 2026?\" (its by-date phrase rule) although they closed on schedule (`s25_wp6_collect.py --statewide`,",
              "same 3-per-event draw). Same specifications as WP6.", "",
              md_table(pd.DataFrame(st).set_index("test"), "{:,.4f}"), ""]
    else:
        L += ["## 5. Senate / governor sensitivity (DEVIATION FROM ADDENDUM 2)", "",
              "Not run: statewide market data not (fully) available" + (" (simulated run)." if sim else "."), ""]

    # ---- verdict lines ---------------------------------------------------------
    summ = [("Partisan share controls (partial rho)", ps["partial rho"], ps["p"]),
            ("Balanced bettors", t2.loc["(b) balanced partisan share 0.3-0.7", "rho"], t2.loc["(b) balanced partisan share 0.3-0.7", "p"]),
            ("Single-party bettors", t2.loc["(c) single-party bettors (share <= 0.01 or >= 0.99)", "rho"],
             t2.loc["(c) single-party bettors (share <= 0.01 or >= 0.99)", "p"]),
            ("Price-style controls (partial rho)", ps2["partial rho"], ps2["p"]),
            ("Common-shock permutation (finite p)", obs, p_greater)]
    L += ["## Does persistence survive? (post hoc reading)", "",
          "| check | rho | one-sided p |", "|---|---|---|"] + \
         [f"| {a} | {b:+.3f} | {c:.3g} |" for a, b, c in summ] + [""]
    pd.DataFrame(summ, columns=["check", "rho", "p"]).to_csv(O / "table_26_wp6_robustness.csv", index=False)
    (O / "wp6_robustness.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
