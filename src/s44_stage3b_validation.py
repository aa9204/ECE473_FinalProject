"""Stage 3B Validation: Predictive Performance, Paired Bootstrap Inference, Chronological Stability, and Signal Quantiles."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s33_phase1e_results import spearman  # noqa: E402
from s40_preliminary_predictive import (  # noqa: E402
    _eval_regression_metrics,
    _fit_ols,
    _non_overlapping,
    _pred_ols,
)
from s42_stage3b_predictability import (  # noqa: E402
    SAMPLES,
    _build_stage3b_grid,
    _select_stage3a_features,
)

OUT_DIR = ROOT / "output" / "stage3"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 20261203
N_BOOTSTRAPS = 1000


def compute_directional_accuracy(y: np.ndarray, yhat: np.ndarray) -> dict:
    """Compute directional accuracy with explicit zero-change handling."""
    y = np.asarray(y, dtype=float)
    yhat = np.asarray(yhat, dtype=float)
    nz_mask = y != 0.0
    n_nz = int(np.sum(nz_mask))
    frac_zero = float(np.mean(y == 0.0)) if len(y) > 0 else np.nan
    all_zero_pred = bool(np.all(yhat == 0.0))

    if all_zero_pred:
        dir_acc_nz = np.nan
    elif n_nz > 0:
        dir_acc_nz = float(np.mean(np.sign(yhat[nz_mask]) == np.sign(y[nz_mask])))
    else:
        dir_acc_nz = np.nan

    # Strict: y == 0 is only correct if yhat == 0
    dir_acc_strict = float(np.mean(np.sign(yhat) == np.sign(y))) if len(y) > 0 else np.nan
    return {
        "frac_zero_y": frac_zero,
        "n_nonzero_y": n_nz,
        "dir_acc_nonzero": dir_acc_nz,
        "dir_acc_all_strict": dir_acc_strict,
    }


def _r2_vs_zero(y: np.ndarray, yhat: np.ndarray) -> float:
    denom = float(np.sum(y ** 2))
    if denom <= 0:
        return np.nan
    return float(1.0 - np.sum((y - yhat) ** 2) / denom)


def event_bootstrap_model_rho(
    ev_df: pd.DataFrame,
    y: np.ndarray,
    preds: dict[str, np.ndarray],
    n_boot: int = N_BOOTSTRAPS,
    seed: int = SEED,
) -> dict[str, tuple[float, float]]:
    """Event-block percentile bootstrap 95% CIs for each model's Spearman rho."""
    events = ev_df["event_slug"].astype(str).to_numpy()
    uniq_ev = np.unique(events)
    if len(uniq_ev) < 3:
        return {k: (np.nan, np.nan) for k in preds}
    ev_to_idx = {e: np.where(events == e)[0] for e in uniq_ev}
    rng = np.random.default_rng(seed)
    draws = {k: [] for k in preds if k != "Benchmark"}
    for _ in range(n_boot):
        chosen = rng.choice(uniq_ev, size=len(uniq_ev), replace=True)
        idx = np.concatenate([ev_to_idx[e] for e in chosen])
        yb = y[idx]
        for k in draws:
            r, _ = spearman(preds[k][idx], yb)
            if np.isfinite(r):
                draws[k].append(float(r))
    out = {"Benchmark": (np.nan, np.nan)}
    for k, vals in draws.items():
        if len(vals) >= 10:
            out[k] = (float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975)))
        else:
            out[k] = (np.nan, np.nan)
    return out


