"""Stage 3B: Behavioral Predictability (Skill-Linked Behaviors vs. Aggregate Order Flow)."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s33_phase1e_results import spearman  # noqa: E402
from s40_preliminary_predictive import (  # noqa: E402
    _attach_rolling_pit_skill,
    _eval_regression_metrics,
    _fit_ols,
    _non_overlapping,
    _pred_ols,
)
from stage2_prices import (  # noqa: E402
    PRIMARY_FORWARD_TOLERANCES_SEC,
    PRIMARY_PRE_TOLERANCE_SEC,
    build_market_price_series,
)
from stage2_skill import filter_exposure_increasing  # noqa: E402

OUT_DIR = ROOT / "output" / "stage3"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 20261203
N_BOOTSTRAPS = 500

SAMPLES = [
    ("US", "us", "markets.csv", 0.50, "us_rolling_skill_point_in_time_v2.csv"),
    ("Non-US", "nonus", "markets_nonus.csv", 0.40, "non_us_rolling_skill_point_in_time_v2.csv"),
    ("GE", "ge", "markets_ge.csv", 0.50, "ge_rolling_skill_point_in_time_v2.csv"),
]

BEH_MAP = {
    "abs_exposure_before": "dir_wt_abs_exposure_before",
    "prior_build_count": "dir_wt_prior_build_count",
    "log_build_speed": "dir_wt_log_build_speed",
    "prior_red_or_rev": "dir_wt_prior_red_or_rev",
    "exec_frag_1h": "dir_wt_exec_frag_1h",
    "log_time_since_prev_exec": "dir_wt_log_time_since_prev_exec",
    "log_rel_exec_size": "dir_wt_log_rel_exec_size",
    "log_usdc": "dir_wt_log_usdc",
    "same_dir_streak": "dir_wt_same_dir_streak",
    "market_life_sched": "dir_wt_market_life_sched",
    "log_hours_to_sched_end": "dir_wt_log_hours_to_sched_end",
}


def _select_stage3a_features(sample: str, t_thresh: float = 2.0) -> list[str]:
    """Select Stage 3A skill-linked behavioral features strictly from training-split D_24h regressions."""
    df = pd.read_csv(OUT_DIR / "table_stage3a_behavioral_characterization.csv")
    sub = df[
        (df["sample"] == sample)
        & (df["split"] == "train_split_only")
        & (df["score_type"] == "D_24h_primary")
        & (df["t_twoway"].abs() >= t_thresh)
    ].copy()
    selected = [BEH_MAP[v] for v in sub["behavior_var"] if v in BEH_MAP]
    return sorted(set(selected))


def _build_stage3b_grid(
    sample: str,
    markets: pd.DataFrame,
    execs: pd.DataFrame,
    roll_path: Path,
    split_q: float,
) -> tuple[pd.DataFrame, float]:
    cutoff = float(markets["resolution_ts"].quantile(split_q))
    ref_df, _ = build_market_price_series(execs)
    ref_df = ref_df.sort_values(["condition_id", "t", "tx_hash"]).reset_index(drop=True)

    # Taker-preferred deduplicated executions for aggregate order flow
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

    # All executions sorted for wallet-in-market point-in-time features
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
    ex["prior_build_count"] = (ex.groupby(["wallet_l", "condition_id"], sort=False)["is_build"].cumsum() - ex["is_build"]).astype(float)
    ex["is_red_or_rev"] = ex["position_action"].isin(["reducing", "closing", "reversing"]).astype(float)
    ex["prior_red_or_rev"] = ((ex.groupby(["wallet_l", "condition_id"], sort=False)["is_red_or_rev"].cumsum() - ex["is_red_or_rev"]) > 0).astype(float)
    first_ts = ex.groupby(["wallet_l", "condition_id"], sort=False)["timestamp"].transform("first")
    cum_build = ex.groupby(["wallet_l", "condition_id"], sort=False)["build_quantity"].cumsum()
    elapsed_hr = (ex["timestamp"] - first_ts) / 3600.0
    ex["log_build_speed"] = np.where((ex["prior_build_count"] >= 1) & (elapsed_hr > 0), np.log1p(np.clip(cum_build / elapsed_hr, 0.0, None)), np.nan)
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

    exp_inc = filter_exposure_increasing(ex)
    exp_inc = _attach_rolling_pit_skill(exp_inc, roll_path)
    exp_inc = exp_inc.merge(
        markets[["condition_id", "resolution_ts", "event_slug", "start_ts", "end_ts"]].drop_duplicates("condition_id"),
        on="condition_id",
        how="inner",
    )
    exp_inc = exp_inc[exp_inc["timestamp"] < exp_inc["resolution_ts"]].copy()

    end_ts = pd.to_numeric(exp_inc["end_ts"], errors="coerce")
    start_ts = pd.to_numeric(exp_inc["start_ts"], errors="coerce")
    exp_inc["market_life_sched"] = np.clip((exp_inc["timestamp"] - start_ts) / (end_ts - start_ts).replace(0, np.nan), 0.0, 1.5)
    exp_inc["log_hours_to_sched_end"] = np.log1p(np.clip((end_ts - exp_inc["timestamp"]) / 3600.0, 0.0, None))
    exp_inc["abs_exposure_before"] = np.log1p(np.abs(pd.to_numeric(exp_inc["exposure_before"], errors="coerce").fillna(0.0)))
    exp_inc["log_usdc"] = np.log1p(exp_inc["usdc"])

    # Pre-index ref_df for fast 24h market volume lookup at execution timestamp for log_rel_exec_size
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

    ex_cids = exp_inc["condition_id"].to_numpy()
    ex_ts = exp_inc["timestamp"].to_numpy(float)
    ex_u = exp_inc["usdc"].to_numpy(float)
    rel_sz = np.full(len(exp_inc), np.nan)
    for i in range(len(exp_inc)):
        rg = ref_groups.get(ex_cids[i])
        if rg is None:
            continue
        rt, _, rc_u = rg
        lo24 = int(np.searchsorted(rt, ex_ts[i] - 86400.0, side="left"))
        hi24 = int(np.searchsorted(rt, ex_ts[i], side="left"))
        v24 = rc_u[hi24] - rc_u[lo24]
        if v24 > 0:
            rel_sz[i] = np.log1p(ex_u[i] / v24)
    exp_inc["log_rel_exec_size"] = rel_sz

    # Build hourly grid & aggregate directional-weighted behaviors
    exp_inc["t_grid"] = np.ceil(exp_inc["timestamp"] / 3600.0) * 3600.0
    exp_inc = exp_inc[exp_inc["t_grid"] < exp_inc["resolution_ts"]].copy()
    exp_inc["scored_usdc"] = np.where(exp_inc["eb_skill"].notna(), exp_inc["usdc"], 0.0)

    for src_col, dst_col in BEH_MAP.items():
        val = pd.to_numeric(exp_inc[src_col], errors="coerce").fillna(0.0)
        exp_inc[f"_dw_{dst_col}"] = exp_inc["dir0"] * exp_inc["usdc"] * val

    agg_dict = {"win_usdc": ("usdc", "sum"), "win_scored_usdc": ("scored_usdc", "sum")}
    for dst_col in BEH_MAP.values():
        agg_dict[dst_col] = (f"_dw_{dst_col}", "sum")

    grid = exp_inc.groupby(["condition_id", "t_grid"], as_index=False).agg(**agg_dict)
    for dst_col in BEH_MAP.values():
        grid[dst_col] = grid[dst_col] / grid["win_usdc"].replace(0, np.nan)

    grid = grid.merge(
        markets[["condition_id", "event_slug", "start_ts", "end_ts", "resolution_ts"]].drop_duplicates("condition_id"),
        on="condition_id",
        how="left",
    )
    grid["has_scored_wallet"] = grid["win_scored_usdc"] > 0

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

            t1 = t + 3600.0
            if t1 < res_t:
                j1 = int(np.searchsorted(rt, t1, side="right")) - 1
                if j1 >= 0 and rt[j1] > t and (t1 - rt[j1]) <= tol_1h:
                    p_fwd_1h[i] = rp[j1]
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
    grid["log_recent_usdc_24h"] = np.log1p(np.clip(recent_usdc_24h, 0.0, None))
    grid["volatility_24h"] = vol_24h
    g_end = pd.to_numeric(grid["end_ts"], errors="coerce")
    g_start = pd.to_numeric(grid["start_ts"], errors="coerce")
    grid["log_hours_to_sched_end"] = np.log1p(np.clip((g_end - grid["t_grid"]) / 3600.0, 0.0, None))
    grid["market_life_sched"] = np.clip((grid["t_grid"] - g_start) / (g_end - g_start).replace(0, np.nan), 0.0, 1.5)
    grid["mkt_signed_build_vol_1h"] = np.sign(mkt_signed_build_1h) * np.log1p(np.abs(mkt_signed_build_1h))
    grid["mkt_dir_imbalance_1h"] = mkt_dir_imb_1h
    grid["y_1h"] = p_fwd_1h - grid["p_cur"]
    grid["y_24h"] = p_fwd_24h - grid["p_cur"]
    return grid, cutoff


def _boot_paired(ev_df: pd.DataFrame, y: np.ndarray, preds: dict[str, np.ndarray]) -> dict[tuple[str, str], tuple[float, float, float]]:
    events = ev_df["event_slug"].astype(str).to_numpy()
    uniq_ev = np.unique(events)
    if len(uniq_ev) < 3:
        return {}
    ev_to_idx = {e: np.where(events == e)[0] for e in uniq_ev}
    rng = np.random.default_rng(SEED)
    pairs = [
        ("M0", "M2_flow"),
        ("M0", "M2_skill_beh"),
        ("M0", "M2_all_beh"),
        ("M2_flow", "M2_skill_beh"),
        ("M2_flow", "M2_all_beh"),
        ("M2_skill_beh", "M2_all_beh"),
    ]
    pairs = [(a, b) for a, b in pairs if a in preds and b in preds]
    loss = {k: np.abs(y - v) for k, v in preds.items()}
    obs = {p: float(np.mean(loss[p[0]]) - np.mean(loss[p[1]])) for p in pairs}
    draws = {p: [] for p in pairs}
    for _ in range(N_BOOTSTRAPS):
        chosen = rng.choice(uniq_ev, size=len(uniq_ev), replace=True)
        idx = np.concatenate([ev_to_idx[e] for e in chosen])
        for a, b in pairs:
            draws[(a, b)].append(float(np.mean(loss[a][idx]) - np.mean(loss[b][idx])))
    return {
        p: (obs[p], float(np.quantile(draws[p], 0.025)), float(np.quantile(draws[p], 0.975)))
        for p in pairs
    }


def main() -> None:
    rows = []
    sel_rows = []
    for sample, dir_name, mkt_file, split_q, roll_file in SAMPLES:
        print(f"\n=== Stage 3B: {sample} ===")
        skill_feats = _select_stage3a_features(sample, t_thresh=2.0)
        print(f"  Training-selected Stage 3A features: {skill_feats}")
        sel_rows.append({"sample": sample, "selected_skill_features": "|".join(skill_feats), "n_features": len(skill_feats)})

        markets = pd.read_csv(ROOT / "data" / "interim" / mkt_file)
        markets["condition_id"] = markets["condition_id"].astype(str)
        markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
        markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
        execs = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "executions.csv.gz", dtype={"token_id": str})

        grid, cutoff = _build_stage3b_grid(sample, markets, execs, ROOT / "output" / "phase1c" / roll_file, split_q)

        m0_cols = ["p_cur", "log_recent_usdc_24h", "volatility_24h", "log_hours_to_sched_end", "market_life_sched"]
        flow_cols = ["mkt_signed_build_vol_1h", "mkt_dir_imbalance_1h"]
        models = [
            ("Benchmark", []),
            ("M0", m0_cols),
            ("M2_flow", m0_cols + flow_cols),
        ]
        if skill_feats:
            models.append(("M2_skill_beh", m0_cols + skill_feats))
            models.append(("M2_all_beh", m0_cols + flow_cols + skill_feats))

        for target_col, h_sec in [("y_1h", 3600.0), ("y_24h", 86400.0)]:
            valid = grid.dropna(subset=[target_col, "p_cur"]).copy()
            tr_raw = valid[(valid["t_grid"] + h_sec <= cutoff) & (valid["t_grid"] + h_sec < valid["resolution_ts"])].copy()
            ev_raw = valid[(valid["t_grid"] > cutoff) & (valid["t_grid"] + h_sec < valid["resolution_ts"])].copy()
            step_sec = 86400.0 if h_sec >= 86400.0 else 3600.0
            tr_all = _non_overlapping(tr_raw, step_sec)
            ev_all = _non_overlapping(ev_raw, step_sec)
            tr_match = tr_all[tr_all["has_scored_wallet"]].copy()
            ev_match = ev_all[ev_all["has_scored_wallet"]].copy()

            for comp_name, tr_df, ev_df in [("A_matched_scored", tr_match, ev_match), ("B_broad_all", tr_all, ev_all)]:
                if len(tr_df) < 30 or len(ev_df) < 20:
                    rows.append({
                        "sample": sample, "target": target_col, "comparison": comp_name,
                        "model": "INSUFFICIENT_DATA", "n_train": len(tr_df), "n_eval": len(ev_df),
                        "eval_markets": int(ev_df["condition_id"].nunique()), "eval_events": int(ev_df["event_slug"].nunique()),
                    })
                    continue

                all_cols = sorted({c for _, cs in models for c in cs})
                meds = {c: float(tr_df[c].median()) if tr_df[c].notna().any() else 0.0 for c in all_cols}
                tr_imp = tr_df[all_cols].fillna(meds).astype(float)
                ev_imp = ev_df[all_cols].fillna(meds).astype(float)
                means = tr_imp.mean()
                stds = tr_imp.std(ddof=1).replace(0.0, 1.0).fillna(1.0)
                tr_z = (tr_imp - means) / stds
                ev_z = (ev_imp - means) / stds

                y_tr = tr_df[target_col].to_numpy(float)
                y_ev = ev_df[target_col].to_numpy(float)
                mkt_ev = ev_df["condition_id"].to_numpy()

                preds = {}
                for m_name, cols in models:
                    if m_name == "Benchmark":
                        yhat = np.zeros_like(y_ev)
                    else:
                        beta = _fit_ols(tr_z[cols].to_numpy(float), y_tr)
                        yhat = _pred_ols(ev_z[cols].to_numpy(float), beta)
                    preds[m_name] = yhat
                    metrics = _eval_regression_metrics(y_ev, yhat, mkt_ev)
                    rows.append({
                        "sample": sample, "target": target_col, "comparison": comp_name,
                        "model": m_name, "n_train": len(tr_df), "n_eval": len(ev_df),
                        "eval_markets": int(ev_df["condition_id"].nunique()),
                        "eval_events": int(ev_df["event_slug"].nunique()),
                        "eval_volume_usdc": float(ev_df["win_usdc"].sum()),
                        **metrics,
                    })

                for (a, b), (d_obs, d_lo, d_hi) in _boot_paired(ev_df, y_ev, preds).items():
                    rows.append({
                        "sample": sample, "target": target_col, "comparison": comp_name,
                        "model": f"PAIRED_MAE_REDUCTION_{a}_minus_{b}",
                        "n_train": len(tr_df), "n_eval": len(ev_df),
                        "eval_markets": int(ev_df["condition_id"].nunique()),
                        "eval_events": int(ev_df["event_slug"].nunique()),
                        "paired_diff": d_obs, "paired_ci_low": d_lo, "paired_ci_high": d_hi,
                    })

    pd.DataFrame(rows).to_csv(OUT_DIR / "table_stage3b_predictability.csv", index=False)
    pd.DataFrame(sel_rows).to_csv(OUT_DIR / "table_stage3b_selected_features.csv", index=False)
    print("\nSaved Stage 3B tables to", OUT_DIR)


if __name__ == "__main__":
    main()
