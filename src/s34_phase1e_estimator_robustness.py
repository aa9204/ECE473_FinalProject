"""Supplementary Phase 1E estimator and extreme-return robustness analysis."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s31_dynamic_skill import fit_entry_price_style, style_residual  # noqa: E402
from s33_phase1e_results import (  # noqa: E402
    average_ranks,
    corrected_eligible_positions,
    resample_event_rows,
    spearman,
)

SEED = 20261203
N_PERMUTATIONS = 1000
N_BOOTSTRAPS = 500
MIN_HISTORY = 5
ROLLING_MIN_HISTORY = 3


def original_roi_tstat(values: pd.Series | np.ndarray,
                       near_zero: float = 1e-12) -> float:
    """Return mean/(sample SD/sqrt(n)); do not invent values for zero variance."""
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return float("nan")
    sd = float(np.std(x, ddof=1))
    if not np.isfinite(sd) or sd <= near_zero:
        return float("nan")
    return float(np.mean(x) / (sd / np.sqrt(len(x))))


def winsor_bounds(values: pd.Series | np.ndarray,
                  lower: float, upper: float) -> tuple[float, float]:
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if not len(x):
        return float("nan"), float("nan")
    return tuple(float(v) for v in np.quantile(x, [lower, upper]))


def apply_training_winsorization(training: pd.Series | np.ndarray,
                                values: pd.Series | np.ndarray,
                                lower: float, upper: float) -> np.ndarray:
    lo, hi = winsor_bounds(training, lower, upper)
    x = np.asarray(values, dtype=float)
    if not np.isfinite(lo) or not np.isfinite(hi):
        return np.full(x.shape, np.nan, dtype=float)
    return np.clip(x, lo, hi)


def capital_weighted_mean(values: pd.Series | np.ndarray,
                          capital: pd.Series | np.ndarray) -> float:
    x, c = np.asarray(values, dtype=float), np.asarray(capital, dtype=float)
    valid = np.isfinite(x) & np.isfinite(c) & (c > 0)
    if not np.any(valid):
        return float("nan")
    return float(np.sum(x[valid] * c[valid]) / np.sum(c[valid]))


def capital_weighted_sampling_variance(
    values: pd.Series | np.ndarray, capital: pd.Series | np.ndarray
) -> float:
    """Plug-in variance of weighted mean under independent market returns.

    The weighted sample variance uses the unbiased denominator
    1 - sum(w**2); its variance as an estimator of the weighted mean is
    multiplied by sum(w**2). Equal weights reduce to s^2/n.
    """
    x, c = np.asarray(values, dtype=float), np.asarray(capital, dtype=float)
    valid = np.isfinite(x) & np.isfinite(c) & (c > 0)
    x, c = x[valid], c[valid]
    if len(x) < 2:
        return float("nan")
    w = c / c.sum()
    denom = 1.0 - float(np.dot(w, w))
    if denom <= 0:
        return float("nan")
    mean = float(np.dot(w, x))
    weighted_variance = float(np.dot(w, (x - mean) ** 2) / denom)
    return weighted_variance * float(np.dot(w, w))


def estimate_prior(wallet_stats: pd.DataFrame,
                   mean_col: str = "mean",
                   sampling_col: str = "sampling_variance") -> tuple[float, float]:
    if wallet_stats.empty:
        return float("nan"), 0.0
    mu = float(wallet_stats[mean_col].mean())
    observed = (float(wallet_stats[mean_col].var(ddof=1))
                if len(wallet_stats) > 1 else 0.0)
    sampling = pd.to_numeric(wallet_stats[sampling_col], errors="coerce")
    tau2 = max(0.0, observed - float(sampling.mean()))
    return mu, tau2


def posterior_score(mean: float, sampling_variance: float,
                   prior_mean: float, prior_variance: float) -> tuple[float, float]:
    if not np.isfinite(mean) or not np.isfinite(prior_mean):
        return float("nan"), float("nan")
    if not np.isfinite(prior_variance) or prior_variance <= 0:
        return prior_mean, 0.0
    variance = max(0.0, float(sampling_variance))
    weight = prior_variance / (prior_variance + variance)
    return prior_mean + weight * (mean - prior_mean), weight


def transformed_training_rows(training: pd.DataFrame, adjusted: bool = False,
                              winsor: tuple[float, float] | None = None) -> pd.DataFrame:
    d = training.copy()
    if adjusted:
        d = d.dropna(subset=["entry_price", "gross_roi"]).copy()
        style = fit_entry_price_style(d)
        d = style_residual(d, style)
        d["model_roi"] = d["style_roi"]
    else:
        d["model_roi"] = pd.to_numeric(d["gross_roi"], errors="coerce")
    if winsor:
        lo, hi = winsor_bounds(d["model_roi"], *winsor)
        d["model_roi"] = d["model_roi"].clip(lo, hi)
    return d


def build_training_scores(training: pd.DataFrame, adjusted: bool = False,
                          winsor: tuple[float, float] | None = None,
                          capital_weighted: bool = False,
                          min_markets: int = MIN_HISTORY,
                          roi_col: str = "gross_roi") -> tuple[pd.DataFrame, dict]:
    """Fit wallet statistics and EB prior using training rows only."""
    d = training.copy()
    d = d.drop_duplicates(["wallet", "condition_id"], keep="last")
    d["gross_roi"] = pd.to_numeric(d[roi_col], errors="coerce")
    d = d.dropna(subset=["gross_roi", "gross_capital"])
    d = d[d["gross_capital"].gt(0)].copy()
    benchmark = fit_entry_price_style(d) if adjusted else None
    if adjusted:
        d = d.dropna(subset=["entry_price"])
        d = style_residual(d, benchmark).rename(columns={"style_roi": "model_roi"})
    else:
        d["model_roi"] = d["gross_roi"]
    if winsor:
        lo, hi = winsor_bounds(d["model_roi"], *winsor)
        d["model_roi"] = d["model_roi"].clip(lo, hi)
    grouped = []
    for wallet, group in d.groupby("wallet", sort=False):
        if group["condition_id"].nunique() < min_markets:
            continue
        values = group["model_roi"].to_numpy(float)
        if capital_weighted:
            mean = capital_weighted_mean(values, group["gross_capital"])
            sampling = capital_weighted_sampling_variance(
                values, group["gross_capital"]
            )
        else:
            mean = float(np.mean(values))
            variance = float(np.var(values, ddof=1)) if len(values) > 1 else np.nan
            sampling = variance / len(values) if np.isfinite(variance) else np.nan
        grouped.append({
            "wallet": wallet, "n_markets": group["condition_id"].nunique(),
            "mean": mean, "sampling_variance": sampling,
            "training_capital": float(group["gross_capital"].sum()),
            "training_pnl": float(group["gross_pnl"].sum()),
        })
    stats = pd.DataFrame(grouped)
    if stats.empty:
        return stats, {"prior_mean": np.nan, "prior_variance": 0.0,
                       "benchmark": benchmark}
    mu, tau2 = estimate_prior(stats)
    scores = []
    for row in stats.itertuples(index=False):
        score, reliability = posterior_score(
            row.mean, row.sampling_variance, mu, tau2
        )
        scores.append((score, reliability))
    stats[["score", "reliability"]] = scores
    return stats, {"prior_mean": mu, "prior_variance": tau2,
                   "benchmark": benchmark}


def fixed_split(markets: pd.DataFrame, positions: pd.DataFrame,
                split: float) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create a chronological market split and enforce wallet-specific PIT."""
    m = markets.copy()
    m["resolution_ts"] = pd.to_numeric(m["resolution_ts"], errors="coerce")
    m["outcome_available_ts"] = pd.to_numeric(
        m.get("closed_ts", pd.Series(np.nan, index=m.index)), errors="coerce"
    ).fillna(m["resolution_ts"])
    m = m.dropna(subset=["resolution_ts"])
    cutoff = float(m["resolution_ts"].quantile(split))
    training_ids = set(m.loc[m["resolution_ts"].le(cutoff), "condition_id"])
    evaluation_ids = set(m.loc[m["resolution_ts"].gt(cutoff), "condition_id"])
    eligible = corrected_eligible_positions(m, positions)
    eligible["event_slug"] = eligible["event_slug"].fillna(
        eligible["condition_id"].astype(str)
    )
    availability = m.set_index("condition_id")["outcome_available_ts"]
    eligible["outcome_available_ts"] = eligible["condition_id"].map(availability)
    training = eligible[eligible["condition_id"].isin(training_ids)].copy()
    evaluation = eligible[eligible["condition_id"].isin(evaluation_ids)].copy()
    latest = training.groupby("wallet")["outcome_available_ts"].max()
    evaluation["latest_training_available_ts"] = evaluation["wallet"].map(latest)
    evaluation["entry_ts"] = pd.to_numeric(evaluation["entry_ts"], errors="coerce")
    evaluation = evaluation[
        evaluation["latest_training_available_ts"].notna()
        & evaluation["entry_ts"].gt(evaluation["latest_training_available_ts"])
    ].copy()
    return training, evaluation, m


