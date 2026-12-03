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
    fallback = pd.to_numeric(d["resolution_ts"], errors="coerce")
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
                        prior_markets: pd.DataFrame | None = None) -> pd.DataFrame:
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
    pos["outcome_available_ts"] = pos["condition_id"].astype(str).map(availability)
    pos = pos.dropna(subset=["outcome_available_ts", "roi"])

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
        prior_pos["outcome_available_ts"] = prior_pos["condition_id"].astype(str).map(prior_avail)
        prior_stats = wallet_stats(prior_pos, min_markets)
    else:
        prior_stats = wallet_stats(pos, min_markets)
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
    for i, row in d.iterrows():
        history = histories.get(str(row["wallet"]))
        if history is None:
            continue
        times, rois, _, _, _ = history
        eligible = rois[times < float(row["timestamp"])]
        if len(eligible) < min_markets:
            continue
        mean = float(np.mean(eligible))
        variance = float(np.var(eligible, ddof=1)) if len(eligible) > 1 else 0.0
        sampling_variance = variance / len(eligible)
        n[i] = len(eligible)
        raw[i] = mean
        eb[i] = posterior_mean(mean, sampling_variance, prior_mean, tau2)

    d["n_markets"] = n
    d["raw_mean_roi"] = raw
    d["eb_skill"] = eb
    d["prior_mean"] = prior_mean
    d["prior_variance"] = tau2
    d["skill_spec"] = "rolling_point_in_time"
    d["score_available_ts"] = d["timestamp"]
    d["outcome_leakage_detected"] = d["n_markets"].notna()
    return d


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

    audit = audit_trade_caches(pre_markets, root / "data" / "raw" / "trades")
    (out_dir / "pre_cache_audit.json").write_text(
        json.dumps({k: v for k, v in audit.items() if k != "market_rows"},
                   indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
