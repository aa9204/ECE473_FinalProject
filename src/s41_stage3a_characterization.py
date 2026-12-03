"""Stage 3A: Behavioral Characterization of Historically Stronger Traders."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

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

SAMPLES = [
    ("US", "us", "markets.csv", 0.50),
    ("Non-US", "nonus", "markets_nonus.csv", 0.40),
    ("GE", "ge", "markets_ge.csv", 0.50),
]

MIN_HIST = 3


def _compute_rolling_pit_tstat_from_markets(
    mkt_rows: pd.DataFrame,
    avail_col: str,
    val_col: str,
    query_df: pd.DataFrame,
    min_hist: int = MIN_HIST,
) -> pd.Series:
    """Compute strictly backward-looking wallet t-stat at each query timestamp."""
    m = mkt_rows.dropna(subset=[avail_col, val_col]).sort_values(["wallet_l", avail_col]).copy()
    by_w = {
        w: (g[avail_col].to_numpy(float), g[val_col].to_numpy(float))
        for w, g in m.groupby("wallet_l", sort=False)
    }
    q_wallets = query_df["wallet_l"].to_numpy()
    q_ts = query_df["timestamp"].to_numpy(float)
    out = np.full(len(query_df), np.nan, dtype=float)
    for i in range(len(query_df)):
        hist = by_w.get(q_wallets[i])
        if hist is None:
            continue
        ts_arr, val_arr = hist
        k = int(np.searchsorted(ts_arr, q_ts[i], side="left"))  # strictly < t
        if k < min_hist:
            continue
        vals = val_arr[:k]
        sd = float(np.std(vals, ddof=1))
        if not np.isfinite(sd) or sd <= 1e-12:
            continue
        out[i] = float(np.mean(vals) / (sd / np.sqrt(k)))
    return pd.Series(out, index=query_df.index)


def _twoway_cluster_se(
    X: np.ndarray,
    resid: np.ndarray,
    c1: np.ndarray,
    c2: np.ndarray,
) -> np.ndarray:
    """Cameron-Gelbach-Miller (2011) two-way cluster-robust SEs."""
    XtX_inv = np.linalg.pinv(X.T @ X)
    scores = X * resid[:, None]

    def _meat(groups: np.ndarray) -> np.ndarray:
        df_s = pd.DataFrame(scores)
        df_s["_g"] = groups
        summed = df_s.groupby("_g", sort=False).sum().to_numpy(float)
        return summed.T @ summed

    pair_groups = pd.Series(c1).astype(str) + "||" + pd.Series(c2).astype(str)
    M1 = _meat(c1)
    M2 = _meat(c2)
    M12 = _meat(pair_groups.to_numpy())
    diag1 = np.diag(XtX_inv @ M1 @ XtX_inv)
    diag2 = np.diag(XtX_inv @ M2 @ XtX_inv)
    diag_tw = np.diag(XtX_inv @ (M1 + M2 - M12) @ XtX_inv)
    # Cameron-Gelbach-Miller (2011) variance floor: max of two-way and one-way variances
    diag = np.maximum(diag_tw, np.maximum(diag1, diag2))
    return np.sqrt(np.maximum(diag, 1e-18))


def _fit_ols_twoway(
    df: pd.DataFrame,
    y_col: str,
    x_col: str,
    ctrl_cols: list[str],
) -> dict | None:
    cols = [y_col, x_col] + ctrl_cols
    sub = df.dropna(subset=cols).copy()
    if len(sub) < 50 or sub["wallet_l"].nunique() < 10 or sub["event_slug"].nunique() < 5:
        return None
    # Standardize Y, X, and controls within sample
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

    C_list = []
    for c in ctrl_cols:
        v = sub[c].to_numpy(float)
        sd = float(np.std(v, ddof=1))
        if sd > 1e-12:
            C_list.append((v - float(np.mean(v))) / sd)
    X = np.column_stack([np.ones(len(sub)), x_z] + C_list)
    beta, *_ = np.linalg.lstsq(X, y_z, rcond=None)
    resid = y_z - X @ beta
    se = _twoway_cluster_se(
        X,
        resid,
        sub["wallet_l"].to_numpy(),
        sub["event_slug"].astype(str).to_numpy(),
    )
    b_x = float(beta[1])
    se_x = float(se[1])
    t_x = b_x / se_x if se_x > 0 else np.nan
    return {
        "n_obs": len(sub),
        "n_wallets": int(sub["wallet_l"].nunique()),
        "n_markets": int(sub["condition_id"].nunique()),
        "n_events": int(sub["event_slug"].nunique()),
        "beta_std": b_x,
        "se_twoway": se_x,
        "t_twoway": float(t_x),
    }


def analyze_sample(sample: str, dir_name: str, mkt_file: str, split_q: float) -> tuple[list[dict], list[dict]]:
    print(f"\n=== Stage 3A: {sample} ===")
    markets = pd.read_csv(ROOT / "data" / "interim" / mkt_file)
    markets["condition_id"] = markets["condition_id"].astype(str)
    markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
    markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
    closed = pd.to_numeric(markets.get("closed_ts", pd.Series(np.nan, index=markets.index)), errors="coerce")
    markets["outcome_available_ts"] = closed.fillna(markets["resolution_ts"])
    cutoff = float(markets["resolution_ts"].quantile(split_q))

    execs = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "executions.csv.gz", dtype={"token_id": str})
    positions = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "positions.csv.gz")

    # 1. Stage 2 price & context attachment (for D and A_clean histories)
    ref_df, wallet_txs = build_market_price_series(execs)
    exp_inc = filter_exposure_increasing(execs)
    exp_inc = exp_inc.merge(
        markets[["condition_id", "resolution_ts", "event_slug", "start_ts", "end_ts"]].drop_duplicates("condition_id"),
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
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])
    cands_1h = compute_market_backward_moves(ref_df, markets, lookback_hours=1)
    theta_1h = calibrate_move_threshold(cands_1h, train_ids, quantile=0.90)
    events_1h = detect_price_movement_events(cands_1h, threshold=theta_1h, cooldown_seconds=3600)
    ctx_df = assign_trading_contexts(priced, events_1h, wallet_txs, response_window_sec=3600, lookback_hours=1)

    # 2. Point-in-time behavioral features on all executions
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
    ex["is_red_or_rev"] = ex["position_action"].isin(["reducing", "closing", "reversing"]).astype(float)
    ex["prior_red_or_rev"] = ((ex.groupby(["wallet_l", "condition_id"], sort=False)["is_red_or_rev"].cumsum() - ex["is_red_or_rev"]) > 0).astype(float)
    first_ts = ex.groupby(["wallet_l", "condition_id"], sort=False)["timestamp"].transform("first")
    cum_build = ex.groupby(["wallet_l", "condition_id"], sort=False)["build_quantity"].cumsum()
    elapsed_hr = (ex["timestamp"] - first_ts) / 3600.0
    ex["log_build_speed"] = np.where((ex["prior_build_count"] >= 1) & (elapsed_hr > 0), np.log1p(np.clip(cum_build / elapsed_hr, 0.0, None)), np.nan)
    ex["dir_change"] = (ex["dir0"] != ex.groupby(["wallet_l", "condition_id"], sort=False)["dir0"].shift(1)).astype(int)
    ex["streak_id"] = ex.groupby(["wallet_l", "condition_id"], sort=False)["dir_change"].cumsum()
    ex["same_dir_streak"] = (ex.groupby(["wallet_l", "condition_id", "streak_id"], sort=False).cumcount() + 1).astype(float)

    # Prior total executions of wallet across all markets strictly before timestamp
    ex_w_sort = ex.sort_values(["wallet_l", "timestamp", "tx_hash"]).copy()
    ex_w_sort["log_prior_execs"] = np.log1p(ex_w_sort.groupby("wallet_l", sort=False).cumcount())
    # Execution fragmentation in [t - 1h, t] in same market by wallet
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

    ex = ex.merge(ex_w_sort[["condition_id", "wallet_l", "tx_hash", "log_prior_execs"]].drop_duplicates(["condition_id", "wallet_l", "tx_hash"]), on=["condition_id", "wallet_l", "tx_hash"], how="left")

    ctx_df["wallet_l"] = ctx_df["wallet"].astype(str).str.lower()
    ctx_df["timestamp"] = pd.to_numeric(ctx_df["timestamp"], errors="coerce")
    panel = ctx_df.merge(
        ex[["condition_id", "wallet_l", "tx_hash", "log_time_since_prev_exec", "prior_build_count", "prior_red_or_rev", "log_build_speed", "same_dir_streak", "exec_frag_1h", "log_prior_execs"]].drop_duplicates(["condition_id", "wallet_l", "tx_hash"]),
        on=["condition_id", "wallet_l", "tx_hash"],
        how="left",
    )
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

    # 3. Rolling PIT historical scores (D_24h primary, ROI_t economic, A_clean_24h exploratory)
    # D_24h market-level availability: max(timestamp + 86400, p_fwd_24h_actual_ts)
    d_valid = panel.dropna(subset=["A_24h", "p_fwd_24h_actual_ts"]).copy()
    d_valid["avail_ts"] = np.maximum(d_valid["timestamp"] + 86400.0, pd.to_numeric(d_valid["p_fwd_24h_actual_ts"], errors="coerce"))
    d_mkt = d_valid.groupby(["wallet_l", "condition_id"], as_index=False).agg(
        mkt_mean=("A_24h", "mean"),
        avail_ts=("avail_ts", "max"),
    )
    panel["pit_D_24h"] = _compute_rolling_pit_tstat_from_markets(d_mkt, "avail_ts", "mkt_mean", panel, min_hist=MIN_HIST)

    ac_valid = panel[(panel["trading_context"] == "A_clean") & panel["A_24h"].notna() & panel["p_fwd_24h_actual_ts"].notna()].copy()
    ac_valid["avail_ts"] = np.maximum(ac_valid["timestamp"] + 86400.0, pd.to_numeric(ac_valid["p_fwd_24h_actual_ts"], errors="coerce"))
    ac_mkt = ac_valid.groupby(["wallet_l", "condition_id"], as_index=False).agg(
        mkt_mean=("A_24h", "mean"),
        avail_ts=("avail_ts", "max"),
    )
    panel["pit_A_clean_24h"] = _compute_rolling_pit_tstat_from_markets(ac_mkt, "avail_ts", "mkt_mean", panel, min_hist=MIN_HIST)

    # Economic benchmark: rolling PIT ROI_t from completed positions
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

    # 4. Run Stage 3A regressions on training-split and full sample
    beh_vars = [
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
    ctrl_cols = ["p0", "volatility_24h", "log_recent_usdc_24h", "market_life_sched", "log_prior_execs"]
    score_cols = [("D_24h_primary", "pit_D_24h"), ("ROI_t_econ", "pit_ROI_t"), ("A_clean_24h_expl", "pit_A_clean_24h")]

    panel["is_train_split"] = panel["condition_id"].isin(train_ids)
    reg_rows = []
    for split_label, sub_df in [("full_sample", panel), ("train_split_only", panel[panel["is_train_split"]])]:
        for score_label, s_col in score_cols:
            for beh_cat, b_col in beh_vars:
                ctrls = [c for c in ctrl_cols if c != b_col]
                res = _fit_ols_twoway(sub_df, b_col, s_col, ctrls)
                if res is None:
                    continue
                reg_rows.append({
                    "sample": sample,
                    "split": split_label,
                    "score_type": score_label,
                    "behavior_category": beh_cat,
                    "behavior_var": b_col,
                    **res,
                })

    # 5. Descriptive position-management outcomes (completed positions; clearly NOT predictors)
    # Match each position's entry_ts to the wallet's PIT D_24h & ROI_t at entry
    pos_c["timestamp"] = pd.to_numeric(pos_c["entry_ts"], errors="coerce")
    pos_c = pos_c.merge(markets[["condition_id", "event_slug"]], on="condition_id", how="left")
    pos_c["pit_D_24h"] = _compute_rolling_pit_tstat_from_markets(d_mkt, "avail_ts", "mkt_mean", pos_c, min_hist=MIN_HIST)
    pos_c["pit_ROI_t"] = _compute_rolling_pit_tstat_from_markets(pos_c, "outcome_available_ts", "gross_roi", pos_c, min_hist=MIN_HIST)
    pos_c["closed_out_flag"] = pos_c["closed_out"].astype(float)
    pos_c["has_reduction_flag"] = (pd.to_numeric(pos_c["n_exec"], errors="coerce") > pd.to_numeric(pos_c["n_build_exec"], errors="coerce")).astype(float)
    pos_c["log_build_hhi"] = pd.to_numeric(pos_c["build_hhi"], errors="coerce")
    pos_c["log_holding_hours_closed"] = np.where(pos_c["closed_out"].astype(bool), np.log1p(np.clip(pd.to_numeric(pos_c["holding_hours"], errors="coerce"), 0.0, None)), np.nan)
    pos_c["p0"] = pd.to_numeric(pos_c["entry_price"], errors="coerce")
    pos_c["log_prior_execs"] = 0.0  # position-level placeholder

    desc_rows = []
    for score_label, s_col in [("D_24h_primary", "pit_D_24h"), ("ROI_t_econ", "pit_ROI_t")]:
        for b_col in ["closed_out_flag", "has_reduction_flag", "log_build_hhi", "log_holding_hours_closed"]:
            res = _fit_ols_twoway(pos_c, b_col, s_col, ["p0"])
            if res is None:
                continue
            desc_rows.append({
                "sample": sample,
                "split": "descriptive_completed_positions",
                "score_type": score_label,
                "behavior_category": "Descriptive position outcome",
                "behavior_var": b_col,
                **res,
            })

    print(f"  Stage 3A complete: {len(reg_rows)} execution regressions, {len(desc_rows)} descriptive position regressions")
    return reg_rows, desc_rows


def main() -> None:
    all_reg, all_desc = [], []
    for sample, dir_name, mkt_file, split_q in SAMPLES:
        r, d = analyze_sample(sample, dir_name, mkt_file, split_q)
        all_reg.extend(r)
        all_desc.extend(d)
    pd.DataFrame(all_reg + all_desc).to_csv(OUT_DIR / "table_stage3a_behavioral_characterization.csv", index=False)
    print("\nSaved table_stage3a_behavioral_characterization.csv to", OUT_DIR)


if __name__ == "__main__":
    main()
