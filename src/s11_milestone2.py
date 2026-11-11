"""Step 11 - Milestone II: are the patterns systematic and robust?

Every test below has its decision rule fixed here, before any result is
printed, and the same rule is repeated in output/milestone2_results.md ahead
of each result.

DATA AND DESIGNS
  Skill is never measured on the markets where behavior is tested.
    fwd  skill terciles from the EARLIER half (wallet_skill.csv, s07); behavior
         measured on the LATER half (evaluation markets). High vs Low tercile.
    alt  same split, but High = skill_t >= 1.645 and Low = skill_t <= -1.645.
    rev  reversed split: skill terciles re-estimated on the LATER half
         (same rule as s07), behavior measured on the EARLIER half.

CONTROLS (historical order books are not public, so liquidity comes from fills)
  per market : log taker volume, log unique wallets (maker + taker), log median
               taker execution size, Roll spread proxy 2*sqrt(-cov(dp_t, dp_t-1))
               on the sequence of taker execution prices (0 when the
               autocovariance is positive), economics-topic dummy.
  per trade  : log(1 + taker USDC in the same market over the previous 24h),
               |p0 - 0.5|, log trade size.
  per position: log position size (USDC traded), taker share of the position.
  Market fixed effects (within-market demeaning) are the strongest control and
  are used in the PRIMARY specification of every test. Standard errors are
  cluster-robust (CR1) by market throughout.

SPECIFICATIONS (identical for every test)
  baseline  fwd, no controls, no FE (for reference; Milestone 1 analog)
  PRIMARY   fwd, observation-level controls + market FE
  R1        fwd, observation-level + market-level controls, no FE
  R2        alt skill definition (|skill_t| >= 1.645), controls + FE
  R3        reversed split, controls + FE
  R4        fwd, controls + FE, every market weighted equally
  H1-H7     fwd, controls + FE, within: politics / economics markets;
            low / mid / high liquidity tercile (market log taker volume,
            within the evaluation set); first / second half of the evaluation
            period (by market resolution date)

DECISION RULE (s10's rule, applied to each test's pre-named coefficient)
  SUPPORTED   coefficient has the predicted sign with one-sided p < 0.05 in
              the PRIMARY spec AND the predicted sign in >= 3 of R1-R4.
  OPPOSITE    the same rule holds for the opposite sign.
  otherwise   NOT SUPPORTED.
  SYSTEMATIC  (reported next to the verdict) the predicted sign in >= 5 of the
              7 subsamples H1-H7, and no subsample significantly opposite
              (two-sided 5%).
  Influence check: the primary spec is re-run dropping one market at a time.

TESTS
  A1 timing        position level, y = entry_life (share of market life at the
                   first fill); coefficient on High, predicted > 0. Secondary
                   outcomes: late entry (entry_life >= 0.9), USDC-weighted life
                   of the position's taker executions.
  A2 late trades   s10 Q2 regression z = High + Late + High x Late + controls
                   (+FE), cell-weighted; coefficient High x Late, predicted > 0.
  B  splitting     position level, y = build_hhi (1 = one shot); coefficient on
                   High, predicted < 0 (more splitting). Controls include log
                   position size because splitting rises mechanically with size.
                   Secondary: log n_build_exec (> 0), max_exec_share (< 0).
  C  short horizon z_h = dir0 * (p0 at t+h - p0) / sqrt(p0 (1 - p0)), h = 24h
                   (primary) and 1h; z_h = High + Late + controls (+FE),
                   cell-weighted; coefficient on High, predicted > 0.
  Q1 reconciliation  evaluation positions: hit rate, average price paid for the
                   side bet on (the market-implied chance of being right), and
                   edge = correct - price paid. Reconciled if High - Low edge is
                   > 0 (one-sided p < 0.05, market FE) while the High - Low hit
                   rate gap is not significantly positive.

Outputs: output/milestone2_results.md, table_8_* ... table_14_*.csv,
         fig8_* ... fig13_*.png
"""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

from common import load_config
from s07_build_measures import add_markouts, reference_prices, skill_table
from s09_descriptives import BLUE, INK, MUTED, TERCILE, md_table
from s10_skill_and_informativeness import p_one_sided

ALT_T = 1.645
P0_RANGE = (0.02, 0.98)
MKT_CTRL = ["mk_log_vol", "mk_log_wallets", "mk_log_med_trade", "mk_roll", "mk_econ"]
POS_CTRL = ["log_size", "taker_share"]
TRADE_CTRL = ["log_vol24", "p0_dist", "log_trade"]

SPECS = [  # name, role, design, subset (column, value), fe, market controls, weighting
    ("Baseline: no controls, no FE", "baseline", "fwd", None, False, False, "base"),
    ("PRIMARY: controls + market FE", "primary", "fwd", None, True, False, "base"),
    ("R1: market liquidity controls, no FE", "robustness", "fwd", None, False, True, "base"),
    ("R2: alt skill (|skill_t| >= 1.645)", "robustness", "alt", None, True, False, "base"),
    ("R3: reversed split (skill late, test early)", "robustness", "rev", None, True, False, "base"),
    ("R4: markets weighted equally", "robustness", "fwd", None, True, False, "market"),
    ("H1: politics markets", "heterogeneity", "fwd", ("topic", "politics"), True, False, "base"),
    ("H2: economics markets", "heterogeneity", "fwd", ("topic", "economics"), True, False, "base"),
    ("H3: low-liquidity tercile", "heterogeneity", "fwd", ("liq", "low"), True, False, "base"),
    ("H4: mid-liquidity tercile", "heterogeneity", "fwd", ("liq", "mid"), True, False, "base"),
    ("H5: high-liquidity tercile", "heterogeneity", "fwd", ("liq", "high"), True, False, "base"),
    ("H6: first half of evaluation period", "heterogeneity", "fwd", ("half", "first"), True, False, "base"),
    ("H7: second half of evaluation period", "heterogeneity", "fwd", ("half", "second"), True, False, "base"),
]
ROLE_COLOR = {"baseline": MUTED, "primary": TERCILE["high"], "robustness": TERCILE["mid"],
              "heterogeneity": TERCILE["low"]}