def paired_event_bootstrap_inference(
    ev_df: pd.DataFrame,
    y: np.ndarray,
    preds: dict[str, np.ndarray],
    n_boot: int = N_BOOTSTRAPS,
    seed: int = SEED,
) -> list[dict]:
    """Paired event-block bootstrap 95% CIs for A minus B on rho, MAE, RMSE, and R2."""
    events = ev_df["event_slug"].astype(str).to_numpy()
    uniq_ev = np.unique(events)
    if len(uniq_ev) < 3:
        return []
    ev_to_idx = {e: np.where(events == e)[0] for e in uniq_ev}
    rng = np.random.default_rng(seed)

    pairs = [
        ("M2_flow", "M0"),
        ("M2_skill_beh", "M0"),
        ("M2_all_beh", "M0"),
        ("M2_all_beh", "M2_flow"),
        ("M2_flow", "M2_skill_beh"),
    ]
    pairs = [(a, b) for a, b in pairs if a in preds and b in preds]
    if not pairs:
        return []

    def _metrics(yb: np.ndarray, p: np.ndarray) -> tuple[float, float, float, float]:
        err = yb - p
        mae = float(np.mean(np.abs(err)))
        rmse = float(np.sqrt(np.mean(err ** 2)))
        r2 = _r2_vs_zero(yb, p)
        rho, _ = spearman(p, yb)
        return float(rho), mae, rmse, float(r2)

    obs_m = {k: _metrics(y, preds[k]) for k in preds if k != "Benchmark"}
    draws = {p: {"rho": [], "mae": [], "rmse": [], "r2": []} for p in pairs}

    for _ in range(n_boot):
        chosen = rng.choice(uniq_ev, size=len(uniq_ev), replace=True)
        idx = np.concatenate([ev_to_idx[e] for e in chosen])
        yb = y[idx]
        m_draw = {}
        for a, b in pairs:
            if a not in m_draw:
                m_draw[a] = _metrics(yb, preds[a][idx])
            if b not in m_draw:
                m_draw[b] = _metrics(yb, preds[b][idx])
            ra, maea, rmsea, r2a = m_draw[a]
            rb, maeb, rmseb, r2b = m_draw[b]
            if np.isfinite(ra) and np.isfinite(rb):
                draws[(a, b)]["rho"].append(ra - rb)
            draws[(a, b)]["mae"].append(maea - maeb)
            draws[(a, b)]["rmse"].append(rmsea - rmseb)
            if np.isfinite(r2a) and np.isfinite(r2b):
                draws[(a, b)]["r2"].append(r2a - r2b)

    out_rows = []
    for a, b in pairs:
        ra, maea, rmsea, r2a = obs_m[a]
        rb, maeb, rmseb, r2b = obs_m[b]
        row = {"comparison_pair": f"{a}_minus_{b}", "model_a": a, "model_b": b}
        for key, obs_val in [("rho", ra - rb), ("mae", maea - maeb), ("rmse", rmsea - rmseb), ("r2", r2a - r2b)]:
            arr = np.asarray(draws[(a, b)][key], dtype=float)
            arr = arr[np.isfinite(arr)]
            row[f"delta_{key}"] = float(obs_val)
            if len(arr) >= 10:
                lo = float(np.quantile(arr, 0.025))
                hi = float(np.quantile(arr, 0.975))
                row[f"delta_{key}_ci_low"] = lo
                row[f"delta_{key}_ci_high"] = hi
                row[f"delta_{key}_excludes_zero"] = bool((lo > 0) or (hi < 0))
            else:
                row[f"delta_{key}_ci_low"] = np.nan
                row[f"delta_{key}_ci_high"] = np.nan
                row[f"delta_{key}_excludes_zero"] = False
        out_rows.append(row)
    return out_rows


def _fit_and_predict_models(
    tr_df: pd.DataFrame,
    ev_df: pd.DataFrame,
    target_col: str,
    models: list[tuple[str, list[str]]],
) -> dict[str, np.ndarray]:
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
    preds = {}
    for m_name, cols in models:
        if m_name == "Benchmark":
            preds[m_name] = np.zeros_like(y_ev)
        else:
            beta = _fit_ols(tr_z[cols].to_numpy(float), y_tr)
            preds[m_name] = _pred_ols(ev_z[cols].to_numpy(float), beta)
    return preds


