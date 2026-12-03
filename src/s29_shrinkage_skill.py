"""Extension 1: out-of-sample skill persistence with shrinkage and style adjustment.

Uses only the rebuilt position/fill tables and saved market lists. Entry prices
from the position/fill data stand in for unavailable market price histories.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from common import load_config
from markout_inference import finite_permutation_pvalue
from markout_inference import finite_permutation_pvalue
from s18_wp2_makers import role_table

SIMS = 1000
SEED = 20261201
MIN_EST = 5
MIN_TEST = 3
VAR_EPS = 1e-12
SCORE_NAMES = (
    "raw_skill_t",
    "EB_shrunk_mean_ROI",
    "style_adjusted_mean_ROI",
    "style_adjusted_EB",
)


@dataclass
class Sample:
    name: str
    markets: pd.DataFrame
    positions: pd.DataFrame
    fills: pd.DataFrame
    executions: pd.DataFrame


@dataclass
class PriceStyle:
    cutpoints: np.ndarray
    bucket_means: dict[int, float]
    grand_mean: float

    def predict(self, prices: pd.Series) -> np.ndarray:
        values = pd.to_numeric(prices, errors="coerce").to_numpy(float)
        valid = np.isfinite(values) & (values >= 0) & (values <= 1)
        buckets = np.zeros(len(values), dtype=int)
        buckets[valid] = np.searchsorted(self.cutpoints, values[valid], side="right")
        out = np.full(len(values), self.grand_mean, dtype=float)
        for bucket, mean in self.bucket_means.items():
            out[valid & (buckets == bucket)] = mean
        return out


def load_sample(name: str, market_path: Path, processed: Path) -> Sample:
    required_paths = [
        market_path,
        processed / "positions.csv.gz",
        processed / "fills.csv.gz",
        processed / "executions.csv.gz",
    ]
    missing = [str(path) for path in required_paths if not path.exists()]
    if missing:
        raise FileNotFoundError(f"{name}: required rebuilt inputs are missing: {', '.join(missing)}")

    markets = pd.read_csv(market_path, dtype={"token_0": str, "token_1": str})
    positions = pd.read_csv(processed / "positions.csv.gz")
    fills = pd.read_csv(processed / "fills.csv.gz", dtype={"token_id": str})
    executions = pd.read_csv(processed / "executions.csv.gz", dtype={"token_id": str})
    required_market = {"condition_id", "resolution_ts", "winning_index"}
    required_position = {
        "wallet", "condition_id", "pnl", "capital", "roi", "direction",
        "incomplete", "entry_price",
    }
    required_fill = {
        "wallet", "condition_id", "role", "side", "usdc", "size", "p0",
        "dir0", "token_won", "self_trade",
    }
    for frame, required, label in [
        (markets, required_market, "market list"),
        (positions, required_position, "positions"),
        (fills, required_fill, "fills"),
    ]:
        absent = required.difference(frame.columns)
        if absent:
            raise ValueError(f"{name} {label} lacks required columns: {sorted(absent)}")
    if "complete" in positions:
        complete = positions["complete"].astype(bool)
        if not complete.equals(positions["incomplete"].eq(0)):
            raise ValueError(f"{name}: complete and incomplete flags disagree")
    else:
        positions["complete"] = positions["incomplete"].eq(0)
    if "event_slug" in markets:
        markets["event"] = markets["event_slug"].fillna(markets["condition_id"])
    else:
        markets["event"] = markets["condition_id"]
    markets["outcome0"] = markets["winning_index"].eq(0).astype(int)
    markets["res_date"] = pd.to_datetime(
        markets.get("end_ts", markets["resolution_ts"]), unit="s", utc=True
    ).dt.strftime("%Y-%m-%d")
    fills = fills[fills["self_trade"].eq(0)].copy()
    return Sample(name, markets, positions, fills, executions)


def set_sample_split(sample: Sample, quantile: float) -> None:
    cut = sample.markets["resolution_ts"].quantile(quantile)
    sample.markets["set"] = np.where(sample.markets["resolution_ts"] <= cut, "estimation", "test")


def prepare_ge_estimation(us: Sample, ge: Sample) -> tuple[Sample, Sample]:
    """WP6 compares all US primary/CPI markets against the General Election sample."""
    us_estimation = Sample(
        us.name, us.markets.copy(), us.positions, us.fills, us.executions
    )
    us_estimation.markets["set"] = "estimation"
    ge.markets["set"] = "test"
    return us_estimation, ge


def wallet_stats(rows: pd.DataFrame, value: str, min_markets: int) -> pd.DataFrame:
    d = rows.dropna(subset=[value]).copy()
    g = d.groupby("wallet").agg(
        n=("condition_id", "nunique"),
        mean=(value, "mean"),
        variance=(value, "var"),
    )
    g = g[g["n"] >= min_markets].copy()
    g["variance"] = g["variance"].fillna(0.0).clip(lower=0.0)
    g["sampling_variance"] = g["variance"] / g["n"]
    with np.errstate(divide="ignore", invalid="ignore"):
        g["skill_t"] = g["mean"] / np.sqrt(g["sampling_variance"])
    return g


def fit_prior(stats: pd.DataFrame) -> tuple[float, float]:
    if stats.empty:
        return float("nan"), float("nan")
    mu = float(stats["mean"].mean())
    observed = float(stats["mean"].var(ddof=1)) if len(stats) > 1 else 0.0
    tau2 = max(0.0, observed - float(stats["sampling_variance"].mean()))
    return mu, tau2


def posterior_mean(mean: np.ndarray | pd.Series, sampling_variance: np.ndarray | pd.Series,
                   prior_mean: float, tau2: float) -> np.ndarray:
    m = np.asarray(mean, dtype=float)
    v = np.asarray(sampling_variance, dtype=float)
    if not np.isfinite(prior_mean) or not np.isfinite(tau2) or tau2 <= 0:
        return np.full(m.shape, prior_mean, dtype=float)
    reliability = tau2 / (tau2 + v)
    return prior_mean + reliability * (m - prior_mean)


def fit_price_style(estimation: pd.DataFrame) -> PriceStyle:
    d = estimation.dropna(subset=["entry_price", "roi"]).copy()
    d = d[d["entry_price"].between(0, 1)]
    if d.empty:
        means = estimation["roi"].dropna()
        grand = float(means.mean()) if len(means) else 0.0
        return PriceStyle(np.array([], dtype=float), {}, grand)
    qs = np.quantile(d["entry_price"].to_numpy(float), np.arange(0.1, 1.0, 0.1))
    cutpoints = np.unique(qs)
    buckets = np.searchsorted(cutpoints, d["entry_price"].to_numpy(float), side="right")
    d["_price_bucket"] = buckets
    bucket_means = d.groupby("_price_bucket")["roi"].mean().to_dict()
    return PriceStyle(cutpoints, {int(k): float(v) for k, v in bucket_means.items()},
                      float(d["roi"].mean()))


def attach_style_residual(rows: pd.DataFrame, style: PriceStyle) -> pd.DataFrame:
    d = rows.copy()
    d["style_expected_roi"] = style.predict(d["entry_price"])
    d["style_roi"] = d["roi"] - d["style_expected_roi"]
    return d


def scores_from_rows(rows: pd.DataFrame, min_markets: int,
                     eb_prior: tuple[float, float],
                     style_prior: tuple[float, float]) -> tuple[dict[str, pd.Series], pd.DataFrame, pd.DataFrame]:
    raw = wallet_stats(rows, "roi", min_markets)
    style = wallet_stats(rows, "style_roi", min_markets)
    raw_mu, raw_tau2 = eb_prior
    style_mu, style_tau2 = style_prior
    values = {
        "raw_skill_t": raw["skill_t"],
        "EB_shrunk_mean_ROI": pd.Series(
            posterior_mean(raw["mean"], raw["sampling_variance"], raw_mu, raw_tau2),
            index=raw.index,
        ),
        "style_adjusted_mean_ROI": style["mean"],
        "style_adjusted_EB": pd.Series(
            posterior_mean(style["mean"], style["sampling_variance"], style_mu, style_tau2),
            index=style.index,
        ),
    }
    return values, raw, style


def average_ranks(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="mergesort")
    ordered = values[order]
    starts = np.r_[0, np.flatnonzero(ordered[1:] != ordered[:-1]) + 1]
    ends = np.r_[starts[1:], len(values)]
    ranks = np.empty(len(values), dtype=float)
    for start, end in zip(starts, ends):
        ranks[order[start:end]] = (start + 1 + end) / 2
    return ranks


def correlation(est_values: pd.Series, wallets: np.ndarray, test_values: np.ndarray,
                finite_only: bool = True) -> tuple[float, int]:
    est = est_values.reindex(wallets).to_numpy(float)
    valid = ~np.isnan(est) & ~np.isnan(test_values)
    if finite_only:
        valid &= np.isfinite(est) & np.isfinite(test_values)
    if valid.sum() < 3 or np.unique(est[valid]).size < 2 or np.unique(test_values[valid]).size < 2:
        return float("nan"), int(valid.sum())
    x = average_ranks(est[valid])
    y = average_ranks(test_values[valid])
    x -= x.mean()
    y -= y.mean()
    denom = np.sqrt(np.dot(x, x) * np.dot(y, y))
    return (float(np.dot(x, y) / denom) if denom else float("nan"), int(valid.sum()))


def holdings(rows: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    buy = rows["side"].eq("BUY")
    h = rows.assign(
        cash=np.where(buy, -rows["usdc"], rows["usdc"]),
        cap=np.where(buy, rows["usdc"], 0.0),
        vol=rows["usdc"],
        s0=np.where(rows["outcome_index"].eq(0), np.where(buy, 1, -1) * rows["size"], 0.0),
        s1=np.where(rows["outcome_index"].eq(1), np.where(buy, 1, -1) * rows["size"], 0.0),
    )
    return h.groupby(keys, as_index=False)[["cash", "cap", "vol", "s0", "s1"]].sum()


def add_observed_roi(rows: pd.DataFrame, markets: pd.DataFrame, denominator: str) -> pd.DataFrame:
    d = rows.copy()
    outcomes = markets.set_index("condition_id")["outcome0"]
    y = d["condition_id"].map(outcomes).to_numpy(float)
    d["pnl"] = d["cash"] + d["s0"] * y + d["s1"] * (1 - y)
    d["denominator"] = d[denominator]
    d["roi"] = d["pnl"] / d["denominator"]
    d["n_fills"] = 1
    return d


def position_market_proxy(positions: pd.DataFrame) -> pd.Series:
    d = positions[
        positions["complete"].astype(bool)
        & positions["capital"].gt(0)
        & positions["entry_price"].between(0, 1)
    ].copy()
    d["p0_paid_proxy"] = np.where(
        d["direction"].eq(1), d["entry_price"], 1 - d["entry_price"]
    )
    weighted = (d["p0_paid_proxy"] * d["capital"]).groupby(d["condition_id"]).sum()
    weight = d.groupby("condition_id")["capital"].sum()
    return weighted / weight


def role_entry_prices(fills: pd.DataFrame) -> pd.DataFrame:
    f = fills.copy()
    f["side_price"] = np.where(f["dir0"].gt(0), f["p0"], 1 - f["p0"])
    f["weighted_price"] = f["side_price"] * f["size"]
    g = f.groupby(["wallet", "condition_id", "role"])[["weighted_price", "size"]].sum()
    return (g["weighted_price"] / g["size"]).rename("entry_price").reset_index()


def role_rows(sample: Sample) -> pd.DataFrame:
    rows = role_table(sample.fills, sample.markets)
    valid_fills = sample.fills.merge(
        sample.markets[["condition_id", "resolution_ts"]], on="condition_id", how="inner"
    )
    valid_fills = valid_fills[valid_fills["timestamp"] <= valid_fills["resolution_ts"]]
    return rows.merge(role_entry_prices(valid_fills), on=["wallet", "condition_id", "role"], how="left")


def role_panel(sample: Sample, role: str, estimation_sample: Sample | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    train_sample = estimation_sample or sample
    train_table = role_rows(train_sample)
    test_table = role_rows(sample)
    train = train_table[(train_table["role"] == role) & (train_table["set"] == "estimation")].copy()
    test = test_table[(test_table["role"] == role) & (test_table["set"] == "test")].copy()
    test_markets = sample.markets[sample.markets["set"].eq("test")]
    test_ids = set(test_markets["condition_id"])
    f = sample.fills[
        sample.fills["role"].eq(role) & sample.fills["condition_id"].isin(test_ids)
    ].copy()
    f = f.merge(test_markets[["condition_id", "resolution_ts"]], on="condition_id", how="inner")
    f = f[f["timestamp"] <= f["resolution_ts"]]
    h = holdings(f, ["wallet", "condition_id"])
    h = h.merge(test[["wallet", "condition_id", "entry_price"]], on=["wallet", "condition_id"], how="inner")
    h = h[h["vol"].gt(0)].copy()
    h = add_observed_roi(h, test_markets, "vol")
    h = h.rename(columns={"vol": "role_usdc"})
    return train, h, test_markets


def make_perm_arrays(h: pd.DataFrame, test_markets: pd.DataFrame,
                     estimation_scores: dict[str, pd.Series],
                     priors: dict[str, tuple[float, float]],
                     style: PriceStyle, proxy_positions: pd.DataFrame) -> "PermutationScorer":
    d = h.copy().reset_index(drop=True)
    d["style_expected_roi"] = style.predict(d["entry_price"])
    wallets, wallet_code = np.unique(d["wallet"].to_numpy(), return_inverse=True)
    market_ids, market_code = np.unique(d["condition_id"].to_numpy(), return_inverse=True)
    market_frame = test_markets.set_index("condition_id")
    y_obs = market_frame["outcome0"].reindex(market_ids).to_numpy(float)
    events = market_frame["event"].reindex(market_ids).fillna(pd.Series(market_ids, index=market_ids))
    event_codes, event_names = pd.factorize(events)

    p_market = position_market_proxy(proxy_positions)
    p_use = p_market.reindex(market_ids).to_numpy(float).copy()
    missing_probability = ~np.isfinite(p_use)
    p_use[missing_probability] = 0.5

    return PermutationScorer(
        d, wallets, wallet_code, market_ids, market_code, y_obs, event_codes,
        p_use, missing_probability, estimation_scores, priors,
    )


class PermutationScorer:
    def __init__(self, rows: pd.DataFrame, wallets: np.ndarray, wallet_code: np.ndarray,
                 market_ids: np.ndarray, market_code: np.ndarray, y_obs: np.ndarray,
                 event_codes: np.ndarray, p_use: np.ndarray, missing_probability: np.ndarray,
                 estimation_scores: dict[str, pd.Series], priors: dict[str, tuple[float, float]]):
        self.wallets = wallets
        self.wallet_code = wallet_code
        self.market_ids = market_ids
        self.market_code = market_code
        self.y_obs = y_obs
        self.event_codes = event_codes
        self.p_use = p_use
        self.missing_probability = missing_probability
        self.cash = rows["cash"].to_numpy(float)
        self.s0 = rows["s0"].to_numpy(float)
        self.s1 = rows["s1"].to_numpy(float)
        self.denominator = rows["denominator"].to_numpy(float)
        self.style_expected = rows["style_expected_roi"].to_numpy(float)
        self.n = np.bincount(wallet_code, minlength=len(wallets)).astype(float)
        self.estimation_scores = estimation_scores
        self.priors = priors

    def score_draw(self, y_market: np.ndarray) -> dict[str, np.ndarray]:
        roi = (self.cash + self.s0 * y_market[self.market_code]
               + self.s1 * (1 - y_market[self.market_code])) / self.denominator
        style_roi = roi - self.style_expected
        n = self.n
        total = np.bincount(self.wallet_code, weights=roi, minlength=len(self.wallets))
        total_sq = np.bincount(self.wallet_code, weights=roi * roi, minlength=len(self.wallets))
        style_total = np.bincount(self.wallet_code, weights=style_roi, minlength=len(self.wallets))
        style_sq = np.bincount(self.wallet_code, weights=style_roi * style_roi, minlength=len(self.wallets))
        mean = total / n
        style_mean = style_total / n
        variance = np.maximum(0.0, (total_sq - total * mean) / np.maximum(n - 1, 1))
        style_variance = np.maximum(0.0, (style_sq - style_total * style_mean) / np.maximum(n - 1, 1))
        sampling_var = variance / n
        style_sampling_var = style_variance / n
        with np.errstate(divide="ignore", invalid="ignore"):
            raw_t = mean / np.sqrt(sampling_var)
        raw_t[(n < MIN_TEST) | (variance <= 0)] = np.nan
        valid_n = n >= MIN_TEST
        out = {
            "raw_skill_t": raw_t,
            "EB_shrunk_mean_ROI": np.full(len(n), np.nan),
            "style_adjusted_mean_ROI": np.where(valid_n, style_mean, np.nan),
            "style_adjusted_EB": np.full(len(n), np.nan),
        }
        mu, tau2 = self.priors["EB_shrunk_mean_ROI"]
        out["EB_shrunk_mean_ROI"][valid_n] = posterior_mean(
            mean[valid_n], sampling_var[valid_n], mu, tau2
        )
        mu, tau2 = self.priors["style_adjusted_EB"]
        out["style_adjusted_EB"][valid_n] = posterior_mean(
            style_mean[valid_n], style_sampling_var[valid_n], mu, tau2
        )
        return out

    def rho(self, score_name: str, y_market: np.ndarray) -> float:
        test = self.score_draw(y_market)[score_name]
        rho, _ = correlation(self.estimation_scores[score_name], self.wallets, test)
        return rho

    def run(self, rng: np.random.Generator) -> dict[str, dict[str, np.ndarray]]:
        samples = {
            "independent": {name: np.full(SIMS, np.nan) for name in SCORE_NAMES},
            "shared_event": {name: np.full(SIMS, np.nan) for name in SCORE_NAMES},
        }
        observed_scores = self.score_draw(self.y_obs)
        observed = {
            name: correlation(self.estimation_scores[name], self.wallets, observed_scores[name])[0]
            for name in SCORE_NAMES
        }
        for i in range(SIMS):
            y = (rng.random(len(self.p_use)) < self.p_use).astype(float)
            scores = self.score_draw(y)
            for name in SCORE_NAMES:
                samples["independent"][name][i] = correlation(
                    self.estimation_scores[name], self.wallets, scores[name]
                )[0]
            event_uniform = rng.random(self.event_codes.max() + 1)
            y_shared = (event_uniform[self.event_codes] < self.p_use).astype(float)
            shared_scores = self.score_draw(y_shared)
            for name in SCORE_NAMES:
                samples["shared_event"][name][i] = correlation(
                    self.estimation_scores[name], self.wallets, shared_scores[name]
                )[0]
        return {"observed": observed, **samples}


def labels_from_scores(scores: pd.Series) -> pd.Series:
    s = scores[np.isfinite(scores)]
    if len(s) < 3 or s.nunique() < 3:
        return pd.Series(dtype=str)
    terciles = pd.qcut(s.rank(method="first"), 3, labels=["low", "mid", "high"]).astype(str)
    return terciles


def test_roi_gap(rows: pd.DataFrame, labels: pd.Series) -> float:
    if labels.empty:
        return float("nan")
    d = rows.groupby("wallet").agg(
        pnl=("pnl", "sum"), den=("denominator", "sum"), n=("condition_id", "nunique")
    )
    d = d[d["n"] >= MIN_TEST]
    d["roi"] = (d["pnl"] / d["den"]).clip(-1, 5)
    d["tercile"] = labels.reindex(d.index)
    high = d.loc[d["tercile"].eq("high"), "roi"].dropna()
    low = d.loc[d["tercile"].eq("low"), "roi"].dropna()
    return float(high.mean() - low.mean()) if len(high) and len(low) else float("nan")


def add_market_metadata(markets: pd.DataFrame) -> pd.DataFrame:
    m = markets.copy()
    if "event" not in m:
        m["event"] = m["event_slug"].fillna(m["condition_id"]) if "event_slug" in m else m["condition_id"]
    if "outcome0" not in m:
        m["outcome0"] = m["winning_index"].eq(0).astype(int)
    if "set" not in m:
        m["set"] = "test"
    return m


def prepare_overall_h(sample: Sample, test_markets: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    test_ids = set(test_markets["condition_id"])
    complete = sample.positions[
        sample.positions["complete"].astype(bool) & sample.positions["capital"].gt(0)
    ]
    test_positions = complete[complete["condition_id"].isin(test_ids)]
    ex = sample.executions[sample.executions["condition_id"].isin(test_ids)]
    h = holdings(ex, ["wallet", "condition_id"])
    h = h.merge(test_positions[["wallet", "condition_id", "entry_price"]],
                on=["wallet", "condition_id"], how="inner")
    h = h[h["cap"].gt(0)].copy()
    h = add_observed_roi(h, test_markets, "cap").rename(columns={"cap": "capital"})
    return h, complete


def prepare_role_h(sample: Sample, role: str, test_markets: pd.DataFrame) -> pd.DataFrame:
    test_ids = set(test_markets["condition_id"])
    f = sample.fills[
        sample.fills["role"].eq(role) & sample.fills["condition_id"].isin(test_ids)
    ].merge(test_markets[["condition_id", "resolution_ts"]], on="condition_id", how="inner")
    f = f[f["timestamp"] <= f["resolution_ts"]]
    h = holdings(f, ["wallet", "condition_id"])
    prices = role_entry_prices(f)
    prices = prices[prices["role"].eq(role)][["wallet", "condition_id", "entry_price"]]
    h = h.merge(prices, on=["wallet", "condition_id"], how="inner")
    h = h[h["vol"].gt(0)].copy()
    return add_observed_roi(h, test_markets, "vol").rename(columns={"vol": "role_usdc"})


def summarize_panel(sample_name: str, role_name: str, train: pd.DataFrame, test_h: pd.DataFrame,
                    test_markets: pd.DataFrame, proxy_positions: pd.DataFrame,
                    rng: np.random.Generator) -> list[dict]:
    if train.empty or test_h.empty:
        return [{
            "sample": sample_name, "role": role_name, "measure": name,
            "spearman_rho": np.nan, "matched_wallets": 0, "high_low_test_roi_gap": np.nan,
            "eligible_estimation_wallets": 0, "eligible_test_wallets": 0,
            "estimation_zero_sd_wallets": 0, "test_zero_sd_wallets": 0,
            "raw_skill_t_abs_gt_1e6": 0, "estimation_nonfinite_scores": 0,
            "test_nonfinite_scores": 0, "permutation_p_independent": np.nan,
            "permutation_p_shared_event": np.nan, "finite_independent_draws": 0,
            "finite_shared_event_draws": 0, "price_proxy_fallback_markets": 0,
        } for name in SCORE_NAMES]

    style = fit_price_style(train)
    train = attach_style_residual(train, style)
    test_h = attach_style_residual(test_h, style)
    est_raw = wallet_stats(train, "roi", MIN_EST)
    est_style = wallet_stats(train, "style_roi", MIN_EST)
    raw_prior = fit_prior(est_raw)
    style_prior = fit_prior(est_style)
    priors = {
        "EB_shrunk_mean_ROI": raw_prior,
        "style_adjusted_EB": style_prior,
    }
    est_scores, _, _ = scores_from_rows(train, MIN_EST, raw_prior, style_prior)
    test_scores, test_raw_stats, _ = scores_from_rows(test_h, MIN_TEST, raw_prior, style_prior)
    test_wallets = test_h["wallet"].drop_duplicates().to_numpy()
    test_counts = test_h.groupby("wallet")["condition_id"].nunique()
    test_eligible = set(test_counts[test_counts >= MIN_TEST].index)

    result = []
    scorer = make_perm_arrays(
        test_h, test_markets, est_scores, priors, style, proxy_positions
    )
    draws = scorer.run(rng)
    for name in SCORE_NAMES:
        est_score = est_scores[name]
        test_score = test_scores[name]
        rho, matched = correlation(est_score, test_wallets, test_score.reindex(test_wallets).to_numpy(float))
        labels = labels_from_scores(est_score)
        gap = test_roi_gap(test_h, labels)
        nonfinite_est = int((est_score.reindex(est_score.index).isna() | ~np.isfinite(est_score.reindex(est_score.index))).sum())
        nonfinite_test = int((test_score.reindex(test_score.index).isna() | ~np.isfinite(test_score.reindex(test_score.index))).sum())
        null_ind = draws["independent"][name]
        null_shared = draws["shared_event"][name]
        observed = draws["observed"][name]
        finite_ind = null_ind[np.isfinite(null_ind)]
        finite_shared = null_shared[np.isfinite(null_shared)]
        est_zero = int((est_raw["variance"] <= VAR_EPS).sum())
        test_zero = int((test_raw_stats["variance"] <= VAR_EPS).sum())
        raw_extreme = int((est_raw["skill_t"].abs() > 1e6).sum())
        result.append({
            "sample": sample_name,
            "role": role_name,
            "measure": name,
            "spearman_rho": rho,
            "matched_wallets": matched,
            "high_low_test_roi_gap": gap,
            "eligible_estimation_wallets": int(est_score.notna().sum()),
            "eligible_test_wallets": len(test_eligible),
            "estimation_zero_sd_wallets": est_zero,
            "test_zero_sd_wallets": test_zero,
            "raw_skill_t_abs_gt_1e6": raw_extreme,
            "estimation_nonfinite_scores": nonfinite_est,
            "test_nonfinite_scores": nonfinite_test,
            "permutation_observed_rho": observed,
            "permutation_p_independent": (
                finite_permutation_pvalue(finite_ind, observed, "greater")
                if len(finite_ind) and np.isfinite(observed) else np.nan
            ),
            "permutation_p_shared_event": (
                finite_permutation_pvalue(finite_shared, observed, "greater")
                if len(finite_shared) and np.isfinite(observed) else np.nan
            ),
            "finite_independent_draws": len(finite_ind),
            "finite_shared_event_draws": len(finite_shared),
            "style_price_buckets": len(style.bucket_means),
            "price_proxy_fallback_markets": int(scorer.missing_probability.sum()),
            "raw_prior_mean": raw_prior[0],
            "raw_prior_variance": raw_prior[1],
            "style_prior_mean": style_prior[0],
            "style_prior_variance": style_prior[1],
        })
    print(
        f"{sample_name} / {role_name}: {len(train):,} estimation rows, "
        f"{len(test_h):,} test rows; {SIMS} permutation draws per null.",
        flush=True,
    )
    return result


def run_cohort(sample: Sample, sample_name: str, train_source: Sample | None,
               rng: np.random.Generator) -> list[dict]:
    train_source = train_source or sample
    train_market = train_source.markets[train_source.markets["set"].eq("estimation")]
    test_markets = sample.markets[sample.markets["set"].eq("test")].copy()

    # Overall positions follow s07/s17 complete-position eligibility.
    train = train_source.positions[
        train_source.positions["complete"].astype(bool) & train_source.positions["capital"].gt(0)
        & train_source.positions["condition_id"].isin(train_market["condition_id"])
    ].copy()
    test_h, complete_positions = prepare_overall_h(sample, test_markets)
    rows = summarize_panel(sample_name, "overall", train, test_h, test_markets, complete_positions, rng)

    # Role skill follows s18 H2.4: ROI = PnL / USDC traded, with separate
    # estimation/test wallet-market-role rows and no position-level completion filter.
    train_roles = role_rows(train_source)
    for role, role_label in (("taker", "H2.4a taker"), ("maker", "H2.4b maker")):
        role_train = train_roles[
            train_roles["role"].eq(role) & train_roles["set"].eq("estimation")
        ].copy()
        role_test = prepare_role_h(sample, role, test_markets)
        rows.extend(summarize_panel(
            sample_name, role_label, role_train, role_test, test_markets, complete_positions, rng
        ))
    return rows


def report_markdown(table: pd.DataFrame, split_info: list[str]) -> str:
    primary = table[table["measure"].isin(SCORE_NAMES)]
    columns = [
        ("sample", "Sample"), ("role", "Role"), ("measure", "Score"),
        ("spearman_rho", "OOS rho"), ("high_low_test_roi_gap", "High-Low ROI"),
        ("estimation_zero_sd_wallets", "Est. zero-SD wallets"),
        ("raw_skill_t_abs_gt_1e6", "Est. |raw t| > 1e6"),
        ("permutation_p_independent", "Perm p (ind.)"),
        ("permutation_p_shared_event", "Perm p (event)"),
    ]
    lines = [
        "# Shrinkage and style-adjusted skill persistence (Extension 1)",
        "",
        "This is a post hoc extension; it does not change earlier results or verdicts.",
        "",
        "## Splits and eligibility",
        "",
    ]
    lines.extend(f"- {item}" for item in split_info)
    lines += [
        "- Overall scores use `complete == True` (equivalent to `incomplete == 0`) and positive USDC capital. "
        "Wallets need at least five estimation positions and three test positions.",
        "- H2.4a/b use `s18_wp2_makers.role_table`: separate taker and maker ROI = PnL / USDC traded, "
        "with the same five/three-market thresholds.",
        "",
        "## Results",
        "",
        "Empirical Bayes uses a normal-normal posterior mean. Its prior mean is the unweighted grand mean of "
        "wallet mean ROI; between-wallet variance is the observed variance of wallet means minus average "
        "within-wallet sampling variance, floored at zero. Estimation priors are fixed for test scores and "
        "permutations.",
        "",
        "Style adjustment subtracts the estimation-window mean ROI for the position's entry-price decile. "
        "Decile cutpoints and bucket means are learned only from estimation rows and applied unchanged to test "
        "rows. Both raw residual means and shrunk residual means are reported.",
        "",
        "The style-only null follows s28: positions/fills are held fixed and 1,000 outcome draws are made with "
        "independent markets and with one shared uniform per event. Since price-history files are unavailable, "
        "market outcome probabilities are proxied by the capital-weighted market average of position "
        "`entry_price`, converted to outcome-0 probability using position direction; missing proxies use 0.5. "
        "Thus the permutation is s28-style, not an exact reproduction of its 24-hour price-history null.",
        "",
        "“Zero-SD wallets” counts eligible estimation wallets whose within-wallet ROI variance is at most "
        f"{VAR_EPS:g}; `|raw t| > 1e6` also flags numerical explosions. Degenerate raw scores are excluded from "
        "rank correlations/permutation correlations when non-finite. Permutation p-values are the fraction of "
        "finite draws with rho at least the observed permutation rho.",
        "",
        "When the estimated between-wallet variance is zero, all EB posterior scores equal the prior mean; the "
        "corresponding rank correlation, tercile gap, and permutation p-value are not estimable and remain blank. "
        "No raw-score fallback is substituted.",
        "",
        "| " + " | ".join(label for _, label in columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in primary.itertuples(index=False):
        values = row._asdict()
        cells = []
        for field, _ in columns:
            value = values[field]
            if isinstance(value, (float, np.floating)):
                cells.append("" if not np.isfinite(value) else f"{value:.3f}")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "The CSV includes the unshrunk style-adjusted score, matched-wallet counts, non-finite score counts, "
        "prior moments, price-bucket counts, missing-proxy counts, and finite permutation draw counts.",
        "",
        "## Data note",
        "",
        "Inputs are the rebuilt files at `data/processed/positions.csv.gz`, "
        "`data/processed/nonus/positions.csv.gz`, and `data/processed/ge/positions.csv.gz`, joined to their "
        "respective saved market lists. No `data/raw/prices.csv` or other price-history file is read. The "
        "repository's General Election analysis is `s26_wp6_general.py` (with collection in "
        "`s25_wp6_collect.py`); its estimation window is all US Primaries/CPI markets, tested on all GE markets.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    cfg = load_config()
    P = cfg["paths"]
    us = load_sample("US Design 1", P["interim"] / "markets.csv", P["processed"])
    nonus = load_sample("Non-US", P["interim"] / "markets_nonus.csv", P["processed"] / "nonus")
    ge = load_sample("General Election", P["interim"] / "markets_ge.csv", P["processed"] / "ge")
    set_sample_split(us, cfg["measures"]["skill_split_quantile"])
    set_sample_split(nonus, 0.40)
    us_ge, ge = prepare_ge_estimation(us, ge)

    rng = np.random.default_rng(SEED)
    results = []
    results.extend(run_cohort(us, "US Design 1", None, rng))
    results.extend(run_cohort(nonus, "Non-US", None, rng))
    results.extend(run_cohort(ge, "General Election", us_ge, rng))
    table = pd.DataFrame(results)
    output_csv = P["output"] / "table_28_s29_shrinkage.csv"
    output_md = P["output"] / "s29_shrinkage_skill.md"
    table.to_csv(output_csv, index=False)

    split_info = [
        f"US Design 1: {int(us.markets['set'].eq('estimation').sum())} estimation / "
        f"{int(us.markets['set'].eq('test').sum())} evaluation markets, split at the configured "
        f"{cfg['measures']['skill_split_quantile']:.0%} resolution-date quantile (s07).",
        f"Non-US: {int(nonus.markets['set'].eq('estimation').sum())} earliest-resolving estimation / "
        f"{int(nonus.markets['set'].eq('test').sum())} later test markets (s17, 40/60 split).",
        f"General Election: all {len(us.markets)} US Primaries/CPI markets are estimation and all "
        f"{len(ge.markets)} GE markets are test, matching s26 WP6.",
    ]
    output_md.write_text(report_markdown(table, split_info))
    print(f"Saved {output_csv} and {output_md}")


if __name__ == "__main__":
    main()