# --------------------------------------------------------------------------
# Estimation
# --------------------------------------------------------------------------
def fe_wls(d, y, xs, w=None, fe=True):
    """Weighted OLS, optional market fixed effects (weighted within-market
    demeaning), CR1 standard errors clustered by market. Regressors with no
    (within-market) variation are dropped. Returns None if not estimable."""
    d = d.dropna(subset=[y] + xs)
    if len(d) < 10:
        return None
    codes, _ = pd.factorize(d["condition_id"])
    G = codes.max() + 1
    wt = np.ones(len(d)) if w is None else d[w].to_numpy(float)
    wt = wt / wt.mean()
    Y = d[y].to_numpy(float)
    X = d[xs].to_numpy(float)
    if fe:
        sw = np.bincount(codes, weights=wt, minlength=G)

        def dm(v):
            return v - (np.bincount(codes, weights=wt * v, minlength=G) / sw)[codes]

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
    if G < 2 or n <= k:
        return None
    s = np.sqrt(wt)
    Xs, Ys = X * s[:, None], Y * s
    XtX_inv = np.linalg.pinv(Xs.T @ Xs)
    beta = XtX_inv @ Xs.T @ Ys
    sc = Xs * (Ys - Xs @ beta)[:, None]
    S = np.column_stack([np.bincount(codes, weights=sc[:, j], minlength=G) for j in range(k)])
    V = G / (G - 1) * (n - 1) / (n - k) * XtX_inv @ (S.T @ S) @ XtX_inv
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    res = pd.DataFrame({"coef": beta, "se": se, "t": beta / np.where(se > 0, se, np.nan)}, index=names)
    res.attrs.update(n=n, G=G)
    return res


def wmean_ci(d, col, w):
    """Weighted mean with a market-clustered 95% half-width (as in s10)."""
    d = d.dropna(subset=[col])
    ww = d[w]
    m = float((d[col] * ww).sum() / ww.sum())
    s = (d.assign(_r=(d[col] - m) * ww)).groupby("condition_id")["_r"].sum()
    return m, 1.96 * math.sqrt((s ** 2).sum()) / ww.sum(), len(d)


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
def roll_spread(p: np.ndarray) -> float:
    p = p[(p > P0_RANGE[0]) & (p < P0_RANGE[1])]
    if len(p) < 30:
        return np.nan
    dp = np.diff(p)
    c = np.cov(dp[1:], dp[:-1])[0, 1]
    return 2 * math.sqrt(-c) if c < 0 else 0.0


def market_controls(P, markets, ex):
    f = pd.read_csv(P["processed"] / "fills.csv.gz", usecols=["condition_id", "wallet", "role", "usdc"])
    tex = ex[ex["role"] == "taker"].sort_values(["condition_id", "timestamp"])
    mc = pd.DataFrame({
        "taker_volume": f[f["role"] == "taker"].groupby("condition_id")["usdc"].sum(),
        "n_wallets": f.groupby("condition_id")["wallet"].nunique(),
        "median_taker_trade": tex.groupby("condition_id")["usdc"].median(),
        "n_taker_exec": tex.groupby("condition_id").size(),
        "roll_spread": tex.groupby("condition_id")["p0"].agg(lambda s: roll_spread(s.to_numpy())),
    })
    mc = markets[["condition_id", "question", "topic", "set", "resolution_ts"]].merge(
        mc, left_on="condition_id", right_index=True, how="left")
    mc["mk_log_vol"] = np.log(mc["taker_volume"].clip(lower=1))
    mc["mk_log_wallets"] = np.log(mc["n_wallets"].clip(lower=1))
    mc["mk_log_med_trade"] = np.log(mc["median_taker_trade"].clip(lower=0.01))
    # Markets with too few trades for a Roll estimate get the set median.
    mc["mk_roll"] = mc["roll_spread"].fillna(mc.groupby("set")["roll_spread"].transform("median"))
    mc["mk_econ"] = (mc["topic"] == "economics").astype(float)
    # Liquidity tercile and period half are defined within each market set.
    mc["liq"] = mc.groupby("set")["mk_log_vol"].transform(
        lambda s: pd.qcut(s.rank(method="first"), 3, labels=["low", "mid", "high"]).astype(str))
    mc["half"] = np.where(mc["resolution_ts"] <= mc.groupby("set")["resolution_ts"].transform("median"),
                          "first", "second")
    return mc


def trailing_volume(tr, hours=24):
    """Taker USDC in the same market over [t - hours, t), excluding the trade."""
    out = np.zeros(len(tr))
    t_all, u_all = tr["timestamp"].to_numpy(), tr["usdc"].to_numpy()
    for idx in tr.groupby("condition_id").indices.values():
        o = idx[np.argsort(t_all[idx], kind="stable")]
        ts = t_all[o]
        cu = np.concatenate([[0.0], np.cumsum(u_all[o])])
        lo = np.searchsorted(ts, ts - hours * 3600, side="left")
        hi = np.searchsorted(ts, ts, side="left")
        out[o] = cu[hi] - cu[lo]
    return out


def build_trades(cfg, markets, ex, prices):
    """Taker executions in ALL markets (s07 builds only the evaluation set; the
    reversed split needs the estimation set too), same construction as s07."""
    tr = ex[ex["role"] == "taker"].merge(
        markets[["condition_id", "start_ts", "resolution_ts", "winning_index"]], on="condition_id")
    tr["outcome0"] = (tr["winning_index"] == 0).astype(int)
    tr["vol24"] = trailing_volume(tr)
    tr = tr[tr["timestamp"] <= tr["resolution_ts"]].copy()
    tr["life"] = ((tr["timestamp"] - tr["start_ts"]) / (tr["resolution_ts"] - tr["start_ts"])).clip(0, 1)
    tr = add_markouts(tr, reference_prices(prices, ex), cfg["measures"]["markout_hours"])
    tr["log_vol24"] = np.log1p(tr["vol24"])
    tr["p0_dist"] = (tr["p0"] - 0.5).abs()
    tr["log_trade"] = np.log(tr["usdc"].clip(lower=0.01))
    return tr


