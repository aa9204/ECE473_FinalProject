"""Phase 1C: point-in-time and empirical-Bayes wallet skill specifications."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


def outcome_available_ts(markets: pd.DataFrame) -> dict[str, float]:
    """Map markets to verified observed close/availability timestamps.

    `closed_ts` is preferred. `resolution_ts` is used only as a fallback and
    `end_ts` is never used as an outcome-publication timestamp.
    """
    d = markets.copy()
    if "closed_ts" in d:
        available = pd.to_numeric(d["closed_ts"], errors="coerce")
    else:
        available = pd.Series(np.nan, index=d.index, dtype=float)
    fallback = (pd.to_numeric(d["resolution_ts"], errors="coerce")
                if "resolution_ts" in d
                else pd.Series(np.nan, index=d.index, dtype=float))
    available = available.fillna(fallback)
    return dict(zip(d["condition_id"].astype(str), available.astype(float)))


def fit_prior(stats: pd.DataFrame) -> tuple[float, float]:
    if stats.empty:
        return float("nan"), 0.0
    mean_col = "raw_mean_roi" if "raw_mean_roi" in stats else "mean"
    mu = float(stats[mean_col].mean())
    observed = float(stats[mean_col].var(ddof=1)) if len(stats) > 1 else 0.0
    tau2 = max(0.0, observed - float(stats["sampling_variance"].mean()))
    return mu, tau2


def posterior_mean(mean: float, sampling_variance: float,
                   prior_mean: float, tau2: float) -> float:
    if not np.isfinite(prior_mean):
        return float("nan")
    if tau2 <= 0 or not np.isfinite(tau2):
        return prior_mean
    reliability = tau2 / (tau2 + max(sampling_variance, 0.0))
    return prior_mean + reliability * (mean - prior_mean)


def wallet_stats(rows: pd.DataFrame, min_markets: int) -> pd.DataFrame:
    d = rows.dropna(subset=["roi"]).copy()
    d = d[d["capital"].gt(0)] if "capital" in d else d
    d = d[d["complete"].astype(bool)] if "complete" in d else d
    d = d.drop_duplicates(subset=["wallet", "condition_id"], keep="last")
    g = d.groupby("wallet").agg(
        n_markets=("condition_id", "nunique"),
        raw_mean_roi=("roi", "mean"),
        roi_variance=("roi", "var"),
    )
    g = g[g["n_markets"] >= min_markets].copy()
    g["roi_variance"] = g["roi_variance"].fillna(0.0).clip(lower=0.0)
    g["sampling_variance"] = g["roi_variance"] / g["n_markets"]
    return g


def fixed_pre_skill(pre_positions: pd.DataFrame, pre_markets: pd.DataFrame,
                    min_markets: int = 5) -> pd.DataFrame:
    d = pre_positions.copy()
    d["roi"] = pd.to_numeric(
        d["gross_roi"] if "gross_roi" in d else d["roi"], errors="coerce"
    )
    d["capital"] = pd.to_numeric(
        d["gross_capital"] if "gross_capital" in d else d["capital"], errors="coerce"
    )
    if "complete" not in d:
        d["complete"] = d["accounting_complete"].eq(1)
    d = d[d["complete"].astype(bool) & d["capital"].gt(0)].copy()

    availability = outcome_available_ts(pre_markets)
    d["outcome_available_ts"] = d["condition_id"].astype(str).map(availability)
    d = d.dropna(subset=["outcome_available_ts", "roi"])
    stats = wallet_stats(d, min_markets)
    if stats.empty:
        return pd.DataFrame(columns=[
            "raw_mean_roi", "n_markets", "prior_mean", "prior_variance", "eb_skill",
        ])
    prior_mean, tau2 = fit_prior(stats)
    stats["prior_mean"] = prior_mean
    stats["prior_variance"] = tau2
    stats["eb_skill"] = [
        posterior_mean(row.raw_mean_roi, row.sampling_variance, prior_mean, tau2)
        for row in stats.itertuples()
    ]
    stats["skill_spec"] = "fixed_pre"
    stats["score_available_ts"] = float("nan")
    return stats


def rolling_skill_scores(decisions: pd.DataFrame, historical_positions: pd.DataFrame,
                        historical_markets: pd.DataFrame, min_markets: int = 3,
                        prior_positions: pd.DataFrame | None = None,
                        prior_markets: pd.DataFrame | None = None,
                        availability_delay_seconds: float = 0.0) -> pd.DataFrame:
    """Attach rolling empirical-Bayes scores to decision rows."""
    d = decisions.reset_index(drop=True).copy()
    d["timestamp"] = pd.to_numeric(d["timestamp"], errors="coerce")
    pos = historical_positions.copy()
    pos["roi"] = pd.to_numeric(
        pos["gross_roi"] if "gross_roi" in pos else pos["roi"], errors="coerce"
    )
    pos["capital"] = pd.to_numeric(
        pos["gross_capital"] if "gross_capital" in pos else pos["capital"], errors="coerce"
    )
    if "complete" not in pos:
        pos["complete"] = pos["accounting_complete"].eq(1)
    pos = pos[pos["complete"].astype(bool) & pos["capital"].gt(0)].copy()
    availability = outcome_available_ts(historical_markets)
    availability = {cid: ts + availability_delay_seconds for cid, ts in availability.items()
                    if np.isfinite(ts)}
    pos["outcome_available_ts"] = pos["condition_id"].astype(str).map(availability)
    pos = pos.dropna(subset=["outcome_available_ts", "roi"])
    pos = pos.drop_duplicates(subset=["wallet", "condition_id"], keep="last")

    if prior_positions is not None:
        prior_pos = prior_positions.copy()
        prior_pos["roi"] = pd.to_numeric(
            prior_pos["gross_roi"] if "gross_roi" in prior_pos else prior_pos["roi"],
            errors="coerce",
        )
        prior_pos["capital"] = pd.to_numeric(
            prior_pos["gross_capital"] if "gross_capital" in prior_pos else prior_pos["capital"],
            errors="coerce",
        )
        if "complete" not in prior_pos:
            prior_pos["complete"] = prior_pos["accounting_complete"].eq(1)
        prior_pos = prior_pos[
            prior_pos["complete"].astype(bool) & prior_pos["capital"].gt(0)
        ].copy()
        prior_avail = outcome_available_ts(prior_markets)
        prior_avail = {cid: ts + availability_delay_seconds for cid, ts in prior_avail.items()
                       if np.isfinite(ts)}
        prior_pos["outcome_available_ts"] = prior_pos["condition_id"].astype(str).map(prior_avail)
        prior_stats = wallet_stats(prior_pos, min_markets)
    else:
        earliest_decision = float(pd.to_numeric(d["timestamp"], errors="coerce").min())
        eligible_prior = pos[pos["outcome_available_ts"] < earliest_decision].copy()
        prior_stats = wallet_stats(eligible_prior, min_markets)
    prior_mean, tau2 = fit_prior(prior_stats)

    pos = pos.sort_values(["wallet", "outcome_available_ts", "condition_id"])
    histories: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
    for wallet, group in pos.groupby("wallet", sort=False):
        g = group.sort_values("outcome_available_ts")
        times = g["outcome_available_ts"].to_numpy(float)
        rois = g["roi"].to_numpy(float)
        histories[str(wallet)] = (times, rois,
                                  np.array([wallet] * len(g)), np.array([]), np.array([]))

    n = np.full(len(d), np.nan)
    raw = np.full(len(d), np.nan)
    eb = np.full(len(d), np.nan)
    prior_means = np.full(len(d), np.nan)
    prior_variances = np.full(len(d), np.nan)
    prior_pos_for_decisions = prior_pos if prior_positions is not None else pos
    prior_avail_for_decisions = (
        outcome_available_ts(prior_markets) if prior_positions is not None
        else availability
    )
    prior_avail_for_decisions = {
        cid: ts + availability_delay_seconds
        for cid, ts in prior_avail_for_decisions.items()
        if np.isfinite(ts)
    }
    prior_pos_for_decisions = prior_pos_for_decisions.copy()
    prior_pos_for_decisions["outcome_available_ts"] = (
        prior_pos_for_decisions["condition_id"].astype(str).map(
            prior_avail_for_decisions
        )
    )
    prior_pos_for_decisions = prior_pos_for_decisions.dropna(
        subset=["outcome_available_ts", "roi"]
    )
    prior_pos_for_decisions = prior_pos_for_decisions.drop_duplicates(
        subset=["wallet", "condition_id"], keep="last"
    )
    distinct_prior_availability = np.sort(
        prior_pos_for_decisions["outcome_available_ts"].dropna().unique()
    )
    prior_cache: dict[float, tuple[float, float]] = {}
    for i, row in d.iterrows():
        history = histories.get(str(row["wallet"]))
        if history is None:
            continue
        times, rois, _, _, _ = history
        eligible = rois[times < float(row["timestamp"])]
        if len(eligible) < min_markets:
            continue
        cutoff_index = int(np.searchsorted(
            distinct_prior_availability, float(row["timestamp"]),
            side="left",
        ))
        eligible_availability = (
            distinct_prior_availability[:cutoff_index]
            if cutoff_index > 0 else np.array([], dtype=float)
        )
        if len(eligible_availability):
            cache_key = float(eligible_availability[-1])
        else:
            cache_key = float("-inf")
        if cache_key not in prior_cache:
            if len(eligible_availability):
                eligible_prior = prior_pos_for_decisions[
                    prior_pos_for_decisions["outcome_available_ts"]
                    <= cache_key
                ]
            else:
                eligible_prior = prior_pos_for_decisions.iloc[0:0]
            prior_stats = wallet_stats(eligible_prior, min_markets)
            prior_cache[cache_key] = fit_prior(prior_stats)
        decision_prior_mean, decision_tau2 = prior_cache[cache_key]
        prior_means[i] = decision_prior_mean
        prior_variances[i] = decision_tau2
        if not np.isfinite(decision_prior_mean):
            continue
        mean = float(np.mean(eligible))
        variance = float(np.var(eligible, ddof=1)) if len(eligible) > 1 else 0.0
        sampling_variance = variance / len(eligible)
        n[i] = len(eligible)
        raw[i] = mean
        eb[i] = posterior_mean(mean, sampling_variance,
                               decision_prior_mean, decision_tau2)

    d["n_markets"] = n
    d["raw_mean_roi"] = raw
    d["eb_skill"] = eb
    d["prior_mean"] = prior_means
    d["prior_variance"] = prior_variances
    d["skill_spec"] = "rolling_point_in_time"
    d["score_available_ts"] = d["timestamp"]
    d["outcome_leakage_detected"] = d["n_markets"].notna()
    return d


def fit_entry_price_style(training_positions: pd.DataFrame) -> dict:
    """Fit decile entry-price benchmarks using training observations only."""
    d = training_positions.copy()
    d["roi"] = pd.to_numeric(
        d["gross_roi"] if "gross_roi" in d else d["roi"], errors="coerce"
    )
    d["entry_price"] = pd.to_numeric(d.get("entry_price"), errors="coerce")
    d = d.dropna(subset=["roi", "entry_price"])
    d = d[d["entry_price"].between(0, 1)]
    if d.empty:
        return {"cutpoints": np.array([]), "bucket_means": {}, "grand_mean": 0.0}
    cutpoints = np.unique(np.quantile(d["entry_price"].to_numpy(float),
                                      np.arange(0.1, 1.0, 0.1)))
    buckets = np.searchsorted(cutpoints, d["entry_price"].to_numpy(float),
                              side="right")
    d["_bucket"] = buckets
    bucket_means = d.groupby("_bucket")["roi"].mean().to_dict()
    return {
        "cutpoints": cutpoints,
        "bucket_means": {int(k): float(v) for k, v in bucket_means.items()},
        "grand_mean": float(d["roi"].mean()),
    }


def style_residual(positions: pd.DataFrame, style: dict) -> pd.DataFrame:
    d = positions.copy()
    base_roi = pd.to_numeric(
        d["gross_roi"] if "gross_roi" in d else d["roi"], errors="coerce"
    ).to_numpy(float)
    price = pd.to_numeric(d.get("entry_price"), errors="coerce").to_numpy(float)
    cutpoints = style["cutpoints"]
    buckets = np.zeros(len(d), dtype=int)
    valid = np.isfinite(price) & (price >= 0) & (price <= 1)
    buckets[valid] = np.searchsorted(cutpoints, price[valid], side="right")
    expected = np.full(len(d), style["grand_mean"], dtype=float)
    for bucket, mean in style["bucket_means"].items():
        expected[valid & (buckets == bucket)] = mean
    d["style_roi"] = base_roi - expected
    return d


def rolling_style_skill_scores(decisions: pd.DataFrame,
                               historical_positions: pd.DataFrame,
                               historical_markets: pd.DataFrame,
                               prior_positions: pd.DataFrame,
                               prior_markets: pd.DataFrame,
                               min_markets: int = 3,
                               availability_delay_seconds: float = 0.0) -> pd.DataFrame:
    """Rolling gross-ROI and entry-price-style-adjusted EB specifications."""
    prior_pos = prior_positions.copy()
    prior_pos["gross_roi"] = pd.to_numeric(
        prior_pos["gross_roi"] if "gross_roi" in prior_pos else prior_pos["roi"],
        errors="coerce",
    )
    prior_avail = outcome_available_ts(prior_markets)
    prior_avail = {cid: ts + availability_delay_seconds for cid, ts in prior_avail.items()
                   if np.isfinite(ts)}
    prior_pos["outcome_available_ts"] = prior_pos["condition_id"].astype(str).map(prior_avail)
    prior_pos = prior_pos.dropna(subset=["outcome_available_ts", "gross_roi", "entry_price"])
    prior_pos = prior_pos[
        (prior_pos["complete"].astype(bool)
         if "complete" in prior_pos
         else prior_pos.get("accounting_complete",
                            pd.Series(1, index=prior_pos.index)).eq(1))
        & pd.to_numeric(prior_pos["gross_capital"], errors="coerce").gt(0)
    ].copy()
    style = fit_entry_price_style(prior_pos)
    prior_pos = style_residual(prior_pos, style)

    pos = historical_positions.copy()
    pos["gross_roi"] = pd.to_numeric(
        pos["gross_roi"] if "gross_roi" in pos else pos["roi"], errors="coerce",
    )
    pos["entry_price"] = pd.to_numeric(pos["entry_price"], errors="coerce")
    availability = outcome_available_ts(historical_markets)
    availability = {cid: ts + availability_delay_seconds for cid, ts in availability.items()
                    if np.isfinite(ts)}
    pos["outcome_available_ts"] = pos["condition_id"].astype(str).map(availability)
    pos = pos.dropna(subset=["outcome_available_ts", "gross_roi"])
    pos = pos.drop_duplicates(subset=["wallet", "condition_id"], keep="last")
    pos = pos[
        (pos["complete"].astype(bool)
         if "complete" in pos
         else pos.get("accounting_complete",
                      pd.Series(1, index=pos.index)).eq(1))
        & pd.to_numeric(
            pos["gross_capital"] if "gross_capital" in pos else pos["capital"],
            errors="coerce",
        ).gt(0)
    ].copy()
    pos = style_residual(pos, style)

    gross = rolling_skill_scores(
        decisions, pos,
        historical_markets, min_markets=min_markets,
        prior_positions=prior_pos,
        prior_markets=prior_markets,
        availability_delay_seconds=availability_delay_seconds,
    )
    gross = gross.rename(columns={"eb_skill": "gross_eb_skill",
                                  "raw_mean_roi": "gross_raw_mean_roi"})

    style_pos = pos.rename(columns={"style_roi": "roi"})
    style_prior_stats = wallet_stats(prior_pos.rename(columns={"style_roi": "roi"}),
                                     min_markets)
    style_prior_mean, style_tau2 = fit_prior(style_prior_stats)
    style_pos = style_pos.sort_values(["wallet", "outcome_available_ts", "condition_id"])
    histories = {}
    for wallet, group in style_pos.groupby("wallet", sort=False):
        g = group.sort_values("outcome_available_ts")
        histories[str(wallet)] = (
            g["outcome_available_ts"].to_numpy(float),
            g["roi"].to_numpy(float),
        )
    d = gross.copy()
    n = np.full(len(d), np.nan)
    raw = np.full(len(d), np.nan)
    eb = np.full(len(d), np.nan)
    for i, row in d.iterrows():
        history = histories.get(str(row["wallet"]))
        if history is None:
            continue
        times, values = history
        eligible = values[times < float(row["timestamp"])]
        if len(eligible) < min_markets:
            continue
        mean = float(np.mean(eligible))
        variance = float(np.var(eligible, ddof=1)) if len(eligible) > 1 else 0.0
        n[i] = len(eligible)
        raw[i] = mean
        eb[i] = posterior_mean(mean, variance / len(eligible),
                               style_prior_mean, style_tau2)
    d["style_n_markets"] = n
    d["style_adjusted_raw_mean_roi"] = raw
    d["style_adjusted_eb_skill"] = eb
    d["style_prior_mean"] = style_prior_mean
    d["style_prior_variance"] = style_tau2
    d["style_cutpoints"] = json.dumps(style["cutpoints"].tolist())
    d["style_spec"] = "rolling_entry_price_decile_style_adjusted_v1"
    return d


def minimum_history_diagnostics(decisions: pd.DataFrame,
                               historical_positions: pd.DataFrame,
                               historical_markets: pd.DataFrame,
                               thresholds: tuple[int, ...] = (3, 5, 10, 20),
                               availability_delay_seconds: float = 0.0) -> pd.DataFrame:
    """Report rolling eligibility and distinct-event history diagnostics."""
    pos = historical_positions.copy()
    pos["roi"] = pd.to_numeric(
        pos["gross_roi"] if "gross_roi" in pos else pos["roi"], errors="coerce"
    )
    pos["capital"] = pd.to_numeric(
        pos["gross_capital"] if "gross_capital" in pos else pos["capital"],
        errors="coerce",
    )
    if "complete" not in pos:
        pos["complete"] = pos["accounting_complete"].eq(1)
    pos = pos[pos["complete"].astype(bool) & pos["capital"].gt(0)].copy()
    availability = outcome_available_ts(historical_markets)
    availability = {cid: ts + availability_delay_seconds for cid, ts in availability.items()
                    if np.isfinite(ts)}
    pos["outcome_available_ts"] = pos["condition_id"].astype(str).map(availability)
    pos = pos.dropna(subset=["outcome_available_ts", "roi"])
    pos = pos.drop_duplicates(subset=["wallet", "condition_id"], keep="last")
    market_events = historical_markets.copy()
    event_col = "event_slug" if "event_slug" in market_events else "condition_id"
    event_map = dict(zip(market_events["condition_id"].astype(str),
                         market_events[event_col].fillna(market_events["condition_id"]).astype(str)))
    pos["event_slug"] = pos["condition_id"].astype(str).map(event_map)
    pos = pos.sort_values(["wallet", "outcome_available_ts", "condition_id"])

    rows = []
    decision_times = decisions[["wallet", "timestamp"]].drop_duplicates()
    histories = {}
    for wallet, group in pos.groupby("wallet", sort=False):
        g = group.sort_values(["outcome_available_ts", "condition_id"])
        histories[str(wallet)] = (
            g["outcome_available_ts"].to_numpy(float),
            g["condition_id"].astype(str).to_numpy(),
            g["event_slug"].astype(str).to_numpy(),
            g["roi"].to_numpy(float),
        )
    for threshold in thresholds:
        covered = 0
        covered_wallets = set()
        market_counts = []
        event_counts = []
        variances = []
        for row in decision_times.itertuples(index=False):
            history = histories.get(str(row.wallet))
            if history is None:
                continue
            times, condition_ids, event_slugs, rois = history
            eligible = np.searchsorted(times, float(row.timestamp), side="left")
            if eligible == 0:
                continue
            eligible_ids = condition_ids[:eligible]
            n = len(np.unique(eligible_ids))
            if n >= threshold:
                covered += 1
                covered_wallets.add(str(row.wallet))
                market_counts.append(n)
                event_counts.append(len(np.unique(event_slugs[:eligible])))
                eligible_rois = rois[:eligible]
                if len(np.unique(eligible_ids)) > 1:
                    variances.append(float(np.var(eligible_rois, ddof=1)))
        rows.append({
            "minimum_markets": threshold,
            "decision_rows": len(decision_times),
            "covered_decisions": covered,
            "coverage": covered / len(decision_times) if len(decision_times) else 0.0,
            "covered_wallets": len(covered_wallets),
            "median_history_markets": float(np.median(market_counts)) if market_counts else np.nan,
            "median_distinct_events": float(np.median(event_counts)) if event_counts else np.nan,
            "mean_distinct_events": float(np.mean(event_counts)) if event_counts else np.nan,
            "median_history_roi_variance": float(np.median(variances)) if variances else np.nan,
        })
    return pd.DataFrame(rows)


def accounting_eligibility_diagnostics(pre_positions: pd.DataFrame,
                                       sample_positions: pd.DataFrame) -> dict:
    d = sample_positions.copy()
    total_positions = len(d)
    total_wallets = d["wallet"].nunique()
    reasons = {}
    if "complete" in d:
        incomplete = ~d["complete"].astype(bool)
        reasons["legacy_incomplete"] = int(incomplete.sum())
    elif "accounting_complete" in d:
        incomplete = ~d["accounting_complete"].eq(1)
        reasons["accounting_incomplete"] = int(incomplete.sum())
    capital_col = "gross_capital" if "gross_capital" in d else "capital"
    reasons["nonpositive_or_missing_capital"] = int(
        (~pd.to_numeric(d[capital_col], errors="coerce").gt(0)).sum()
    )
    eligible = d
    if "complete" in d:
        eligible = eligible[eligible["complete"].astype(bool)]
    elif "accounting_complete" in d:
        eligible = eligible[eligible["accounting_complete"].eq(1)]
    eligible = eligible[pd.to_numeric(
        eligible[capital_col], errors="coerce"
    ).gt(0)]
    return {
        "total_positions": total_positions,
        "total_wallets": total_wallets,
        "eligible_positions": len(eligible),
        "eligible_wallets": int(eligible["wallet"].nunique()),
        "excluded_positions": total_positions - len(eligible),
        "excluded_wallets": len(set(d["wallet"]) - set(eligible["wallet"])),
        **reasons,
    }


def audit_trade_caches(markets: pd.DataFrame, raw_dir: Path) -> dict:
    market_ids = markets["condition_id"].astype(str)
    missing_done = missing_files = bad_json_lines = empty_all = empty_taker = 0
    all_total = taker_total = 0
    page_metadata = 0
    rows = []
    for cid in market_ids:
        done = raw_dir / f"{cid}.done"
        all_path = raw_dir / f"{cid}__all.jsonl"
        taker_path = raw_dir / f"{cid}__taker.jsonl"
        if not done.exists():
            missing_done += 1
        if not all_path.exists() or not taker_path.exists():
            missing_files += 1
            continue
        all_count = taker_count = 0
        for path, counter_name in ((all_path, "all"), (taker_path, "taker")):
            count = 0
            for line in path.open("rb"):
                if not line.strip():
                    continue
                count += 1
                try:
                    json.loads(line)
                except json.JSONDecodeError:
                    bad_json_lines += 1
            if counter_name == "all":
                all_count = count
            else:
                taker_count = count
        all_total += all_count
        taker_total += taker_count
        if all_count == 0:
            empty_all += 1
        if taker_count == 0:
            empty_taker += 1
        page_dir = raw_dir / ".pages" / cid
        if page_dir.exists():
            page_metadata += sum(1 for p in page_dir.rglob("*") if p.is_file())
        rows.append({
            "condition_id": cid,
            "done": done.exists(),
            "all_rows": all_count,
            "taker_rows": taker_count,
            "page_metadata_files": page_metadata,
        })
    return {
        "markets": int(len(market_ids)),
        "missing_done": missing_done,
        "missing_files": missing_files,
        "bad_json_lines": bad_json_lines,
        "empty_all": empty_all,
        "empty_taker": empty_taker,
        "all_rows": all_total,
        "taker_rows": taker_total,
        "page_metadata_files": page_metadata,
        "pagination_complete": bool(page_metadata > 0),
        "market_rows": rows,
    }


def main() -> None:
    """Write offline Phase 1C tables; no data collection is performed."""
    root = Path(__file__).resolve().parents[1]
    interim = root / "data" / "interim"
    corrected = root / "data" / "processed" / "corrected" / "phase1b.v1"
    out_dir = root / "output" / "phase1c"
    out_dir.mkdir(parents=True, exist_ok=True)

    market_files = {
        "US": interim / "markets.csv",
        "Non-US": interim / "markets_nonus.csv",
        "GE": interim / "markets_ge.csv",
        "Pre": interim / "markets_pre.csv",
    }
    loaded = {}
    for name, path in market_files.items():
        suffix = {"US": "us", "Non-US": "nonus", "GE": "ge", "Pre": "pre"}[name]
        markets = pd.read_csv(
            path, dtype={"condition_id": str, "token_0": str, "token_1": str}
        )
        positions = pd.read_csv(
            corrected / suffix / "positions.csv.gz",
            dtype={"wallet": str, "condition_id": str},
        )
        if "gross_roi" not in positions:
            positions["gross_roi"] = positions["roi"]
        if "gross_capital" not in positions:
            positions["gross_capital"] = positions["capital"]
        loaded[name] = (markets, positions)

    pre_markets, pre_positions = loaded["Pre"]
    fixed = fixed_pre_skill(pre_positions, pre_markets, min_markets=5)
    fixed.reset_index().to_csv(out_dir / "fixed_pre_skill.csv", index=False)

    rows = []
    pre_wallets = set(pre_positions["wallet"].dropna().astype(str))
    for name in ("US", "Non-US", "GE", "Pre"):
        markets, positions = loaded[name]
        wallets = set(positions["wallet"].dropna().astype(str))
        overlap = wallets & pre_wallets
        overlap_fixed = overlap & set(fixed.index.astype(str))
        rows.append({
            "sample": name,
            "markets": int(len(markets)),
            "positions": int(len(positions)),
            "wallets": int(len(wallets)),
            "pre_period_wallet_overlap": int(len(overlap)),
            "fixed_pre_score_overlap": int(len(overlap_fixed)),
        })
    summary = pd.DataFrame(rows)
    summary.to_csv(out_dir / "wallet_overlap_summary.csv", index=False)

    for name in ("US", "Non-US", "GE"):
        markets, positions = loaded[name]
        fills = pd.read_csv(
            corrected / {"US": "us", "Non-US": "nonus", "GE": "ge"}[name] / "fills.csv.gz",
            dtype={"wallet": str, "condition_id": str},
        )
        fills = fills[fills["self_trade"].eq(0)].copy()
        decisions = fills[["wallet", "timestamp"]].drop_duplicates().copy()
        historical_positions = pd.concat(
            [pre_positions, positions], ignore_index=True
        )
        historical_markets = pd.concat(
            [pre_markets, markets], ignore_index=True
        )
        rolling = rolling_skill_scores(
            decisions,
            historical_positions,
            historical_markets,
            min_markets=3,
            prior_positions=pre_positions,
            prior_markets=pre_markets,
        )
        rolling.to_csv(out_dir / f"{name.lower().replace('-', '_')}_rolling_skill.csv", index=False)
        style = rolling_style_skill_scores(
            decisions,
            historical_positions,
            historical_markets,
            pre_positions,
            pre_markets,
            min_markets=3,
        )
        style.to_csv(
            out_dir / f"{name.lower().replace('-', '_')}_rolling_style_skill.csv",
            index=False,
        )
        history = minimum_history_diagnostics(
            decisions, historical_positions, historical_markets,
            thresholds=(3, 5, 10, 20),
        )
        history["sample"] = name
        history.to_csv(
            out_dir / f"{name.lower().replace('-', '_')}_minimum_history_diagnostics.csv",
            index=False,
        )
        sensitivity_rows = [{
            "sample": name,
            "delay_seconds": 0,
            "covered_decisions": int(rolling["eb_skill"].notna().sum()),
            "coverage": float(rolling["eb_skill"].notna().mean()),
        }]
        for delay_hours in (1, 24, 48):
            delayed = rolling_skill_scores(
                decisions,
                historical_positions,
                historical_markets,
                min_markets=3,
                prior_positions=pre_positions,
                prior_markets=pre_markets,
                availability_delay_seconds=delay_hours * 3600,
            )
            sensitivity_rows.append({
                "sample": name,
                "delay_seconds": delay_hours * 3600,
                "covered_decisions": int(delayed["eb_skill"].notna().sum()),
                "coverage": float(delayed["eb_skill"].notna().mean()),
            })
        pd.DataFrame(sensitivity_rows).to_csv(
            out_dir / f"{name.lower().replace('-', '_')}_availability_sensitivity.csv",
            index=False,
        )

    accounting_rows = []
    for name, suffix in (("US", "us"), ("Non-US", "nonus"), ("GE", "ge"), ("Pre", "pre")):
        positions = pd.read_csv(
            corrected / suffix / "positions.csv.gz",
            dtype={"wallet": str, "condition_id": str},
        )
        accounting_rows.append({
            "sample": name,
            **accounting_eligibility_diagnostics(pre_positions, positions),
        })
    pd.DataFrame(accounting_rows).to_csv(
        out_dir / "accounting_eligibility_diagnostics.csv",
        index=False,
    )

    audit = audit_trade_caches(pre_markets, root / "data" / "raw" / "trades")
    (out_dir / "pre_cache_audit.json").write_text(
        json.dumps({k: v for k, v in audit.items() if k != "market_rows"},
                   indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
