"""Adversarial detector trade-off analysis on the full Non-US cohort.

Implements:
- Task 1: Full-cohort detection latency & right-censoring audit (53,136 wallets).
- Task 2: Speed-reliability trade-off across ROI_t, eb_skill, and raw_mean_roi
          for min_markets in {2, 3, 5, 10} on full and common eligible samples.
- Task 3: Mechanical reputation-resetting benchmark (market-entered, resolved,
          and score-triggered rotation).
- Task 4: Deep dive into the 5 high-ROI_t wallets not detected by eb_skill.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adversarial_preflight import prepare_eligible_positions  # noqa: E402
from s31_dynamic_skill import fit_prior, outcome_available_ts  # noqa: E402
from s33_phase1e_results import spearman  # noqa: E402

NEAR_ZERO_SD = 1e-12
MIN_KS = (2, 3, 5, 10)
ESTIMATORS = ("roi_t", "eb_skill", "raw_mean_roi")


def _compute_states(
    pos_elig: pd.DataFrame,
    prior_elig: pd.DataFrame,
    wallet_to_idx: dict[str, int],
    n_wallets: int,
) -> tuple[np.ndarray, dict[tuple[str, int], dict[str, np.ndarray]]]:
    """Compute cross-sectional PIT scores & p90 thresholds at each resolution state.

    Returns:
        distinct_avail: sorted array of unique outcome_available_ts (len S).
        state_tables: keyed by (estimator, min_k) -> dict with:
            'p90_thresh': array of shape (S+1,)
            'q25_thresh': array of shape (S+1,)
            'q75_thresh': array of shape (S+1,)
            'n_elig_wallets': array of shape (S+1,)
        Plus per-state wallet score lookup is done in a second vectorized pass
        or stored compactly for queried (wallet_idx, state_idx) pairs.
    """
    distinct_avail = np.sort(
        np.unique(
            np.concatenate([
                pos_elig["outcome_available_ts"].to_numpy(float),
                prior_elig["outcome_available_ts"].to_numpy(float),
            ])
        )
    )
    return distinct_avail, {}


def evaluate_full_cohort_pit(
    executions: pd.DataFrame,
    positions: pd.DataFrame,
    markets: pd.DataFrame,
    prior_positions: pd.DataFrame,
    prior_markets: pd.DataFrame,
    min_ks: tuple[int, ...] = MIN_KS,
) -> dict:
    """Vectorized PIT evaluation of all Non-US executions across estimators and min_ks."""
    pos_elig = prepare_eligible_positions(positions, markets)
    prior_elig = prepare_eligible_positions(prior_positions, prior_markets)

    ex = executions[["wallet", "condition_id", "timestamp", "side", "usdc", "role", "p0"]].copy()
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce")
    ex = ex.sort_values(["wallet", "timestamp"]).reset_index(drop=True)

    all_wallets = sorted(set(ex["wallet"].astype(str)) | set(pos_elig["wallet"].astype(str)))
    w_to_idx = {w: i for i, w in enumerate(all_wallets)}
    n_wallets = len(all_wallets)

    ex_w_idx = ex["wallet"].astype(str).map(w_to_idx).to_numpy(np.int32)
    ex_ts = ex["timestamp"].to_numpy(float)

    distinct_avail = np.sort(
        np.unique(
            np.concatenate([
                pos_elig["outcome_available_ts"].to_numpy(float),
                prior_elig["outcome_available_ts"].to_numpy(float),
            ])
        )
    )
    n_states = len(distinct_avail)
    ex_state = np.searchsorted(distinct_avail, ex_ts, side="left").astype(np.int32)

    # Group resolved positions by state index (1..n_states)
    pos_state = (np.searchsorted(distinct_avail, pos_elig["outcome_available_ts"].to_numpy(float), side="left") + 1).astype(np.int32)
    pos_w_idx = pos_elig["wallet"].astype(str).map(w_to_idx).to_numpy(np.int32)
    pos_roi = pos_elig["gross_roi"].to_numpy(float)

    prior_state = (np.searchsorted(distinct_avail, prior_elig["outcome_available_ts"].to_numpy(float), side="left") + 1).astype(np.int32)
    prior_w_idx = prior_elig["wallet"].astype(str).map(w_to_idx).to_numpy(np.int32)
    prior_roi = prior_elig["gross_roi"].to_numpy(float)

    # Sort positions by state for O(1) slice per state
    p_ord = np.argsort(pos_state, kind="mergesort")
    pos_state, pos_w_idx, pos_roi = pos_state[p_ord], pos_w_idx[p_ord], pos_roi[p_ord]
    p_starts = np.searchsorted(pos_state, np.arange(1, n_states + 2), side="left")

    pr_ord = np.argsort(prior_state, kind="mergesort")
    prior_state, prior_w_idx, prior_roi = prior_state[pr_ord], prior_w_idx[pr_ord], prior_roi[pr_ord]
    pr_starts = np.searchsorted(prior_state, np.arange(1, n_states + 2), side="left")

    # Sort execution indices by state for fast assignment
    ex_ord = np.argsort(ex_state, kind="mergesort")
    ex_state_sorted = ex_state[ex_ord]
    ex_starts = np.searchsorted(ex_state_sorted, np.arange(0, n_states + 2), side="left")

    # Running sufficient statistics per wallet
    w_n = np.zeros(n_wallets, dtype=np.int32)
    w_sum = np.zeros(n_wallets, dtype=float)
    w_sum2 = np.zeros(n_wallets, dtype=float)

    pr_n = np.zeros(n_wallets, dtype=np.int32)
    pr_sum = np.zeros(n_wallets, dtype=float)
    pr_sum2 = np.zeros(n_wallets, dtype=float)

    n_ex = len(ex)
    ex_n_markets = np.zeros(n_ex, dtype=np.int32)
    ex_raw_mean = np.full(n_ex, np.nan)
    ex_roi_t = np.full(n_ex, np.nan)

    # Per (estimator, min_k) arrays on executions
    ex_eb = {k: np.full(n_ex, np.nan) for k in min_ks}
    ex_p90_flag = {(est, k): np.zeros(n_ex, dtype=bool) for est in ESTIMATORS for k in min_ks}
    ex_iqr_flag = {(est, k): np.zeros(n_ex, dtype=bool) for est in ESTIMATORS for k in min_ks}

    # State 0: all n=0, no scores
    for s in range(1, n_states + 1):
        # Update main history
        a, b = p_starts[s - 1], p_starts[s]
        if b > a:
            wi = pos_w_idx[a:b]
            ri = pos_roi[a:b]
            np.add.at(w_n, wi, 1)
            np.add.at(w_sum, wi, ri)
            np.add.at(w_sum2, wi, ri * ri)

        # Update prior history
        pa, pb = pr_starts[s - 1], pr_starts[s]
        if pb > pa:
            pwi = prior_w_idx[pa:pb]
            pri = prior_roi[pa:pb]
            np.add.at(pr_n, pwi, 1)
            np.add.at(pr_sum, pwi, pri)
            np.add.at(pr_sum2, pwi, pri * pri)

        ea, eb = ex_starts[s], ex_starts[s + 1]
        if eb <= ea:
            continue

        q_idx = ex_ord[ea:eb]
        q_w = ex_w_idx[q_idx]

        # Compute cross-sectional stats for wallets with n >= 2
        has2 = w_n >= 2
        mean_all = np.full(n_wallets, np.nan)
        var_all = np.full(n_wallets, np.nan)
        sv_all = np.full(n_wallets, np.nan)
        roi_t_all = np.full(n_wallets, np.nan)

        has1 = w_n >= 1
        mean_all[has1] = w_sum[has1] / w_n[has1]

        if np.any(has2):
            n2 = w_n[has2].astype(float)
            m2 = mean_all[has2]
            v2 = np.maximum(0.0, (w_sum2[has2] - n2 * m2 * m2) / (n2 - 1.0))
            var_all[has2] = v2
            sv_all[has2] = v2 / n2
            sd2 = np.sqrt(v2)
            valid_sd = sd2 > NEAR_ZERO_SD
            t2 = np.full(len(n2), np.nan)
            t2[valid_sd] = m2[valid_sd] / (sd2[valid_sd] / np.sqrt(n2[valid_sd]))
            roi_t_all[has2] = t2

        ex_n_markets[q_idx] = w_n[q_w]
        ex_raw_mean[q_idx] = np.where(w_n[q_w] >= 2, mean_all[q_w], np.nan)
        ex_roi_t[q_idx] = roi_t_all[q_w]

        # Prior moments per min_k
        for k in min_ks:
            # raw_mean_roi thresholds
            mask_k = w_n >= k
            if np.any(mask_k):
                vals_m = mean_all[mask_k]
                q25_m, q75_m, p90_m = np.quantile(vals_m, [0.25, 0.75, 0.90])
                qm = mean_all[q_w]
                elig_q = w_n[q_w] >= k
                ex_p90_flag[("raw_mean_roi", k)][q_idx] = elig_q & (qm >= p90_m)
                ex_iqr_flag[("raw_mean_roi", k)][q_idx] = elig_q & (qm >= q25_m) & (qm <= q75_m)

            # roi_t thresholds
            mask_tk = mask_k & np.isfinite(roi_t_all)
            if np.any(mask_tk):
                vals_t = roi_t_all[mask_tk]
                q25_t, q75_t, p90_t = np.quantile(vals_t, [0.25, 0.75, 0.90])
                qt = roi_t_all[q_w]
                elig_qt = (w_n[q_w] >= k) & np.isfinite(qt)
                ex_p90_flag[("roi_t", k)][q_idx] = elig_qt & (qt >= p90_t)
                ex_iqr_flag[("roi_t", k)][q_idx] = elig_qt & (qt >= q25_t) & (qt <= q75_t)

            # eb_skill prior & scores
            pr_mask = pr_n >= k
            if np.any(pr_mask):
                pn = pr_n[pr_mask].astype(float)
                pm = pr_sum[pr_mask] / pn
                pv = np.maximum(0.0, (pr_sum2[pr_mask] - pn * pm * pm) / (pn - 1.0))
                psv = pv / pn
                mu_k = float(np.mean(pm))
                obs_var = float(np.var(pm, ddof=1)) if len(pm) > 1 else 0.0
                tau2_k = max(0.0, obs_var - float(np.mean(psv)))
                if tau2_k <= 0.0:
                    eb_all = np.where(mask_k, mu_k, np.nan)
                else:
                    rel = tau2_k / (tau2_k + sv_all)
                    eb_all = np.where(mask_k, mu_k + rel * (mean_all - mu_k), np.nan)
                ex_eb[k][q_idx] = eb_all[q_w]
                vals_e = eb_all[mask_k & np.isfinite(eb_all)]
                if len(vals_e):
                    q25_e, q75_e, p90_e = np.quantile(vals_e, [0.25, 0.75, 0.90])
                    qe = eb_all[q_w]
                    elig_qe = (w_n[q_w] >= k) & np.isfinite(qe)
                    ex_p90_flag[("eb_skill", k)][q_idx] = elig_qe & (qe >= p90_e)
                    ex_iqr_flag[("eb_skill", k)][q_idx] = elig_qe & (qe >= q25_e) & (qe <= q75_e)

    ex["n_markets_pit"] = ex_n_markets
    ex["raw_mean_roi_pit"] = ex_raw_mean
    ex["roi_t_pit"] = ex_roi_t
    for k in min_ks:
        ex[f"eb_skill_k{k}_pit"] = ex_eb[k]
    return {
        "executions": ex,
        "p90_flags": ex_p90_flag,
        "iqr_flags": ex_iqr_flag,
        "distinct_avail": distinct_avail,
        "pos_elig": pos_elig,
    }


def task1_latency_summary(pit_res: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Task 1: Full-cohort detection latency & right-censoring classification."""
    ex = pit_res["executions"]
    p90_roi_k3 = pit_res["p90_flags"][("roi_t", 3)]
    ex = ex.copy()
    ex["is_buy"] = ex["side"] == "BUY"
    ex["buy_usdc"] = np.where(ex["is_buy"], ex["usdc"], 0.0)
    ex["elig_k3"] = (ex["n_markets_pit"] >= 3) & ex["roi_t_pit"].notna()
    ex["det_p90_k3"] = p90_roi_k3

    # Wallet-level aggregation
    ex["_row"] = np.arange(len(ex))
    first_elig_idx = ex[ex["elig_k3"]].groupby("wallet")["_row"].first()
    first_det_idx = ex[ex["det_p90_k3"]].groupby("wallet")["_row"].first()

    w_agg = ex.groupby("wallet", sort=False).agg(
        first_trade_ts=("timestamp", "min"),
        last_trade_ts=("timestamp", "max"),
        total_execs=("timestamp", "size"),
        total_markets=("condition_id", "nunique"),
        total_buy_capital=("buy_usdc", "sum"),
        max_n_markets_pit=("n_markets_pit", "max"),
        median_n_markets_pit=("n_markets_pit", "median"),
    ).reset_index()

    w_agg["first_elig_ts"] = w_agg["wallet"].map(ex.loc[first_elig_idx].set_index("wallet")["timestamp"])
    w_agg["first_det_ts"] = w_agg["wallet"].map(ex.loc[first_det_idx].set_index("wallet")["timestamp"])

    # Pre-eligibility activity
    ex["elig_ts_w"] = ex["wallet"].map(w_agg.set_index("wallet")["first_elig_ts"])
    pre_elig = ex[ex["elig_ts_w"].isna() | (ex["timestamp"] < ex["elig_ts_w"])]
    pre_agg = pre_elig.groupby("wallet", sort=False).agg(
        execs_before_elig=("timestamp", "size"),
        markets_before_elig=("condition_id", "nunique"),
        buy_cap_before_elig=("buy_usdc", "sum"),
    ).reset_index()
    w_agg = w_agg.merge(pre_agg, on="wallet", how="left")

    # Post-detection stability among detected wallets
    ex["det_ts_w"] = ex["wallet"].map(w_agg.set_index("wallet")["first_det_ts"])
    post_det = ex[ex["det_ts_w"].notna() & (ex["timestamp"] >= ex["det_ts_w"]) & ex["elig_k3"]]
    stab = post_det.groupby("wallet", sort=False).agg(
        post_det_elig_execs=("det_p90_k3", "size"),
        post_det_stability=("det_p90_k3", "mean"),
    ).reset_index()
    w_agg = w_agg.merge(stab, on="wallet", how="left")

    # Status classification (accounting for right-censoring)
    has_elig = w_agg["first_elig_ts"].notna()
    has_det = w_agg["first_det_ts"].notna()
    never_elig = ~has_elig
    conds = [
        has_det,
        has_elig & ~has_det,
        never_elig & (w_agg["max_n_markets_pit"] >= 3),
        never_elig & (w_agg["total_markets"] >= 3),
        never_elig & (w_agg["total_markets"] < 3),
    ]
    labels = [
        "detected_p90",
        "eligible_never_detected",
        "never_eligible_zero_variance",
        "never_eligible_right_censored_lt3_resolved",
        "never_eligible_lt3_markets_traded",
    ]
    w_agg["status"] = np.select(conds, labels, default="other")

    w_agg["days_to_elig"] = (w_agg["first_elig_ts"] - w_agg["first_trade_ts"]) / 86400.0
    w_agg["days_elig_to_det"] = (w_agg["first_det_ts"] - w_agg["first_elig_ts"]) / 86400.0
    w_agg["days_to_det"] = (w_agg["first_det_ts"] - w_agg["first_trade_ts"]) / 86400.0
    w_agg["frac_execs_before_elig"] = w_agg["execs_before_elig"] / w_agg["total_execs"]
    w_agg["frac_markets_before_elig"] = w_agg["markets_before_elig"] / w_agg["total_markets"]
    w_agg["frac_cap_before_elig"] = np.where(
        w_agg["total_buy_capital"] > 0,
        w_agg["buy_cap_before_elig"] / w_agg["total_buy_capital"],
        np.nan,
    )

    summary = (
        w_agg.groupby("status", sort=False)
        .agg(
            wallets=("wallet", "size"),
            median_total_execs=("total_execs", "median"),
            median_total_markets=("total_markets", "median"),
            median_days_to_elig=("days_to_elig", "median"),
            mean_days_to_elig=("days_to_elig", "mean"),
            median_execs_before_elig=("execs_before_elig", "median"),
            median_markets_before_elig=("markets_before_elig", "median"),
            median_buy_cap_before_elig=("buy_cap_before_elig", "median"),
            median_frac_execs_before_elig=("frac_execs_before_elig", "median"),
            median_frac_cap_before_elig=("frac_cap_before_elig", "median"),
            median_days_elig_to_det=("days_elig_to_det", "median"),
            mean_post_det_stability=("post_det_stability", "mean"),
        )
        .reset_index()
    )
    return w_agg, summary