def label(df, set_name, labels):
    d = df[df["set"] == set_name].copy()
    d["grp"] = d["wallet"].map(labels)
    d = d[d["grp"].isin(["high", "low"])].copy()
    d["high"] = (d["grp"] == "high").astype(float)
    return d


def trade_sample(tr, set_name, labels, late_cut):
    d = label(tr, set_name, labels)
    d = d[d["p0"].between(*P0_RANGE)].copy()
    sd = np.sqrt(d["p0"] * (1 - d["p0"]))
    for col, src in [("z_res", "markout_res"), ("z_1h", "markout_1h"), ("z_24h", "markout_24h")]:
        z = d[src] / sd
        lo, hi = z.quantile([0.01, 0.99])
        d[col] = z.clip(lo, hi)
    d["late"] = (d["life"] >= late_cut).astype(float)
    d["hxl"] = d["high"] * d["late"]
    d["cell_w"] = 1.0 / d.groupby(["wallet", "condition_id", "late"])["p0"].transform("size")
    return d


# --------------------------------------------------------------------------
# Running a test across all specifications
# --------------------------------------------------------------------------
def prepare(data, spec, y, ctrl, base_w):
    name, role, design, subset, fe, mkt, wmode = spec
    d = data[design]
    if subset is not None:
        d = d[d[subset[0]] == subset[1]]
    d = d.copy()
    d["_w"] = 1.0 if base_w is None else d[base_w]
    if wmode == "market" and len(d):
        d["_w"] = d["_w"] / d.groupby("condition_id")["_w"].transform("sum")
    return d, fe, (ctrl + MKT_CTRL if mkt else ctrl) if role != "baseline" else []


def run_test(data, y, xs, coef, sign, ctrl, base_w=None):
    rows, primary = [], None
    for spec in SPECS:
        d, fe, controls = prepare(data, spec, y, ctrl, base_w)
        res = fe_wls(d, y, xs + controls, "_w", fe) if len(d) else None
        dd = d.dropna(subset=[y] + xs + controls)
        both = dd.groupby("condition_id")["high"].agg(["min", "max"])
        row = {"specification": spec[0], "role": spec[1], "outcome": y, "coefficient": coef,
               "predicted sign": "+" if sign > 0 else "-", "coef": np.nan, "se": np.nan, "t": np.nan,
               "p (predicted dir.)": np.nan, "obs": len(dd), "markets": dd["condition_id"].nunique(),
               "markets w/ both groups": int((both["min"] < both["max"]).sum()),
               "high obs": int(dd["high"].sum()) if len(dd) else 0}
        if res is not None and coef in res.index:
            c, se, t = res.loc[coef, ["coef", "se", "t"]]
            row.update(coef=c, se=se, t=t, **{"p (predicted dir.)": p_one_sided(sign * t)})
        small = row["markets w/ both groups"] < 15 or row["high obs"] < 100
        row["note"] = "small cell" if small else ""
        rows.append(row)
        if spec[1] == "primary":
            primary = (res, dd, xs + controls, fe)
    return pd.DataFrame(rows), primary


def verdict(tab, sign):
    pr = tab[tab["role"] == "primary"].iloc[0]
    rob = tab[tab["role"] == "robustness"]
    het = tab[tab["role"] == "heterogeneity"].dropna(subset=["coef"])
    n_rob = int((np.sign(rob["coef"]) == sign).sum())
    n_rob_opp = int((np.sign(rob["coef"]) == -sign).sum())
    n_het = int((np.sign(het["coef"]) == sign).sum())
    het_sig_opp = int(((np.sign(het["coef"]) == -sign) & (het["t"].abs() > 1.96)).sum())
    if pr["p (predicted dir.)"] < 0.05 and n_rob >= 3:
        v = "SUPPORTED"
    elif p_one_sided(-sign * pr["t"]) < 0.05 and n_rob_opp >= 3:
        v = "OPPOSITE"
    else:
        v = "NOT SUPPORTED"
    systematic = n_het >= 5 and het_sig_opp == 0
    return {"verdict": v, "coef": pr["coef"], "t": pr["t"], "p": pr["p (predicted dir.)"], "n_rob": n_rob,
            "n_het": n_het, "n_het_total": len(het), "het_sig_opp": het_sig_opp, "systematic": systematic}


def influence(primary, y, coef, markets):
    """Re-run the primary spec dropping one market at a time."""
    res, d, xs, fe = primary
    full = res.loc[coef, "coef"]
    out = []
    for m in d["condition_id"].unique():
        r = fe_wls(d[d["condition_id"] != m], y, xs, "_w", fe)
        if r is not None and coef in r.index:
            out.append({"dropped": m, "coef": r.loc[coef, "coef"], "t": r.loc[coef, "t"]})
    o = pd.DataFrame(out)
    o["shift"] = o["coef"] - full
    top = o.loc[o["shift"].abs().idxmax()]
    q = markets.set_index("condition_id")["question"].get(top["dropped"], top["dropped"])
    return {"outcome": y, "coefficient": coef, "full": full, "min": o["coef"].min(), "max": o["coef"].max(),
            "same sign": float((np.sign(o["coef"]) == np.sign(full)).mean()),
            "max |t|": o["t"].abs().max(), "min |t|": o["t"].abs().min(),
            "drops that lose 5% one-sided significance": int(((o["t"].abs() < 1.645) & (abs(res.loc[coef, "t"]) >= 1.645)).sum()),
            "most influential market": q, "coef without it": top["coef"], "t without it": top["t"]}


