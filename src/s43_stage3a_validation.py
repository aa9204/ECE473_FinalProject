"""Stage 3A Validation: Statistical Inference, OOS Stability, and Confounding Controls."""
from __future__ import annotations

import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s41_stage3a_characterization import (  # noqa: E402
    MIN_HIST,
    SAMPLES,
    _compute_rolling_pit_tstat_from_markets,
    _twoway_cluster_se,
)
from stage2_prices import (  # noqa: E402
    PRIMARY_FORWARD_TOLERANCES_SEC,
    PRIMARY_PRE_TOLERANCE_SEC,
    attach_stage2_prices,
    build_market_price_series,
    calibrate_move_threshold,
    compute_market_backward_moves,
    detect_price_movement_events,
)
from stage2_skill import assign_trading_contexts, filter_exposure_increasing  # noqa: E402

OUT_DIR = ROOT / "output" / "stage3"
OUT_DIR.mkdir(parents=True, exist_ok=True)

Z_975 = 1.959963984540054

BEH_VARS = [
    ("Entry timing", "market_life_sched"),
    ("Entry timing", "log_hours_to_sched_end"),
    ("Exposure accumulation", "abs_exposure_before"),
    ("Exposure accumulation", "prior_build_count"),
    ("Exposure accumulation", "log_build_speed"),
    ("Exposure accumulation", "prior_red_or_rev"),
    ("Execution concentration", "exec_frag_1h"),
    ("Execution concentration", "log_time_since_prev_exec"),
    ("Relative size", "log_rel_exec_size"),
    ("Relative size", "log_usdc"),
    ("Directional persistence", "same_dir_streak"),
]

HIGHLIGHTED_BEH = {
    "abs_exposure_before",
    "log_build_speed",
    "log_usdc",
    "log_rel_exec_size",
    "prior_red_or_rev",
    "same_dir_streak",
}


def two_sided_normal_p(z: float) -> float:
    """Two-sided normal p-value using exact erfc."""
    if not np.isfinite(z):
        return np.nan
    return float(math.erfc(abs(float(z)) / math.sqrt(2.0)))


def holm_adjust(p_values: list[float] | np.ndarray) -> np.ndarray:
    """Holm-Bonferroni step-down adjusted p-values, preserving NaNs."""
    p_arr = np.asarray(p_values, dtype=float)
    adj = np.full(len(p_arr), np.nan, dtype=float)
    valid_idx = np.where(np.isfinite(p_arr))[0]
    m = len(valid_idx)
    if m == 0:
        return adj
    order = valid_idx[np.argsort(p_arr[valid_idx])]
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p_arr[idx]
        running_max = max(running_max, float(val))
        adj[idx] = min(running_max, 1.0)
    return adj


