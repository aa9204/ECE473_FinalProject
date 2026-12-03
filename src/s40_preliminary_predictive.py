"""Stage 3 Preflight Section 5: Preliminary Predictive Comparison (M0-M3)."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s33_phase1e_results import spearman  # noqa: E402
from stage2_prices import (  # noqa: E402
    PRIMARY_FORWARD_TOLERANCES_SEC,
    PRIMARY_PRE_TOLERANCE_SEC,
    build_market_price_series,
)
from stage2_skill import filter_exposure_increasing  # noqa: E402

OUT_DIR = ROOT / "output" / "stage3_preflight"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 20261203
N_BOOTSTRAPS = 500

SAMPLES = [
    ("US", "us", "markets.csv", 0.50, "us_rolling_skill_point_in_time_v2.csv"),
    ("Non-US", "nonus", "markets_nonus.csv", 0.40, "non_us_rolling_skill_point_in_time_v2.csv"),
    ("GE", "ge", "markets_ge.csv", 0.50, "ge_rolling_skill_point_in_time_v2.csv"),
]


def _fit_ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    Xd = np.column_stack([np.ones(len(X)), X])
    beta, *_ = np.linalg.lstsq(Xd, y, rcond=None)
    return beta


def _pred_ols(X: np.ndarray, beta: np.ndarray) -> np.ndarray:
    Xd = np.column_stack([np.ones(len(X)), X])
    return Xd @ beta


def _fit_logistic_irls(X: np.ndarray, y: np.ndarray, l2: float = 1e-4, max_iter: int = 30) -> np.ndarray:
    Xd = np.column_stack([np.ones(len(X)), X])
    n, p = Xd.shape
    beta = np.zeros(p, dtype=float)
    reg = np.eye(p, dtype=float) * l2
    reg[0, 0] = 0.0  # do not regularize intercept
    for _ in range(max_iter):
        eta = np.clip(Xd @ beta, -20.0, 20.0)
        prob = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(prob * (1.0 - prob), 1e-6, 0.25)
        grad = Xd.T @ (prob - y) + reg @ beta
        hess = (Xd.T * w) @ Xd + reg
        try:
            step = np.linalg.solve(hess, grad)
        except np.linalg.LinAlgError:
            break
        beta -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return beta


def _pred_logistic(X: np.ndarray, beta: np.ndarray) -> np.ndarray:
    Xd = np.column_stack([np.ones(len(X)), X])
    eta = np.clip(Xd @ beta, -20.0, 20.0)
    return np.clip(1.0 / (1.0 + np.exp(-eta)), 1e-6, 1.0 - 1e-6)


def _attach_rolling_pit_skill(exec_df: pd.DataFrame, roll_path: Path) -> pd.DataFrame:
    """Attach strictly prior rolling PIT eb_skill (score_available_ts < exec timestamp)."""
    roll = pd.read_csv(roll_path)
    roll["wallet"] = roll["wallet"].astype(str).str.lower()
    roll["score_available_ts"] = pd.to_numeric(roll["score_available_ts"], errors="coerce")
    roll["eb_skill"] = pd.to_numeric(roll["eb_skill"], errors="coerce")
    # Note: in s31_dynamic_skill.py, outcome_leakage_detected was set to n_markets.notna()
    # while the underlying score strictly used outcome_available_ts < timestamp.
    roll = roll[roll["n_markets"].ge(3) & roll["eb_skill"].notna() & roll["score_available_ts"].notna()].copy()
    roll = roll.sort_values(["score_available_ts", "wallet"]).drop_duplicates(["wallet", "score_available_ts"], keep="last")

    ex = exec_df.copy()
    ex["wallet_l"] = ex["wallet"].astype(str).str.lower()
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce")
    ex = ex.sort_values("timestamp").reset_index(drop=True)
    roll_sorted = roll[["wallet", "score_available_ts", "eb_skill"]].rename(columns={"wallet": "wallet_l"}).sort_values("score_available_ts")

    merged = pd.merge_asof(
        ex,
        roll_sorted,
        left_on="timestamp",
        right_on="score_available_ts",
        by="wallet_l",
        direction="backward",
        allow_exact_matches=True,
    )
    return merged


def _build_market_time_grid(
    sample: str,
    markets: pd.DataFrame,
    execs: pd.DataFrame,
    roll_path: Path,
    split_q: float,
) -> tuple[pd.DataFrame, dict]:
    """Construct non-overlapping market-time grid with point-in-time features & targets."""
    cutoff = float(markets["resolution_ts"].quantile(split_q))

    # 1. Deduplicated transaction-price series (taker-preferred per tx_hash, no maker/taker cancellation!)
    ref_df, _ = build_market_price_series(execs)
    ref_df = ref_df.sort_values(["condition_id", "t", "tx_hash"]).reset_index(drop=True)

    # Deduplicated taker-preferred executions for signed market flow
    ex_dedup = execs.copy()
    ex_dedup["condition_id"] = ex_dedup["condition_id"].astype(str)
    ex_dedup["tx_hash"] = ex_dedup["tx_hash"].astype(str)
    ex_dedup["timestamp"] = pd.to_numeric(ex_dedup["timestamp"], errors="coerce")
    ex_dedup["usdc"] = pd.to_numeric(ex_dedup["usdc"], errors="coerce").fillna(0.0)
    ex_dedup["dir0"] = pd.to_numeric(ex_dedup["dir0"], errors="coerce").fillna(0.0)
    ex_dedup["build_quantity"] = pd.to_numeric(ex_dedup["build_quantity"], errors="coerce").fillna(0.0)
    ex_dedup["_role_rank"] = np.where(ex_dedup["role"].astype(str).str.lower() == "taker", 0, 1)
    ex_dedup = (
        ex_dedup.sort_values(["condition_id", "timestamp", "tx_hash", "_role_rank"])
        .drop_duplicates(["condition_id", "tx_hash"], keep="first")
        .reset_index(drop=True)
    )
    ex_dedup["signed_usdc"] = ex_dedup["dir0"] * ex_dedup["usdc"]
    ex_dedup["signed_build_usdc"] = np.where(ex_dedup["build_quantity"] > 0, ex_dedup["signed_usdc"], 0.0)

    # 2. Exposure-increasing executions with strictly prior wallet features & rolling PIT skill
    ex_all = execs.copy()
    ex_all["condition_id"] = ex_all["condition_id"].astype(str)
    ex_all["wallet"] = ex_all["wallet"].astype(str)
    ex_all["timestamp"] = pd.to_numeric(ex_all["timestamp"], errors="coerce")
    ex_all["usdc"] = pd.to_numeric(ex_all["usdc"], errors="coerce").fillna(0.0)
    ex_all["dir0"] = pd.to_numeric(ex_all["dir0"], errors="coerce").fillna(0.0)
    ex_all["build_quantity"] = pd.to_numeric(ex_all["build_quantity"], errors="coerce").fillna(0.0)
    ex_all = ex_all.sort_values(["condition_id", "timestamp", "tx_hash"]).reset_index(drop=True)
    ex_all["is_build"] = (ex_all["build_quantity"] > 0).astype(int)
    ex_all["prior_build_count"] = ex_all.groupby(["wallet", "condition_id"], sort=False)["is_build"].cumsum() - ex_all["is_build"]
    ex_all["has_prior_build"] = (ex_all["prior_build_count"] >= 1).astype(float)
    ex_all["dir_change"] = (ex_all["dir0"] != ex_all.groupby(["wallet", "condition_id"], sort=False)["dir0"].shift(1)).astype(int)
    ex_all["streak_id"] = ex_all.groupby(["wallet", "condition_id"], sort=False)["dir_change"].cumsum()
    ex_all["same_dir_streak"] = (ex_all.groupby(["wallet", "condition_id", "streak_id"], sort=False).cumcount() + 1).astype(float)

    exp_inc = filter_exposure_increasing(ex_all)
    exp_inc = _attach_rolling_pit_skill(exp_inc, roll_path)
    exp_inc = exp_inc.merge(
        markets[["condition_id", "resolution_ts", "event_slug", "start_ts", "end_ts", "winning_index"]].drop_duplicates("condition_id"),
        on="condition_id",
        how="inner",
    )
    exp_inc = exp_inc[exp_inc["timestamp"] < exp_inc["resolution_ts"]].copy()

    # Volume diagnostics: eligible wallets vs PIT-scored decisions
    tot_exp_vol = float(exp_inc["usdc"].sum())
    scored_wallets = set(exp_inc.loc[exp_inc["eb_skill"].notna(), "wallet_l"].unique())
    vol_eligible_wallets = float(exp_inc.loc[exp_inc["wallet_l"].isin(scored_wallets), "usdc"].sum())
    vol_pit_decisions = float(exp_inc.loc[exp_inc["eb_skill"].notna(), "usdc"].sum())

    # Pre-index market arrays for fast lookup
    ref_groups = {
        cid: (
            g["t"].to_numpy(float),
            g["p"].to_numpy(float),
            np.cumsum(np.insert(g["usdc"].to_numpy(float), 0, 0.0)),
        )
        for cid, g in ref_df.groupby("condition_id", sort=False)
    }
    flow_groups = {
        cid: (
            g["timestamp"].to_numpy(float),
            np.cumsum(np.insert(g["usdc"].to_numpy(float), 0, 0.0)),
            np.cumsum(np.insert(g["signed_usdc"].to_numpy(float), 0, 0.0)),
            np.cumsum(np.insert(g["signed_build_usdc"].to_numpy(float), 0, 0.0)),
        )
        for cid, g in ex_dedup.groupby("condition_id", sort=False)
    }

    # Build hourly grid points where >= 1 exposure-increasing execution occurred in (t_grid - 3600, t_grid]
    exp_inc["t_grid"] = np.ceil(exp_inc["timestamp"] / 3600.0) * 3600.0
    exp_inc = exp_inc[exp_inc["t_grid"] < exp_inc["resolution_ts"]].copy()

    # Aggregate execution features per (condition_id, t_grid)
    exp_inc["dir_usdc"] = exp_inc["dir0"] * exp_inc["usdc"]
    exp_inc["skill_dir_usdc"] = np.where(exp_inc["eb_skill"].notna(), exp_inc["eb_skill"] * exp_inc["dir_usdc"], 0.0)
    exp_inc["scored_usdc"] = np.where(exp_inc["eb_skill"].notna(), exp_inc["usdc"], 0.0)
    exp_inc["streak_usdc"] = exp_inc["same_dir_streak"] * exp_inc["usdc"]
    exp_inc["prior_build_usdc"] = exp_inc["has_prior_build"] * exp_inc["usdc"]

    grid = exp_inc.groupby(["condition_id", "t_grid"], as_index=False).agg(
        win_usdc=("usdc", "sum"),
        win_n_exec=("tx_hash", "size"),
        win_n_wallets=("wallet_l", "nunique"),
        win_dir_usdc=("dir_usdc", "sum"),
        win_skill_dir_usdc=("skill_dir_usdc", "sum"),
        win_scored_usdc=("scored_usdc", "sum"),
        win_streak_usdc=("streak_usdc", "sum"),
        win_prior_build_usdc=("prior_build_usdc", "sum"),
    )
    grid = grid.merge(
        markets[["condition_id", "event_slug", "start_ts", "end_ts", "resolution_ts", "winning_index"]].drop_duplicates("condition_id"),
        on="condition_id",
        how="left",
    )
    grid["outcome0"] = np.where(
        pd.to_numeric(grid["winning_index"], errors="coerce") == 0,
        1.0,
        np.where(pd.to_numeric(grid["winning_index"], errors="coerce") == 1, 0.0, np.nan),
    )
    grid["eb_skill_dir_wt"] = np.where(grid["win_scored_usdc"] > 0, grid["win_skill_dir_usdc"] / grid["win_scored_usdc"], np.nan)
    grid["avg_same_dir_streak"] = grid["win_streak_usdc"] / grid["win_usdc"].replace(0, np.nan)
    grid["share_prior_build"] = grid["win_prior_build_usdc"] / grid["win_usdc"].replace(0, np.nan)
    grid["has_scored_wallet"] = grid["win_scored_usdc"] > 0

    # Attach market-state and forward price targets at t_grid
    n = len(grid)
    p_cur = np.full(n, np.nan)
    recent_usdc_24h = np.full(n, np.nan)
    vol_24h = np.full(n, np.nan)
    mkt_signed_build_1h = np.full(n, np.nan)
    mkt_dir_imb_1h = np.full(n, np.nan)
    p_fwd_1h = np.full(n, np.nan)
    p_fwd_24h = np.full(n, np.nan)

    cids = grid["condition_id"].to_numpy()
    t_arr_g = grid["t_grid"].to_numpy(float)
    res_arr = pd.to_numeric(grid["resolution_ts"], errors="coerce").to_numpy(float)
    tol_pre = PRIMARY_PRE_TOLERANCE_SEC
    tol_1h = PRIMARY_FORWARD_TOLERANCES_SEC[1]
    tol_24h = PRIMARY_FORWARD_TOLERANCES_SEC[24]

    for i in range(n):
        cid = cids[i]
        t = t_arr_g[i]
        res_t = res_arr[i]
        rg = ref_groups.get(cid)
        if rg is not None:
            rt, rp, rc_u = rg
            idx_cur = int(np.searchsorted(rt, t, side="right")) - 1
            if idx_cur >= 0 and (t - rt[idx_cur]) <= tol_pre:
                p_cur[i] = rp[idx_cur]
            lo24 = int(np.searchsorted(rt, t - 86400.0, side="left"))
            hi24 = int(np.searchsorted(rt, t, side="right"))
            recent_usdc_24h[i] = rc_u[hi24] - rc_u[lo24]
            if hi24 - lo24 >= 3:
                vol_24h[i] = float(np.std(np.diff(rp[lo24:hi24]), ddof=1))

            # Forward 1h
            t1 = t + 3600.0
            if t1 < res_t:
                j1 = int(np.searchsorted(rt, t1, side="right")) - 1
                if j1 >= 0 and rt[j1] > t and (t1 - rt[j1]) <= tol_1h:
                    p_fwd_1h[i] = rp[j1]
            # Forward 24h
            t24 = t + 86400.0
            if t24 < res_t:
                j24 = int(np.searchsorted(rt, t24, side="right")) - 1
                if j24 >= 0 and rt[j24] > t and (t24 - rt[j24]) <= tol_24h:
                    p_fwd_24h[i] = rp[j24]

        fg = flow_groups.get(cid)
        if fg is not None:
            ft, fc_u, fc_su, fc_sbu = fg
            hi1 = int(np.searchsorted(ft, t, side="right"))
            lo1 = int(np.searchsorted(ft, t - 3600.0, side="left"))
            tot1 = fc_u[hi1] - fc_u[lo1]
            sv1 = fc_su[hi1] - fc_su[lo1]
            sbv1 = fc_sbu[hi1] - fc_sbu[lo1]
            mkt_signed_build_1h[i] = sbv1
            if tot1 > 0:
                mkt_dir_imb_1h[i] = sv1 / tot1

    grid["p_cur"] = p_cur
    grid["recent_usdc_24h"] = recent_usdc_24h
    grid["log_recent_usdc_24h"] = np.log1p(np.clip(recent_usdc_24h, 0.0, None))
    grid["volatility_24h"] = vol_24h
    end_ts = pd.to_numeric(grid["end_ts"], errors="coerce")
    start_ts = pd.to_numeric(grid["start_ts"], errors="coerce")
    grid["log_hours_to_sched_end"] = np.log1p(np.clip((end_ts - grid["t_grid"]) / 3600.0, 0.0, None))
    grid["market_life_sched"] = np.clip((grid["t_grid"] - start_ts) / (end_ts - start_ts).replace(0, np.nan), 0.0, 1.5)
    grid["mkt_signed_build_vol_1h"] = np.sign(mkt_signed_build_1h) * np.log1p(np.abs(mkt_signed_build_1h))
    grid["mkt_dir_imbalance_1h"] = mkt_dir_imb_1h
    grid["rel_exec_size_vs_24h_mkt"] = np.where(grid["recent_usdc_24h"] > 0, grid["win_usdc"] / grid["recent_usdc_24h"], np.nan)
    grid["y_1h"] = p_fwd_1h - grid["p_cur"]
    grid["y_24h"] = p_fwd_24h - grid["p_cur"]
    grid["cutoff_ts"] = cutoff

    diag = {
        "sample": sample,
        "cutoff_ts": cutoff,
        "total_exp_inc_vol": tot_exp_vol,
        "vol_from_eligible_wallets": vol_eligible_wallets,
        "share_vol_eligible_wallets": vol_eligible_wallets / max(1e-12, tot_exp_vol),
        "vol_at_pit_scored_decisions": vol_pit_decisions,
        "share_vol_pit_scored_decisions": vol_pit_decisions / max(1e-12, tot_exp_vol),
        "total_scored_wallets": len(scored_wallets),
    }
    return grid, diag


def _non_overlapping(df: pd.DataFrame, min_gap_sec: float) -> pd.DataFrame:
    if df.empty:
        return df
    out_idx = []
    for _, grp in df.sort_values(["condition_id", "t_grid"]).groupby("condition_id", sort=False):
        last_t = -np.inf
        for idx, t in zip(grp.index, grp["t_grid"]):
            if t - last_t >= min_gap_sec:
                out_idx.append(idx)
                last_t = t
    return df.loc[out_idx].copy()


def _eval_regression_metrics(y: np.ndarray, yhat: np.ndarray, mkt_ids: np.ndarray) -> dict:
    err = y - yhat
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    denom = float(np.sum(y ** 2))
    r2_zero = float(1.0 - np.sum(err ** 2) / denom) if denom > 0 else np.nan
    rho, _ = spearman(yhat, y)
    # Market-balanced MAE and R2
    df_m = pd.DataFrame({"cid": mkt_ids, "abs_e": np.abs(err), "sq_e": err ** 2, "sq_y": y ** 2})
    m_agg = df_m.groupby("cid", sort=False).mean()
    mae_mb = float(m_agg["abs_e"].mean())
    r2_mb = float(1.0 - m_agg["sq_e"].sum() / m_agg["sq_y"].sum()) if m_agg["sq_y"].sum() > 0 else np.nan
    return {"mae": mae, "rmse": rmse, "r2_vs_bench": r2_zero, "spearman_rho": rho, "mae_mkt_bal": mae_mb, "r2_mkt_bal": r2_mb}


def _eval_binary_metrics(y: np.ndarray, p: np.ndarray, p_bench: np.ndarray, mkt_ids: np.ndarray) -> dict:
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    pb = np.clip(p_bench, 1e-6, 1.0 - 1e-6)
    brier = float(np.mean((y - p) ** 2))
    brier_b = float(np.mean((y - pb) ** 2))
    logloss = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    bss = float(1.0 - brier / brier_b) if brier_b > 0 else np.nan
    df_m = pd.DataFrame({"cid": mkt_ids, "brier": (y - p) ** 2, "ll": -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))})
    m_agg = df_m.groupby("cid", sort=False).mean()
    return {
        "brier": brier,
        "logloss": logloss,
        "brier_skill_vs_bench": bss,
        "brier_mkt_bal": float(m_agg["brier"].mean()),
        "logloss_mkt_bal": float(m_agg["ll"].mean()),
    }


def _event_bootstrap_diff(
    ev_df: pd.DataFrame,
    y: np.ndarray,
    preds: dict[str, np.ndarray],
    is_binary: bool,
    n_boot: int = N_BOOTSTRAPS,
    seed: int = SEED,
) -> dict[tuple[str, str], tuple[float, float, float]]:
    """Bootstrap event_slug blocks to compute 95% CIs for paired loss reduction (A - B)."""
    events = ev_df["event_slug"].astype(str).to_numpy()
    uniq_ev = np.unique(events)
    if len(uniq_ev) < 3:
        return {}
    ev_to_idx = {e: np.where(events == e)[0] for e in uniq_ev}
    rng = np.random.default_rng(seed)

    pairs = [("M0", "M1"), ("M0", "M2"), ("M0", "M3"), ("M1", "M2"), ("M2", "M3")]
    pairs = [(a, b) for a, b in pairs if a in preds and b in preds]
    loss = {}
    for name, p in preds.items():
        loss[name] = (y - p) ** 2 if is_binary else np.abs(y - p)

    obs_diff = {pair: float(np.mean(loss[pair[0]]) - np.mean(loss[pair[1]])) for pair in pairs}
    draws = {pair: [] for pair in pairs}
    for _ in range(n_boot):
        chosen = rng.choice(uniq_ev, size=len(uniq_ev), replace=True)
        idx = np.concatenate([ev_to_idx[e] for e in chosen])
        for a, b in pairs:
            draws[(a, b)].append(float(np.mean(loss[a][idx]) - np.mean(loss[b][idx])))
    return {
        pair: (obs_diff[pair], float(np.quantile(draws[pair], 0.025)), float(np.quantile(draws[pair], 0.975)))
        for pair in pairs
    }


def run_target_comparison(
    sample: str,
    grid: pd.DataFrame,
    diag: dict,
    target_col: str,
    horizon_sec: float,
    is_binary: bool,
) -> tuple[list[dict], list[dict]]:
    cutoff = diag["cutoff_ts"]
    # Strict target observability:
    # Train: t_grid + horizon_sec <= cutoff and < resolution_ts
    # Eval: t_grid > cutoff and t_grid + horizon_sec < resolution_ts
    valid = grid.dropna(subset=[target_col, "p_cur"]).copy()
    tr_raw = valid[(valid["t_grid"] + horizon_sec <= cutoff) & (valid["t_grid"] + horizon_sec < valid["resolution_ts"])].copy()
    ev_raw = valid[(valid["t_grid"] > cutoff) & (valid["t_grid"] + horizon_sec < valid["resolution_ts"])].copy()

    step_sec = 86400.0 if horizon_sec >= 86400.0 else 3600.0
    tr_all = _non_overlapping(tr_raw, step_sec)
    ev_all = _non_overlapping(ev_raw, step_sec)

    m0_cols = ["p_cur", "log_recent_usdc_24h", "volatility_24h", "log_hours_to_sched_end", "market_life_sched"]
    m1_cols = m0_cols + ["eb_skill_dir_wt"]
    m2_cols = m0_cols + ["mkt_signed_build_vol_1h", "mkt_dir_imbalance_1h", "rel_exec_size_vs_24h_mkt", "avg_same_dir_streak", "share_prior_build"]
    m3_cols = m0_cols + ["eb_skill_dir_wt"] + ["mkt_signed_build_vol_1h", "mkt_dir_imbalance_1h", "rel_exec_size_vs_24h_mkt", "avg_same_dir_streak", "share_prior_build"]

    # Comparison A (matched): require has_scored_wallet == True
    tr_match = tr_all[tr_all["has_scored_wallet"]].copy()
    ev_match = ev_all[ev_all["has_scored_wallet"]].copy()

    results = []
    coef_rows = []

    configs = [
        ("A_matched_M0_M3", tr_match, ev_match, [("Benchmark", []), ("M0_Market", m0_cols), ("M1_Identity", m1_cols), ("M2_Behavior", m2_cols), ("M3_Combined", m3_cols)]),
        ("B_broad_M0_M2", tr_all, ev_all, [("Benchmark", []), ("M0_Market", m0_cols), ("M2_Behavior", m2_cols)]),
    ]

    for comp_name, tr_df, ev_df, models in configs:
        if len(tr_df) < 30 or len(ev_df) < 20:
            results.append({
                "sample": sample, "comparison": comp_name, "target": target_col,
                "model": "INSUFFICIENT_DATA", "n_train": len(tr_df), "n_eval": len(ev_df),
                "eval_markets": int(ev_df["condition_id"].nunique()), "eval_events": int(ev_df["event_slug"].nunique()),
            })
            continue

        # Training-only median imputation and standardization
        all_feat_cols = sorted({c for _, cols in models for c in cols})
        meds = {c: float(tr_df[c].median()) if tr_df[c].notna().any() else 0.0 for c in all_feat_cols}
        tr_imp = tr_df[all_feat_cols].fillna(meds).astype(float)
        ev_imp = ev_df[all_feat_cols].fillna(meds).astype(float)
        means = tr_imp.mean()
        stds = tr_imp.std(ddof=1).replace(0.0, 1.0).fillna(1.0)
        tr_z = (tr_imp - means) / stds
        ev_z = (ev_imp - means) / stds

        y_tr = tr_df[target_col].to_numpy(float)
        y_ev = ev_df[target_col].to_numpy(float)
        p_cur_ev = ev_df["p_cur"].to_numpy(float)
        mkt_ev = ev_df["condition_id"].to_numpy()

        preds_ev: dict[str, np.ndarray] = {}
        for m_name, cols in models:
            if m_name == "Benchmark":
                yhat = p_cur_ev if is_binary else np.zeros_like(y_ev)
            else:
                X_tr = tr_z[cols].to_numpy(float)
                X_ev = ev_z[cols].to_numpy(float)
                if is_binary:
                    beta = _fit_logistic_irls(X_tr, y_tr)
                    yhat = _pred_logistic(X_ev, beta)
                else:
                    beta = _fit_ols(X_tr, y_tr)
                    yhat = _pred_ols(X_ev, beta)
                for feat_name, b_val in zip(["intercept"] + cols, beta):
                    coef_rows.append({
                        "sample": sample, "comparison": comp_name, "target": target_col,
                        "model": m_name, "feature": feat_name, "coef_std": float(b_val),
                    })
            preds_ev[m_name.split("_")[0]] = yhat

            if is_binary:
                metrics = _eval_binary_metrics(y_ev, yhat, p_cur_ev, mkt_ev)
            else:
                metrics = _eval_regression_metrics(y_ev, yhat, mkt_ev)

            results.append({
                "sample": sample,
                "comparison": comp_name,
                "target": target_col,
                "model": m_name,
                "n_train": len(tr_df),
                "n_eval": len(ev_df),
                "eval_markets": int(ev_df["condition_id"].nunique()),
                "eval_events": int(ev_df["event_slug"].nunique()),
                "eval_volume_usdc": float(ev_df["win_usdc"].sum()),
                "share_vol_eligible_wallets": diag["share_vol_eligible_wallets"],
                "share_vol_pit_scored_decisions": diag["share_vol_pit_scored_decisions"],
                **metrics,
            })

        # Paired event-block bootstrap differences (loss reduction: A - B > 0 means B has lower error!)
        boot_diffs = _event_bootstrap_diff(ev_df, y_ev, preds_ev, is_binary=is_binary)
        for (a, b), (d_obs, d_lo, d_hi) in boot_diffs.items():
            results.append({
                "sample": sample,
                "comparison": comp_name,
                "target": target_col,
                "model": f"PAIRED_LOSS_REDUCTION_{a}_minus_{b}",
                "n_train": len(tr_df),
                "n_eval": len(ev_df),
                "eval_markets": int(ev_df["condition_id"].nunique()),
                "eval_events": int(ev_df["event_slug"].nunique()),
                "paired_diff": d_obs,
                "paired_ci_low": d_lo,
                "paired_ci_high": d_hi,
            })

    return results, coef_rows


def main() -> None:
    all_results = []
    all_coefs = []
    for sample, dir_name, mkt_file, split_q, roll_file in SAMPLES:
        print(f"\n=== Section 5 Preliminary Predictive: {sample} ===")
        markets = pd.read_csv(ROOT / "data" / "interim" / mkt_file)
        markets["condition_id"] = markets["condition_id"].astype(str)
        markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
        markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
        execs = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "executions.csv.gz", dtype={"token_id": str})

        grid, diag = _build_market_time_grid(sample, markets, execs, ROOT / "output" / "phase1c" / roll_file, split_q)
        print(f"  Grid rows={len(grid)}, scored_vol_share={diag['share_vol_pit_scored_decisions']:.3f} (eligible_wallet_vol_share={diag['share_vol_eligible_wallets']:.3f})")

        for target_col, h_sec, is_bin in [
            ("y_1h", 3600.0, False),
            ("y_24h", 86400.0, False),
            ("outcome0", 0.0, True),
        ]:
            res, coefs = run_target_comparison(sample, grid, diag, target_col, h_sec, is_bin)
            all_results.extend(res)
            all_coefs.extend(coefs)

    pd.DataFrame(all_results).to_csv(OUT_DIR / "table_preliminary_predictive_comparison.csv", index=False)
    pd.DataFrame(all_coefs).to_csv(OUT_DIR / "table_preliminary_predictive_coefficients.csv", index=False)
    print("\nDone! Saved table_preliminary_predictive_comparison.csv and coefficients to", OUT_DIR)


if __name__ == "__main__":
    main()