def fmt_tab(tab):
    d = tab.set_index("specification")[["coef", "se", "t", "p (predicted dir.)", "obs", "markets",
                                          "markets w/ both groups", "high obs", "note"]].copy()
    d["p (predicted dir.)"] = d["p (predicted dir.)"].map(lambda v: "" if pd.isna(v) else f"{v:.3g}")
    for c in ["obs", "markets", "markets w/ both groups", "high obs"]:
        d[c] = d[c].map(lambda v: f"{int(v):,}")
    return md_table(d)


def verdict_lines(v, what):
    sysw = ("SYSTEMATIC across subsamples" if v["systematic"] else "NOT systematic across subsamples")
    return [f"- Primary coefficient {v['coef']:+.4f} (t = {v['t']:.2f}, one-sided p in predicted direction "
            f"= {v['p']:.3g}); predicted sign in {v['n_rob']} of 4 robustness specs; in {v['n_het']} of "
            f"{v['n_het_total']} subsamples ({v['het_sig_opp']} significantly opposite).", "",
            f"**Verdict: {v['verdict']}** (hypothesis: {what}). Heterogeneity: {sysw}.", ""]


def influence_line(inf):
    return (f"Influence (drop one market at a time): coefficient ranges {inf['min']:+.4f} to {inf['max']:+.4f} "
            f"(full {inf['full']:+.4f}); same sign in {inf['same sign']:.0%} of drops. Most influential market: "
            f"*{inf['most influential market']}* (without it: {inf['coef without it']:+.4f}, "
            f"t = {inf['t without it']:.2f}). Drops that cost one-sided 5% significance: "
            f"{inf['drops that lose 5% one-sided significance']}.")


# --------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------
def forest(tab, title, xlabel, path):
    t = tab.dropna(subset=["coef"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 0.32 * len(t) + 1.4))
    ax.grid(axis="y", visible=False)
    y = np.arange(len(t))
    for role, c in ROLE_COLOR.items():
        m = (t["role"] == role).to_numpy()
        if m.any():
            ax.errorbar(t["coef"][m], y[m], xerr=1.96 * t["se"][m], fmt="o", markersize=5, color=c,
                        ecolor=c, elinewidth=2, capsize=0, label=role)
    ax.axvline(0, color=MUTED, linewidth=0.8)
    ax.set_yticks(y, [s + ("  *" if n else "") for s, n in zip(t["specification"], t["note"])], fontsize=8)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8)
    fig.savefig(path)
    plt.close(fig)


def cells_figure(cells, path):
    panels = [("z_1h", "1 hour"), ("z_24h", "24 hours"), ("z_res", "Resolution")]
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 3.6), sharey=True)
    x = np.array([0, 1])
    for ax, (col, ttl) in zip(axes, panels):
        ax.grid(axis="x", visible=False)
        for k, t in enumerate(["low", "high"]):
            c = cells[(cells["outcome"] == col) & (cells["skill"] == t)]
            ax.errorbar(x + (k - 0.5) * 0.1, c["mean"], yerr=c["±95%"], marker="o", markersize=6, linewidth=2,
                        capsize=4, color=TERCILE[t], label=f"{t} skill")
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_xticks(x, ["Early", "Late (last 10%)"])
        ax.set_xlim(-0.4, 1.4)
        ax.set_title(f"Horizon: {ttl}", fontsize=10)
    axes[0].set_ylabel("Mean standardized markout (z)")
    axes[0].legend(loc="upper left", fontsize=8)
    fig.suptitle("Informativeness by horizon, skill and timing (95% CI)", fontweight="bold", fontsize=11)
    fig.savefig(path)
    plt.close(fig)


def price_figure(t13, path):
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.grid(axis="x", visible=False)
    xs = np.arange(len(t13))
    for x_, (t, r) in zip(xs, t13.iterrows()):
        ax.bar(x_ - 0.17, r["hit rate"], width=0.32, color=TERCILE[t])
        ax.bar(x_ + 0.17, r["price paid"], width=0.32, color="white", edgecolor=TERCILE[t], hatch="///",
               linewidth=1)
        ax.annotate(f"edge {r['edge']:+.3f}", (x_, max(r["hit rate"], r["price paid"])), xytext=(0, 4),
                    textcoords="offset points", ha="center", fontsize=8, color=INK)
    handles = [Patch(facecolor=MUTED, label="hit rate (share correct)"),
               Patch(facecolor="white", edgecolor=MUTED, hatch="///", label="price paid (implied chance)")]
    ax.set_xticks(xs, [f"{t} skill" for t in t13.index])
    ax.set_ylabel("Probability")
    ax.set_ylim(0, max(t13[["hit rate", "price paid"]].max()) * 1.25)
    ax.set_title("Hit rate vs. price paid, by skill tercile")
    ax.legend(handles=handles, loc="upper right", fontsize=8)
    fig.savefig(path)
    plt.close(fig)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def build_design1(cfg):
    """Design 1 analysis data (also used by s16_power): labels, controls,
    position and trade samples for the fwd / alt / rev designs."""
    P, M = cfg["paths"], cfg["measures"]
    O = P["output"]
    late_cut = M["life_bins"][-3]
    markets = pd.read_csv(P["interim"] / "markets.csv")
    if "topic" not in markets:
        markets["topic"] = "all"
    if "question" not in markets:
        markets["question"] = markets["condition_id"]
    cut = markets["resolution_ts"].quantile(M["skill_split_quantile"])
    markets["set"] = np.where(markets["resolution_ts"] <= cut, "estimation", "evaluation")
    ex = pd.read_csv(P["processed"] / "executions.csv.gz", dtype={"token_id": str})
    pos = pd.read_csv(P["processed"] / "positions.csv.gz")
    prices = pd.read_csv(P["raw"] / "prices.csv")
    sk = pd.read_csv(P["processed"] / "wallet_skill.csv")

    # ---- skill labels for the three designs -------------------------------
    pos = pos.merge(markets[["condition_id", "set"]], on="condition_id")
    sk_rev = skill_table(pos[pos["set"] == "evaluation"], M["min_markets_for_skill"])
    lab = {"fwd": sk.set_index("wallet")["skill_tercile"],
           "alt": sk.set_index("wallet")["skill_t"].map(
               lambda v: "high" if v >= ALT_T else ("low" if v <= -ALT_T else "mid")),
           "rev": sk_rev.set_index("wallet")["skill_tercile"]}
    test_set = {"fwd": "evaluation", "alt": "evaluation", "rev": "estimation"}

    # ---- controls --------------------------------------------------------
    mc = market_controls(P, markets, ex)
    mcols = ["condition_id", "liq", "half", "topic"] + MKT_CTRL
    tr = build_trades(cfg, markets, ex, prices).merge(markets[["condition_id", "set"]], on="condition_id")
    tr = tr.merge(mc[mcols], on="condition_id")

    # ---- position-level data ---------------------------------------------
    pos = pos[(pos["incomplete"] == 0) & (pos["entry_life"] <= 1)].copy()
    pos["entry_life"] = pos["entry_life"].clip(lower=0)
    pos["late_entry"] = (pos["entry_life"] >= late_cut).astype(float)
    pos["log_size"] = np.log(pos["volume_usdc"].clip(lower=1))
    pos["log_n_build"] = np.log(pos["n_build_exec"].clip(lower=1))
    vw = tr.assign(wl=tr["life"] * tr["usdc"]).groupby(["wallet", "condition_id"])[["wl", "usdc"]].sum()
    pos = pos.merge((vw["wl"] / vw["usdc"]).rename("vw_life").reset_index(), on=["wallet", "condition_id"],
                    how="left")
    pos = pos.merge(mc[mcols], on="condition_id")
    PD = {k: label(pos, test_set[k], lab[k]) for k in lab}
    TD = {k: trade_sample(tr, test_set[k], lab[k], late_cut) for k in lab}

    return dict(P=P, M=M, O=O, late_cut=late_cut, markets=markets, ex=ex, pos=pos, mc=mc, tr=tr, lab=lab,
                test_set=test_set, PD=PD, TD=TD)