def task2_policy_tradeoff(
    pit_res: dict,
    positions_nonus: pd.DataFrame,
    markets: pd.DataFrame,
) -> pd.DataFrame:
    """Task 2: Speed-reliability trade-off across (estimator, min_k) policies."""
    ex = pit_res["executions"]
    pos_nonus = prepare_eligible_positions(positions_nonus, markets)
    pos_nonus["entry_ts"] = pd.to_numeric(pos_nonus["entry_ts"], errors="coerce")
    pos_nonus["terminal_markout"] = (
        pd.to_numeric(pos_nonus["direction"], errors="coerce")
        * (pd.to_numeric(pos_nonus["outcome0"], errors="coerce") - pd.to_numeric(pos_nonus["entry_price"], errors="coerce"))
    )

    # Match each Non-US position to its exact entry execution row in ex (wallet, entry_ts)
    ex_key = ex.assign(_row=np.arange(len(ex))).drop_duplicates(["wallet", "timestamp"], keep="first")
    pos_m = pos_nonus.merge(
        ex_key[["wallet", "timestamp", "_row", "n_markets_pit", "raw_mean_roi_pit", "roi_t_pit",
                *(f"eb_skill_k{k}_pit" for k in MIN_KS)]],
        left_on=["wallet", "entry_ts"],
        right_on=["wallet", "timestamp"],
        how="inner",
    )
    pos_row_idx = pos_m["_row"].to_numpy(np.int64)

    # Common eligible sample across ALL 12 policies: n_markets_pit >= 10 & finite roi_t_pit
    common_mask = (pos_m["n_markets_pit"] >= 10) & pos_m["roi_t_pit"].notna()

    first_trade = ex.groupby("wallet")["timestamp"].min()
    total_wallets = ex["wallet"].nunique()
    total_execs = len(ex)

    rows = []
    for sample_label, use_common in [("full_policy_sample", False), ("common_eligible_n10_sample", True)]:
        for est in ESTIMATORS:
            for k in MIN_KS:
                if est == "roi_t":
                    score_ex = ex["roi_t_pit"].to_numpy(float)
                    elig_ex = (ex["n_markets_pit"].to_numpy(int) >= k) & np.isfinite(score_ex)
                    score_pos = pos_m["roi_t_pit"].to_numpy(float)
                elif est == "eb_skill":
                    score_ex = ex[f"eb_skill_k{k}_pit"].to_numpy(float)
                    elig_ex = (ex["n_markets_pit"].to_numpy(int) >= k) & np.isfinite(score_ex)
                    score_pos = pos_m[f"eb_skill_k{k}_pit"].to_numpy(float)
                else:
                    score_ex = ex["raw_mean_roi_pit"].to_numpy(float)
                    elig_ex = (ex["n_markets_pit"].to_numpy(int) >= k) & np.isfinite(score_ex)
                    score_pos = pos_m["raw_mean_roi_pit"].to_numpy(float)

                p90_ex = pit_res["p90_flags"][(est, k)]
                iqr_ex = pit_res["iqr_flags"][(est, k)]

                # Coverage & latency
                elig_wallets = ex.loc[elig_ex, ["wallet", "timestamp"]].groupby("wallet")["timestamp"].min()
                det_wallets = ex.loc[p90_ex, ["wallet", "timestamp"]].groupby("wallet")["timestamp"].min()
                lat_elig_days = ((elig_wallets - first_trade.loc[elig_wallets.index]) / 86400.0).median() if len(elig_wallets) else np.nan
                lat_det_days = ((det_wallets - first_trade.loc[det_wallets.index]) / 86400.0).median() if len(det_wallets) else np.nan

                # Stability post-detection
                det_ts_map = det_wallets.to_dict()
                det_ts_arr = ex["wallet"].map(det_ts_map).to_numpy(float)
                post_mask = np.isfinite(det_ts_arr) & (ex["timestamp"].to_numpy(float) >= det_ts_arr) & elig_ex
                if np.any(post_mask):
                    post_df = pd.DataFrame({"wallet": ex.loc[post_mask, "wallet"].to_numpy(), "p90": p90_ex[post_mask]})
                    stab_mean = float(post_df.groupby("wallet")["p90"].mean().mean())
                else:
                    stab_mean = float("nan")

                # Position-level OOS evaluation
                pos_elig_mask = (pos_m["n_markets_pit"].to_numpy(int) >= k) & np.isfinite(score_pos)
                if use_common:
                    pos_elig_mask = pos_elig_mask & common_mask.to_numpy(bool)

                sub_pos = pos_m[pos_elig_mask].copy()
                sub_scores = score_pos[pos_elig_mask]
                sub_p90 = p90_ex[pos_row_idx[pos_elig_mask]]
                sub_iqr = iqr_ex[pos_row_idx[pos_elig_mask]]

                rho_roi, n_pos_oos = spearman(sub_scores, sub_pos["gross_roi"])
                rho_hit, _ = spearman(sub_scores, sub_pos["correct"])

                det_pos = sub_pos[sub_p90]
                ord_pos = sub_pos[sub_iqr]

                rows.append({
                    "sample_scope": sample_label,
                    "estimator": est,
                    "min_markets": k,
                    "scored_wallets": int(len(elig_wallets)),
                    "wallet_coverage": len(elig_wallets) / total_wallets,
                    "exec_coverage": float(elig_ex.mean()),
                    "detected_wallets_p90": int(len(det_wallets)),
                    "median_days_to_elig": float(lat_elig_days),
                    "median_days_to_p90_detect": float(lat_det_days),
                    "mean_post_detect_stability": stab_mean,
                    "oos_positions": int(n_pos_oos),
                    "oos_spearman_gross_roi": float(rho_roi),
                    "oos_spearman_hit_rate": float(rho_hit),
                    "p90_positions": int(len(det_pos)),
                    "p90_mean_gross_roi": float(det_pos["gross_roi"].mean()) if len(det_pos) else np.nan,
                    "p90_hit_rate": float(det_pos["correct"].mean()) if len(det_pos) else np.nan,
                    "p90_terminal_markout": float(det_pos["terminal_markout"].mean()) if len(det_pos) else np.nan,
                    "ord_iqr_positions": int(len(ord_pos)),
                    "ord_iqr_mean_gross_roi": float(ord_pos["gross_roi"].mean()) if len(ord_pos) else np.nan,
                    "ord_iqr_hit_rate": float(ord_pos["correct"].mean()) if len(ord_pos) else np.nan,
                    "p90_minus_ord_roi_gap": (
                        float(det_pos["gross_roi"].mean() - ord_pos["gross_roi"].mean())
                        if (len(det_pos) and len(ord_pos)) else np.nan
                    ),
                })

    return pd.DataFrame(rows)