def add_entry_price_adjustment(training: pd.DataFrame,
                               evaluation: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    train = training.dropna(subset=["entry_price", "gross_roi"]).copy()
    benchmark = fit_entry_price_style(train)
    train = style_residual(train, benchmark).rename(columns={"style_roi": "adjusted_roi"})
    test = evaluation.dropna(subset=["entry_price"]).copy()
    # Apply training-only cutpoints and bucket means to evaluation rows.
    cutpoints = benchmark["cutpoints"]
    bucket = np.searchsorted(cutpoints, test["entry_price"].to_numpy(float), side="right")
    expected = np.full(len(test), benchmark["grand_mean"], dtype=float)
    for b, value in benchmark["bucket_means"].items():
        expected[bucket == b] = value
    test["adjusted_roi"] = test["gross_roi"].to_numpy(float) - expected
    return train, test, benchmark


def wallet_targets(evaluation: pd.DataFrame, min_markets: int = 3) -> pd.DataFrame:
    d = evaluation.dropna(subset=["gross_pnl", "gross_capital"]).copy()
    d = d[d["gross_capital"].gt(0)]
    targets = d.groupby("wallet").agg(
        future_pnl=("gross_pnl", "sum"),
        future_capital=("gross_capital", "sum"),
        n_future_markets=("condition_id", "nunique"),
        n_future_rows=("condition_id", "size"),
        events=("event_slug", "nunique"),
    ).assign(
        future_roi=lambda x: x["future_pnl"] / x["future_capital"]
    )
    return targets[targets["n_future_markets"].ge(min_markets)]


def align_scores_targets(scores: pd.DataFrame, targets: pd.DataFrame,
                         score_col: str = "score") -> pd.DataFrame:
    if scores["wallet"].duplicated().any():
        raise ValueError("fixed comparison requires one score per wallet")
    return (scores.set_index("wallet")[[score_col]]
            .join(targets, how="inner").dropna(subset=[score_col, "future_roi"]))


def common_sample(score_map: dict[str, pd.DataFrame],
                  targets: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], list[str]]:
    common = set(targets.index)
    for scores in score_map.values():
        common &= set(scores.loc[np.isfinite(scores["score"]), "wallet"])
    wallets = sorted(common)
    return {
        name: scores[scores["wallet"].isin(wallets)].set_index("wallet").loc[wallets]
        for name, scores in score_map.items()
    }, wallets


def high_low_roi(scores: np.ndarray, outcomes: np.ndarray) -> float:
    valid = np.isfinite(scores) & np.isfinite(outcomes)
    scores, outcomes = scores[valid], outcomes[valid]
    if len(scores) < 3 or np.unique(scores).size < 3:
        return float("nan")
    labels = pd.qcut(pd.Series(scores).rank(method="first"), 3,
                     labels=["low", "mid", "high"])
    return float(outcomes[np.asarray(labels == "high")].mean()
                 - outcomes[np.asarray(labels == "low")].mean())


def paired_event_bootstrap(
    evaluation: pd.DataFrame,
    score_map: dict[str, pd.DataFrame],
    n_boot: int = N_BOOTSTRAPS,
    seed: int = SEED,
) -> tuple[dict[str, tuple[float, float]], dict[tuple[str, str], tuple[float, float]]]:
    """Use shared event draws for estimator CIs and paired rho differences."""
    events = evaluation["event_slug"].dropna().astype(str).unique()
    if not len(events):
        return {}, {}
    rng = np.random.default_rng(seed)
    wallets = sorted(set.intersection(*[
        set(score_map[name].index) for name in score_map
    ]))
    draws = {name: [] for name in score_map}
    pairs = {(a, b): [] for a in score_map for b in score_map if a < b}
    for rep in range(n_boot):
        chosen = rng.choice(events, size=len(events), replace=True)
        sampled = resample_event_rows(evaluation, chosen)
        target = wallet_targets(sampled, min_markets=1)
        for name, scores in score_map.items():
            idx = [w for w in wallets if w in target.index]
            rho, _ = spearman(scores.loc[idx, "score"], target.loc[idx, "future_roi"])
            gap = high_low_roi(scores.loc[idx, "score"].to_numpy(float),
                               target.loc[idx, "future_roi"].to_numpy(float))
            draws[name].append((rho, gap))
        for a, b in pairs:
            ra = draws[a][-1][0]
            rb = draws[b][-1][0]
            if np.isfinite(ra) and np.isfinite(rb):
                pairs[(a, b)].append(ra - rb)
    ci = {}
    for name, vals in draws.items():
        arr = np.asarray(vals, dtype=float)
        ci[name] = (
            tuple(np.nanquantile(arr[:, 0], [.025, .975]))
            + tuple(np.nanquantile(arr[:, 1], [.025, .975]))
        )
    pair_ci = {
        pair: tuple(np.quantile(np.asarray(vals), [.025, .975]))
        for pair, vals in pairs.items() if vals
    }
    return ci, pair_ci


def permutation_pvalues(scores: np.ndarray, outcomes: np.ndarray,
                        assignments: np.ndarray) -> tuple[float, float, float]:
    observed, _ = spearman(scores, outcomes)
    if not np.isfinite(observed):
        return np.nan, np.nan, np.nan
    draws = np.array([spearman(scores[p], outcomes)[0] for p in assignments])
    draws = draws[np.isfinite(draws)]
    if not len(draws):
        return np.nan, np.nan, np.nan
    return (
        float((1 + np.sum(draws >= observed)) / (len(draws) + 1)),
        float((1 + np.sum(draws <= observed)) / (len(draws) + 1)),
        float((1 + np.sum(np.abs(draws) >= abs(observed))) / (len(draws) + 1)),
    )