def main():
    cfg = load_config()
    D = build_design1(cfg)
    P, M, O, late_cut = D["P"], D["M"], D["O"], D["late_cut"]
    markets, ex, pos, mc, tr, lab = D["markets"], D["ex"], D["pos"], D["mc"], D["tr"], D["lab"]
    PD, TD = D["PD"], D["TD"]
    mc.to_csv(O / "table_8_market_controls.csv", index=False)

    ev = mc[mc["set"] == "evaluation"]
    n_lab = {k: int(lab[k].isin(["high", "low"]).sum()) for k in lab}
    L = ["# Milestone II: are the skill patterns systematic and robust?", "",
         "Generated by `src/s11_milestone2.py`. Every decision rule below was fixed in the script before",
         "results were produced; each section states its rule before its result.", "",
         "## Design", "",
         "**Held-out skill.** Skill is never measured on the markets where behavior is tested.",
         f"- *fwd* (main): skill terciles from the earlier {int((markets.set == 'estimation').sum())} markets; "
         f"behavior on the later {int((markets.set == 'evaluation').sum())}. High vs Low tercile "
         f"({n_lab['fwd']:,} labeled High/Low wallets).",
         f"- *alt*: same split, High = skill_t >= {ALT_T}, Low = skill_t <= -{ALT_T} ({n_lab['alt']:,} wallets).",
         f"- *rev*: reversed split. Skill re-estimated on the later markets (same rule as s07), behavior "
         f"tested on the earlier markets ({n_lab['rev']:,} wallets).", "",
         "**Controls.** Historical order books are not public, and Gamma's `liquidity_gamma` is "
         f"{'zero for every market (it reports current liquidity, and closed markets have none)' if (markets.get('liquidity_gamma', pd.Series([0])) == 0).all() else 'a current snapshot'},",
         "so liquidity is built from fills. Per market: log taker volume, log unique wallets (maker + taker),",
         "log median taker execution size, a Roll (1984) spread proxy 2*sqrt(-cov(dp_t, dp_t-1)) on taker",
         "execution prices (set to 0 when the autocovariance is positive), and an economics-topic dummy.",
         "Per trade: log(1 + market taker USDC in the previous 24h), |p0 - 0.5|, log trade size. Per position:",
         "log position size (USDC) and taker share. Market fixed effects (within-market demeaning) are the",
         "strongest control and are used in every PRIMARY specification. SEs are clustered by market.", "",
         f"Roll spread is 0 (positive autocovariance) in {(ev['roll_spread'] == 0).mean():.0%} of evaluation "
         f"markets and missing (<30 trades) in {ev['roll_spread'].isna().mean():.0%}; median "
         f"{ev['roll_spread'].median():.4f}. Roll assumes a stationary price, which fails as prices trend to 0 or 1, so it is",
         "a noisy control; market FE (which absorbs every fixed market difference) is the primary control.", "",
         md_table(mc.groupby("set")[["taker_volume", "n_wallets", "median_taker_trade", "roll_spread"]].median()
                  .rename_axis("median by set")), "",
         "**Specifications (the same for every test).**", "",
         "| spec | what it is |", "|---|---|",
         "| Baseline | fwd, no controls, no FE (reference only) |",
         "| PRIMARY | fwd, observation controls + market FE |",
         "| R1 | fwd, observation + market liquidity controls, no FE |",
         "| R2 | alternative skill definition (|skill_t| >= 1.645), controls + FE |",
         "| R3 | reversed split (skill from later markets, tested on earlier ones), controls + FE |",
         "| R4 | fwd, controls + FE, each market weighted equally |",
         "| H1-H7 | fwd, controls + FE, within politics / economics; low / mid / high liquidity tercile (market log taker volume); first / second half of the evaluation period |",
         "",
         "**Decision rule (s10's rule).** A pattern is SUPPORTED if the pre-named coefficient has the predicted",
         "sign with one-sided p < 0.05 in the PRIMARY spec AND the predicted sign in at least 3 of R1-R4.",
         "OPPOSITE if the same holds for the opposite sign; otherwise NOT SUPPORTED. It is called SYSTEMATIC",
         "if it also has the predicted sign in at least 5 of the 7 subsamples H1-H7 with none significantly",
         "opposite (two-sided 5%). Rows marked *small cell* have < 15 markets containing both High and Low",
         "wallets or < 100 High observations; read them with care.", ""]
    all_tabs, verdicts, infl = [], {}, []

    # ---- Test A1: timing -------------------------------------------------
    A = {}
    for y in ["entry_life", "late_entry", "vw_life"]:
        A[y] = run_test(PD, y, ["high"], "high", +1, POS_CTRL)
        all_tabs.append(A[y][0].assign(test="A1 timing"))
    tA, prA = A["entry_life"]
    vA = verdict(tA, +1)
    infA = influence(prA, "entry_life", "high", markets)
    infl.append({"test": "A1", **infA})
    pd.concat([A[y][0] for y in A]).to_csv(O / "table_9_test_a_timing.csv", index=False)
    forest(tA, "Test A1: do high-skill wallets enter later?", "High - Low entry point (share of market life)",
           O / "fig8_test_a_timing.png")
    sec = pd.DataFrame([{**A[y][0][A[y][0].role == r].iloc[0][["coef", "se", "t", "p (predicted dir.)", "obs"]]
                         .to_dict(), "outcome": y, "spec": r} for y in A for r in ["baseline", "primary"]])
    sec = sec.set_index(["outcome"])[["spec", "coef", "se", "t", "p (predicted dir.)", "obs"]]
    L += ["## Test A1. Do high-skill wallets concentrate their trading late?", "",
          "**Method.** One row per evaluation-market position (wallet x market) of a High or Low wallet;",
          "positions flagged incomplete (shares from outside the book) are dropped. Outcome: entry_life, the",
          "first fill's position in market life (0 = open, 1 = resolution). Regressors: High, log position size,",
          "taker share, market FE. Secondary outcomes (same specs, reported, not part of the verdict): late",
          f"entry (entry_life >= {late_cut}) and the USDC-weighted life of the position's taker trades.", "",
          "**Decision rule:** coefficient on High > 0 under the common rule above.", "",
          fmt_tab(tA), "", "Secondary outcomes (baseline and primary specs):", "", md_table(sec, "{:,.4f}"), "",
          influence_line(infA), ""] + verdict_lines(vA, "high-skill wallets enter positions later in market life")
    verdicts["A1 timing (entry_life, High > Low)"] = vA

    # ---- Test A2: s10 Q2 with controls -----------------------------------
    tA2, prA2 = run_test(TD, "z_res", ["high", "late", "hxl"], "hxl", +1, TRADE_CTRL, "cell_w")
    all_tabs.append(tA2.assign(test="A2 late informativeness"))
    vA2 = verdict(tA2, +1)
    infA2 = influence(prA2, "z_res", "hxl", markets)
    infl.append({"test": "A2", **infA2})
    tA2.to_csv(O / "table_10_test_a2_late_informativeness.csv", index=False)
    forest(tA2, "Test A2: are high-skill late trades more informative?", "High x Late coefficient (z units)",
           O / "fig9_test_a2_late_informativeness.png")
    full_A2 = prA2[0].rename_axis("z_res (primary, FE)")
    L += ["## Test A2. Are high-skill wallets' late trades more informative (s10 Q2, with controls)?", "",
          "**Method.** Evaluation-set taker trades of High and Low wallets at p0 in [0.02, 0.98];",
          "z = dir0 (outcome0 - p0) / sqrt(p0 (1 - p0)), winsorized 1/99; regression",
          "z = High + Late + High x Late + log trailing-24h volume + |p0 - 0.5| + log trade size (+ market FE),",
          f"Late = last {1 - late_cut:.0%} of market life, each wallet x market x early/late cell weighted equally.",
          "The Baseline row reproduces s10's primary estimate.", "",
          "**Decision rule:** High x Late > 0 under the common rule above.", "",
          fmt_tab(tA2), "", "Full primary regression:", "", md_table(full_A2, "{:,.4f}"), "",
          influence_line(infA2), ""] + verdict_lines(vA2, "high-skill wallets' late trades are more informative")
    verdicts["A2 late informativeness (High x Late > 0)"] = vA2

    # ---- Test B: splitting -----------------------------------------------
    B = {}
    for y, s in [("build_hhi", -1), ("log_n_build", +1), ("max_exec_share", -1)]:
        B[y] = run_test(PD, y, ["high"], "high", s, POS_CTRL)
        all_tabs.append(B[y][0].assign(test="B splitting"))
    tB, prB = B["build_hhi"]
    vB = verdict(tB, -1)
    infB = influence(prB, "build_hhi", "high", markets)
    infl.append({"test": "B", **infB})
    pd.concat([B[y][0] for y in B]).to_csv(O / "table_11_test_b_splitting.csv", index=False)
    forest(tB, "Test B: do high-skill wallets split orders more?",
           "High - Low build HHI (negative = more splitting)", O / "fig10_test_b_splitting.png")
    secB = pd.DataFrame([{**B[y][0][B[y][0].role == r].iloc[0][["coef", "se", "t", "p (predicted dir.)", "obs"]]
                          .to_dict(), "outcome": y, "spec": r} for y in B for r in ["baseline", "primary"]])
    secB = secB.set_index("outcome")[["spec", "coef", "se", "t", "p (predicted dir.)", "obs"]]
    L += ["## Test B. Do high-skill wallets split their orders more?", "",
          "**Method.** Same position sample as A1. Outcome: build_hhi, the Herfindahl of the sizes of the",
          "executions that built the position (1 = one shot, 1/n = n equal slices). Regressors: High, log",
          "position size (splitting rises mechanically with size), taker share (resting orders fill in many",
          "small pieces), market FE. Secondary outcomes: log n_build_exec (predicted +) and max_exec_share",
          "(predicted -).", "",
          "**Decision rule:** coefficient on High < 0 under the common rule above.", "",
          fmt_tab(tB), "", "Secondary outcomes (baseline and primary specs; p is in each outcome's predicted direction):",
          "", md_table(secB, "{:,.4f}"), "",
          influence_line(infB), ""] + verdict_lines(vB, "high-skill wallets build positions in more, smaller slices")
    verdicts["B splitting (build_hhi, High < Low)"] = vB

    # ---- Test C: short-horizon informativeness ---------------------------
    C = {}
    for y in ["z_24h", "z_1h"]:
        C[y] = run_test(TD, y, ["high", "late"], "high", +1, TRADE_CTRL, "cell_w")
        all_tabs.append(C[y][0].assign(test="C short horizon"))
    tC, prC = C["z_24h"]
    vC = verdict(tC, +1)
    vC1 = verdict(C["z_1h"][0], +1)
    infC = influence(prC, "z_24h", "high", markets)
    infl.append({"test": "C", **infC})
    # interaction version, primary spec only (reported)
    inter = []
    for y in ["z_1h", "z_24h", "z_res"]:
        d, fe, ctrl = prepare(TD, SPECS[1], y, TRADE_CTRL, "cell_w")
        r = fe_wls(d, y, ["high", "late", "hxl"] + ctrl, "_w", fe)
        inter.append({"outcome": y, **{f"{c} coef": r.loc[c, "coef"] for c in ["high", "late", "hxl"]},
                      **{f"{c} t": r.loc[c, "t"] for c in ["high", "hxl"]}, "obs": r.attrs["n"]})
    inter = pd.DataFrame(inter).set_index("outcome")
    pd.concat([C[y][0] for y in C]).to_csv(O / "table_12_test_c_short_horizon.csv", index=False)
    cells = []
    d = TD["fwd"]
    for col in ["z_1h", "z_24h", "z_res"]:
        for h in (0, 1):
            for la in (0, 1):
                m, ci, n = wmean_ci(d[(d.high == h) & (d.late == la)], col, "cell_w")
                cells.append({"outcome": col, "skill": "high" if h else "low",
                              "timing": "late" if la else "early", "mean": m, "±95%": ci, "trades": n})
    cells = pd.DataFrame(cells)
    cells.to_csv(O / "table_12b_test_c_cells.csv", index=False)
    cells_figure(cells, O / "fig12_short_horizon_cells.png")
    forest(tC, "Test C: do high-skill trades move prices their way (24h)?", "High - Low standardized 24h markout",
           O / "fig11_test_c_short_horizon.png")
    L += ["## Test C. Does skill show up in short-horizon price moves rather than resolution accuracy?", "",
          "**Method.** Same trade sample as A2. Standardized markout z_h = dir0 (p0 at t+h - p0) / sqrt(p0 (1 - p0))",
          "with the reference price from public price history (s07), winsorized 1/99. When t+h is past",
          "resolution the resolved value is used, so for trades in the last day z_24h equals the resolution",
          "markout. A markout includes the spread paid, so the level can be negative for everyone; the test",
          "is High vs Low. Regression: z_h = High + Late + trade controls (+ market FE), cell-weighted.", "",
          "**Decision rule:** coefficient on High > 0 under the common rule; 24h is primary, 1h secondary.", "",
          "24-hour markout:", "", fmt_tab(tC), "", "1-hour markout:", "", fmt_tab(C["z_1h"][0]), "",
          "Cell means (cell-weighted, market-clustered 95% CI), fwd design:", "",
          md_table(cells.set_index("outcome"), "{:,.4f}"), "",
          "With the High x Late interaction (primary spec, reported only):", "", md_table(inter, "{:,.4f}"), "",
          influence_line(infC), ""] + verdict_lines(vC, "high-skill trades predict 24h price moves") + [
          f"1-hour secondary: {vC1['verdict']} (coef {vC1['coef']:+.4f}, t = {vC1['t']:.2f}, "
          f"{vC1['n_rob']}/4 robustness).", ""]
    verdicts["C short horizon (24h, High > Low)"] = vC
    verdicts["C short horizon (1h, High > Low), secondary"] = vC1

    # ---- Q1 reconciliation: prices vs hit rate ---------------------------
    pe = pos[(pos["set"] == "evaluation") & (pos["capital"] > 0)].copy()
    pe["grp"] = pe["wallet"].map(lab["fwd"])
    pe = pe[pe["grp"].isin(list(TERCILE))]
    b = ex.merge(pe[["wallet", "condition_id", "direction"]], on=["wallet", "condition_id"])
    b = b[np.sign(b["signed0"]) == b["direction"]]
    b["cost"] = np.where(b["direction"] == 1, b["p0"], 1 - b["p0"]) * b["size"]
    c = b.groupby(["wallet", "condition_id"])[["cost", "size"]].sum()
    pe = pe.merge((c["cost"] / c["size"]).rename("price_paid").reset_index(), on=["wallet", "condition_id"])
    pe["edge"] = pe["correct"] - pe["price_paid"]
    pe["roi_c"] = pe["roi"].clip(-1, 5)
    pe["one"] = 1.0
    rows = []
    for t in TERCILE:
        g = pe[pe["grp"] == t]
        r = {"positions": len(g), "wallets": g["wallet"].nunique()}
        for col, nm in [("correct", "hit rate"), ("price_paid", "price paid"), ("edge", "edge"), ("roi_c", "ROI")]:
            r[nm], r[nm + " ±95%"], _ = wmean_ci(g, col, "one")
        r["price paid if correct"] = g.loc[g["correct"] == 1, "price_paid"].mean()
        r["price paid if wrong"] = g.loc[g["correct"] == 0, "price_paid"].mean()
        rows.append({"tercile": t, **r})
    t13 = pd.DataFrame(rows).set_index("tercile")
    hl = pe[pe["grp"].isin(["high", "low"])].assign(high=lambda x: (x["grp"] == "high").astype(float))
    reg = []
    for y in ["correct", "price_paid", "edge", "roi_c"]:
        r = fe_wls(hl, y, ["high", "log_size"], None, True)
        reg.append({"outcome": y, "High - Low": r.loc["high", "coef"], "se": r.loc["high", "se"],
                    "t": r.loc["high", "t"], "obs": r.attrs["n"], "markets": r.attrs["G"]})
    reg = pd.DataFrame(reg).set_index("outcome")
    t13.to_csv(O / "table_13_q1_prices_vs_hit.csv")
    reg.to_csv(O / "table_13b_q1_prices_vs_hit_regressions.csv")
    price_figure(t13, O / "fig13_prices_vs_hit.png")
    e_t, h_t = reg.loc["edge", "t"], reg.loc["correct", "t"]
    recon = p_one_sided(e_t) < 0.05 and h_t < 1.96
    L += ["## Q1 reconciled: skill shows up in prices paid, not in direction", "",
          "**Method.** Evaluation-market positions (complete, capital > 0) of wallets with an estimation-period",
          "tercile. price paid = share-weighted average price of the side the wallet bet on, over the executions",
          "that built the position: it is the market-implied chance that the bet is right. edge = correct -",
          "price paid = realized profit per share bought. A wallet that is right no more often but pays less",
          "per share of the eventual winner has a higher edge and ROI with the same hit rate.", "",
          "**Decision rule:** reconciled if the High - Low edge is > 0 with one-sided p < 0.05 (position level,",
          "market FE, log size control, clustered by market) while the High - Low hit-rate gap is not",
          "significantly positive (t < 1.96).", "",
          md_table(t13), "", md_table(reg, "{:,.4f}"), "",
          f"**Verdict: {'RECONCILED' if recon else 'NOT reconciled'}** - High - Low edge {reg.loc['edge', 'High - Low']:+.4f} "
          f"(t = {e_t:.2f}), hit-rate gap {reg.loc['correct', 'High - Low']:+.4f} (t = {h_t:.2f}), price-paid gap "
          f"{reg.loc['price_paid', 'High - Low']:+.4f} (t = {reg.loc['price_paid', 't']:.2f}).", "",
          "Note: these are position-level means (each position counts once); s10's Table 6 averages wallets.", ""]

    # ---- summary & warnings ----------------------------------------------
    allt = pd.concat(all_tabs, ignore_index=True)
    infl = pd.DataFrame(infl)
    infl.to_csv(O / "table_14_influence.csv", index=False)
    summ = pd.DataFrame([{"test": k, "verdict": v["verdict"], "primary coef": v["coef"], "t": v["t"],
                          "robust specs same sign": f"{v['n_rob']}/4", "subsamples same sign": f"{v['n_het']}/{v['n_het_total']}",
                          "systematic": "yes" if v["systematic"] else "no"} for k, v in verdicts.items()])
    summ = pd.concat([summ, pd.DataFrame([{"test": "Q1 prices vs hit rate", "verdict": "RECONCILED" if recon else "NOT reconciled",
                                           "primary coef": reg.loc["edge", "High - Low"], "t": e_t}])],
                     ignore_index=True).set_index("test").fillna("")
    flags = []
    sm = allt[(allt["note"] != "") & allt["role"].isin(["primary", "robustness", "heterogeneity"])]
    if len(sm):
        flags.append("Small cells: " + "; ".join(sorted(set(sm["specification"]))) + ".")
    for _, r in infl.iterrows():
        if r["same sign"] < 1:
            flags.append(f"Test {r['test']}: dropping one market flips the sign in {1 - r['same sign']:.0%} of drops.")
        if r["drops that lose 5% one-sided significance"] > 0:
            flags.append(f"Test {r['test']}: the primary estimate loses one-sided 5% significance when any one of "
                         f"{r['drops that lose 5% one-sided significance']} market(s) is dropped (e.g. "
                         f"*{r['most influential market']}*: t = {r['t without it']:.2f}).")
        if abs(r["coef without it"] - r["full"]) > 0.5 * abs(r["full"]):
            flags.append(f"Test {r['test']}: one market (*{r['most influential market']}*) moves the coefficient "
                         f"by more than half ({r['full']:+.4f} -> {r['coef without it']:+.4f}).")
    main_y = ["entry_life", "z_res", "build_hhi", "z_24h", "z_1h"]
    rb = allt[allt["role"].isin(["robustness", "heterogeneity"]) & allt["outcome"].isin(main_y)].dropna(subset=["coef"])
    sgn = np.where(rb["predicted sign"] == "+", 1, -1)
    for _, r in rb[(np.sign(rb["coef"]) == -sgn) & (rb["t"].abs() > 1.96)].iterrows():
        flags.append(f"Significantly opposite to prediction: {r['test']} / {r['outcome']} / {r['specification']} "
                     f"(coef {r['coef']:+.4f}, t = {r['t']:.2f}).")
    het = allt[allt["role"] == "heterogeneity"].dropna(subset=["coef"])
    unstable = het[het["se"] > 3 * het.groupby(["test", "outcome"])["se"].transform("median")]
    for _, r in unstable.iterrows():
        flags.append(f"Unstable estimate: {r['test']} / {r['outcome']} / {r['specification']} (se {r['se']:.3f}).")
    L += ["## Summary of verdicts", "", md_table(summ, "{:,.3f}"), "",
          "Things to watch:" if flags else "No small-cell, influence or instability flags.", ""]
    L += [f"- {f}" for f in flags] + [""]
    (O / "milestone2_results.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