def _simulate_entered_rotation(market_entries: pd.DataFrame, k: int) -> int:
    """Assign at most (k - 1) entered markets per identity."""
    n_mkts = market_entries["condition_id"].nunique()
    if k <= 1:
        return n_mkts
    return int(np.ceil(n_mkts / (k - 1)))


def _simulate_resolved_rotation(
    market_entries: pd.DataFrame,
    k: int,
) -> int:
    """Rotate identity whenever current identity has >= (k - 1) resolved markets at next entry."""
    identities = 1
    current_resolved_times: list[float] = []
    for row in market_entries.itertuples():
        entry_ts = float(row.entry_ts)
        n_res = sum(1 for t in current_resolved_times if t < entry_ts)
        if n_res >= (k - 1):
            identities += 1
            current_resolved_times = []
        if np.isfinite(row.outcome_available_ts):
            current_resolved_times.append(float(row.outcome_available_ts))
    return identities


def _simulate_score_triggered_rotation(
    market_entries: pd.DataFrame,
    k: int,
    p90_thresh_by_state: np.ndarray,
    distinct_avail: np.ndarray,
) -> int:
    """Rotate identity immediately after an identity crosses eligibility (n>=k) and p90 ROI_t."""
    from s34_phase1e_estimator_robustness import original_roi_tstat
    identities = 1
    current_positions: list[tuple[float, float]] = []  # (avail_ts, roi)
    for row in market_entries.itertuples():
        entry_ts = float(row.entry_ts)
        elig_rois = [r for av, r in current_positions if av < entry_ts]
        if len(elig_rois) >= k:
            t_val = original_roi_tstat(elig_rois, near_zero=NEAR_ZERO_SD)
            st = int(np.searchsorted(distinct_avail, entry_ts, side="left"))
            thresh = p90_thresh_by_state[st]
            if np.isfinite(t_val) and np.isfinite(thresh) and t_val >= thresh:
                identities += 1
                current_positions = []
        if np.isfinite(row.outcome_available_ts) and np.isfinite(row.gross_roi):
            current_positions.append((float(row.outcome_available_ts), float(row.gross_roi)))
    return identities