def fit_ols_twoway_inference(
    df: pd.DataFrame,
    y_col: str,
    x_col: str,
    ctrl_cols: list[str],
    fe_col: str | None = None,
) -> dict | None:
    """Standardized OLS with optional within-group FE demeaning and two-way cluster SEs."""
    req_cols = [y_col, x_col] + ctrl_cols + (["event_slug"] if fe_col is None else [fe_col])
    sub = df.dropna(subset=list(dict.fromkeys(req_cols))).copy()
    if len(sub) < 50 or sub["wallet_l"].nunique() < 10 or sub["event_slug"].nunique() < 5:
        return None

    y = sub[y_col].to_numpy(float)
    y_sd = float(np.std(y, ddof=1))
    if y_sd <= 1e-12:
        return None
    y_z = (y - float(np.mean(y))) / y_sd

    x = sub[x_col].to_numpy(float)
    x_sd = float(np.std(x, ddof=1))
    if x_sd <= 1e-12:
        return None
    x_z = (x - float(np.mean(x))) / x_sd

    c_mat_cols = []
    used_ctrls = []
    for c in ctrl_cols:
        v = sub[c].to_numpy(float)
        sd = float(np.std(v, ddof=1))
        if sd > 1e-12:
            c_mat_cols.append((v - float(np.mean(v))) / sd)
            used_ctrls.append(c)

    if fe_col is not None:
        # Frisch-Waugh-Lovell exact within-group demeaning for fixed effects
        grp_codes = pd.Categorical(sub[fe_col].astype(str)).codes
        work = pd.DataFrame({"y": y_z, "x": x_z})
        for j, col_arr in enumerate(c_mat_cols):
            work[f"c_{j}"] = col_arr
        work["_g"] = grp_codes
        demeaned = work.groupby("_g", sort=False).transform(lambda s: s - s.mean())
        y_fit = demeaned["y"].to_numpy(float)
        x_fit = demeaned["x"].to_numpy(float)
        if float(np.std(x_fit, ddof=1)) <= 1e-12:
            return None
        c_fit = [demeaned[f"c_{j}"].to_numpy(float) for j in range(len(c_mat_cols))]
        X = np.column_stack([x_fit] + c_fit)
        x_idx = 0
    else:
        y_fit = y_z
        X = np.column_stack([np.ones(len(sub)), x_z] + c_mat_cols)
        x_idx = 1

    beta, *_ = np.linalg.lstsq(X, y_fit, rcond=None)
    resid = y_fit - X @ beta
    se = _twoway_cluster_se(
        X,
        resid,
        sub["wallet_l"].to_numpy(),
        sub["event_slug"].astype(str).to_numpy(),
    )
    b_x = float(beta[x_idx])
    se_x = float(se[x_idx])
    t_x = b_x / se_x if se_x > 0 else np.nan
    p_raw = two_sided_normal_p(t_x)
    return {
        "n_obs": int(len(sub)),
        "n_wallets": int(sub["wallet_l"].nunique()),
        "n_markets": int(sub["condition_id"].nunique()),
        "n_events": int(sub["event_slug"].nunique()),
        "beta_std": b_x,
        "se_twoway": se_x,
        "ci_low_95": float(b_x - Z_975 * se_x),
        "ci_high_95": float(b_x + Z_975 * se_x),
        "t_twoway": float(t_x),
        "p_raw": p_raw,
        "n_controls": len(used_ctrls),
    }


