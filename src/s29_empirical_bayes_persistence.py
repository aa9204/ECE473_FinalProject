"""Step 29 - POST HOC DIAGNOSTIC: persistence with empirical-Bayes skill.

Adds a numerically stable alternative to skill_t without changing earlier
outputs. Wallet skill is the empirical-Bayes posterior mean of per-market ROI;
the same measure is used for estimation/test persistence and in s28's
style-only outcome permutations. The market-implied probability is proxied by
the size-weighted mean fill p0 because the documented fill data are available
without requiring a separate raw price-history file.

Outputs: output/diagnostics_empirical_bayes.md,
         output/table_29a_empirical_bayes_q1.csv,
         output/table_29b_empirical_bayes_permutation.csv
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from common import load_config
from s09_descriptives import md_table
from s10_skill_and_informativeness import p_one_sided
from s18_wp2_makers import role_table
from wp_common import load_samples
from markout_inference import finite_permutation_pvalue

SIMS = 1000
SEED = 20261113


def empirical_bayes(
    rows: pd.DataFrame,
    min_n: int,
    prior_mean: float | None = None,
    tau2: float | None = None,
) -> tuple[pd.Series, float, float]:
    """Return posterior mean ROI per wallet, optionally using fixed prior moments."""
    d = rows.dropna(subset=["roi"])
    g = d.groupby("wallet").agg(
        n=("condition_id", "nunique"), mean=("roi", "mean"), var=("roi", "var")
    )
    g = g[g["n"] >= min_n].copy()
    if g.empty:
        return pd.Series(dtype=float), float("nan"), float("nan")

    sampling_var = g["var"].fillna(0.0) / g["n"]
    if prior_mean is None or tau2 is None:
        prior_mean = float(g["mean"].mean())
        observed_var = float(g["mean"].var(ddof=1)) if len(g) > 1 else 0.0
        tau2 = max(0.0, observed_var - float(sampling_var.mean()))
    if tau2 == 0:
        score = pd.Series(prior_mean, index=g.index, dtype=float)
    else:
        reliability = tau2 / (tau2 + sampling_var)
        score = prior_mean + reliability * (g["mean"] - prior_mean)
    score.name = "eb_skill"
    return score, prior_mean, tau2


def rank_corr(est: pd.Series, test: pd.Series) -> tuple[float, float, int]:
    both = pd.concat([est.rename("est"), test.rename("test")], axis=1).dropna()
    if len(both) < 3 or both["est"].nunique() < 2 or both["test"].nunique() < 2:
        return float("nan"), float("nan"), len(both)
    rho = float(both["est"].rank().corr(both["test"].rank()))
    t = rho * math.sqrt((len(both) - 2) / max(1 - rho * rho, 1e-12))
    return rho, p_one_sided(t), len(both)


def average_ranks(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="mergesort")
    sorted_values = values[order]
    starts = np.r_[0, np.flatnonzero(sorted_values[1:] != sorted_values[:-1]) + 1]
    ends = np.r_[starts[1:], len(values)]
    ranks = np.empty(len(values), dtype=float)
    for start, end in zip(starts, ends):
        ranks[order[start:end]] = (start + 1 + end) / 2
    return ranks


def q1_result(name: str, pos: pd.DataFrame, min_est: int) -> dict:
    p = pos[(pos["incomplete"] == 0) & (pos["capital"] > 0)].copy()
    est_rows, test_rows = p[p["set"] == "estimation"], p[p["set"] != "estimation"]
    est, prior_mean, tau2 = empirical_bayes(est_rows, min_est)
    test, _, _ = empirical_bayes(test_rows, 3, prior_mean, tau2)
    if len(est) < 3:
        raise ValueError(f"{name}: fewer than three eligible estimation wallets for tercile ranking.")
    rho, p_rho, n_both = rank_corr(est, test)

    labels = pd.qcut(est.rank(method="first"), 3, labels=["low", "mid", "high"]).astype(str)
    test_wallet = test_rows.groupby("wallet").agg(pnl=("pnl", "sum"), capital=("capital", "sum"))
    test_wallet["roi"] = (test_wallet["pnl"] / test_wallet["capital"]).clip(-1, 5)
    test_wallet["tercile"] = labels.reindex(test_wallet.index)
    high = test_wallet.loc[test_wallet["tercile"] == "high", "roi"].dropna()
    low = test_wallet.loc[test_wallet["tercile"] == "low", "roi"].dropna()
    gap = float(high.mean() - low.mean()) if len(high) and len(low) else float("nan")

    raw = est_rows.groupby("wallet")["roi"].agg(["size", "mean", "std"])
    raw = raw[raw["size"] >= min_est]
    with np.errstate(divide="ignore", invalid="ignore"):
        raw_t = raw["mean"] / (raw["std"] / np.sqrt(raw["size"]))
    return {
        "result": name,
        "estimation wallets": len(est),
        "test wallets": len(test),
        "matched wallets": n_both,
        "EB Spearman": rho,
        "one-sided p": p_rho,
        "high-low test ROI": gap,
        "skill identified": bool(rho > 0 and p_rho < 0.05 and gap > 0),
        "prior mean ROI": prior_mean,
        "between-wallet prior variance": tau2,
        "raw |skill_t| > 1e6": int((raw_t.abs() > 1e6).sum()),
        "EB estimation score values": int(est.nunique()),
    }


def holdings(rows: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    buy = rows["side"].eq("BUY")
    h = rows.assign(
        cash=np.where(buy, -rows["usdc"], rows["usdc"]),
        cap=np.where(buy, rows["usdc"], 0.0),
        vol=rows["usdc"],
        s0=np.where(rows["outcome_index"] == 0, np.where(buy, 1, -1) * rows["size"], 0.0),
        s1=np.where(rows["outcome_index"] == 1, np.where(buy, 1, -1) * rows["size"], 0.0),
    )
    return h.groupby(keys, as_index=False)[["cash", "cap", "vol", "s0", "s1"]].sum()


def paid_price_proxy(mk: pd.DataFrame, fills: pd.DataFrame) -> pd.Series:
    """Market-level price-implied probability from the documented fill p0 values."""
    f = fills.drop(columns=["resolution_ts"], errors="ignore").merge(
        mk[["condition_id", "resolution_ts"]], on="condition_id"
    )
    f = f[(f["timestamp"] <= f["resolution_ts"]) & (f["size"] > 0)]
    f = f.dropna(subset=["p0", "size"])
    weighted = (f["p0"] * f["size"]).groupby(f["condition_id"]).sum()
    shares = f.groupby("condition_id")["size"].sum()
    return weighted / shares


class EmpiricalBayesPerm:
    def __init__(self, rows: pd.DataFrame, est_skill: pd.Series, denom: str,
                 prior_mean: float, tau2: float, min_test: int = 3):
        r = rows.reset_index(drop=True)
        self.w_code, self.wallets = pd.factorize(r["wallet"])
        self.m_code, self.markets = pd.factorize(r["condition_id"])
        self.cash, self.s0, self.s1 = (r[c].to_numpy() for c in ("cash", "s0", "s1"))
        self.den = r[denom].to_numpy()
        self.est = est_skill.reindex(self.wallets).to_numpy()
        self.prior_mean = prior_mean
        self.tau2 = tau2
        self.min_test = min_test

    def rho(self, outcome0: np.ndarray) -> float:
        roi = (self.cash + self.s0 * outcome0[self.m_code] +
               self.s1 * (1 - outcome0[self.m_code])) / self.den
        n = np.bincount(self.w_code, minlength=len(self.wallets)).astype(float)
        total = np.bincount(self.w_code, weights=roi, minlength=len(self.wallets))
        mean = total / np.where(n > 0, n, 1)
        total_sq = np.bincount(self.w_code, weights=roi * roi, minlength=len(self.wallets))
        sample_var = np.maximum(0.0, (total_sq - total * mean) / np.maximum(n - 1, 1))

        valid = (n >= self.min_test) & np.isfinite(self.est)
        if valid.sum() < 3:
            return float("nan")
        sampling_var = sample_var[valid] / n[valid]
        if self.tau2 == 0:
            test = np.full(valid.sum(), self.prior_mean)
        else:
            reliability = self.tau2 / (self.tau2 + sampling_var)
            test = self.prior_mean + reliability * (mean[valid] - self.prior_mean)

        est = self.est[valid]
        if np.unique(est).size < 2 or np.unique(test).size < 2:
            return float("nan")
        x_rank, y_rank = average_ranks(est), average_ranks(test)
        x_rank -= x_rank.mean()
        y_rank -= y_rank.mean()
        denom = np.sqrt(np.dot(x_rank, x_rank) * np.dot(y_rank, y_rank))
        return float(np.dot(x_rank, y_rank) / denom) if denom else float("nan")


def permutation(name: str, perm: EmpiricalBayesPerm, mk: pd.DataFrame,
                market_probability: pd.Series, q1_rho: float,
                rng: np.random.Generator) -> dict:
    p_paid = market_probability.reindex(perm.markets).to_numpy()
    y_obs = mk.set_index("condition_id")["outcome0"].reindex(perm.markets).to_numpy(float)
    event = mk.set_index("condition_id")["event"].reindex(perm.markets)
    event_code, _ = pd.factorize(event)
    p_use = np.where(np.isfinite(p_paid), p_paid, 0.5)

    obs = perm.rho(y_obs)
    independent = np.array([
        perm.rho((rng.random(len(p_use)) < p_use).astype(float)) for _ in range(SIMS)
    ])
    shared = np.array([
        perm.rho((rng.random(event_code.max() + 1)[event_code] < p_use).astype(float))
        for _ in range(SIMS)
    ])
    row = {
        "result": name, "Q1 EB rho reference": q1_rho, "observed EB rho": obs,
        "test wallets": int(np.isfinite(perm.est).sum()),
        "markets with paid-price proxy": int(np.isfinite(p_paid).sum()),
        "markets using 0.5 fallback": int((~np.isfinite(p_paid)).sum()),
    }
    for label, samples in (("independent legs", independent), ("shared draw per event", shared)):
        finite = samples[np.isfinite(samples)]
        row[f"null mean ({label})"] = float(finite.mean()) if len(finite) else np.nan
        row[f"null 95% ({label})"] = (
            f"[{np.quantile(finite, .025):+.3f}, {np.quantile(finite, .975):+.3f}]"
            if len(finite) else "not estimable"
        )
        row[f"p ({label})"] = finite_permutation_pvalue(finite, obs, "greater")
    return row


def sample_q1_rows(sample: dict) -> pd.DataFrame:
    pos = sample["pos"].merge(sample["markets"][["condition_id", "set"]], on="condition_id")
    return pos


def permutation_inputs(
    sample: dict, role: str | None = None
) -> tuple[pd.DataFrame, pd.Series, EmpiricalBayesPerm, float, float]:
    mk = sample["markets"]
    test_mk = mk[mk["set"] == "test"].copy()
    test_ids = set(test_mk["condition_id"])

    if role is None:
        pos = sample["pos"].merge(mk[["condition_id", "set"]], on="condition_id")
        complete = pos[(pos["incomplete"] == 0) & (pos["capital"] > 0)]
        est_rows = complete[complete["set"] == "estimation"].rename(columns={"roi": "roi"})
        est, prior_mean, tau2 = empirical_bayes(est_rows, 5)
        h = holdings(sample["ex"], ["wallet", "condition_id"])
        h = h.merge(complete[["wallet", "condition_id"]], on=["wallet", "condition_id"])
        h = h[h["condition_id"].isin(test_ids) & (h["cap"] > 0)]
        denom = "cap"
    else:
        g = role_table(sample["fills"], mk)
        est, prior_mean, tau2 = empirical_bayes(g[(g["role"] == role) & (g["set"] == "estimation")], 5)
        f = sample["fills"]
        f = f[(f["role"] == role) & f["condition_id"].isin(test_ids)]
        h = holdings(f, ["wallet", "condition_id"])
        h = h[h["vol"] > 0]
        denom = "vol"
    return test_mk, est, EmpiricalBayesPerm(h, est, denom, prior_mean, tau2), prior_mean, tau2


def main() -> None:
    cfg = load_config()
    P = cfg["paths"]
    required = [
        P["interim"] / "markets.csv",
        P["processed"] / "positions.csv.gz",
        P["processed"] / "executions.csv.gz",
        P["processed"] / "fills.csv.gz",
    ]
    missing = [str(path) for path in required if not Path(path).exists()]
    if missing:
        raise FileNotFoundError("Required source datasets are missing: " + ", ".join(missing))

    data = load_samples(cfg, need=("fills", "ex", "pos"))
    if "US" not in data:
        raise FileNotFoundError("US source tables could not be loaded from configured data paths.")

    q1_rows = [q1_result("Design 1 Q1 (US)", sample_q1_rows(data["US"]),
                         cfg["measures"]["min_markets_for_skill"])]
    if "Non-US" in data:
        q1_rows.append(q1_result("Extension A Q1 (non-US)", sample_q1_rows(data["Non-US"]),
                                 cfg["measures"]["min_markets_for_skill"]))
    q1 = pd.DataFrame(q1_rows)
    q1.to_csv(P["output"] / "table_29a_empirical_bayes_q1.csv", index=False)

    rng = np.random.default_rng(SEED)
    perm_rows = []
    for sample_name, label in (("Non-US", "Extension A Q1 (non-US)"),
                               ("US", "Design 1 Q1 (US)")):
        if sample_name not in data:
            continue
        S = data[sample_name]
        market_probability = paid_price_proxy(S["markets"], S["fills"])
        q1_match = q1.loc[q1["result"] == label, "EB Spearman"]
        test_mk, est, perm, _, _ = permutation_inputs(S)
        perm_rows.append(permutation(
            label, perm, test_mk, market_probability,
            float(q1_match.iloc[0]) if len(q1_match) else np.nan, rng
        ))
        if sample_name == "Non-US":
            g = role_table(S["fills"], S["markets"])
            for role, hid in (("taker", "WP2 H2.4a taker skill (non-US)"),
                              ("maker", "WP2 H2.4b maker skill (non-US)")):
                erows = g[(g["role"] == role) & (g["set"] == "estimation")]
                es, role_prior_mean, role_tau2 = empirical_bayes(erows, 5)
                tr = g[(g["role"] == role) & (g["set"] == "test")]
                ts, _, _ = empirical_bayes(tr, 3, role_prior_mean, role_tau2)
                published, _, _ = rank_corr(es, ts)
                test_mk, _, perm, _, _ = permutation_inputs(S, role)
                perm_rows.append(permutation(hid, perm, test_mk, market_probability, published, rng))

    perm = pd.DataFrame(perm_rows)
    perm.to_csv(P["output"] / "table_29b_empirical_bayes_permutation.csv", index=False)

    qcols = ["estimation wallets", "test wallets", "matched wallets", "EB Spearman",
             "one-sided p", "high-low test ROI", "skill identified",
             "raw |skill_t| > 1e6", "EB estimation score values"]
    pcols = ["Q1 EB rho reference", "observed EB rho", "null mean (independent legs)",
             "null 95% (independent legs)", "p (independent legs)",
             "null mean (shared draw per event)", "null 95% (shared draw per event)",
             "p (shared draw per event)"]
    lines = [
        "# Empirical-Bayes skill persistence and style-only permutation (POST HOC)",
        "",
        "**Post hoc diagnostic; it adds outputs and changes no earlier result or verdict.**",
        "",
        "**Skill measure.** Replace the raw mean-ROI t-statistic with an empirical-Bayes posterior mean of per-market ROI. "
        "The prior mean and between-wallet variance are estimated from estimation-period wallet means and then held "
        "fixed for test-period and permutation scores; each wallet's mean is shrunk according to its estimated sampling "
        "variance. This removes the division by "
        "near-zero within-wallet standard deviations that made raw `skill_t` numerically explosive.",
        "",
        "**Q1.** Estimation and test-period posterior means are ranked for persistence. Wallet terciles use the "
        "estimation-period posterior means; the high-minus-low test ROI gap uses the original pooled-ROI definition "
        "and clipping rule.",
        "",
        md_table(q1.set_index("result")[qcols], "{:,.3f}"),
        "",
        "**Style-only permutation.** Bets are held fixed and outcomes are redrawn under independent-leg and "
        "shared-event assumptions. Because the documented fill data provide `p0` (price of outcome 0) but no "
        "separate price-history table, each market's draw probability is proxied by its size-weighted mean fill "
        "`p0`; missing market proxies use 0.5 and are counted in the table. This differs from s28's 24-hour "
        "pre-resolution history price, and is reported as a post hoc approximation. The posterior-mean ROI measure "
        "is recomputed for each draw, preserving each wallet's held-fixed price/position style while avoiding the "
        "raw skill_t variance-denominator explosion. p is the share of draws with rho at least the observed EB rho.",
        "",
        md_table(perm.set_index("result")[pcols], "{:,.3f}"),
        "",
        "If the estimation-period prior's between-wallet variance is zero, all posterior means tie and rank "
        "persistence is reported as not estimable rather than falling back to raw skill.",
        "",
    ]
    (P["output"] / "diagnostics_empirical_bayes.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
