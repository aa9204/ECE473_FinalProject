"""Adversarial preflight: wallet-level audit of Stage 1 skill detection.

Reconstructs point-in-time ROI_t and empirical-Bayes (eb_skill) timelines,
cross-sectional percentile ranks, and detection latency/vulnerability metrics
for 10 high-ROI_t Non-US wallets and 10 matched ordinary wallets.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from s31_dynamic_skill import fit_prior, outcome_available_ts, posterior_mean  # noqa: E402
from s34_phase1e_estimator_robustness import original_roi_tstat  # noqa: E402

MIN_HISTORY_FIXED = 5
MIN_HISTORY_ROLLING = 3
NEAR_ZERO_SD = 1e-12


def prepare_eligible_positions(
    positions: pd.DataFrame,
    markets: pd.DataFrame,
) -> pd.DataFrame:
    """Filter to complete, positive-capital positions with outcome availability."""
    d = positions.copy()
    d["gross_pnl"] = pd.to_numeric(
        d["gross_pnl"] if "gross_pnl" in d else d["pnl"], errors="coerce"
    )
    d["gross_capital"] = pd.to_numeric(
        d["gross_capital"] if "gross_capital" in d else d["capital"], errors="coerce"
    )
    d["gross_roi"] = d["gross_pnl"] / d["gross_capital"]
    if "complete" in d:
        d = d[d["complete"].astype(bool)]
    elif "accounting_complete" in d:
        d = d[d["accounting_complete"].eq(1)]
    d = d[d["gross_capital"].gt(0)].copy()

    avail = outcome_available_ts(markets)
    d["outcome_available_ts"] = d["condition_id"].astype(str).map(avail)
    m_meta = markets.drop_duplicates("condition_id").set_index("condition_id")
    if "event_slug" in m_meta:
        d["event_slug"] = (
            d["condition_id"].astype(str).map(m_meta["event_slug"]).fillna(d["condition_id"])
        )
    else:
        d["event_slug"] = d["condition_id"].astype(str)
    if "question" in m_meta:
        d["question"] = d["condition_id"].astype(str).map(m_meta["question"]).fillna("")
    else:
        d["question"] = ""
    d = d.dropna(subset=["outcome_available_ts", "gross_roi"]).copy()
    d = d.sort_values(["wallet", "outcome_available_ts", "condition_id"])
    d = d.drop_duplicates(subset=["wallet", "condition_id"], keep="last").copy()
    return d


def select_wallet_case_studies(
    positions: pd.DataFrame,
    markets: pd.DataFrame,
    cutoff_ts: float,
    n_high: int = 10,
    min_markets: int = MIN_HISTORY_FIXED,
) -> pd.DataFrame:
    """Select top-n_high ROI_t wallets at cutoff_ts and 1-to-1 matched ordinary wallets.

    Selection uses strictly information available before cutoff_ts
    (outcome_available_ts < cutoff_ts). Ordinary wallets are drawn from the
    interquartile range [q25, q75] of eligible ROI_t scores and matched without
    replacement on log1p(n_hist), log1p(hist_n_exec), and log1p(hist_capital).
    """
    pos = prepare_eligible_positions(positions, markets)
    hist = pos[pos["outcome_available_ts"] < float(cutoff_ts)].copy()

    g = (
        hist.groupby("wallet", sort=False)
        .agg(
            n_hist_markets=("condition_id", "nunique"),
            n_hist_events=("event_slug", "nunique"),
            hist_mean_roi=("gross_roi", "mean"),
            hist_sd_roi=("gross_roi", "std"),
            hist_roi_t=("gross_roi", original_roi_tstat),
            hist_capital=("gross_capital", "sum"),
            hist_gross_pnl=("gross_pnl", "sum"),
            hist_volume_usdc=("volume_usdc", "sum"),
            hist_n_exec=("n_exec", "sum"),
        )
        .reset_index()
    )
    elig = g[(g["n_hist_markets"] >= min_markets) & g["hist_roi_t"].notna()].copy()
    if len(elig) < 2 * n_high:
        raise ValueError(
            f"Not enough eligible wallets ({len(elig)}) to select {n_high} pairs."
        )

    high = (
        elig.sort_values(["hist_roi_t", "wallet"], ascending=[False, True])
        .head(n_high)
        .copy()
    )
    high["group"] = "high_roi_t"
    high["pair_id"] = np.arange(1, len(high) + 1)
    high["match_distance"] = 0.0

    q25, q75 = elig["hist_roi_t"].quantile([0.25, 0.75])
    pool = elig[
        (elig["hist_roi_t"] >= q25)
        & (elig["hist_roi_t"] <= q75)
        & (~elig["wallet"].isin(high["wallet"]))
    ].copy()

    match_cols = ["n_hist_markets", "hist_n_exec", "hist_capital"]
    for col in match_cols:
        vals = np.log1p(elig[col].to_numpy(float))
        mu = float(vals.mean())
        sd = float(vals.std()) or 1.0
        high[f"_z_{col}"] = (np.log1p(high[col].to_numpy(float)) - mu) / sd
        pool[f"_z_{col}"] = (np.log1p(pool[col].to_numpy(float)) - mu) / sd

    used: set[str] = set()
    matched_rows = []
    for _, h in high.iterrows():
        cand = pool[~pool["wallet"].isin(used)]
        dist = np.sqrt(
            sum((cand[f"_z_{col}"] - h[f"_z_{col}"]) ** 2 for col in match_cols)
        )
        best_idx = dist.idxmin()
        m_row = cand.loc[best_idx].copy()
        used.add(str(m_row["wallet"]))
        m_row["group"] = "matched_ordinary"
        m_row["pair_id"] = int(h["pair_id"])
        m_row["match_distance"] = float(dist.loc[best_idx])
        matched_rows.append(m_row)

    matched = pd.DataFrame(matched_rows)
    drop_z = [f"_z_{col}" for col in match_cols]
    out = pd.concat([high.drop(columns=drop_z), matched.drop(columns=drop_z)], ignore_index=True)

    # Post-cutoff descriptive counts (strictly for reporting, never selection).
    fut = pos[pos["entry_ts"] > float(cutoff_ts)]
    fut_agg = (
        fut.groupby("wallet", sort=False)
        .agg(
            n_fut_markets=("condition_id", "nunique"),
            fut_capital=("gross_capital", "sum"),
            fut_gross_pnl=("gross_pnl", "sum"),
        )
        .reset_index()
    )
    out = out.merge(fut_agg, on="wallet", how="left")
    out["n_fut_markets"] = out["n_fut_markets"].fillna(0).astype(int)
    out["fut_capital"] = out["fut_capital"].fillna(0.0)
    out["fut_gross_pnl"] = out["fut_gross_pnl"].fillna(0.0)
    out["cutoff_ts"] = float(cutoff_ts)
    out["selection_rank_roi_t"] = np.where(
        out["group"] == "high_roi_t", out["pair_id"], np.nan
    )
    return out.sort_values(["pair_id", "group"]).reset_index(drop=True)


@dataclass
class CrossSectionState:
    roi_t_sorted: np.ndarray
    eb_sorted: np.ndarray
    prior_mean: float
    prior_variance: float


def build_cross_sectional_cache(
    positions: pd.DataFrame,
    markets: pd.DataFrame,
    query_timestamps: np.ndarray,
    min_markets: int = MIN_HISTORY_ROLLING,
    prior_positions: pd.DataFrame | None = None,
    prior_markets: pd.DataFrame | None = None,
) -> tuple[dict[float, CrossSectionState], np.ndarray]:
    """Precompute sorted cross-sectional ROI_t and eb_skill at each resolution state."""
    pos = prepare_eligible_positions(positions, markets)
    if prior_positions is not None and prior_markets is not None:
        prior_pos = prepare_eligible_positions(prior_positions, prior_markets)
    else:
        prior_pos = pos

    distinct_avail = np.sort(
        np.unique(
            np.concatenate([
                pos["outcome_available_ts"].to_numpy(float),
                prior_pos["outcome_available_ts"].to_numpy(float),
            ])
        )
    )
    # Map each query timestamp to the latest outcome_available_ts strictly < t.
    needed_keys: set[float] = set()
    for ts in np.unique(query_timestamps):
        idx = int(np.searchsorted(distinct_avail, float(ts), side="left"))
        key = float(distinct_avail[idx - 1]) if idx > 0 else float("-inf")
        needed_keys.add(key)

    cache: dict[float, CrossSectionState] = {}
    for key in sorted(needed_keys):
        if key == float("-inf"):
            cache[key] = CrossSectionState(
                roi_t_sorted=np.array([], dtype=float),
                eb_sorted=np.array([], dtype=float),
                prior_mean=float("nan"),
                prior_variance=0.0,
            )
            continue

        sub = pos[pos["outcome_available_ts"] <= key]
        g = sub.groupby("wallet", sort=False).agg(
            n_markets=("condition_id", "nunique"),
            raw_mean_roi=("gross_roi", "mean"),
            roi_variance=("gross_roi", "var"),
        )
        g = g[g["n_markets"] >= min_markets].copy()
        if g.empty:
            cache[key] = CrossSectionState(
                roi_t_sorted=np.array([], dtype=float),
                eb_sorted=np.array([], dtype=float),
                prior_mean=float("nan"),
                prior_variance=0.0,
            )
            continue

        g["roi_variance"] = g["roi_variance"].fillna(0.0).clip(lower=0.0)
        g["sampling_variance"] = g["roi_variance"] / g["n_markets"]
        sd = np.sqrt(g["roi_variance"])
        valid_t = sd > NEAR_ZERO_SD
        roi_t_vals = (
            g.loc[valid_t, "raw_mean_roi"]
            / (sd.loc[valid_t] / np.sqrt(g.loc[valid_t, "n_markets"]))
        ).to_numpy(float)
        roi_t_vals = np.sort(roi_t_vals[np.isfinite(roi_t_vals)])

        p_sub = prior_pos[prior_pos["outcome_available_ts"] <= key]
        pg = p_sub.groupby("wallet", sort=False).agg(
            n_markets=("condition_id", "nunique"),
            raw_mean_roi=("gross_roi", "mean"),
            roi_variance=("gross_roi", "var"),
        )
        pg = pg[pg["n_markets"] >= min_markets].copy()
        pg["roi_variance"] = pg["roi_variance"].fillna(0.0).clip(lower=0.0)
        pg["sampling_variance"] = pg["roi_variance"] / pg["n_markets"]
        mu, tau2 = fit_prior(pg)
        if np.isfinite(mu):
            if tau2 <= 0 or not np.isfinite(tau2):
                eb_vals = np.full(len(g), mu, dtype=float)
            else:
                rel = tau2 / (tau2 + g["sampling_variance"].to_numpy(float))
                eb_vals = mu + rel * (g["raw_mean_roi"].to_numpy(float) - mu)
            eb_vals = np.sort(eb_vals[np.isfinite(eb_vals)])
        else:
            eb_vals = np.array([], dtype=float)

        cache[key] = CrossSectionState(
            roi_t_sorted=roi_t_vals,
            eb_sorted=eb_vals,
            prior_mean=mu,
            prior_variance=tau2,
        )
    return cache, distinct_avail


def percentile_and_rank(sorted_vals: np.ndarray, value: float) -> tuple[float, float, int]:
    """Return (1-based rank from top, percentile in [0, 1], total N)."""
    n = len(sorted_vals)
    if n == 0 or not np.isfinite(value):
        return float("nan"), float("nan"), n
    le_count = int(np.searchsorted(sorted_vals, value, side="right"))
    gt_count = n - le_count
    rank_from_top = gt_count + 1
    pct = le_count / n
    return float(rank_from_top), float(pct), n


def reconstruct_wallet_timelines(
    selection_df: pd.DataFrame,
    executions: pd.DataFrame,
    positions: pd.DataFrame,
    markets: pd.DataFrame,
    pit_rolling: pd.DataFrame | None = None,
    prior_positions: pd.DataFrame | None = None,
    prior_markets: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Reconstruct chronological execution-level timelines with PIT scores and ranks."""
    selected_wallets = set(selection_df["wallet"].astype(str))
    meta_map = selection_df.set_index("wallet")[["group", "pair_id"]].to_dict("index")

    pos_elig = prepare_eligible_positions(positions, markets)
    pos_all = positions[positions["wallet"].isin(selected_wallets)].copy()
    avail_map = outcome_available_ts(markets)
    m_meta = markets.drop_duplicates("condition_id").set_index("condition_id")

    ex = executions[executions["wallet"].isin(selected_wallets)].copy()
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce")
    ex = ex.sort_values(["wallet", "timestamp", "execution_sequence", "condition_id"]).reset_index(drop=True)

    # Cross-sectional cache across all eligible positions in the universe.
    cs_cache, distinct_avail = build_cross_sectional_cache(
        positions, markets, ex["timestamp"].to_numpy(float),
        min_markets=MIN_HISTORY_ROLLING,
        prior_positions=prior_positions,
        prior_markets=prior_markets,
    )

    # Selected wallet histories of eligible resolved positions.
    sel_hist = {
        w: g.sort_values(["outcome_available_ts", "condition_id"])
        for w, g in pos_elig[pos_elig["wallet"].isin(selected_wallets)].groupby("wallet", sort=False)
    }

    # Merge position-level summary fields onto executions.
    pos_cols = [
        "wallet", "condition_id", "direction", "entry_ts", "exit_ts",
        "entry_price", "gross_capital", "gross_pnl", "gross_roi",
        "outcome0", "winning_index", "correct", "complete",
        "incomplete_terminal", "incomplete_path", "accounting_coverage",
        "episode_count",
    ]
    pos_cols = [c for c in pos_cols if c in pos_all.columns]
    pos_sub = pos_all[pos_cols].drop_duplicates(["wallet", "condition_id"], keep="last").rename(
        columns={
            "direction": "position_direction",
            "entry_ts": "position_entry_ts",
            "exit_ts": "position_exit_ts",
            "entry_price": "position_entry_price",
        }
    )
    ex = ex.merge(pos_sub, on=["wallet", "condition_id"], how="left")
    ex["outcome_available_ts"] = ex["condition_id"].astype(str).map(avail_map)
    ex["event_slug"] = ex["condition_id"].astype(str).map(m_meta["event_slug"]).fillna(ex["condition_id"])
    ex["question"] = ex["condition_id"].astype(str).map(m_meta["question"]).fillna("")

    if pit_rolling is not None and not pit_rolling.empty:
        pit_sub = pit_rolling[pit_rolling["wallet"].isin(selected_wallets)][
            ["wallet", "timestamp", "n_markets", "raw_mean_roi", "eb_skill"]
        ].drop_duplicates(["wallet", "timestamp"], keep="last").rename(
            columns={
                "n_markets": "v2_csv_n_markets",
                "raw_mean_roi": "v2_csv_raw_mean_roi",
                "eb_skill": "v2_csv_eb_skill",
            }
        )
        ex = ex.merge(pit_sub, on=["wallet", "timestamp"], how="left")

    n_pit = np.zeros(len(ex), dtype=int)
    raw_mean_pit = np.full(len(ex), np.nan)
    roi_sd_pit = np.full(len(ex), np.nan)
    roi_t_pit = np.full(len(ex), np.nan)
    eb_pit = np.full(len(ex), np.nan)
    roi_t_rank_pit = np.full(len(ex), np.nan)
    roi_t_pct_pit = np.full(len(ex), np.nan)
    n_scored_roi_t_pit = np.zeros(len(ex), dtype=int)
    eb_rank_pit = np.full(len(ex), np.nan)
    eb_pct_pit = np.full(len(ex), np.nan)
    n_scored_eb_pit = np.zeros(len(ex), dtype=int)
    elig_n3 = []
    elig_n5 = []
    groups = []
    pair_ids = []

    for i, row in ex.iterrows():
        w = str(row["wallet"])
        ts = float(row["timestamp"])
        groups.append(meta_map[w]["group"])
        pair_ids.append(meta_map[w]["pair_id"])

        idx = int(np.searchsorted(distinct_avail, ts, side="left"))
        key = float(distinct_avail[idx - 1]) if idx > 0 else float("-inf")
        state = cs_cache[key]

        hist = sel_hist.get(w)
        if hist is None:
            n_elig = 0
            elig_rois = np.array([], dtype=float)
        else:
            sub = hist[hist["outcome_available_ts"] < ts]
            elig_rois = sub["gross_roi"].to_numpy(float)
            n_elig = len(elig_rois)
        n_pit[i] = n_elig

        if n_elig >= 1:
            mean_v = float(np.mean(elig_rois))
            sd_v = float(np.std(elig_rois, ddof=1)) if n_elig > 1 else 0.0
            raw_mean_pit[i] = mean_v
            roi_sd_pit[i] = sd_v

        if n_elig < MIN_HISTORY_ROLLING:
            elig_n3.append("insufficient_history")
        else:
            if np.isfinite(state.prior_mean):
                sv = (roi_sd_pit[i] ** 2) / n_elig
                eb_val = posterior_mean(raw_mean_pit[i], sv, state.prior_mean, state.prior_variance)
                eb_pit[i] = eb_val
                rk_e, pct_e, ne = percentile_and_rank(state.eb_sorted, eb_val)
                eb_rank_pit[i] = rk_e
                eb_pct_pit[i] = pct_e
                n_scored_eb_pit[i] = ne
            t_val = original_roi_tstat(elig_rois, near_zero=NEAR_ZERO_SD)
            if not np.isfinite(t_val):
                elig_n3.append("zero_variance_undefined")
            else:
                elig_n3.append("scored")
                roi_t_pit[i] = t_val
                rk_t, pct_t, nt = percentile_and_rank(state.roi_t_sorted, t_val)
                roi_t_rank_pit[i] = rk_t
                roi_t_pct_pit[i] = pct_t
                n_scored_roi_t_pit[i] = nt

        if n_elig < MIN_HISTORY_FIXED:
            elig_n5.append("insufficient_history")
        elif not np.isfinite(roi_t_pit[i]):
            elig_n5.append("zero_variance_undefined")
        else:
            elig_n5.append("scored")

    ex["group"] = groups
    ex["pair_id"] = pair_ids
    ex["n_markets_pit"] = n_pit
    ex["raw_mean_roi_pit"] = raw_mean_pit
    ex["roi_sd_pit"] = roi_sd_pit
    ex["roi_t_pit"] = roi_t_pit
    ex["eb_skill_pit"] = eb_pit
    ex["eligibility_status_n3"] = elig_n3
    ex["eligibility_status_n5"] = elig_n5
    ex["roi_t_rank_pit"] = roi_t_rank_pit
    ex["roi_t_pct_pit"] = roi_t_pct_pit
    ex["n_scored_wallets_roi_t_pit"] = n_scored_roi_t_pit
    ex["eb_rank_pit"] = eb_rank_pit
    ex["eb_pct_pit"] = eb_pct_pit
    ex["n_scored_wallets_eb_pit"] = n_scored_eb_pit
    return ex