def _build_stage3a_panel(sample: str, dir_name: str, mkt_file: str, split_q: float) -> tuple[pd.DataFrame, set[str]]:
    """Build Stage 3A execution panel with PIT skill scores and confounding controls."""
    markets = pd.read_csv(ROOT / "data" / "interim" / mkt_file)
    markets["condition_id"] = markets["condition_id"].astype(str)
    markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
    markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
    closed = pd.to_numeric(markets.get("closed_ts", pd.Series(np.nan, index=markets.index)), errors="coerce")
    markets["outcome_available_ts"] = closed.fillna(markets["resolution_ts"])
    markets["neg_risk_flag"] = markets.get("neg_risk", False).astype(float)
    markets["log_lifetime_days"] = np.log1p(
        np.clip(pd.to_numeric(markets.get("lifetime_days", np.nan), errors="coerce"), 0.0, None)
    )
    cutoff = float(markets["resolution_ts"].quantile(split_q))
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])

    execs = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "executions.csv.gz",
        dtype={"token_id": str},
    )
    positions = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "positions.csv.gz"
    )

    ref_df, wallet_txs = build_market_price_series(execs)
    exp_inc = filter_exposure_increasing(execs)
    exp_inc = exp_inc.merge(
        markets[["condition_id", "resolution_ts", "event_slug", "start_ts", "end_ts", "neg_risk_flag", "log_lifetime_days"]]
        .drop_duplicates("condition_id"),
        on="condition_id",
        how="inner",
    )
    exp_inc = exp_inc[pd.to_numeric(exp_inc["timestamp"], errors="coerce") < exp_inc["resolution_ts"]].copy()
    priced = attach_stage2_prices(
        exp_inc,
        ref_df,
        wallet_txs,
        pre_tolerance_sec=PRIMARY_PRE_TOLERANCE_SEC,
        forward_tolerances_sec=PRIMARY_FORWARD_TOLERANCES_SEC,
        lookback_hours=(1,),
        exclude_own_tx=True,
    )
    cands_1h = compute_market_backward_moves(ref_df, markets, lookback_hours=1)
    theta_1h = calibrate_move_threshold(cands_1h, train_ids, quantile=0.90)
    events_1h = detect_price_movement_events(cands_1h, threshold=theta_1h, cooldown_seconds=3600)
    ctx_df = assign_trading_contexts(priced, events_1h, wallet_txs, response_window_sec=3600, lookback_hours=1)

    # All executions sorted for point-in-time wallet & wallet-market features
    ex = execs.copy()
    ex["condition_id"] = ex["condition_id"].astype(str)
    ex["wallet_l"] = ex["wallet"].astype(str).str.lower()
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce")
    ex["usdc"] = pd.to_numeric(ex["usdc"], errors="coerce").fillna(0.0)
    ex["dir0"] = pd.to_numeric(ex["dir0"], errors="coerce").fillna(0.0)
    ex["build_quantity"] = pd.to_numeric(ex["build_quantity"], errors="coerce").fillna(0.0)
    ex = ex.sort_values(["wallet_l", "condition_id", "timestamp", "tx_hash"]).reset_index(drop=True)

    ex["prev_ts"] = ex.groupby(["wallet_l", "condition_id"], sort=False)["timestamp"].shift(1)
    ex["log_time_since_prev_exec"] = np.log1p(np.clip(ex["timestamp"] - ex["prev_ts"], 0.0, None))
    ex["is_build"] = (ex["build_quantity"] > 0).astype(int)
    ex["prior_build_count"] = ex.groupby(["wallet_l", "condition_id"], sort=False)["is_build"].cumsum() - ex["is_build"]
    ex["prior_exec_in_mkt"] = ex.groupby(["wallet_l", "condition_id"], sort=False).cumcount().astype(float)
    ex["log_prior_mkt_execs"] = np.log1p(ex["prior_exec_in_mkt"])
    cum_mkt_usdc = ex.groupby(["wallet_l", "condition_id"], sort=False)["usdc"].cumsum() - ex["usdc"]
    ex["log_prior_mkt_usdc"] = np.log1p(np.clip(cum_mkt_usdc, 0.0, None))

    ex["is_red_or_rev"] = ex["position_action"].isin(["reducing", "closing", "reversing"]).astype(float)
    ex["prior_red_or_rev"] = (
        (ex.groupby(["wallet_l", "condition_id"], sort=False)["is_red_or_rev"].cumsum() - ex["is_red_or_rev"]) > 0
    ).astype(float)
    first_ts = ex.groupby(["wallet_l", "condition_id"], sort=False)["timestamp"].transform("first")
    cum_build = ex.groupby(["wallet_l", "condition_id"], sort=False)["build_quantity"].cumsum()
    elapsed_hr = (ex["timestamp"] - first_ts) / 3600.0
    ex["log_build_speed"] = np.where(
        (ex["prior_build_count"] >= 1) & (elapsed_hr > 0),
        np.log1p(np.clip(cum_build / elapsed_hr, 0.0, None)),
        np.nan,
    )
    ex["dir_change"] = (ex["dir0"] != ex.groupby(["wallet_l", "condition_id"], sort=False)["dir0"].shift(1)).astype(int)
    ex["streak_id"] = ex.groupby(["wallet_l", "condition_id"], sort=False)["dir_change"].cumsum()
    ex["same_dir_streak"] = (ex.groupby(["wallet_l", "condition_id", "streak_id"], sort=False).cumcount() + 1).astype(float)

    frag_1h = np.ones(len(ex), dtype=float)
    for _, grp in ex.groupby(["wallet_l", "condition_id"], sort=False):
        if len(grp) <= 1:
            continue
        ts_a = grp["timestamp"].to_numpy(float)
        idxs = grp.index.to_numpy()
        for j in range(len(ts_a)):
            lo = int(np.searchsorted(ts_a, ts_a[j] - 3600.0, side="left"))
            frag_1h[idxs[j]] = float(j - lo + 1)
    ex["exec_frag_1h"] = frag_1h

    # Wallet-level cross-market history strictly before timestamp
    ex_w_sort = ex.sort_values(["wallet_l", "timestamp", "tx_hash"]).copy()
    ex_w_sort["log_prior_execs"] = np.log1p(ex_w_sort.groupby("wallet_l", sort=False).cumcount())
    cum_w_usdc = ex_w_sort.groupby("wallet_l", sort=False)["usdc"].cumsum() - ex_w_sort["usdc"]
    ex_w_sort["log_prior_usdc"] = np.log1p(np.clip(cum_w_usdc, 0.0, None))
    # Prior distinct markets traded by wallet strictly before current execution
    ex_w_sort["_first_in_mkt"] = (~ex_w_sort.duplicated(["wallet_l", "condition_id"], keep="first")).astype(int)
    ex_w_sort["log_prior_markets"] = np.log1p(
        np.clip(ex_w_sort.groupby("wallet_l", sort=False)["_first_in_mkt"].cumsum() - ex_w_sort["_first_in_mkt"], 0, None)
    )

    ex = ex.merge(
        ex_w_sort[["condition_id", "wallet_l", "tx_hash", "log_prior_execs", "log_prior_usdc", "log_prior_markets"]]
        .drop_duplicates(["condition_id", "wallet_l", "tx_hash"]),
        on=["condition_id", "wallet_l", "tx_hash"],
        how="left",
    )

    ctx_df["wallet_l"] = ctx_df["wallet"].astype(str).str.lower()
    ctx_df["timestamp"] = pd.to_numeric(ctx_df["timestamp"], errors="coerce")
    merge_cols = [
        "condition_id", "wallet_l", "tx_hash",
        "log_time_since_prev_exec", "prior_build_count", "prior_red_or_rev",
        "log_build_speed", "same_dir_streak", "exec_frag_1h",
        "log_prior_execs", "log_prior_usdc", "log_prior_markets",
        "log_prior_mkt_execs", "log_prior_mkt_usdc",
    ]
    panel = ctx_df.merge(
        ex[merge_cols].drop_duplicates(["condition_id", "wallet_l", "tx_hash"]),
        on=["condition_id", "wallet_l", "tx_hash"],
        how="left",
    )

    # Market liquidity proxy: 24h market execution count from ref_df
    ref_groups = {
        cid: g["t"].to_numpy(float)
        for cid, g in ref_df.sort_values(["condition_id", "t"]).groupby("condition_id", sort=False)
    }
    p_cids = panel["condition_id"].to_numpy()
    p_ts = panel["timestamp"].to_numpy(float)
    mkt_execs_24h = np.zeros(len(panel), dtype=float)
    for i in range(len(panel)):
        rt = ref_groups.get(p_cids[i])
        if rt is None:
            continue
        lo24 = int(np.searchsorted(rt, p_ts[i] - 86400.0, side="left"))
        hi24 = int(np.searchsorted(rt, p_ts[i], side="left"))
        mkt_execs_24h[i] = float(max(hi24 - lo24, 0))
    panel["log_recent_execs_24h"] = np.log1p(mkt_execs_24h)

    end_ts = pd.to_numeric(panel["end_ts"], errors="coerce")
    start_ts = pd.to_numeric(panel["start_ts"], errors="coerce")
    panel["market_life_sched"] = np.clip((panel["timestamp"] - start_ts) / (end_ts - start_ts).replace(0, np.nan), 0.0, 1.5)
    panel["log_hours_to_sched_end"] = np.log1p(np.clip((end_ts - panel["timestamp"]) / 3600.0, 0.0, None))
    panel["abs_exposure_before"] = np.log1p(np.abs(pd.to_numeric(panel["exposure_before"], errors="coerce").fillna(0.0)))
    panel["log_recent_usdc_24h"] = np.log1p(np.clip(pd.to_numeric(panel["recent_usdc_24h"], errors="coerce").fillna(0.0), 0.0, None))
    panel["log_rel_exec_size"] = np.where(
        panel["recent_usdc_24h"] > 0,
        np.log1p(panel["usdc"] / panel["recent_usdc_24h"]),
        np.nan,
    )
    panel["log_usdc"] = np.log1p(panel["usdc"])
    panel["p0_extremity"] = np.abs(pd.to_numeric(panel["p0"], errors="coerce") - 0.5)

    # Rolling PIT D_24h and ROI_t
    d_valid = panel.dropna(subset=["A_24h", "p_fwd_24h_actual_ts"]).copy()
    d_valid["avail_ts"] = np.maximum(d_valid["timestamp"] + 86400.0, pd.to_numeric(d_valid["p_fwd_24h_actual_ts"], errors="coerce"))
    d_mkt = d_valid.groupby(["wallet_l", "condition_id"], as_index=False).agg(
        mkt_mean=("A_24h", "mean"),
        avail_ts=("avail_ts", "max"),
    )
    panel["pit_D_24h"] = _compute_rolling_pit_tstat_from_markets(d_mkt, "avail_ts", "mkt_mean", panel, min_hist=MIN_HIST)

    pos_c = positions[positions["complete"].astype(bool)].copy()
    pos_c["wallet_l"] = pos_c["wallet"].astype(str).str.lower()
    pos_c["condition_id"] = pos_c["condition_id"].astype(str)
    pos_c["gross_capital"] = pd.to_numeric(pos_c["gross_capital"], errors="coerce")
    pos_c["gross_pnl"] = pd.to_numeric(pos_c["gross_pnl"], errors="coerce")
    pos_c = pos_c[pos_c["gross_capital"] > 0].copy()
    pos_c["gross_roi"] = pos_c["gross_pnl"] / pos_c["gross_capital"]
    pos_c = pos_c.merge(markets[["condition_id", "outcome_available_ts"]], on="condition_id", how="left")
    pos_c = pos_c.drop_duplicates(["wallet_l", "condition_id"], keep="last")
    panel["pit_ROI_t"] = _compute_rolling_pit_tstat_from_markets(pos_c, "outcome_available_ts", "gross_roi", panel, min_hist=MIN_HIST)

    panel["is_train_split"] = panel["condition_id"].isin(train_ids)
    return panel, train_ids