def variance_diagnostics(training: pd.DataFrame, stats: pd.DataFrame,
                         prior: dict, estimator: str, sample: str,
                         split_name: str) -> dict:
    if stats.empty:
        return {"sample": sample, "split": split_name, "estimator": estimator,
                "wallets": 0, "markets": 0, "prior_variance": 0.0}
    mean_var = float(stats["mean"].var(ddof=1)) if len(stats) > 1 else 0.0
    sampling = stats["sampling_variance"].dropna()
    score = stats["score"].dropna()
    sampling_contrib = sampling.clip(lower=0).sort_values(ascending=False)
    between_contrib = (stats["mean"] - stats["mean"].mean()).pow(2).sort_values(
        ascending=False
    )
    roi_col = "model_roi" if "model_roi" in training else "gross_roi"
    market_contrib = training.dropna(subset=[roi_col]).copy()
    market_contrib["_wallet_mean"] = market_contrib["wallet"].map(
        stats.set_index("wallet")["mean"]
    )
    market_contrib["_resid_ss"] = (
        pd.to_numeric(market_contrib[roi_col], errors="coerce")
        - market_contrib["_wallet_mean"]
    ) ** 2
    by_market = market_contrib.groupby("condition_id")["_resid_ss"].sum().sort_values(
        ascending=False
    )
    def top_share(values: pd.Series, fraction: float) -> float:
        total = float(values.sum())
        n = max(1, int(np.ceil(len(values) * fraction)))
        return float(values.head(n).sum() / total) if total > 0 else np.nan

    return {
        "sample": sample, "split": split_name, "estimator": estimator,
        "wallets": int(len(stats)),
        "markets": int(training["condition_id"].nunique()),
        "observations": int(len(training)),
        "events": int(training["event_slug"].nunique()),
        "history_median": float(stats["n_markets"].median()),
        "history_p95": float(stats["n_markets"].quantile(.95)),
        "observed_between_wallet_variance": mean_var,
        "mean_sampling_variance": float(sampling.mean()) if len(sampling) else np.nan,
        "prior_mean": prior["prior_mean"],
        "prior_variance": prior["prior_variance"],
        "reliability_mean": float(stats["reliability"].mean()),
        "reliability_median": float(stats["reliability"].median()),
        "reliability_p95": float(stats["reliability"].quantile(.95)),
        "reliability_max": float(stats["reliability"].max()),
        "distinct_scores": int(score.nunique()),
        "score_tie_proportion": (
            1 - score.nunique() / len(score) if len(score) else np.nan
        ),
        "sampling_variance_top_10pct_wallet_share": top_share(sampling_contrib, .1),
        "sampling_variance_wallet_hhi": (
            float(np.square(sampling_contrib / sampling_contrib.sum()).sum())
            if sampling_contrib.sum() > 0 else np.nan
        ),
        "between_wallet_variance_top_10pct_wallet_share": top_share(
            between_contrib, .1
        ),
        "within_wallet_market_residual_top_1pct_share": top_share(by_market, .01),
        "within_wallet_market_residual_top_5pct_share": top_share(by_market, .05),
    }


def event_aggregated_training(training: pd.DataFrame) -> pd.DataFrame:
    event = training.groupby(["wallet", "event_slug"], as_index=False).agg(
        gross_pnl=("gross_pnl", "sum"),
        gross_capital=("gross_capital", "sum"),
        n_contracts=("condition_id", "nunique"),
    )
    event["condition_id"] = event["event_slug"].astype(str)
    event["gross_roi"] = event["gross_pnl"] / event["gross_capital"]
    event["entry_price"] = np.nan
    return event[event["gross_capital"].gt(0)].copy()


def entry_price_bucket_diagnostics(training: pd.DataFrame, sample: str) -> list[dict]:
    d = training.dropna(subset=["entry_price", "gross_roi"]).copy()
    benchmark = fit_entry_price_style(d)
    cuts = benchmark["cutpoints"]
    bucket = np.searchsorted(cuts, d["entry_price"].to_numpy(float), side="right")
    d["bucket"] = bucket
    rows = []
    for b, group in d.groupby("bucket"):
        rows.append({
            "sample": sample, "split": "fixed", "estimator": "entry_price_bucket",
            "bucket": int(b),
            "lower_boundary": float(cuts[b-1]) if b > 0 else 0.0,
            "upper_boundary": float(cuts[b]) if b < len(cuts) else 1.0,
            "observations": len(group), "wallets": group["wallet"].nunique(),
            "mean_return": float(group["gross_roi"].mean()),
            "sd_return": float(group["gross_roi"].std()),
            "benchmark_mean": benchmark["bucket_means"].get(int(b), np.nan),
        })
    return rows


def adjusted_variance_sensitivity(training: pd.DataFrame) -> list[dict]:
    rows = []
    for label, fraction in (("all", 0.0), ("top_0.5pct", .005),
                            ("top_0.1pct", .001)):
        base = training.dropna(subset=["gross_roi", "entry_price"]).copy()
        style = fit_entry_price_style(base)
        adjusted = style_residual(base, style)
        residual = adjusted["style_roi"].to_numpy(float)
        if fraction:
            n_remove = max(1, int(np.ceil(len(adjusted) * fraction)))
            order = adjusted["style_roi"].rank(method="first", ascending=False)
            retained = adjusted[order.gt(n_remove)].copy()
        else:
            retained = adjusted.copy()
        stats, prior = build_training_scores(
            retained, adjusted=False, roi_col="style_roi"
        )
        rows.append({
            "treatment": label, "observations": len(retained),
            "wallets": len(stats),
            "observed_between_wallet_variance": (
                float(stats["mean"].var(ddof=1)) if len(stats) > 1 else np.nan
            ),
            "mean_sampling_variance": (
                float(stats["sampling_variance"].mean()) if len(stats) else np.nan
            ),
            "prior_mean": prior["prior_mean"],
            "prior_variance": prior["prior_variance"],
        })
    full = rows[0]
    for row in rows:
        for field in ("observed_between_wallet_variance",
                      "mean_sampling_variance", "prior_variance"):
            base, value = full.get(field, np.nan), row.get(field, np.nan)
            row[f"{field}_change_vs_full"] = value - base
            row[f"{field}_pct_change_vs_full"] = (
                100 * (value - base) / abs(base)
                if np.isfinite(base) and base != 0 and np.isfinite(value) else np.nan
            )
    return rows


def training_binary_performance(executions: pd.DataFrame,
                                markets: pd.DataFrame) -> pd.DataFrame:
    """Aggregate opening exposure markouts once per wallet-market."""
    d = executions.copy()
    d["opening_quantity"] = pd.to_numeric(d["opening_quantity"], errors="coerce")
    d["p0"] = pd.to_numeric(d["p0"], errors="coerce")
    d["exposure_after"] = pd.to_numeric(d["exposure_after"], errors="coerce")
    d = d[d["opening_quantity"].gt(0)].copy()
    d["direction"] = np.sign(d["exposure_after"])
    if "outcome0" in markets:
        outcome = pd.to_numeric(markets["outcome0"], errors="coerce")
    elif "winning_index" in markets:
        outcome = pd.to_numeric(markets["winning_index"], errors="coerce").eq(0).astype(float)
    else:
        raise ValueError("market outcomes require outcome0 or winning_index")
    outcomes = pd.Series(outcome.to_numpy(), index=markets["condition_id"])
    d["outcome0"] = d["condition_id"].map(outcomes)
    d = d.dropna(subset=["outcome0", "p0"])
    d["predictive_performance"] = d["direction"] * (
        pd.to_numeric(d["outcome0"], errors="coerce") - d["p0"]
    )
    d["weighted_alpha"] = d["opening_quantity"] * d["predictive_performance"]
    return d.groupby(["wallet", "condition_id"], as_index=False).agg(
        alpha_numerator=("weighted_alpha", "sum"),
        opening_quantity=("opening_quantity", "sum"),
    ).assign(
        predictive_performance=lambda x: x["alpha_numerator"] / x["opening_quantity"]
    )