def compute_signal_quantiles(
    sample: str,
    target_col: str,
    comp_name: str,
    ev_df: pd.DataFrame,
    y_ev: np.ndarray,
    preds: dict[str, np.ndarray],
    n_boot: int = N_BOOTSTRAPS,
    seed: int = SEED,
) -> list[dict]:
    """Compute realized forward price change (cents/pp) by predicted-signal quintile."""
    y_cents = y_ev * 100.0
    events = ev_df["event_slug"].astype(str).to_numpy()
    markets = ev_df["condition_id"].astype(str).to_numpy()
    vols = ev_df["win_usdc"].to_numpy(float)
    rows = []

    for m_name, yhat in preds.items():
        if m_name == "Benchmark":
            continue
        yhat_cents = yhat * 100.0
        s = pd.Series(yhat)
        try:
            q_labels = pd.qcut(s, 5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
        except ValueError:
            q_labels = pd.qcut(s.rank(method="first"), 5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
        q_arr = q_labels.astype(str).to_numpy()

        for q in ["Q1", "Q2", "Q3", "Q4", "Q5"]:
            mask = q_arr == q
            if not np.any(mask):
                continue
            yq = y_cents[mask]
            yhq = yhat_cents[mask]
            nz_pred = yhq != 0.0
            fav_mask = (np.sign(yq) == np.sign(yhq)) & nz_pred
            unfav_mask = (np.sign(yq) == -np.sign(yhq)) & nz_pred
            rows.append({
                "sample": sample,
                "target": target_col,
                "comparison": comp_name,
                "model": m_name,
                "quantile": q,
                "n_obs": int(np.sum(mask)),
                "n_markets": int(len(np.unique(markets[mask]))),
                "n_events": int(len(np.unique(events[mask]))),
                "volume_usdc": float(np.sum(vols[mask])),
                "mean_pred_cents": float(np.mean(yhq)),
                "mean_realized_cents": float(np.mean(yq)),
                "median_realized_cents": float(np.median(yq)),
                "std_realized_cents": float(np.std(yq, ddof=1)) if np.sum(mask) > 1 else np.nan,
                "frac_pos_y": float(np.mean(yq > 0)),
                "frac_neg_y": float(np.mean(yq < 0)),
                "frac_zero_y": float(np.mean(yq == 0)),
                "p_favorable_dir": float(np.mean(fav_mask[nz_pred])) if np.any(nz_pred) else np.nan,
                "mean_favorable_mag_cents": float(np.mean(np.abs(yq[fav_mask]))) if np.any(fav_mask) else np.nan,
                "mean_unfavorable_mag_cents": float(np.mean(np.abs(yq[unfav_mask]))) if np.any(unfav_mask) else np.nan,
                "spread_ci_low_cents": np.nan,
                "spread_ci_high_cents": np.nan,
            })

        # Q5 minus Q1 spread with event-block bootstrap CI
        m_q5 = q_arr == "Q5"
        m_q1 = q_arr == "Q1"
        if np.any(m_q5) and np.any(m_q1):
            spread = float(np.mean(y_cents[m_q5]) - np.mean(y_cents[m_q1]))
            uniq_ev = np.unique(events)
            ci_lo, ci_hi = np.nan, np.nan
            if len(uniq_ev) >= 3:
                ev_to_idx = {e: np.where(events == e)[0] for e in uniq_ev}
                rng = np.random.default_rng(seed)
                s_draws = []
                for _ in range(n_boot):
                    chosen = rng.choice(uniq_ev, size=len(uniq_ev), replace=True)
                    idx = np.concatenate([ev_to_idx[e] for e in chosen])
                    q_b = q_arr[idx]
                    y_b = y_cents[idx]
                    b5 = q_b == "Q5"
                    b1 = q_b == "Q1"
                    if np.any(b5) and np.any(b1):
                        s_draws.append(float(np.mean(y_b[b5]) - np.mean(y_b[b1])))
                if len(s_draws) >= 10:
                    ci_lo = float(np.quantile(s_draws, 0.025))
                    ci_hi = float(np.quantile(s_draws, 0.975))

            rows.append({
                "sample": sample,
                "target": target_col,
                "comparison": comp_name,
                "model": m_name,
                "quantile": "Q5_minus_Q1",
                "n_obs": int(np.sum(m_q5 | m_q1)),
                "n_markets": int(len(np.unique(markets[m_q5 | m_q1]))),
                "n_events": int(len(np.unique(events[m_q5 | m_q1]))),
                "volume_usdc": float(np.sum(vols[m_q5 | m_q1])),
                "mean_pred_cents": float(np.mean(yhat_cents[m_q5]) - np.mean(yhat_cents[m_q1])),
                "mean_realized_cents": spread,
                "median_realized_cents": float(np.median(y_cents[m_q5]) - np.median(y_cents[m_q1])),
                "std_realized_cents": np.nan,
                "frac_pos_y": float(np.mean(y_cents[m_q5] > 0) - np.mean(y_cents[m_q1] > 0)),
                "frac_neg_y": float(np.mean(y_cents[m_q5] < 0) - np.mean(y_cents[m_q1] < 0)),
                "frac_zero_y": np.nan,
                "p_favorable_dir": np.nan,
                "mean_favorable_mag_cents": np.nan,
                "mean_unfavorable_mag_cents": np.nan,
                "spread_ci_low_cents": ci_lo,
                "spread_ci_high_cents": ci_hi,
            })
    return rows


def expanding_chronological_stability(
    sample: str,
    grid: pd.DataFrame,
    target_col: str,
    h_sec: float,
    models: list[tuple[str, list[str]]],
    n_windows: int = 4,
) -> list[dict]:
    """Evaluate expanding chronological windows on non-overlapping t_grid with strict label observability."""
    valid = grid.dropna(subset=[target_col, "p_cur"]).sort_values("t_grid").copy()
    if len(valid) < 100:
        return []

    step_sec = 86400.0 if h_sec >= 86400.0 else 3600.0
    qs = np.linspace(0.30, 1.0, n_windows + 1)
    bounds = [float(valid["t_grid"].quantile(q)) for q in qs]
    rows = []

    for w_idx in range(n_windows):
        t_start = bounds[w_idx]
        t_end = bounds[w_idx + 1]
        is_last = w_idx == (n_windows - 1)

        tr_raw = valid[(valid["t_grid"] + h_sec <= t_start) & (valid["t_grid"] + h_sec < valid["resolution_ts"])].copy()
        if is_last:
            ev_raw = valid[(valid["t_grid"] >= t_start) & (valid["t_grid"] <= t_end) & (valid["t_grid"] + h_sec < valid["resolution_ts"])].copy()
        else:
            ev_raw = valid[(valid["t_grid"] >= t_start) & (valid["t_grid"] < t_end) & (valid["t_grid"] + h_sec < valid["resolution_ts"])].copy()

        tr_all = _non_overlapping(tr_raw, step_sec)
        ev_all = _non_overlapping(ev_raw, step_sec)
        tr_match = tr_all[tr_all["has_scored_wallet"]].copy()
        ev_match = ev_all[ev_all["has_scored_wallet"]].copy()

        for comp_name, tr_df, ev_df in [("B_broad_all", tr_all, ev_all), ("A_matched_scored", tr_match, ev_match)]:
            if len(tr_df) < 30 or len(ev_df) < 20:
                continue
            preds = _fit_and_predict_models(tr_df, ev_df, target_col, models)
            y_ev = ev_df[target_col].to_numpy(float)
            mkt_ev = ev_df["condition_id"].to_numpy()

            ev_counts = ev_df["event_slug"].astype(str).value_counts(normalize=True)
            mkt_counts = ev_df["condition_id"].astype(str).value_counts(normalize=True)
            max_ev_share = float(ev_counts.iloc[0]) if len(ev_counts) > 0 else np.nan
            max_mkt_share = float(mkt_counts.iloc[0]) if len(mkt_counts) > 0 else np.nan

            m0_metrics = _eval_regression_metrics(y_ev, preds["M0"], mkt_ev)
            for m_name, _ in models:
                if m_name == "Benchmark":
                    continue
                metrics = _eval_regression_metrics(y_ev, preds[m_name], mkt_ev)
                rows.append({
                    "sample": sample,
                    "target": target_col,
                    "comparison": comp_name,
                    "window": f"W{w_idx + 1}",
                    "t_start_utc": pd.to_datetime(t_start, unit="s", utc=True).strftime("%Y-%m-%d %H:%M"),
                    "t_end_utc": pd.to_datetime(t_end, unit="s", utc=True).strftime("%Y-%m-%d %H:%M"),
                    "model": m_name,
                    "n_train": int(len(tr_df)),
                    "n_eval": int(len(ev_df)),
                    "eval_markets": int(ev_df["condition_id"].nunique()),
                    "eval_events": int(ev_df["event_slug"].nunique()),
                    "max_event_share": max_ev_share,
                    "max_market_share": max_mkt_share,
                    **metrics,
                    "delta_rho_vs_m0": float(metrics["spearman_rho"] - m0_metrics["spearman_rho"]),
                    "delta_mae_vs_m0": float(m0_metrics["mae"] - metrics["mae"]),
                })
    return rows


def main() -> None:
    perf_rows = []
    inf_rows = []
    temp_rows = []
    quant_rows = []

    for sample, dir_name, mkt_file, split_q, roll_file in SAMPLES:
        print(f"\n=== Stage 3B Validation: {sample} ===")
        skill_feats = _select_stage3a_features(sample, t_thresh=2.0)

        markets = pd.read_csv(ROOT / "data" / "interim" / mkt_file)
        markets["condition_id"] = markets["condition_id"].astype(str)
        markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
        markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
        execs = pd.read_csv(
            ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "executions.csv.gz",
            dtype={"token_id": str},
        )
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
                    continue

                preds = _fit_and_predict_models(tr_df, ev_df, target_col, models)
                y_ev = ev_df[target_col].to_numpy(float)
                mkt_ev = ev_df["condition_id"].to_numpy()
                rho_cis = event_bootstrap_model_rho(ev_df, y_ev, preds)
                m0_metrics = _eval_regression_metrics(y_ev, preds["M0"], mkt_ev)

                for m_name, _ in models:
                    metrics = _eval_regression_metrics(y_ev, preds[m_name], mkt_ev)
                    dir_m = compute_directional_accuracy(y_ev, preds[m_name])
                    ci_lo, ci_hi = rho_cis.get(m_name, (np.nan, np.nan))
                    perf_rows.append({
                        "sample": sample,
                        "target": target_col,
                        "comparison": comp_name,
                        "model": m_name,
                        "n_train": int(len(tr_df)),
                        "n_eval": int(len(ev_df)),
                        "eval_markets": int(ev_df["condition_id"].nunique()),
                        "eval_events": int(ev_df["event_slug"].nunique()),
                        "eval_volume_usdc": float(ev_df["win_usdc"].sum()),
                        **metrics,
                        "rho_ci_low_95": ci_lo,
                        "rho_ci_high_95": ci_hi,
                        "delta_rho_vs_m0": float(metrics["spearman_rho"] - m0_metrics["spearman_rho"]) if m_name != "Benchmark" else np.nan,
                        "delta_mae_vs_m0": float(m0_metrics["mae"] - metrics["mae"]),
                        "delta_rmse_vs_m0": float(m0_metrics["rmse"] - metrics["rmse"]),
                        "delta_r2_vs_m0": float(metrics["r2_vs_bench"] - m0_metrics["r2_vs_bench"]),
                        **dir_m,
                    })

                for inf_r in paired_event_bootstrap_inference(ev_df, y_ev, preds):
                    inf_rows.append({
                        "sample": sample,
                        "target": target_col,
                        "comparison": comp_name,
                        "n_train": int(len(tr_df)),
                        "n_eval": int(len(ev_df)),
                        "eval_markets": int(ev_df["condition_id"].nunique()),
                        "eval_events": int(ev_df["event_slug"].nunique()),
                        **inf_r,
                    })

                quant_rows.extend(compute_signal_quantiles(sample, target_col, comp_name, ev_df, y_ev, preds))

            temp_rows.extend(expanding_chronological_stability(sample, grid, target_col, h_sec, models, n_windows=4))

    pd.DataFrame(perf_rows).to_csv(OUT_DIR / "table_stage3b_predictive_performance.csv", index=False)
    pd.DataFrame(inf_rows).to_csv(OUT_DIR / "table_stage3b_incremental_inference.csv", index=False)
    pd.DataFrame(temp_rows).to_csv(OUT_DIR / "table_stage3b_temporal_stability.csv", index=False)
    pd.DataFrame(quant_rows).to_csv(OUT_DIR / "table_stage3b_signal_quantiles.csv", index=False)
    print("\nSaved Stage 3B validation tables to", OUT_DIR)


if __name__ == "__main__":
    main()
