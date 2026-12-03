"""Phase 1E: corrected Stage 1 wallet-skill re-estimation."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from s31_dynamic_skill import (
    fit_entry_price_style,
    fixed_pre_skill,
    outcome_available_ts,
    style_residual,
    wallet_stats,
    fit_prior,
)
from markout_inference import add_markouts_versioned, finite_permutation_pvalue


ROOT = Path(__file__).resolve().parents[1]
SIMS = 1000
SEED = 20261203


def average_ranks(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="mergesort")
    ordered = values[order]
    ranks = np.empty(len(values), dtype=float)
    starts = np.r_[0, np.flatnonzero(ordered[1:] != ordered[:-1]) + 1]
    ends = np.r_[starts[1:], len(values)]
    for start, end in zip(starts, ends):
        ranks[order[start:end]] = (start + 1 + end) / 2
    return ranks


def spearman(x: pd.Series | np.ndarray, y: pd.Series | np.ndarray) -> tuple[float, int]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]
    if len(x) < 3 or np.unique(x).size < 2 or np.unique(y).size < 2:
        return float("nan"), int(len(x))
    rx, ry = average_ranks(x), average_ranks(y)
    rx -= rx.mean()
    ry -= ry.mean()
    denom = np.sqrt(np.dot(rx, rx) * np.dot(ry, ry))
    return float(np.dot(rx, ry) / denom) if denom else float("nan"), int(len(x))


def normal_one_sided_p(rho: float, n: int) -> float:
    if not np.isfinite(rho) or n < 3:
        return float("nan")
    statistic = rho * math.sqrt((n - 2) / max(1 - rho * rho, 1e-12))
    return float(0.5 * math.erfc(statistic / math.sqrt(2)))


def distribution_summary(values: np.ndarray, observed: float) -> dict:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if not len(values):
        return {
            "n": 0, "mean": np.nan, "sd": np.nan, "min": np.nan, "max": np.nan,
            "q025": np.nan, "q25": np.nan, "median": np.nan, "q75": np.nan,
            "q975": np.nan, "upper_exceedances": 0, "lower_exceedances": 0,
            "two_sided_exceedances": 0, "ties": 0, "upper_p": np.nan,
            "lower_p": np.nan, "two_sided_p": np.nan,
        }
    upper = int(np.sum(values >= observed))
    lower = int(np.sum(values <= observed))
    two_sided = int(np.sum(np.abs(values) >= abs(observed)))
    ties = int(np.sum(values == observed))
    quantiles = np.quantile(values, [0.025, 0.25, 0.5, 0.75, 0.975])
    return {
        "n": len(values),
        "mean": float(values.mean()),
        "sd": float(values.std(ddof=1)) if len(values) > 1 else 0.0,
        "min": float(values.min()),
        "max": float(values.max()),
        "q025": float(quantiles[0]),
        "q25": float(quantiles[1]),
        "median": float(quantiles[2]),
        "q75": float(quantiles[3]),
        "q975": float(quantiles[4]),
        "upper_exceedances": upper,
        "lower_exceedances": lower,
        "two_sided_exceedances": two_sided,
        "ties": ties,
        "upper_p": (upper + 1) / (len(values) + 1),
        "lower_p": (lower + 1) / (len(values) + 1),
        "two_sided_p": (two_sided + 1) / (len(values) + 1),
    }


def average_by_wallet(
    rows: pd.DataFrame,
    pnl_col: str,
    capital_col: str,
    score_col: str,
    min_markets: int = 3,
) -> pd.DataFrame:
    d = rows.dropna(subset=[pnl_col, capital_col, score_col]).copy()
    d = d[pd.to_numeric(d[capital_col], errors="coerce").gt(0)]
    d["_score"] = pd.to_numeric(d[score_col], errors="coerce")
    g = d.groupby("wallet").agg(
        gross_pnl=(pnl_col, "sum"),
        gross_capital=(capital_col, "sum"),
        n_markets=("condition_id", "nunique"),
        score=("_score", "mean"),
    )
    g = g[g["n_markets"] >= min_markets].copy()
    g["gross_roi"] = g["gross_pnl"] / g["gross_capital"]
    return g


def high_low_gap(wallets: pd.DataFrame) -> float:
    d = wallets.dropna(subset=["score", "gross_roi"]).copy()
    if len(d) < 3 or d["score"].nunique() < 3:
        return float("nan")
    labels = pd.qcut(d["score"].rank(method="first"), 3,
                     labels=["low", "mid", "high"]).astype(str)
    d["tercile"] = labels
    clipped_roi = d["gross_roi"].clip(-1, 5)
    high = clipped_roi.loc[d["tercile"].eq("high")]
    low = clipped_roi.loc[d["tercile"].eq("low")]
    return float(high.mean() - low.mean()) if len(high) and len(low) else float("nan")


def resample_event_rows(rows: pd.DataFrame, chosen_events: np.ndarray) -> pd.DataFrame:
    pieces = []
    for replicate, event in enumerate(chosen_events):
        part = rows[rows["event_slug"].eq(event)].copy()
        part["condition_id"] = (
            part["condition_id"].astype(str) + f"__bootstrap_{replicate}"
        )
        pieces.append(part)
    return pd.concat(pieces, ignore_index=True) if pieces else rows.iloc[0:0].copy()


def event_block_persistence(
    rows: pd.DataFrame,
    score_col: str,
    pnl_col: str,
    capital_col: str,
    min_markets: int = 3,
    n_boot: int = 500,
    seed: int = SEED,
) -> dict:
    event_col = "event_slug" if "event_slug" in rows else "condition_id"
    d = rows.copy()
    d["event_slug"] = d[event_col].fillna(d["condition_id"]).astype(str)
    d = d.dropna(subset=[score_col, pnl_col, capital_col]).copy()
    wallet = average_by_wallet(d, pnl_col, capital_col, score_col, min_markets)
    rho, n = spearman(wallet["score"], wallet["gross_roi"])
    gap = high_low_gap(wallet)
    events = d["event_slug"].dropna().astype(str).unique()
    if len(events) == 0:
        return {
            "rho": float("nan"), "rho_n": 0, "rho_one_sided_p": float("nan"),
            "rho_ci_low": float("nan"), "rho_ci_high": float("nan"),
            "gap": gap, "gap_ci_low": float("nan"), "gap_ci_high": float("nan"),
            "wallets": len(wallet), "events": 0, "rho_boot_draws": 0,
            "gap_boot_draws": 0,
        }
    rng = np.random.default_rng(seed)
    rho_draws, gap_draws = [], []
    for _ in range(n_boot):
        chosen = rng.choice(events, size=len(events), replace=True)
        draw = resample_event_rows(d, chosen)
        w = average_by_wallet(draw, pnl_col, capital_col, score_col, min_markets=1)
        w = w[w.index.isin(wallet.index)]
        r, _ = spearman(w["score"], w["gross_roi"])
        g = high_low_gap(w)
        if np.isfinite(r):
            rho_draws.append(r)
        if np.isfinite(g):
            gap_draws.append(g)
    def ci(values):
        if not values:
            return (float("nan"), float("nan"))
        return (float(np.quantile(values, 0.025)),
                float(np.quantile(values, 0.975)))
    rho_ci = ci(rho_draws)
    gap_ci = ci(gap_draws)
    perm = finite_label_permutation_distribution(
        wallet["score"].to_numpy(float),
        wallet["gross_roi"].to_numpy(float),
        n_sims=SIMS,
        seed=seed,
    )
    rho_boot = distribution_summary(np.asarray(rho_draws), rho)
    gap_boot = distribution_summary(np.asarray(gap_draws), gap)
    return {
        "rho": rho,
        "rho_n": n,
        "rho_analytical_positive_p": normal_one_sided_p(rho, n),
        "rho_ci_low": rho_ci[0],
        "rho_ci_high": rho_ci[1],
        "gap": gap,
        "gap_ci_low": gap_ci[0],
        "gap_ci_high": gap_ci[1],
        "wallets": len(wallet),
        "events": int(d["event_slug"].nunique()),
        "rho_boot_draws": len(rho_draws),
        "gap_boot_draws": len(gap_draws),
        "rho_boot_mean": rho_boot["mean"],
        "rho_boot_sd": rho_boot["sd"],
        "rho_boot_min": rho_boot["min"],
        "rho_boot_max": rho_boot["max"],
        "rho_boot_q025": rho_boot["q025"],
        "rho_boot_q25": rho_boot["q25"],
        "rho_boot_median": rho_boot["median"],
        "rho_boot_q75": rho_boot["q75"],
        "rho_boot_q975": rho_boot["q975"],
        "gap_boot_mean": gap_boot["mean"],
        "gap_boot_sd": gap_boot["sd"],
        "gap_boot_min": gap_boot["min"],
        "gap_boot_max": gap_boot["max"],
        "gap_boot_q025": gap_boot["q025"],
        "gap_boot_q25": gap_boot["q25"],
        "gap_boot_median": gap_boot["median"],
        "gap_boot_q75": gap_boot["q75"],
        "gap_boot_q975": gap_boot["q975"],
        "permutation_mean": perm["mean"],
        "permutation_sd": perm["sd"],
        "permutation_min": perm["min"],
        "permutation_max": perm["max"],
        "permutation_valid_draws": perm["n"],
        "permutation_q025": perm["q025"],
        "permutation_q25": perm["q25"],
        "permutation_median": perm["median"],
        "permutation_q75": perm["q75"],
        "permutation_q975": perm["q975"],
        "permutation_upper_exceedances": perm["upper_exceedances"],
        "permutation_lower_exceedances": perm["lower_exceedances"],
        "permutation_two_sided_exceedances": perm["two_sided_exceedances"],
        "permutation_ties": perm["ties"],
        "permutation_upper_p": perm["upper_p"],
        "permutation_lower_p": perm["lower_p"],
        "permutation_two_sided_p": perm["two_sided_p"],
    }


def finite_label_permutation_distribution(
    scores: np.ndarray,
    outcomes: np.ndarray,
    n_sims: int = SIMS,
    seed: int = SEED,
) -> dict:
    scores = np.asarray(scores, dtype=float)
    outcomes = np.asarray(outcomes, dtype=float)
    valid = np.isfinite(scores) & np.isfinite(outcomes)
    scores, outcomes = scores[valid], outcomes[valid]
    observed, _ = spearman(scores, outcomes)
    if not np.isfinite(observed):
        return distribution_summary(np.array([]), observed)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_sims):
        permuted = rng.permutation(scores)
        r, _ = spearman(permuted, outcomes)
        if np.isfinite(r):
            draws.append(r)
    return distribution_summary(np.asarray(draws), observed)


def finite_label_permutation_pvalue(
    scores: np.ndarray,
    outcomes: np.ndarray,
    n_sims: int = SIMS,
    seed: int = SEED,
) -> float:
    return finite_label_permutation_distribution(
        scores, outcomes, n_sims=n_sims, seed=seed,
    )["upper_p"]


def corrected_eligible_positions(markets: pd.DataFrame,
                                 positions: pd.DataFrame) -> pd.DataFrame:
    d = positions.copy()
    pnl_col = "gross_pnl" if "gross_pnl" in d else "pnl"
    capital_col = "gross_capital" if "gross_capital" in d else "capital"
    d["gross_pnl"] = pd.to_numeric(d[pnl_col], errors="coerce")
    d["gross_capital"] = pd.to_numeric(d[capital_col], errors="coerce")
    d["gross_roi"] = d["gross_pnl"] / d["gross_capital"]
    if "complete" in d:
        d = d[d["complete"].astype(bool)]
    elif "accounting_complete" in d:
        d = d[d["accounting_complete"].eq(1)]
    d = d[d["gross_capital"].gt(0)].copy()
    keep = markets[["condition_id", "event_slug"]].copy() if "event_slug" in markets else markets[["condition_id"]].copy()
    return d.merge(keep, on="condition_id", how="left")


def training_availability_by_wallet(
    training_rows: pd.DataFrame,
    markets: pd.DataFrame,
) -> pd.Series:
    m = markets.copy()
    if "closed_ts" in m:
        closed = pd.to_numeric(m["closed_ts"], errors="coerce")
    else:
        closed = pd.Series(np.nan, index=m.index)
    resolution = pd.to_numeric(m["resolution_ts"], errors="coerce")
    m["outcome_available_ts"] = closed.fillna(resolution)
    avail = training_rows[["wallet", "condition_id"]].merge(
        m[["condition_id", "outcome_available_ts"]],
        on="condition_id", how="left", validate="many_to_one",
    )
    return avail.groupby("wallet")["outcome_available_ts"].max()


def empirical_bayes_fixed(
    estimation_positions: pd.DataFrame,
    test_positions: pd.DataFrame,
    min_est: int = 5,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    est = estimation_positions.dropna(subset=["gross_roi", "gross_capital"]).copy()
    g = est.groupby("wallet").agg(
        n=("condition_id", "nunique"),
        mean=("gross_roi", "mean"),
        variance=("gross_roi", "var"),
    )
    g = g[g["n"] >= min_est].copy()
    g["sampling_variance"] = g["variance"].fillna(0.0) / g["n"]
    if g.empty:
        return pd.DataFrame(), pd.DataFrame()
    mu = float(g["mean"].mean())
    observed = float(g["mean"].var(ddof=1)) if len(g) > 1 else 0.0
    tau2 = max(0.0, observed - float(g["sampling_variance"].mean()))
    reliability = tau2 / (tau2 + g["sampling_variance"]) if tau2 > 0 else 0
    g["score"] = mu + reliability * (g["mean"] - mu)
    test = test_positions.merge(g[["score"]], left_on="wallet", right_index=True, how="inner")
    return g.reset_index(), test


def style_collapse_diagnostic(
    sample: str,
    style_path: Path,
    pre_markets: pd.DataFrame,
    pre_positions: pd.DataFrame,
) -> dict:
    style_rows = pd.read_csv(style_path, dtype={"wallet": str})
    scored = style_rows.dropna(subset=["style_adjusted_eb_skill"])
    decision_scores = pd.to_numeric(
        scored["style_adjusted_eb_skill"], errors="coerce"
    ).dropna()
    wallet_scores = scored.groupby("wallet")["style_adjusted_eb_skill"].last()

    prior = pre_positions.copy()
    prior["gross_roi"] = pd.to_numeric(prior["gross_roi"], errors="coerce")
    prior["gross_capital"] = pd.to_numeric(prior["gross_capital"], errors="coerce")
    prior["outcome_available_ts"] = (
        prior["condition_id"].astype(str).map(outcome_available_ts(pre_markets))
    )
    prior = prior[
        prior["complete"].astype(bool) & prior["gross_capital"].gt(0)
    ].copy()
    prior = prior.dropna(
        subset=["outcome_available_ts", "gross_roi", "entry_price"]
    )
    style = fit_entry_price_style(prior)
    prior = style_residual(prior, style)
    prior["roi"] = prior["style_roi"]
    prior["capital"] = prior["gross_capital"]
    stats = wallet_stats(prior, min_markets=3)
    prior_mean, tau2 = fit_prior(stats)
    sampling = stats["sampling_variance"]
    observed_var = float(stats["raw_mean_roi"].var(ddof=1))
    mean_sampling = float(sampling.mean())
    reliability = (
        tau2 / (tau2 + sampling) if tau2 > 0 else pd.Series(0.0, index=stats.index)
    )
    avail = outcome_available_ts(pre_markets)
    max_pre_available = max(
        (ts for ts in avail.values() if np.isfinite(ts)),
        default=float("nan"),
    )
    score_decisions = style_rows.dropna(subset=["style_adjusted_eb_skill"])
    after_training = (
        pd.to_numeric(score_decisions["timestamp"], errors="coerce")
        > max_pre_available
    ) if np.isfinite(max_pre_available) else pd.Series(False, index=score_decisions.index)
    raw_returns = prior["style_roi"].dropna()
    return {
        "sample": sample,
        "score_observations": len(decision_scores),
        "score_wallets": int(scored["wallet"].nunique()),
        "distinct_decision_scores": int(decision_scores.nunique()),
        "decision_tie_proportion": (
            1 - decision_scores.nunique() / len(decision_scores)
            if len(decision_scores) else np.nan
        ),
        "distinct_wallet_scores": int(wallet_scores.nunique()),
        "wallet_tie_proportion": (
            1 - wallet_scores.nunique() / len(wallet_scores)
            if len(wallet_scores) else np.nan
        ),
        "pre_style_adjusted_observations": len(raw_returns),
        "pre_style_raw_return_mean": float(raw_returns.mean()),
        "pre_style_raw_return_sd": float(raw_returns.std()),
        "pre_style_raw_return_min": float(raw_returns.min()),
        "pre_style_raw_return_q01": float(raw_returns.quantile(.01)),
        "pre_style_raw_return_median": float(raw_returns.median()),
        "pre_style_raw_return_q99": float(raw_returns.quantile(.99)),
        "pre_style_raw_return_max": float(raw_returns.max()),
        "eligible_prior_wallets": len(stats),
        "observed_between_wallet_variance": observed_var,
        "mean_sampling_variance": mean_sampling,
        "prior_mean": prior_mean,
        "tau_squared": tau2,
        "tau_squared_zero_decision_proportion": float(
            style_rows["style_prior_variance"].eq(0).mean()
        ),
        "reliability_mean": float(reliability.mean()),
        "reliability_median": float(reliability.median()),
        "reliability_q95": float(reliability.quantile(.95)),
        "reliability_max": float(reliability.max()),
        "max_pre_outcome_available_ts": max_pre_available,
        "eligible_style_decisions_after_pre_training": int(after_training.sum()),
        "style_decisions_after_pre_training_fraction": (
            float(after_training.mean()) if len(after_training) else np.nan
        ),
    }


def fixed_split_q1(
    markets: pd.DataFrame,
    positions: pd.DataFrame,
    quantile: float,
) -> dict:
    d = corrected_eligible_positions(markets, positions)
    cut = markets["resolution_ts"].quantile(quantile)
    est_ids = set(markets.loc[markets["resolution_ts"] <= cut, "condition_id"])
    test_ids = set(markets.loc[markets["resolution_ts"] > cut, "condition_id"])
    est_rows = d[d["condition_id"].isin(est_ids)]
    test_rows = d[d["condition_id"].isin(test_ids)]
    est, test = empirical_bayes_fixed(est_rows, test_rows)
    if est.empty or test.empty:
        return {"rho": float("nan"), "gap": float("nan"), "wallets": 0,
                "events": int(d["event_slug"].nunique())}
    test_before_chronology = len(test)
    latest_training_outcome = training_availability_by_wallet(est_rows, markets)
    test = test.join(
        latest_training_outcome.rename("latest_training_outcome_ts"),
        on="wallet",
    )
    test["point_in_time_eligible"] = (
        pd.to_numeric(test["entry_ts"], errors="coerce")
        > pd.to_numeric(test["latest_training_outcome_ts"], errors="coerce")
    )
    test = test[test["point_in_time_eligible"]].copy()
    result = event_block_persistence(
        test.rename(columns={"gross_roi": "_unused"}),
        "score", "gross_pnl", "gross_capital", min_markets=3,
    )
    result["eval_positions_after_training_availability"] = len(test)
    result["eval_positions_before_or_at_training_availability"] = (
        test_before_chronology - len(test)
    )
    return result


def fixed_pre_q1(
    pre_markets: pd.DataFrame,
    pre_positions: pd.DataFrame,
    test_markets: pd.DataFrame,
    test_positions: pd.DataFrame,
) -> dict:
    prior = corrected_eligible_positions(pre_markets, pre_positions)
    test = corrected_eligible_positions(test_markets, test_positions)
    scores = fixed_pre_skill(pre_positions, pre_markets, min_markets=5)
    test = test.merge(
        scores[["eb_skill"]].rename(columns={"eb_skill": "score"}),
        left_on="wallet", right_index=True, how="inner",
    )
    latest_training_outcome = training_availability_by_wallet(prior, pre_markets)
    test = test.join(
        latest_training_outcome.rename("latest_training_outcome_ts"),
        on="wallet",
    )
    test["point_in_time_eligible"] = (
        pd.to_numeric(test["entry_ts"], errors="coerce")
        > pd.to_numeric(test["latest_training_outcome_ts"], errors="coerce")
    )
    before_chronology = len(test)
    test = test[test["point_in_time_eligible"]].copy()
    result = event_block_persistence(
        test, "score", "gross_pnl", "gross_capital", min_markets=3,
    )
    result["eval_positions_after_training_availability"] = len(test)
    result["eval_positions_before_or_at_training_availability"] = (
        before_chronology - len(test)
    )
    result["fixed_score_wallets"] = int(scores.index.nunique())
    return result


def load_corrected(markets_path: Path, data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    markets = pd.read_csv(markets_path)
    if "event_slug" not in markets:
        markets["event_slug"] = markets["condition_id"].astype(str)
    positions = pd.read_csv(data_dir / "positions.csv.gz")
    return markets, positions


def make_comparison_table(summary_rows: list[dict]) -> pd.DataFrame:
    specs = {
        ("US", "fixed_pre_period_design2_gross"): (
            "US Design 2 Q1", "0.130 rho; -0.159 gap", "historical preregistered",
            "Corrected accounting and point-in-time pre-outcome availability",
        ),
        ("US", "fixed_resolution_split_gross"): (
            "US Q1 EB", "-0.028 rho; -0.017 gap", "historical / post hoc",
            "Corrected accounting and event dependence; chronology restriction",
        ),
        ("Non-US", "fixed_resolution_split_gross"): (
            "Non-US Q1 EB", "0.509 rho; 0.398 gap", "historical / post hoc",
            "Corrected accounting and event dependence; chronology restriction",
        ),
        ("GE", "rolling_point_in_time_gross"): (
            "GE rolling point-in-time Q1", "0.091 rho; -0.009 gap", "historical / post hoc",
            "Corrected accounting, point-in-time join, and event dependence",
        ),
        ("GE", "fixed_pre_period_gross"): (
            "GE fixed-pre EB (exploratory)", "Not previously estimated",
            "additional corrected specification",
            "Fixed-pre score applied to GE with wallet-specific chronology restriction",
        ),
    }
    data = {(r.get("sample"), r.get("specification")): r for r in summary_rows}
    rows = []
    for key, (test, original, status, reason) in specs.items():
        r = data.get(key, {})
        positive = (
            r.get("permutation_upper_p", 1) < 0.05
            and r.get("rho_ci_low", -1) > 0
            and r.get("gap", -1) > 0
            and r.get("gap_ci_low", -1) > 0
        )
        rows.append({
            "test": test,
            "original_result": original,
            "corrected_rho": r.get("rho", np.nan),
            "corrected_rho_95pct_event_bootstrap_ci": (
                f"[{r.get('rho_ci_low', np.nan):.3f}, {r.get('rho_ci_high', np.nan):.3f}]"
            ),
            "corrected_positive_label_permutation_p": r.get("permutation_upper_p", np.nan),
            "corrected_high_low_gap": r.get("gap", np.nan),
            "corrected_high_low_gap_ci": (
                f"[{r.get('gap_ci_low', np.nan):.3f}, {r.get('gap_ci_high', np.nan):.3f}]"
            ),
            "wallets": r.get("wallets", 0),
            "events": r.get("events", 0),
            "chronology_eligible_evaluation_positions": r.get(
                "eval_positions_after_training_availability", np.nan
            ),
            "conclusion": (
                    "Positive corrected persistence signal"
                    if positive else "Not supported as positive persistence"
            ),
            "plausible_reasons": reason,
            "historical_specification_status": status,
        })
    return pd.DataFrame(rows)


def main() -> None:
    out = ROOT / "output" / "phase1e"
    out.mkdir(parents=True, exist_ok=True)
    corrected = ROOT / "data" / "processed" / "corrected" / "phase1b.v1"
    interim = ROOT / "data" / "interim"

    samples = {}
    for name, suffix, market_file in (
        ("US", "us", "markets.csv"),
        ("Non-US", "nonus", "markets_nonus.csv"),
        ("GE", "ge", "markets_ge.csv"),
    ):
        markets, positions = load_corrected(interim / market_file, corrected / suffix)
        samples[name] = (markets, positions)

    pre_markets, pre_positions = load_corrected(
        interim / "markets_pre.csv", corrected / "pre"
    )
    fixed = fixed_pre_skill(pre_positions, pre_markets, min_markets=5)
    fixed.to_csv(out / "fixed_pre_phase1e_scores.csv")
    style_diagnostics = []
    for name in ("US", "Non-US", "GE"):
        suffix = "non_us" if name == "Non-US" else name.lower()
        style_path = ROOT / "output" / "phase1c" / f"{suffix}_rolling_style_skill.csv"
        style_diagnostics.append(style_collapse_diagnostic(
            name, style_path, pre_markets, pre_positions,
        ))

    summary_rows = []
    # Fixed split specifications: corrected gross position accounting.
    for name, quantile in (("US", 0.5), ("Non-US", 0.4)):
        markets, positions = samples[name]
        r = fixed_split_q1(markets, positions, quantile)
        summary_rows.append({"sample": name, "specification": "fixed_resolution_split_gross",
                             **r})

    us_markets, us_positions = samples["US"]
    design2 = fixed_pre_q1(
        pre_markets, pre_positions, us_markets, us_positions,
    )
    summary_rows.append({
        "sample": "US",
        "specification": "fixed_pre_period_design2_gross",
        **design2,
    })

    # Fixed pre-period specification in GE.
    ge_markets, ge_positions = samples["GE"]
    ge = corrected_eligible_positions(ge_markets, ge_positions)
    ge = ge.merge(
        fixed[["eb_skill"]].rename(columns={"eb_skill": "score"}),
        left_on="wallet", right_index=True, how="inner",
    )
    pre_eligible = corrected_eligible_positions(pre_markets, pre_positions)
    latest_pre_outcome = training_availability_by_wallet(pre_eligible, pre_markets)
    ge = ge.join(latest_pre_outcome.rename("latest_training_outcome_ts"), on="wallet")
    ge["point_in_time_eligible"] = (
        pd.to_numeric(ge["entry_ts"], errors="coerce")
        > pd.to_numeric(ge["latest_training_outcome_ts"], errors="coerce")
    )
    ge_before_chronology = len(ge)
    ge = ge[ge["point_in_time_eligible"]].copy()
    if not ge.empty:
        r = event_block_persistence(
            ge, "score", "gross_pnl", "gross_capital", min_markets=3,
        )
        r["eval_positions_after_training_availability"] = len(ge)
        r["eval_positions_before_or_at_training_availability"] = (
            ge_before_chronology - len(ge)
        )
        summary_rows.append({"sample": "GE", "specification": "fixed_pre_period_gross",
                             **r})

    # Rolling point-in-time entry score, using the exact entry timestamp join.
    rolling_results = []
    a1b_rows = []
    for name, suffix in (("US", "us"), ("Non-US", "non_us"), ("GE", "ge")):
        rolling_path = ROOT / "output" / "phase1c" / f"{suffix}_rolling_skill_point_in_time_v2.csv"
        if not rolling_path.exists():
            continue
        rolling = pd.read_csv(rolling_path, dtype={"wallet": str})
        markets, positions = samples[name]
        d = corrected_eligible_positions(markets, positions)
        d = d.merge(
            rolling[["wallet", "timestamp", "n_markets", "eb_skill"]].rename(
                columns={"timestamp": "entry_ts", "n_markets": "rolling_n_markets",
                         "eb_skill": "score"}
            ),
            on=["wallet", "entry_ts"], how="inner",
        )
        d = d[d["rolling_n_markets"].ge(3)]
        r = event_block_persistence(d, "score", "gross_pnl", "gross_capital",
                                    min_markets=3)
        rolling_results.append({"sample": name,
                                "specification": "rolling_point_in_time_gross",
                                **r})
        summary_rows.append(rolling_results[-1])

        valid_score = d.dropna(subset=["score", "entry_life"])
        if len(valid_score) and valid_score["score"].nunique() >= 3:
            label = pd.qcut(valid_score["score"].rank(method="first"), 3,
                            labels=["low", "mid", "high"]).astype(str)
            valid_score = valid_score.assign(skill_tercile=label)
            hi = valid_score.loc[valid_score["skill_tercile"].eq("high")]
            lo = valid_score.loc[valid_score["skill_tercile"].eq("low")]
            a1b_rows.append({
                "sample": name,
                "test": "A1 entry timing",
                "high_mean_entry_life": float(hi["entry_life"].mean()),
                "low_mean_entry_life": float(lo["entry_life"].mean()),
                "high_low_entry_life": float(hi["entry_life"].mean() - lo["entry_life"].mean()),
                "events": int(valid_score["event_slug"].nunique()),
                "positions": len(valid_score),
            })
            concentration_col = "build_hhi"
            a1b_rows.append({
                "sample": name,
                "test": "B corrected concentration",
                "high_mean": float(hi[concentration_col].mean()),
                "low_mean": float(lo[concentration_col].mean()),
                "high_low": float(hi[concentration_col].mean() - lo[concentration_col].mean()),
                "events": int(valid_score["event_slug"].nunique()),
                "positions": len(valid_score),
                "measure": concentration_col,
            })

        style_path = ROOT / "output" / "phase1c" / f"{suffix}_rolling_style_skill.csv"
        if style_path.exists():
            style = pd.read_csv(style_path, dtype={"wallet": str})
            d_style = corrected_eligible_positions(markets, positions)
            pre_availability = outcome_available_ts(pre_markets)
            latest_pre_availability = max(
                (ts for ts in pre_availability.values() if np.isfinite(ts)),
                default=float("inf"),
            )
            d_style = d_style.merge(
                style[["wallet", "timestamp", "style_n_markets",
                       "style_adjusted_eb_skill"]].rename(
                    columns={"timestamp": "entry_ts",
                             "style_n_markets": "rolling_n_markets",
                             "style_adjusted_eb_skill": "score"}
                ),
                on=["wallet", "entry_ts"], how="inner",
            )
            d_style = d_style[d_style["rolling_n_markets"].ge(3)]
            d_style = d_style[
                pd.to_numeric(d_style["entry_ts"], errors="coerce")
                > latest_pre_availability
            ]
            r_style = event_block_persistence(
                d_style, "score", "gross_pnl", "gross_capital",
                min_markets=3,
            )
            summary_rows.append({
                "sample": name,
                "specification": "rolling_entry_price_style_adjusted",
                **r_style,
            })

    pd.DataFrame(summary_rows).to_csv(out / "table_1e_stage1_persistence.csv", index=False)
    pd.DataFrame(a1b_rows).to_csv(out / "table_1e_a1_b.csv", index=False)
    make_comparison_table(summary_rows).to_csv(
        out / "table_1e_historical_comparison.csv", index=False,
    )
    pd.DataFrame(style_diagnostics).to_csv(
        out / "table_1e_style_collapse_diagnostics.csv", index=False,
    )
    inference_fields = [
        "sample", "specification", "rho", "rho_analytical_positive_p",
        "rho_boot_draws", "gap_boot_draws",
        "rho_boot_mean", "rho_boot_sd", "rho_boot_min",
        "rho_boot_max", "rho_boot_q025", "rho_boot_q25", "rho_boot_median",
        "rho_boot_q75", "rho_boot_q975", "rho_ci_low", "rho_ci_high",
        "gap_boot_mean", "gap_boot_sd", "gap_boot_min", "gap_boot_max",
        "gap_boot_q025", "gap_boot_q25", "gap_boot_median", "gap_boot_q75",
        "gap_boot_q975",
        "permutation_upper_p", "permutation_valid_draws",
        "permutation_upper_exceedances",
        "permutation_lower_exceedances", "permutation_two_sided_exceedances",
        "permutation_ties", "permutation_mean", "permutation_sd",
        "permutation_min", "permutation_max", "permutation_q025",
        "permutation_q25", "permutation_median", "permutation_q75",
        "permutation_q975", "permutation_lower_p",
        "permutation_two_sided_p", "wallets", "rho_n", "events",
    ]
    pd.DataFrame(summary_rows).reindex(columns=inference_fields).to_csv(
        out / "table_1e_inference_diagnostics.csv", index=False,
    )

    # Markout-based C24h diagnostic using transaction prices only.
    c24_rows = []
    for name, suffix in (("US", "us"), ("Non-US", "nonus"), ("GE", "ge")):
        markets, _ = samples[name]
        ex = pd.read_csv(corrected / suffix / "executions.csv.gz",
                         dtype={"wallet": str, "condition_id": str})
        ex = ex[ex["role"].eq("taker")].copy()
        if "self_trade" in ex:
            ex = ex[ex["self_trade"].eq(0)].copy()
        market_keep = ["condition_id", "winning_index", "resolution_ts", "event_slug"]
        if "closed_ts" in markets:
            market_keep.append("closed_ts")
        ex = ex.merge(markets[market_keep], on="condition_id", how="inner")
        ex["outcome0"] = ex["winning_index"].eq(0).astype(int)
        ref = ex.rename(columns={"timestamp": "t", "p0": "p"})[
            ["condition_id", "t", "p"]
        ]
        marked = add_markouts_versioned(ex, ref, [24], {24: 2 * 3600},
                                       transaction_price_source=True)
        rolling_file = ROOT / "output" / "phase1c" / f"{'non_us' if name == 'Non-US' else name.lower()}_rolling_skill_point_in_time_v2.csv"
        if rolling_file.exists():
            rolling = pd.read_csv(rolling_file, dtype={"wallet": str})
            marked = marked.merge(
                rolling[["wallet", "timestamp", "eb_skill"]],
                on=["wallet", "timestamp"], how="left",
            )
        valid = marked.dropna(subset=["markout_24h", "eb_skill"])
        if len(valid) and valid["eb_skill"].nunique() >= 3:
            labels = pd.qcut(valid["eb_skill"].rank(method="first"), 3,
                             labels=["low", "mid", "high"]).astype(str)
            valid = valid.assign(tercile=labels)
            hi = valid.loc[valid["tercile"].eq("high"), "markout_24h"]
            lo = valid.loc[valid["tercile"].eq("low"), "markout_24h"]
            c24_rows.append({
                "sample": name,
                "eligible_executions": len(valid),
                "markets": valid["condition_id"].nunique(),
                "events": valid["event_slug"].nunique(),
                "high_markout_24h": float(hi.mean()),
                "low_markout_24h": float(lo.mean()),
                "high_low_markout_24h": float(hi.mean() - lo.mean()),
            })
    pd.DataFrame(c24_rows).to_csv(out / "table_1e_c24h_markouts.csv", index=False)

    # Presentation-ready figures.
    try:
        import matplotlib.pyplot as plt

        p = pd.DataFrame(summary_rows)
        p = p[p["rho"].notna()]
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.barh(p["sample"] + " / " + p["specification"],
                p["rho"], xerr=np.vstack([
                    p["rho"] - p["rho_ci_low"],
                    p["rho_ci_high"] - p["rho"],
                ]),
                color=["#2f81f7"] * len(p), alpha=0.85)
        ax.axvline(0, color="black", linewidth=1)
        ax.set_xlabel("Spearman rho")
        ax.set_title("Phase 1E corrected out-of-sample skill persistence")
        fig.tight_layout()
        fig.savefig(out / "phase1e_persistence.png", dpi=180)
        plt.close(fig)
    except Exception as exc:
        (out / "figure_notice.txt").write_text(
            f"Figure generation unavailable: {type(exc).__name__}: {exc}\n"
        )

    print(pd.DataFrame(summary_rows).to_string(index=False))
    print(f"Wrote Phase 1E tables and figures to {out}")


if __name__ == "__main__":
    main()