def predictive_wallet_targets(rows: pd.DataFrame,
                              min_markets: int = 3) -> pd.DataFrame:
    targets = rows.groupby("wallet").agg(
        predictive_performance=("predictive_performance", "mean"),
        n_predictive_markets=("condition_id", "nunique"),
    )
    return targets[targets["n_predictive_markets"].ge(min_markets)]


def predictive_eb(training: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    d = training.copy()
    d["gross_roi"] = d["predictive_performance"]
    return build_training_scores(d, roi_col="gross_roi")


def score_binary_predictive(
    sample: str,
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
    evaluation_positions: pd.DataFrame,
    economic_scores: dict[str, pd.DataFrame],
) -> tuple[list[dict], list[dict]]:
    scores, _ = predictive_eb(training)
    economic_scores = economic_scores.copy()
    economic_scores["Opening-exposure predictive EB"] = scores[["wallet", "score"]]
    predictive_target = predictive_wallet_targets(evaluation)
    economic_target = wallet_targets(evaluation_positions)
    rows, coverage = [], []
    rng = np.random.default_rng(SEED + 900 + sum(ord(ch) for ch in sample))
    for estimator, score_frame in economic_scores.items():
        score_series = score_frame.set_index("wallet")["score"]
        score_has_rank = score_series.nunique() > 1
        for target_name, target, eval_rows, target_col in (
            ("future_predictive_performance", predictive_target,
             evaluation, "predictive_performance"),
            ("future_economic_gross_roi", economic_target,
             evaluation_positions, "future_roi"),
        ):
            eligible = sorted(set(score_series.index) & set(target.index))
            x = score_series.loc[eligible].to_numpy(float)
            y = target.loc[eligible, target_col].to_numpy(float)
            rho, n = spearman(x, y)
            assignments = np.array([rng.permutation(n) for _ in range(N_PERMUTATIONS)])
            upper, lower, two = permutation_pvalues(x, y, assignments)
            events = eval_rows["event_slug"].dropna().astype(str).unique()
            rho_draws, gap_draws = [], []
            for _ in range(N_BOOTSTRAPS):
                chosen = rng.choice(events, size=len(events), replace=True)
                sampled = resample_event_rows(eval_rows, chosen)
                if target_col == "future_roi":
                    boot_target = wallet_targets(sampled, min_markets=1)
                else:
                    boot_target = predictive_wallet_targets(sampled, min_markets=1)
                keep = [w for w in eligible if w in boot_target.index]
                r, _ = spearman(
                    score_series.loc[keep], boot_target.loc[keep, target_col]
                )
                if np.isfinite(r):
                    rho_draws.append(r)
                gap = high_low_roi(
                    score_series.loc[keep].to_numpy(float),
                    boot_target.loc[keep, target_col].to_numpy(float),
                )
                if np.isfinite(gap):
                    gap_draws.append(gap)
            rows.append({
                "sample": sample, "fixed_rolling": "fixed",
                "estimator": estimator, "target": target_name, "wallets": n,
                "coverage": n / max(1, target.index.nunique()),
                "oos_rho": rho,
                "rho_ci_low": float(np.quantile(rho_draws, .025)) if rho_draws else np.nan,
                "rho_ci_high": float(np.quantile(rho_draws, .975)) if rho_draws else np.nan,
                "upper_tail_p": upper, "lower_tail_p": lower, "two_sided_p": two,
                "high_low_roi_gap": high_low_roi(x, y),
                "high_low_gap_ci_low": float(np.quantile(gap_draws, .025)) if gap_draws else np.nan,
                "high_low_gap_ci_high": float(np.quantile(gap_draws, .975)) if gap_draws else np.nan,
                "markets": int(eval_rows["condition_id"].nunique()),
                "events": int(eval_rows["event_slug"].nunique()),
                "score_coverage": n,
                "estimability": (
                    "exploratory bounded predictive measure"
                    if estimator == "Opening-exposure predictive EB" and score_has_rank
                    else "estimable" if score_has_rank
                    else "non-estimable: zero prior variance / constant scores"
                ),
            })
            coverage.append({
                "sample": sample, "split": "fixed", "estimator": estimator,
                "target": target_name, "eligible_target_wallets": int(target.index.nunique()),
                "scored_wallets": int(score_series.index.intersection(target.index).nunique()),
                "coverage": len(eligible) / max(1, target.index.nunique()),
                "distinct_scores": int(score_series.loc[
                    score_series.index.intersection(target.index)
                ].nunique()),
                "estimability": (
                    "estimable" if score_has_rank else
                    "non-estimable: zero prior variance / constant scores"
                ),
            })
    return rows, coverage


def binary_observation_rows(executions: pd.DataFrame, markets: pd.DataFrame,
                           positions: pd.DataFrame) -> pd.DataFrame:
    if executions.empty or positions.empty:
        return pd.DataFrame()
    alpha = training_binary_performance(executions, markets)
    keys = positions[[
        "wallet", "condition_id", "gross_pnl", "gross_capital", "event_slug"
    ]].drop_duplicates(["wallet", "condition_id"])
    return alpha.merge(
        keys, on=["wallet", "condition_id"], how="inner", validate="one_to_one"
    )


def run_fixed(sample: str, markets: pd.DataFrame, positions: pd.DataFrame,
              split: float
              ) -> tuple[list[dict], list[dict], list[dict], pd.DataFrame,
                         dict[str, pd.DataFrame]]:
    training, evaluation, markets = fixed_split(markets, positions, split)
    if evaluation.empty or training.empty:
        return [], [], [], evaluation, {}
    train_adjusted, eval_adjusted, _ = add_entry_price_adjustment(training, evaluation)
    spec_inputs = {
        "Historical mean ROI": (training, False, None, False),
        "Original ROI t-statistic": (training, False, None, False),
        "Gross ROI empirical Bayes": (training, False, None, False),
        "Winsorized EB 1/99": (training, False, (.01, .99), False),
        "Winsorized EB 0.5/99.5": (training, False, (.005, .995), False),
        "Capital-weighted ROI EB": (training, False, None, True),
        "Entry-price-adjusted EB": (train_adjusted, True, None, False),
        "Adjusted EB winsorized 1/99": (train_adjusted, True, (.01, .99), False),
        "Adjusted EB winsorized 0.5/99.5": (train_adjusted, True, (.005, .995), False),
    }
    score_map: dict[str, pd.DataFrame] = {}
    diagnostic_rows = []
    for estimator, (fit_data, adjusted, winsor, capital_weighted) in spec_inputs.items():
        stats, prior = build_training_scores(
            fit_data, adjusted=adjusted, winsor=winsor,
            capital_weighted=capital_weighted,
        )
        if estimator == "Original ROI t-statistic":
            tstats = []
            for wallet, group in training.groupby("wallet"):
                eligible = group.drop_duplicates("condition_id")
                if eligible["condition_id"].nunique() >= MIN_HISTORY:
                    tstats.append((wallet, original_roi_tstat(eligible["gross_roi"])))
            scores = pd.DataFrame(tstats, columns=["wallet", "score"]).dropna()
            # Keep t-stat scores strictly on the identical corrected training sample.
            scores = scores[scores["wallet"].isin(stats["wallet"])]
        elif estimator == "Historical mean ROI":
            scores = stats[["wallet", "mean"]].rename(columns={"mean": "score"})
        else:
            scores = stats[["wallet", "score"]].copy()
        score_map[estimator] = scores
        diagnostic_training = transformed_training_rows(
            fit_data, adjusted=adjusted, winsor=winsor
        )
        diagnostic_rows.append(variance_diagnostics(
            diagnostic_training, stats, prior, estimator, sample, "fixed",
        ))

    targets = wallet_targets(evaluation)
    # The collapsed adjusted specification is reported separately and omitted from common sample.
    comparison_names = [
        name for name in score_map if score_map[name]["score"].nunique() > 1
    ]
    common_scores, common_wallets = common_sample(
        {name: score_map[name] for name in comparison_names}, targets
    )
    # Shared random assignments for common-sample estimator permutations.
    rng = np.random.default_rng(SEED + sum(ord(ch) for ch in sample))
    assignments = np.array([rng.permutation(len(common_wallets))
                            for _ in range(N_PERMUTATIONS)])
    bootstrap_cis, pair_cis = paired_event_bootstrap(
        evaluation, common_scores, N_BOOTSTRAPS,
        SEED + sum(ord(ch) for ch in sample),
    )
    comparison_rows = []
    for estimator, scores in common_scores.items():
        y = targets.loc[common_wallets, "future_roi"].to_numpy(float)
        x = scores["score"].to_numpy(float)
        rho, n = spearman(x, y)
        upper, lower, two = permutation_pvalues(x, y, assignments)
        ci = bootstrap_cis.get(estimator, (np.nan,) * 4)
        comparison_rows.append({
            "sample": sample, "fixed_rolling": "fixed", "estimator": estimator,
            "wallets": n, "coverage": n / max(1, targets.index.nunique()),
            "oos_rho": rho, "rho_ci_low": ci[0], "rho_ci_high": ci[1],
            "upper_tail_p": upper, "lower_tail_p": lower,
            "two_sided_p": two, "high_low_roi_gap": high_low_roi(x, y),
            "high_low_gap_ci_low": ci[2], "high_low_gap_ci_high": ci[3],
            "markets": int(evaluation["condition_id"].nunique()),
            "events": int(evaluation["event_slug"].nunique()),
            "score_coverage": n, "rank_corr_gross_eb": np.nan,
            "top_decile_overlap_gross_eb": np.nan,
            "estimability": "estimable",
        })
    gross = common_scores.get("Gross ROI empirical Bayes")
    if gross is not None and len(gross):
        gross_rank = gross["score"].rank(method="average")
        gross_top = set(gross_rank[gross_rank >= gross_rank.quantile(.9)].index)
        for row in comparison_rows:
            estimator = row["estimator"]
            if estimator not in common_scores:
                continue
            scores = common_scores[estimator]
            row["rank_corr_gross_eb"] = spearman(
                scores["score"], gross["score"]
            )[0]
            ranks = scores["score"].rank(method="average")
            top = set(ranks[ranks >= ranks.quantile(.9)].index)
            union = top | gross_top
            row["top_decile_overlap_gross_eb"] = (
                len(top & gross_top) / len(union) if union else np.nan
            )
    # Coverage is also reported outside the common sample.
    coverage_rows = []
    for estimator, scores in score_map.items():
        nscore = int(scores["score"].replace([np.inf, -np.inf], np.nan).dropna().nunique())
        wallet_count = int(scores["wallet"].nunique())
        coverage_row = {
            "sample": sample, "split": "fixed", "estimator": estimator,
            "eligible_target_wallets": int(targets.index.nunique()),
            "all_training_score_wallets": wallet_count,
            "scored_wallets": len(set(scores["wallet"]) & set(targets.index)),
            "coverage": len(set(scores["wallet"]) & set(targets.index))
            / max(1, targets.index.nunique()),
            "distinct_scores": int(scores.loc[
                scores["wallet"].isin(targets.index), "score"
            ].nunique()),
            "estimability": ("non-estimable: constant scores" if nscore < 2 else "estimable"),
        }
        if estimator == "Original ROI t-statistic":
            eligible_n, undefined = 0, 0
            for _, group in training.groupby("wallet"):
                group = group.drop_duplicates("condition_id")
                if group["condition_id"].nunique() >= MIN_HISTORY:
                    eligible_n += 1
                    if not np.isfinite(original_roi_tstat(group["gross_roi"])):
                        undefined += 1
            coverage_row["historical_wallets_meeting_minimum"] = eligible_n
            coverage_row["undefined_or_near_zero_variance_scores"] = undefined
        coverage_rows.append(coverage_row)
    for estimator, scores in score_map.items():
        if scores["score"].nunique() < 2:
            scored_target_n = len(set(scores["wallet"]) & set(targets.index))
            comparison_rows.append({
                "sample": sample, "fixed_rolling": "fixed",
                "estimator": estimator, "wallets": scored_target_n,
                "coverage": scored_target_n / max(1, targets.index.nunique()),
                "score_coverage": scored_target_n, "oos_rho": np.nan,
                "estimability": (
                    "non-estimable: zero prior variance / no rank variation"
                    if estimator.startswith("Entry-price") or estimator.startswith("Adjusted EB")
                    else "non-estimable: constant scores"
                ),
            })
    matched_rows = []
    observed_rhos = {
        name: spearman(
            scores["score"],
            targets.loc[scores.index, "future_roi"],
        )[0]
        for name, scores in common_scores.items()
    }
    requested_pairs = [
        ("Gross ROI empirical Bayes", "Original ROI t-statistic"),
        ("Gross ROI empirical Bayes", "Historical mean ROI"),
        ("Winsorized EB 1/99", "Gross ROI empirical Bayes"),
        ("Winsorized EB 0.5/99.5", "Gross ROI empirical Bayes"),
        ("Capital-weighted ROI EB", "Gross ROI empirical Bayes"),
        ("Entry-price-adjusted EB", "Gross ROI empirical Bayes"),
        ("Adjusted EB winsorized 1/99", "Gross ROI empirical Bayes"),
        ("Adjusted EB winsorized 0.5/99.5", "Gross ROI empirical Bayes"),
    ]
    for a, b in requested_pairs:
        key = (a, b) if a < b else (b, a)
        if key not in pair_cis:
            continue
        low, high = pair_cis[key]
        if key != (a, b):
            low, high = -high, -low
        matched_rows.append({
            "sample": sample, "split": "fixed",
            "estimator_a": a, "estimator_b": b,
            "rho_a": observed_rhos[a], "rho_b": observed_rhos[b],
            "rho_difference_a_minus_b": observed_rhos[a] - observed_rhos[b],
            "rho_difference_a_minus_b_ci_low": low,
            "rho_difference_a_minus_b_ci_high": high,
            "matched_wallets": len(common_wallets),
            "interpretation": "paired event-block percentile CI; shared draws",
        })
    # Match pair names required by the requested primary contrasts.
    # Event-aware alternative requires >=3 independent events per wallet.
    event_rows = event_aggregated_training(training)
    if not event_rows.empty:
        event_stats, event_prior = build_training_scores(
            event_rows, min_markets=3
        )
        diagnostic_rows.append(variance_diagnostics(
            event_rows, event_stats, event_prior,
            "Gross ROI EB event-aware (>=3 events)", sample, "fixed",
        ))
    diagnostic_rows.extend(entry_price_bucket_diagnostics(training, sample))
    for sensitivity in adjusted_variance_sensitivity(training):
        diagnostic_rows.append({
            "sample": sample, "split": "fixed",
            "estimator": "adjusted_tail_sensitivity", **sensitivity,
        })
    return (
        comparison_rows, matched_rows + diagnostic_rows, coverage_rows,
        evaluation, score_map,
    )


def add_token_entry_details(audit: pd.DataFrame,
                           executions: pd.DataFrame) -> pd.DataFrame:
    if audit.empty or executions.empty:
        return audit
    wanted = audit[["wallet", "condition_id"]].drop_duplicates()
    e = executions.merge(
        wanted, on=["wallet", "condition_id"], how="inner", validate="many_to_one"
    )
    buys = e[e["side"].astype(str).str.upper().eq("BUY")].copy()
    buys["size"] = pd.to_numeric(buys["size"], errors="coerce")
    buys["price"] = pd.to_numeric(buys["price"], errors="coerce")
    buys["buy_cost"] = buys["size"] * buys["price"]
    token = buys.groupby(
        ["wallet", "condition_id", "outcome_index"], as_index=False
    ).agg(
        gross_buy_shares=("size", "sum"),
        gross_buy_cost=("buy_cost", "sum"),
    )
    token["gross_buy_vwap"] = token["gross_buy_cost"] / token["gross_buy_shares"]
    wide = token.pivot(
        index=["wallet", "condition_id"],
        columns="outcome_index",
        values=["gross_buy_shares", "gross_buy_vwap"],
    )
    wide.columns = [
        f"token{int(outcome)}_{measure}"
        for measure, outcome in wide.columns
    ]
    wide = wide.reset_index()
    result = audit.merge(
        wide, on=["wallet", "condition_id"], how="left", validate="one_to_one"
    )
    if {"token0_gross_buy_vwap", "token1_gross_buy_vwap"}.issubset(result.columns):
        result["complete_set_buy_cost_per_share"] = (
            result["token0_gross_buy_vwap"] + result["token1_gross_buy_vwap"]
        )
    if {"terminal_inventory_outcome0", "terminal_inventory_outcome1"}.issubset(result.columns):
        result["terminal_complete_set_shares"] = result[
            ["terminal_inventory_outcome0", "terminal_inventory_outcome1"]
        ].min(axis=1)
    return result


def extreme_audit(training: pd.DataFrame, markets: pd.DataFrame,
                  sample: str, executions: pd.DataFrame | None = None
                  ) -> tuple[pd.DataFrame, list[dict]]:
    d = training.dropna(subset=["gross_roi", "entry_price"]).copy()
    style = fit_entry_price_style(d)
    d = style_residual(d, style).rename(columns={"style_roi": "adjusted_roi"})
    d = d.merge(markets[[
        "condition_id", "slug", "question", "category", "topic", "volume_gamma",
        "liquidity_gamma", "scheduled", "neg_risk", "version",
    ]],
                on="condition_id", how="left", validate="many_to_one")
    d["sample"] = sample
    d["position_complete"] = d["complete"]
    d["gross_pnl"] = pd.to_numeric(d["gross_pnl"], errors="coerce")
    d["gross_capital"] = pd.to_numeric(d["gross_capital"], errors="coerce")
    audit = pd.concat([
        d.nlargest(25, "adjusted_roi"),
        d.nlargest(25, "gross_roi"),
        d.nsmallest(10, "gross_roi"),
        d.nsmallest(10, "adjusted_roi"),
    ]).drop_duplicates(["wallet", "condition_id"])
    columns = [
        "sample", "wallet", "condition_id", "event_slug", "slug", "question",
        "category", "topic", "gross_roi", "adjusted_roi", "entry_price",
        "direction", "outcome0", "winning_index", "gross_capital",
        "gross_pnl", "position_complete", "accounting_complete",
        "terminal_inventory_outcome0", "terminal_inventory_outcome1",
        "accounting_coverage", "incomplete_path", "incomplete_terminal",
        "n_fills", "n_exec", "volume_gamma",
        "liquidity_gamma", "scheduled", "neg_risk", "version", "resolution_ts",
    ]
    audit = audit[[c for c in columns if c in audit]].sort_values(
        "adjusted_roi", ascending=False
    )
    if executions is not None:
        audit = add_token_entry_details(audit, executions)
    q = d["adjusted_roi"].quantile([.95, .99, .995])
    diagnostics = []
    for treatment, fraction in (("all", 0.0), ("exclude_top_0.5pct", .005),
                                ("exclude_top_0.1pct", .001)):
        if fraction:
            n_remove = max(1, int(np.ceil(len(d) * fraction)))
            order = d["adjusted_roi"].rank(method="first", ascending=False)
            trimmed = d[order.gt(n_remove)].copy()
        else:
            trimmed = d.copy()
        base_train, prior = build_training_scores(
            trimmed, roi_col="adjusted_roi"
        )
        diagnostics.append({
            "sample": sample, "split": "fixed",
            "estimator": "extreme_return_distribution", "treatment": treatment,
            "observations": len(trimmed), "wallets": len(base_train),
            "adjusted_roi_q95": float(q.loc[.95]),
            "adjusted_roi_q99": float(q.loc[.99]),
            "adjusted_roi_q995": float(q.loc[.995]),
            "adjusted_roi_max": float(d["adjusted_roi"].max()),
            "adjusted_roi_retained_max": float(trimmed["adjusted_roi"].max()),
            "gross_roi_q95": float(d["gross_roi"].quantile(.95)),
            "gross_roi_q99": float(d["gross_roi"].quantile(.99)),
            "gross_roi_q995": float(d["gross_roi"].quantile(.995)),
            "between_wallet_variance": (
                float(base_train["mean"].var(ddof=1)) if len(base_train)>1 else np.nan
            ),
            "mean_sampling_variance": (
                float(base_train["sampling_variance"].mean()) if len(base_train) else np.nan
            ),
            "prior_variance": prior["prior_variance"],
            "wallets_with_extreme_obs": int(
                d.loc[d["adjusted_roi"] >= d["adjusted_roi"].quantile(.995),
                      "wallet"].nunique()
            ),
            "markets_with_extreme_obs": int(
                d.loc[d["adjusted_roi"] >= d["adjusted_roi"].quantile(.995),
                      "condition_id"].nunique()
            ),
        })
    return audit, diagnostics


def pre_period_extreme_audit() -> tuple[pd.DataFrame, list[dict]]:
    market_path = ROOT / "data" / "interim" / "markets_pre.csv"
    position_path = ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "pre" / "positions.csv.gz"
    markets = pd.read_csv(market_path)
    positions = pd.read_csv(position_path)
    d = corrected_eligible_positions(markets, positions)
    availability = markets.copy()
    availability["outcome_available_ts"] = pd.to_numeric(
        availability.get("closed_ts", pd.Series(np.nan, index=availability.index)),
        errors="coerce",
    ).fillna(pd.to_numeric(availability["resolution_ts"], errors="coerce"))
    d["outcome_available_ts"] = d["condition_id"].map(
        availability.set_index("condition_id")["outcome_available_ts"]
    )
    d = d.dropna(subset=["outcome_available_ts", "gross_roi", "entry_price"])
    d = style_residual(d, fit_entry_price_style(d)).rename(
        columns={"style_roi": "adjusted_roi"}
    )
    d["sample"] = "Pre (Phase 1E collapse replication)"
    d["position_complete"] = d["complete"]
    d = d.merge(
        markets[[
            "condition_id", "slug", "question", "category", "topic",
            "volume_gamma", "liquidity_gamma", "scheduled", "neg_risk",
            "version",
        ]],
        on="condition_id", how="left", validate="many_to_one",
    )
    extremes = pd.concat([
        d.nlargest(25, "adjusted_roi"),
        d.nlargest(25, "gross_roi"),
        d.nsmallest(10, "gross_roi"),
        d.nsmallest(10, "adjusted_roi"),
    ]).drop_duplicates(["wallet", "condition_id"])
    cols = [
        "sample", "wallet", "condition_id", "event_slug", "slug", "question",
        "category", "topic", "gross_roi", "adjusted_roi", "entry_price",
        "direction", "outcome0", "winning_index", "gross_capital",
        "gross_pnl", "position_complete", "accounting_complete",
        "terminal_inventory_outcome0", "terminal_inventory_outcome1",
        "accounting_coverage", "incomplete_path", "incomplete_terminal",
        "n_fills", "n_exec", "volume_gamma",
        "liquidity_gamma", "scheduled", "neg_risk", "version", "resolution_ts",
    ]
    extremes = extremes[[c for c in cols if c in extremes]].sort_values(
        "adjusted_roi", ascending=False
    )
    executions = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "pre" / "executions.csv.gz",
        usecols=["wallet", "condition_id", "outcome_index", "side", "price", "size"],
        dtype={"wallet": str, "condition_id": str},
    )
    extremes = add_token_entry_details(extremes, executions)
    diagnostics = []
    for treatment, fraction in (("all", 0.0), ("exclude_top_0.5pct", .005),
                                ("exclude_top_0.1pct", .001)):
        if fraction:
            n_remove = max(1, int(np.ceil(len(d) * fraction)))
            order = d["adjusted_roi"].rank(method="first", ascending=False)
            retained = d[order.gt(n_remove)].copy()
        else:
            retained = d.copy()
        stats, prior = build_training_scores(
            retained, roi_col="adjusted_roi", min_markets=3,
        )
        diagnostics.append({
            "sample": "Pre (Phase 1E collapse replication)",
            "split": "pre_period", "estimator": "adjusted_tail_sensitivity",
            "treatment": treatment, "observations": len(retained),
            "wallets": len(stats),
            "q95": float(d["adjusted_roi"].quantile(.95)),
            "q99": float(d["adjusted_roi"].quantile(.99)),
            "q995": float(d["adjusted_roi"].quantile(.995)),
            "maximum": float(d["adjusted_roi"].max()),
            "retained_maximum": float(retained["adjusted_roi"].max()),
            "gross_roi_max": float(d["gross_roi"].max()),
            "observed_between_wallet_variance": (
                float(stats["mean"].var(ddof=1)) if len(stats) > 1 else np.nan
            ),
            "mean_sampling_variance": (
                float(stats["sampling_variance"].mean()) if len(stats) else np.nan
            ),
            "prior_mean": prior["prior_mean"],
            "prior_variance": prior["prior_variance"],
            "top_tail_wallets": int(d.loc[
                d["adjusted_roi"] >= d["adjusted_roi"].quantile(.995), "wallet"
            ].nunique()),
            "top_tail_markets": int(d.loc[
                d["adjusted_roi"] >= d["adjusted_roi"].quantile(.995), "condition_id"
            ].nunique()),
        })
    full = diagnostics[0]
    for row in diagnostics:
        for field in ("observed_between_wallet_variance",
                      "mean_sampling_variance", "prior_variance"):
            base, value = full[field], row[field]
            row[f"{field}_change_vs_full"] = value - base
            row[f"{field}_pct_change_vs_full"] = (
                100 * (value - base) / abs(base)
                if np.isfinite(base) and base != 0 and np.isfinite(value) else np.nan
            )
    return extremes, diagnostics