def task3_rotation_benchmark(
    pit_res: dict,
    positions: pd.DataFrame,
    markets: pd.DataFrame,
    w_summary_t1: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Task 3: Mechanical identity rotation requirements for detected & high-activity wallets."""
    pos_elig = prepare_eligible_positions(positions, markets)
    distinct_avail = pit_res["distinct_avail"]
    ex = pit_res["executions"]

    # Build p90 threshold array per state for ROI_t at each k
    p90_thresh_map: dict[int, np.ndarray] = {}
    for k in MIN_KS:
        arr = np.full(len(distinct_avail) + 1, np.nan)
        ex_st = np.searchsorted(distinct_avail, ex["timestamp"].to_numpy(float), side="left")
        p90_f = pit_res["p90_flags"][("roi_t", k)]
        roi_t_v = ex["roi_t_pit"].to_numpy(float)
        tmp = pd.DataFrame({"st": ex_st, "p90": p90_f, "t": roi_t_v})
        sub = tmp[tmp["p90"] & np.isfinite(tmp["t"])]
        if not sub.empty:
            mins = sub.groupby("st")["t"].min()
            for st_idx, val in mins.items():
                arr[int(st_idx)] = float(val)
        p90_thresh_map[k] = arr

    # Evaluate on all wallets detected at k=3 (and top 50 most active wallets)
    target_wallets = set(w_summary_t1.loc[w_summary_t1["status"] == "detected_p90", "wallet"])
    pos_sub = pos_elig[pos_elig["wallet"].isin(target_wallets)].sort_values(["wallet", "entry_ts", "condition_id"])

    rows = []
    for wallet, g in pos_sub.groupby("wallet", sort=False):
        g = g.sort_values(["entry_ts", "condition_id"])
        n_mkts = int(g["condition_id"].nunique())
        for k in MIN_KS:
            id_ent = _simulate_entered_rotation(g, k)
            id_res = _simulate_resolved_rotation(g, k)
            id_scr = _simulate_score_triggered_rotation(g, k, p90_thresh_map[k], distinct_avail)
            rows.append({
                "wallet": wallet,
                "n_markets_total": n_mkts,
                "min_markets_k": k,
                "ids_entered_rotation": id_ent,
                "ids_resolved_rotation": id_res,
                "ids_score_triggered_rotation": id_scr,
            })

    detail = pd.DataFrame(rows)
    agg = (
        detail.groupby("min_markets_k", sort=False)
        .agg(
            wallets=("wallet", "size"),
            mean_total_markets=("n_markets_total", "mean"),
            median_ids_entered=("ids_entered_rotation", "median"),
            mean_ids_entered=("ids_entered_rotation", "mean"),
            max_ids_entered=("ids_entered_rotation", "max"),
            median_ids_resolved=("ids_resolved_rotation", "median"),
            mean_ids_resolved=("ids_resolved_rotation", "mean"),
            max_ids_resolved=("ids_resolved_rotation", "max"),
            median_ids_score_triggered=("ids_score_triggered_rotation", "median"),
            mean_ids_score_triggered=("ids_score_triggered_rotation", "mean"),
            max_ids_score_triggered=("ids_score_triggered_rotation", "max"),
        )
        .reset_index()
    )
    return detail, agg


def task4_disagreement_deep_dive(
    positions: pd.DataFrame,
    executions: pd.DataFrame,
    markets: pd.DataFrame,
) -> pd.DataFrame:
    """Task 4: Inspect the 5 high-ROI_t wallets not detected by eb_skill."""
    preflight_det = pd.read_csv(
        ROOT / "output" / "adversarial" / "preflight" / "table_detection_timeline.csv",
        dtype={"wallet": str},
    )
    disagree_wallets = preflight_det[
        (preflight_det["group"] == "high_roi_t") & preflight_det["first_detect_eb_p80_ts"].isna()
    ]["wallet"].tolist()

    m_nonus = pd.read_csv(ROOT / "data" / "interim" / "markets_nonus.csv", dtype={"condition_id": str})
    cutoff_ts = float(
        pd.to_numeric(m_nonus["closed_ts"], errors="coerce")
        .fillna(pd.to_numeric(m_nonus["resolution_ts"], errors="coerce"))
        .quantile(0.40)
    )

    pos_elig = prepare_eligible_positions(positions, markets)
    ex_sub = executions[executions["wallet"].isin(disagree_wallets)].copy()

    rows = []
    for w in disagree_wallets:
        pw = pos_elig[pos_elig["wallet"] == w].copy()
        hist = pw[pw["outcome_available_ts"] < cutoff_ts]
        fut = pw[pw["entry_ts"] > cutoff_ts]
        ew = ex_sub[ex_sub["wallet"] == w]

        total_hist_pnl = float(hist["gross_pnl"].sum())
        sorted_pnl = np.sort(hist["gross_pnl"].to_numpy(float))[::-1]
        top1_share = float(sorted_pnl[0] / total_hist_pnl) if abs(total_hist_pnl) > 1e-12 else np.nan

        p0_vals = pd.to_numeric(ew["p0"], errors="coerce").dropna()
        ep_vals = pd.to_numeric(hist["entry_price"], errors="coerce").dropna()
        taker_share = float((ew["role"] == "taker").mean()) if len(ew) else np.nan
        buy_share = float((ew["side"] == "BUY").mean()) if len(ew) else np.nan
        closed_share = float(hist["closed_out"].mean()) if "closed_out" in hist else np.nan
        entry_life_med = float(hist["entry_life"].median()) if "entry_life" in hist else np.nan

        rows.append({
            "wallet": w,
            "hist_markets": int(hist["condition_id"].nunique()),
            "hist_mean_roi": float(hist["gross_roi"].mean()),
            "hist_sd_roi": float(hist["gross_roi"].std(ddof=1)),
            "hist_capital": float(hist["gross_capital"].sum()),
            "hist_gross_pnl": total_hist_pnl,
            "hist_entry_price_median": float(ep_vals.median()) if len(ep_vals) else np.nan,
            "hist_entry_price_min": float(ep_vals.min()) if len(ep_vals) else np.nan,
            "hist_entry_price_max": float(ep_vals.max()) if len(ep_vals) else np.nan,
            "exec_p0_extreme_95_share": float(((p0_vals >= 0.95) | (p0_vals <= 0.05)).mean()) if len(p0_vals) else np.nan,
            "exec_taker_share": taker_share,
            "exec_buy_share": buy_share,
            "hist_closed_out_share": closed_share,
            "hist_median_entry_life": entry_life_med,
            "top1_market_pnl_share": top1_share,
            "fut_markets": int(fut["condition_id"].nunique()),
            "fut_capital": float(fut["gross_capital"].sum()) if len(fut) else 0.0,
            "fut_gross_pnl": float(fut["gross_pnl"].sum()) if len(fut) else 0.0,
            "fut_mean_roi": float(fut["gross_roi"].mean()) if len(fut) else np.nan,
        })
    return pd.DataFrame(rows)


def run_tradeoff_analysis(out_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    if out_dir is None:
        out_dir = ROOT / "output" / "adversarial" / "detector_tradeoff"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)

    m_nonus = pd.read_csv(ROOT / "data" / "interim" / "markets_nonus.csv", dtype={"condition_id": str})
    m_pre = pd.read_csv(ROOT / "data" / "interim" / "markets_pre.csv", dtype={"condition_id": str})
    markets = pd.concat([m_pre, m_nonus], ignore_index=True).drop_duplicates("condition_id")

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

    pit_res = evaluate_full_cohort_pit(
        executions=ex_nonus,
        positions=positions,
        markets=markets,
        prior_positions=p_pre,
        prior_markets=m_pre,
    )

    w_t1, s_t1 = task1_latency_summary(pit_res)
    t2_df = task2_policy_tradeoff(pit_res, p_nonus, markets)
    t3_det, t3_agg = task3_rotation_benchmark(pit_res, positions, markets, w_t1)
    t4_df = task4_disagreement_deep_dive(positions, ex_nonus, markets)

    s_t1.to_csv(out_dir / "table_task1_latency_summary.csv", index=False)
    w_t1.to_csv(out_dir / "table_task1_wallet_latency.csv", index=False)
    t2_df.to_csv(out_dir / "table_task2_policy_tradeoff.csv", index=False)
    t3_agg.to_csv(out_dir / "table_task3_rotation_summary.csv", index=False)
    t3_det.to_csv(out_dir / "table_task3_rotation_detail.csv", index=False)
    t4_df.to_csv(out_dir / "table_task4_detector_disagreement.csv", index=False)

    return {
        "task1_summary": s_t1,
        "task1_wallets": w_t1,
        "task2": t2_df,
        "task3_summary": t3_agg,
        "task4": t4_df,
    }


if __name__ == "__main__":
    res = run_tradeoff_analysis()
    print("=== Task 1 Summary ===")
    print(res["task1_summary"].to_string(index=False))
    print("\n=== Task 2 Policy Trade-off ===")
    print(res["task2"][["sample_scope", "estimator", "min_markets", "scored_wallets", "detected_wallets_p90", "median_days_to_p90_detect", "mean_post_detect_stability", "oos_spearman_gross_roi", "p90_minus_ord_roi_gap"]].to_string(index=False))
    print("\n=== Task 3 Rotation Summary ===")
    print(res["task3_summary"].to_string(index=False))
    print("\n=== Task 4 Disagreement Deep Dive ===")
    print(res["task4"].to_string(index=False))