def _apply_holm_by_group(df: pd.DataFrame, group_cols: list[str], p_col: str = "p_raw", out_col: str = "p_holm") -> pd.DataFrame:
    out = df.copy()
    out[out_col] = np.nan
    for _, idx in out.groupby(group_cols, sort=False).groups.items():
        idx_list = list(idx)
        out.loc[idx_list, out_col] = holm_adjust(out.loc[idx_list, p_col].to_numpy(float))
    return out


def main() -> None:
    inf_rows = []
    ctrl_rows = []

    base_ctrls = ["p0", "volatility_24h", "log_recent_usdc_24h", "market_life_sched", "log_prior_execs"]
    act_ctrls = ["log_prior_execs", "log_prior_usdc", "log_prior_markets", "log_prior_mkt_execs", "log_prior_mkt_usdc"]
    mkt_ctrls = ["p0", "p0_extremity", "volatility_24h", "log_recent_usdc_24h", "log_recent_execs_24h", "market_life_sched", "log_hours_to_sched_end"]
    char_ctrls = ["neg_risk_flag", "log_lifetime_days"]

    ctrl_specs = [
        ("Spec0_baseline", base_ctrls, None),
        ("Spec1_plus_activity", list(dict.fromkeys(base_ctrls + act_ctrls)), None),
        ("Spec2_plus_mkt_liquidity", list(dict.fromkeys(base_ctrls + act_ctrls + mkt_ctrls)), None),
        ("Spec3_plus_event_fe", list(dict.fromkeys(base_ctrls + act_ctrls + mkt_ctrls + char_ctrls)), "event_slug"),
    ]

    for sample, dir_name, mkt_file, split_q in SAMPLES:
        print(f"\n=== Stage 3A Validation: {sample} ===")
        panel, _ = _build_stage3a_panel(sample, dir_name, mkt_file, split_q)

        # 1A. Inference across train, eval, full splits for D_24h_primary and ROI_t_econ
        splits = [
            ("train_split_only", panel[panel["is_train_split"]]),
            ("eval_split_only", panel[~panel["is_train_split"]]),
            ("full_sample", panel),
        ]
        for split_label, sub_df in splits:
            for score_label, s_col in [("D_24h_primary", "pit_D_24h"), ("ROI_t_econ", "pit_ROI_t")]:
                for beh_cat, b_col in BEH_VARS:
                    ctrls = [c for c in base_ctrls if c != b_col]
                    res = fit_ols_twoway_inference(sub_df, b_col, s_col, ctrls, fe_col=None)
                    if res is None:
                        continue
                    inf_rows.append({
                        "sample": sample,
                        "split": split_label,
                        "score_type": score_label,
                        "behavior_category": beh_cat,
                        "behavior_var": b_col,
                        "is_highlighted_beh": b_col in HIGHLIGHTED_BEH,
                        **res,
                    })

        # 1C. Confounding controls on full_sample and train_split_only for D_24h_primary
        # Use matched observations across all 4 control specs per (split, behavior_var) so sample composition is identical
        for split_label, sub_df in [("train_split_only", panel[panel["is_train_split"]]), ("full_sample", panel)]:
            for beh_cat, b_col in BEH_VARS:
                all_needed = list(dict.fromkeys(
                    [b_col, "pit_D_24h", "event_slug"]
                    + [c for _, cs, _ in ctrl_specs for c in cs if c != b_col]
                ))
                matched_sub = sub_df.dropna(subset=all_needed).copy()
                for spec_name, spec_cs, fe_col in ctrl_specs:
                    ctrls = [c for c in spec_cs if c != b_col]
                    res = fit_ols_twoway_inference(matched_sub, b_col, "pit_D_24h", ctrls, fe_col=fe_col)
                    if res is None:
                        continue
                    ctrl_rows.append({
                        "sample": sample,
                        "split": split_label,
                        "score_type": "D_24h_primary",
                        "control_spec": spec_name,
                        "event_fe": fe_col is not None,
                        "behavior_category": beh_cat,
                        "behavior_var": b_col,
                        "is_highlighted_beh": b_col in HIGHLIGHTED_BEH,
                        **res,
                    })

                # Activity horse-race: in Spec3, what is the association of wallet prior USDC (log_prior_usdc)
                # with the behavior when D_24h is also in the model?
                if b_col in HIGHLIGHTED_BEH and split_label == "full_sample":
                    hr_ctrls = [c for c in ctrl_specs[-1][1] if c not in {b_col, "log_prior_usdc"}] + ["pit_D_24h"]
                    res_act = fit_ols_twoway_inference(matched_sub, b_col, "log_prior_usdc", hr_ctrls, fe_col="event_slug")
                    if res_act is not None:
                        ctrl_rows.append({
                            "sample": sample,
                            "split": split_label,
                            "score_type": "log_prior_usdc_horserace",
                            "control_spec": "Spec3_plus_event_fe",
                            "event_fe": True,
                            "behavior_category": beh_cat,
                            "behavior_var": b_col,
                            "is_highlighted_beh": True,
                            **res_act,
                        })

    inf_df = pd.DataFrame(inf_rows)
    inf_df = _apply_holm_by_group(inf_df, ["sample", "split", "score_type"], "p_raw", "p_holm")
    inf_df = _apply_holm_by_group(inf_df, ["split", "score_type"], "p_raw", "p_holm_global")
    inf_df.to_csv(OUT_DIR / "table_stage3a_coefficient_inference.csv", index=False)

    # 1B. OOS stability: side-by-side train vs eval
    tr_df = inf_df[inf_df["split"] == "train_split_only"].copy()
    ev_df = inf_df[inf_df["split"] == "eval_split_only"].copy()
    key_cols = ["sample", "score_type", "behavior_category", "behavior_var", "is_highlighted_beh"]
    keep_metrics = ["n_obs", "n_wallets", "n_markets", "n_events", "beta_std", "se_twoway", "ci_low_95", "ci_high_95", "t_twoway", "p_raw", "p_holm"]
    merged = tr_df[key_cols + keep_metrics].merge(
        ev_df[key_cols + keep_metrics],
        on=key_cols,
        how="outer",
        suffixes=("_train", "_eval"),
    )
    merged["selected_in_train_t2"] = merged["t_twoway_train"].abs() >= 2.0
    merged["selected_in_train_holm"] = merged["p_holm_train"] < 0.05
    merged["sign_consistent"] = (
        np.sign(merged["beta_std_train"]) == np.sign(merged["beta_std_eval"])
    ) & merged["beta_std_train"].notna() & merged["beta_std_eval"].notna()
    merged["eval_sig_raw_same_sign"] = merged["sign_consistent"] & (merged["p_raw_eval"] < 0.05)
    merged["eval_sig_holm_same_sign"] = merged["sign_consistent"] & (merged["p_holm_eval"] < 0.05)
    merged["attenuation_ratio"] = np.where(
        merged["beta_std_train"].abs() > 1e-12,
        merged["beta_std_eval"] / merged["beta_std_train"],
        np.nan,
    )
    merged.to_csv(OUT_DIR / "table_stage3a_oos_stability.csv", index=False)

    ctrl_df = pd.DataFrame(ctrl_rows)
    ctrl_df = _apply_holm_by_group(ctrl_df, ["sample", "split", "score_type", "control_spec"], "p_raw", "p_holm")
    ctrl_df.to_csv(OUT_DIR / "table_stage3a_confounding_controls.csv", index=False)

    print("\nSaved Stage 3A validation tables to", OUT_DIR)


if __name__ == "__main__":
    main()