def rolling_comparison(sample: str, markets: pd.DataFrame,
                       positions: pd.DataFrame, score_path: Path
                       ) -> tuple[list[dict], list[dict], list[dict]]:
    """Compare rolling mean/t/EB on identical entry-aligned position targets."""
    if not score_path.exists():
        return [], [], []
    score_data = pd.read_csv(score_path, dtype={"wallet": str})
    score_data["timestamp"] = pd.to_numeric(score_data["timestamp"], errors="coerce")
    keys = ["wallet", "timestamp"]
    score_columns = ["n_markets", "raw_mean_roi", "eb_skill"]
    conflicting = score_data.groupby(keys)[score_columns].nunique(dropna=False).gt(1)
    if conflicting.any(axis=None):
        raise ValueError(f"{score_path} has conflicting duplicate wallet-time scores")
    score_data = score_data.drop_duplicates(keys, keep="last")
    d = corrected_eligible_positions(markets, positions)
    d["entry_ts"] = pd.to_numeric(d["entry_ts"], errors="coerce")
    merged = d.merge(
        score_data[["wallet", "timestamp", "n_markets", "raw_mean_roi", "eb_skill"]],
        left_on=["wallet", "entry_ts"], right_on=["wallet", "timestamp"],
        how="inner", validate="many_to_one",
    )
    merged = merged[merged["n_markets"].ge(ROLLING_MIN_HISTORY)].copy()
    avail = markets.copy()
    avail["outcome_available_ts"] = pd.to_numeric(
        avail.get("closed_ts", pd.Series(np.nan, index=avail.index)), errors="coerce"
    ).fillna(pd.to_numeric(avail["resolution_ts"], errors="coerce"))
    availability = avail.set_index("condition_id")["outcome_available_ts"]
    histories = d.copy()
    histories["outcome_available_ts"] = histories["condition_id"].map(availability)
    histories = histories.dropna(subset=["outcome_available_ts"])
    hist_map = {
        w: g.sort_values("outcome_available_ts")
        for w, g in histories.groupby("wallet", sort=False)
    }
    tstats = []
    for row in merged.itertuples():
        history = hist_map.get(row.wallet)
        if history is None:
            tstats.append(np.nan)
            continue
        h = history[history["outcome_available_ts"].lt(row.entry_ts)]
        tstats.append(
            original_roi_tstat(h["gross_roi"])
            if len(h) >= ROLLING_MIN_HISTORY else np.nan
        )
    merged["t_score"] = tstats
    merged["mean_score"] = merged["raw_mean_roi"]
    merged["eb_score"] = merged["eb_skill"]
    targets = wallet_targets(merged)
    # Average historical score by wallet, then evaluate the same future ROI target.
    scores_by_name = {
        "Historical mean ROI": merged.groupby("wallet")["mean_score"].mean().rename("score"),
        "Original ROI t-statistic": merged.groupby("wallet")["t_score"].mean().rename("score"),
        "Gross ROI empirical Bayes": merged.groupby("wallet")["eb_score"].mean().rename("score"),
    }
    targets = wallet_targets(merged)
    coverage = []
    valid_names = []
    for name, scores in scores_by_name.items():
        scores = scores.replace([np.inf, -np.inf], np.nan).dropna()
        scores_by_name[name] = scores
        coverage.append({
            "sample": sample, "split": "rolling", "estimator": name,
            "eligible_target_wallets": int(targets.index.nunique()),
            "scored_wallets": int(scores.index.intersection(targets.index).nunique()),
            "coverage": scores.index.intersection(targets.index).nunique()
            / max(1, targets.index.nunique()),
            "distinct_scores": int(scores.nunique()),
            "estimability": (
                "non-estimable: constant scores" if scores.nunique() < 2 else "estimable"
            ),
        })
        if scores.nunique() > 1:
            valid_names.append(name)
    common = set(targets.index)
    for name in valid_names:
        common &= set(scores_by_name[name].index)
    common = sorted(common)
    score_map = {
        name: scores_by_name[name].loc[common].to_frame()
        for name in valid_names
    }
    evaluation_for_boot = merged[merged["wallet"].isin(common)].copy()
    boot_ci, pair_ci = paired_event_bootstrap(
        evaluation_for_boot, score_map, N_BOOTSTRAPS,
        SEED + 100 + sum(ord(ch) for ch in sample),
    ) if len(score_map) > 1 else ({}, {})
    rng = np.random.default_rng(SEED + 100 + sum(ord(ch) for ch in sample))
    assignments = np.array([rng.permutation(len(common))
                            for _ in range(N_PERMUTATIONS)])
    rows = []
    for name, col in (("Historical mean ROI", "mean_score"),
                      ("Original ROI t-statistic", "t_score"),
                      ("Gross ROI empirical Bayes", "eb_score")):
        scores = scores_by_name[name]
        eligible = [w for w in common if w in scores.index]
        x = scores.loc[eligible].to_numpy(float)
        y = targets.loc[eligible, "future_roi"].to_numpy(float)
        rho, n = spearman(x, y)
        upper, lower, two = permutation_pvalues(x, y, assignments) if len(common) else (
            np.nan, np.nan, np.nan
        )
        ci = boot_ci.get(name, (np.nan,) * 4)
        rows.append({
            "sample": sample, "fixed_rolling": "rolling", "estimator": name,
            "wallets": n, "coverage": n / max(1, targets.index.nunique()),
            "oos_rho": rho, "rho_ci_low": ci[0], "rho_ci_high": ci[1],
            "upper_tail_p": upper, "lower_tail_p": lower,
            "two_sided_p": two, "high_low_roi_gap": high_low_roi(x, y),
            "high_low_gap_ci_low": ci[2], "high_low_gap_ci_high": ci[3],
            "markets": int(merged["condition_id"].nunique()),
            "events": int(merged["event_slug"].nunique()),
            "score_coverage": n,
            "estimability": ("estimable" if scores.nunique() > 1
                             else "non-estimable: constant scores"),
            "rank_corr_gross_eb": (
                spearman(scores.loc[common], scores_by_name[
                    "Gross ROI empirical Bayes"
                ].loc[common])[0]
                if "Gross ROI empirical Bayes" in scores_by_name and common else np.nan
            ),
        })
        if "Gross ROI empirical Bayes" in scores_by_name and common:
            row = rows[-1]
            ranked = scores.loc[common].rank(method="average")
            gross_ranked = scores_by_name["Gross ROI empirical Bayes"].loc[
                common
            ].rank(method="average")
            top = set(ranked[ranked >= ranked.quantile(.9)].index)
            gross_top = set(
                gross_ranked[gross_ranked >= gross_ranked.quantile(.9)].index
            )
            row["top_decile_overlap_gross_eb"] = (
                len(top & gross_top) / len(top | gross_top) if top | gross_top else np.nan
            )
    differences = []
    observed_rhos = {row["estimator"]: row["oos_rho"] for row in rows}
    for a, b in (
        ("Gross ROI empirical Bayes", "Original ROI t-statistic"),
        ("Gross ROI empirical Bayes", "Historical mean ROI"),
    ):
        key = (a, b) if a < b else (b, a)
        if key not in pair_ci:
            continue
        low, high = pair_ci[key]
        if key != (a, b):
            low, high = -high, -low
        differences.append({
            "sample": sample, "split": "rolling",
            "estimator_a": a, "estimator_b": b,
            "rho_a": observed_rhos.get(a), "rho_b": observed_rhos.get(b),
            "rho_difference_a_minus_b": observed_rhos.get(a, np.nan)
            - observed_rhos.get(b, np.nan),
            "rho_difference_a_minus_b_ci_low": low,
            "rho_difference_a_minus_b_ci_high": high,
            "matched_wallets": len(common),
            "interpretation": "paired event-block percentile CI; shared draws",
        })
    return rows, coverage, differences