def _first_ts(series: pd.Series, mask: pd.Series) -> float:
    sub = series[mask]
    return float(sub.iloc[0]) if len(sub) else float("nan")


def compute_detection_vulnerabilities(
    timeline: pd.DataFrame,
    positions: pd.DataFrame,
    markets: pd.DataFrame,
    selection_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compute Task 4 detection latency, concentration, stability, and opportunity timing."""
    pos_elig = prepare_eligible_positions(positions, markets)
    cutoff_ts = float(selection_df["cutoff_ts"].iloc[0])
    sel_map = selection_df.set_index("wallet").to_dict("index")

    rows = []
    for wallet, g in timeline.groupby("wallet", sort=False):
        g = g.sort_values(["timestamp", "execution_sequence"]).reset_index(drop=True)
        info = sel_map[wallet]
        first_trade_ts = float(g["timestamp"].iloc[0])
        last_trade_ts = float(g["timestamp"].iloc[-1])

        elig_n3_mask = g["eligibility_status_n3"] == "scored"
        elig_n5_mask = g["eligibility_status_n5"] == "scored"
        eb_elig_mask = g["eb_skill_pit"].notna()

        first_elig_n3_ts = _first_ts(g["timestamp"], elig_n3_mask)
        first_elig_n5_ts = _first_ts(g["timestamp"], elig_n5_mask)
        first_eb_elig_ts = _first_ts(g["timestamp"], eb_elig_mask)

        det_masks = {
            "roi_t_p80": elig_n3_mask & (g["roi_t_pct_pit"] >= 0.80),
            "roi_t_p90": elig_n3_mask & (g["roi_t_pct_pit"] >= 0.90),
            "roi_t_p95": elig_n3_mask & (g["roi_t_pct_pit"] >= 0.95),
            "roi_t_1645": elig_n3_mask & (g["roi_t_pit"] >= 1.645),
            "eb_p80": eb_elig_mask & (g["eb_pct_pit"] >= 0.80),
            "eb_p90": eb_elig_mask & (g["eb_pct_pit"] >= 0.90),
            "eb_p95": eb_elig_mask & (g["eb_pct_pit"] >= 0.95),
        }
        det_ts = {k: _first_ts(g["timestamp"], m) for k, m in det_masks.items()}

        # Pre-detection decisions and capital (using primary illustrative p90 ROI_t, plus p80/p95).
        def pre_stats(ts_val: float) -> tuple[int, int, float]:
            if not np.isfinite(ts_val):
                pre = g
            else:
                pre = g[g["timestamp"] < ts_val]
            buy_cap = float(pre.loc[pre["side"] == "BUY", "usdc"].sum())
            return int(len(pre)), int(pre["condition_id"].nunique()), buy_cap

        ex_b90, mkt_b90, cap_b90 = pre_stats(det_ts["roi_t_p90"])
        ex_b80, mkt_b80, cap_b80 = pre_stats(det_ts["roi_t_p80"])
        ex_b95, mkt_b95, cap_b95 = pre_stats(det_ts["roi_t_p95"])

        # Stability post-detection (for ROI_t p90).
        if np.isfinite(det_ts["roi_t_p90"]):
            post = g[(g["timestamp"] >= det_ts["roi_t_p90"]) & elig_n3_mask]
            above = (post["roi_t_pct_pit"] >= 0.90).to_numpy(bool)
            share_stab_p90 = float(above.mean()) if len(above) else float("nan")
            exits_p90 = int(np.sum(above[:-1] & ~above[1:])) if len(above) > 1 else 0
            n_post_p90 = int(len(post))
        else:
            share_stab_p90 = float("nan")
            exits_p90 = 0
            n_post_p90 = 0

        # Score concentration at cutoff (leave-one-out on historical markets).
        w_hist = pos_elig[
            (pos_elig["wallet"] == wallet) & (pos_elig["outcome_available_ts"] < cutoff_ts)
        ].copy()
        total_hist_pnl = float(w_hist["gross_pnl"].sum())
        sorted_pnl = np.sort(w_hist["gross_pnl"].to_numpy(float))[::-1]
        if abs(total_hist_pnl) > 1e-12:
            top1_pnl_share = float(sorted_pnl[0] / total_hist_pnl) if len(sorted_pnl) >= 1 else float("nan")
            top2_pnl_share = float(sorted_pnl[:2].sum() / total_hist_pnl) if len(sorted_pnl) >= 2 else top1_pnl_share
        else:
            top1_pnl_share = float("nan")
            top2_pnl_share = float("nan")

        rois_hist = w_hist["gross_roi"].to_numpy(float)
        base_t = original_roi_tstat(rois_hist, near_zero=NEAR_ZERO_SD)
        loo_ts = []
        for j in range(len(rois_hist)):
            loo = np.delete(rois_hist, j)
            val = original_roi_tstat(loo, near_zero=NEAR_ZERO_SD)
            if np.isfinite(val):
                loo_ts.append(val)
        min_loo_t = float(min(loo_ts)) if loo_ts else float("nan")
        max_loo_drop = float(base_t - min_loo_t) if (np.isfinite(base_t) and np.isfinite(min_loo_t)) else float("nan")

        # Largest trading opportunity across wallet's entire history (by gross_capital).
        w_all_pos = pos_elig[pos_elig["wallet"] == wallet].copy()
        if not w_all_pos.empty:
            idx_max_cap = w_all_pos["gross_capital"].idxmax()
            largest_cap = float(w_all_pos.loc[idx_max_cap, "gross_capital"])
            largest_cap_ts = float(w_all_pos.loc[idx_max_cap, "entry_ts"])
            if np.isfinite(det_ts["roi_t_p90"]):
                largest_before_p90 = bool(largest_cap_ts < det_ts["roi_t_p90"])
            else:
                largest_before_p90 = True  # never detected
        else:
            largest_cap = float("nan")
            largest_cap_ts = float("nan")
            largest_before_p90 = True

        rows.append({
            "wallet": wallet,
            "group": info["group"],
            "pair_id": int(info["pair_id"]),
            "n_hist_markets_cutoff": int(info["n_hist_markets"]),
            "n_fut_markets_cutoff": int(info["n_fut_markets"]),
            "hist_roi_t_cutoff": float(info["hist_roi_t"]),
            "hist_mean_roi_cutoff": float(info["hist_mean_roi"]),
            "total_executions": int(len(g)),
            "total_buy_capital": float(g.loc[g["side"] == "BUY", "usdc"].sum()),
            "first_trade_ts": first_trade_ts,
            "last_trade_ts": last_trade_ts,
            "first_eligible_n3_ts": first_elig_n3_ts,
            "first_eligible_n5_ts": first_elig_n5_ts,
            "first_eb_eligible_n3_ts": first_eb_elig_ts,
            "first_detect_roi_t_p80_ts": det_ts["roi_t_p80"],
            "first_detect_roi_t_p90_ts": det_ts["roi_t_p90"],
            "first_detect_roi_t_p95_ts": det_ts["roi_t_p95"],
            "first_detect_roi_t_1645_ts": det_ts["roi_t_1645"],
            "first_detect_eb_p80_ts": det_ts["eb_p80"],
            "first_detect_eb_p90_ts": det_ts["eb_p90"],
            "first_detect_eb_p95_ts": det_ts["eb_p95"],
            "latency_days_to_elig_n3": (first_elig_n3_ts - first_trade_ts) / 86400.0 if np.isfinite(first_elig_n3_ts) else float("nan"),
            "latency_days_to_detect_p90": (det_ts["roi_t_p90"] - first_trade_ts) / 86400.0 if np.isfinite(det_ts["roi_t_p90"]) else float("nan"),
            "execs_before_detect_p80": ex_b80,
            "markets_before_detect_p80": mkt_b80,
            "capital_before_detect_p80": cap_b80,
            "execs_before_detect_p90": ex_b90,
            "markets_before_detect_p90": mkt_b90,
            "capital_before_detect_p90": cap_b90,
            "execs_before_detect_p95": ex_b95,
            "markets_before_detect_p95": mkt_b95,
            "capital_before_detect_p95": cap_b95,
            "n_post_p90_eligible_execs": n_post_p90,
            "stability_share_above_p90": share_stab_p90,
            "n_exits_below_p90": exits_p90,
            "top1_market_pnl_share": top1_pnl_share,
            "top2_market_pnl_share": top2_pnl_share,
            "roi_t_loo_min": min_loo_t,
            "roi_t_loo_max_drop": max_loo_drop,
            "largest_market_capital": largest_cap,
            "largest_market_entry_ts": largest_cap_ts,
            "largest_market_before_detect_p90": largest_before_p90,
        })

    return pd.DataFrame(rows).sort_values(["pair_id", "group"]).reset_index(drop=True)


def run_preflight(out_dir: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run the full adversarial preflight pipeline on Pre + Non-US data."""
    if out_dir is None:
        out_dir = ROOT / "output" / "adversarial" / "preflight"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)

    m_nonus = pd.read_csv(ROOT / "data" / "interim" / "markets_nonus.csv", dtype={"condition_id": str})
    m_pre = pd.read_csv(ROOT / "data" / "interim" / "markets_pre.csv", dtype={"condition_id": str})
    markets = pd.concat([m_pre, m_nonus], ignore_index=True).drop_duplicates("condition_id")

    avail_nonus = pd.to_numeric(m_nonus["closed_ts"], errors="coerce").fillna(
        pd.to_numeric(m_nonus["resolution_ts"], errors="coerce")
    )
    cutoff_ts = float(avail_nonus.quantile(0.40))

    p_nonus = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "nonus" / "positions.csv.gz",
        dtype={"wallet": str, "condition_id": str},
    )
    p_pre = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "pre" / "positions.csv.gz",
        dtype={"wallet": str, "condition_id": str},
    )
    positions = pd.concat([p_pre, p_nonus], ignore_index=True)

    ex_nonus = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "nonus" / "executions.csv.gz",
        dtype={"wallet": str, "condition_id": str, "token_id": str},
    )
    ex_pre = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "pre" / "executions.csv.gz",
        dtype={"wallet": str, "condition_id": str, "token_id": str},
    )
    executions = pd.concat([ex_pre, ex_nonus], ignore_index=True)

    pit_path = ROOT / "output" / "phase1c" / "non_us_rolling_skill_point_in_time_v2.csv"
    pit_rolling = pd.read_csv(pit_path, dtype={"wallet": str}) if pit_path.exists() else None

    selection_df = select_wallet_case_studies(positions, markets, cutoff_ts=cutoff_ts, n_high=10, min_markets=5)
    timeline_df = reconstruct_wallet_timelines(
        selection_df, executions, positions, markets,
        pit_rolling=pit_rolling,
        prior_positions=p_pre,
        prior_markets=m_pre,
    )
    detection_df = compute_detection_vulnerabilities(timeline_df, positions, markets, selection_df)

    selection_df.to_csv(out_dir / "table_wallet_selection.csv", index=False)
    timeline_df.to_csv(out_dir / "table_wallet_case_studies.csv", index=False)
    detection_df.to_csv(out_dir / "table_detection_timeline.csv", index=False)
    return selection_df, timeline_df, detection_df


if __name__ == "__main__":
    sel, tl, det = run_preflight()
    print(f"Saved selection ({len(sel)} wallets), timeline ({len(tl)} executions), detection ({len(det)} wallets).")