def main() -> None:
    out = ROOT / "output" / "phase1e" / "robustness"
    out.mkdir(parents=True, exist_ok=True)
    corrected = ROOT / "data" / "processed" / "corrected" / "phase1b.v1"
    interim = ROOT / "data" / "interim"
    sample_files = [
        ("US", "us", "markets.csv", .5, "us"),
        ("Non-US", "nonus", "markets_nonus.csv", .4, "non_us"),
        ("GE", "ge", "markets_ge.csv", .5, "ge"),
    ]
    comparison, differences, diagnostics, coverage, extremes = [], [], [], [], []
    for sample, suffix, market_file, split, score_suffix in sample_files:
        markets = pd.read_csv(interim / market_file)
        if "event_slug" not in markets:
            markets["event_slug"] = markets["condition_id"].astype(str)
        positions = pd.read_csv(corrected / suffix / "positions.csv.gz")
        rows, diagnostic_rows, coverage_rows, evaluation, fixed_score_map = run_fixed(
            sample, markets, positions, split
        )
        comparison.extend(rows)
        coverage.extend(coverage_rows)
        for row in diagnostic_rows:
            if "sample" in row and "estimator" in row:
                diagnostics.append(row)
            else:
                differences.append(row)
        train, eval_positions, _ = fixed_split(markets, positions, split)
        execution_path = corrected / suffix / "executions.csv.gz"
        executions = pd.read_csv(
            execution_path,
            usecols=["condition_id", "wallet", "timestamp", "p0", "opening_quantity",
                     "exposure_after", "side", "outcome_index", "price", "size"],
            dtype={"wallet": str, "condition_id": str},
        )
        audit, extreme_diag = extreme_audit(train, markets, sample, executions)
        extremes.append(audit)
        diagnostics.extend(extreme_diag)
        training_exec = executions[
            executions["condition_id"].isin(train["condition_id"])
        ]
        evaluation_exec = executions[
            executions["condition_id"].isin(eval_positions["condition_id"])
        ]
        train_alpha = binary_observation_rows(training_exec, markets, train)
        eval_alpha = binary_observation_rows(
            evaluation_exec, markets, eval_positions
        )
        if not train_alpha.empty and not eval_alpha.empty:
            economic_scores = {
                name: fixed_score_map[name]
                for name in (
                    "Historical mean ROI", "Original ROI t-statistic",
                    "Gross ROI empirical Bayes",
                )
                if name in fixed_score_map
            }
            predictive_rows, predictive_coverage = score_binary_predictive(
                sample, train_alpha, eval_alpha, eval_positions,
                economic_scores,
            )
            comparison.extend(predictive_rows)
            coverage.extend(predictive_coverage)
        rolling_path = ROOT / "output" / "phase1c" / f"{score_suffix}_rolling_skill_point_in_time_v2.csv"
        rolling_rows, rolling_coverage, rolling_differences = rolling_comparison(
            sample, markets, positions, rolling_path
        )
        comparison.extend(rolling_rows)
        coverage.extend(rolling_coverage)
        differences.extend(rolling_differences)
    pre_audit, pre_diagnostics = pre_period_extreme_audit()
    extremes.append(pre_audit)
    diagnostics.extend(pre_diagnostics)
    pd.DataFrame(comparison).to_csv(out / "table_estimator_comparison.csv", index=False)
    pd.DataFrame(differences).to_csv(out / "table_matched_estimator_differences.csv", index=False)
    pd.DataFrame(diagnostics).to_csv(out / "table_variance_diagnostics.csv", index=False)
    pd.DataFrame(coverage).to_csv(out / "table_score_coverage.csv", index=False)
    if extremes:
        pd.concat(extremes, ignore_index=True).to_csv(
            out / "table_extreme_return_audit.csv", index=False
        )


if __name__ == "__main__":
    main()
