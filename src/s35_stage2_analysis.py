"""Stage 2 empirical runner: Differentiating Anticipatory vs. Reactive Trading Skill."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s31_dynamic_skill import outcome_available_ts
from s33_phase1e_results import (
    corrected_eligible_positions,
    empirical_bayes_fixed,
    finite_label_permutation_distribution,
    spearman,
)
from s34_phase1e_estimator_robustness import fixed_split, original_roi_tstat
from stage2_prices import (
    ALT_FORWARD_TOLERANCES_SEC,
    ALT_PRE_TOLERANCE_SEC,
    PRIMARY_FORWARD_TOLERANCES_SEC,
    PRIMARY_PRE_TOLERANCE_SEC,
    attach_stage2_prices,
    build_market_price_series,
    calibrate_move_threshold,
    compute_market_backward_moves,
    detect_price_movement_events,
)
from stage2_skill import (
    _spearman_ci_and_perm,
    aggregate_to_market_level,
    anticipatory_trend_regression,
    build_wallet_profiles,
    classify_reactive_responses,
    enforce_evaluation_chronology,
    filter_exposure_increasing,
    paired_cross_skill_comparison,
    wallet_scores_from_markets,
)

SAMPLES = {
    "US": ("data/interim/markets.csv", "data/processed/corrected/phase1b.v1/us", 0.50),
    "Non-US": ("data/interim/markets_nonus.csv", "data/processed/corrected/phase1b.v1/nonus", 0.40),
    "GE": ("data/interim/markets_ge.csv", "data/processed/corrected/phase1b.v1/ge", 0.50),
}
SEED = 42
N_SIMS = 1000
N_BOOT = 500


def _roi_scores_from_training(train_pos: pd.DataFrame, min_markets: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute Stage 1 original ROI t-stat (primary) and gross EB (alternative) from training positions."""
    g = train_pos.groupby("wallet", as_index=False).agg(
        n_markets=("condition_id", "nunique"),
        mean_roi=("gross_roi", "mean"),
        sd_roi=("gross_roi", "std"),
    )
    g = g[g["n_markets"] >= min_markets].copy()
    tstats = []
    for w, grp in train_pos.groupby("wallet"):
        if grp["condition_id"].nunique() >= min_markets:
            tstats.append({"wallet": w, "S_score": original_roi_tstat(grp["gross_roi"])})
    roi_t_df = pd.DataFrame(tstats) if tstats else pd.DataFrame(columns=["wallet", "S_score"])

    eb_df, _ = empirical_bayes_fixed(train_pos, train_pos.iloc[0:0], min_est=min_markets)
    if not eb_df.empty:
        eb_df = eb_df[["wallet", "score"]].rename(columns={"score": "S_score"})
    else:
        eb_df = pd.DataFrame(columns=["wallet", "S_score"])
    return roi_t_df, eb_df


def analyze_sample(
    sample_name: str,
    markets_path: Path,
    data_dir: Path,
    split_q: float,
) -> dict:
    print(f"\n=== Analyzing {sample_name} (split={split_q}) ===")
    markets = pd.read_csv(markets_path)
    markets["condition_id"] = markets["condition_id"].astype(str)
    if "event_slug" not in markets:
        markets["event_slug"] = markets["condition_id"]
    markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)

    execs = pd.read_csv(data_dir / "executions.csv.gz", dtype={"token_id": str})
    positions = pd.read_csv(data_dir / "positions.csv.gz")

    # Market split matching Phase 1E
    markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
    cutoff = float(markets["resolution_ts"].quantile(split_q))
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])
    eval_ids = set(markets.loc[markets["resolution_ts"] > cutoff, "condition_id"])

    # Observable transaction-price proxy & own-execution exclusion
    ref_df, wallet_txs = build_market_price_series(execs)

    # Exposure-increasing executions before resolution
    exp_inc = filter_exposure_increasing(execs)
    exp_inc = exp_inc.merge(
        markets[["condition_id", "resolution_ts", "event_slug", "start_ts"]].drop_duplicates("condition_id"),
        on="condition_id",
        how="inner",
    )
    exp_inc = exp_inc[pd.to_numeric(exp_inc["timestamp"], errors="coerce") < exp_inc["resolution_ts"]].copy()

    # Attach primary & alternative prices
    priced_pri = attach_stage2_prices(
        exp_inc,
        ref_df,
        wallet_txs,
        pre_tolerance_sec=PRIMARY_PRE_TOLERANCE_SEC,
        forward_tolerances_sec=PRIMARY_FORWARD_TOLERANCES_SEC,
        lookback_hours=(1, 6, 24),
        exclude_own_tx=True,
    )
    priced_alt = attach_stage2_prices(
        exp_inc,
        ref_df,
        wallet_txs,
        pre_tolerance_sec=ALT_PRE_TOLERANCE_SEC,
        forward_tolerances_sec=ALT_FORWARD_TOLERANCES_SEC,
        lookback_hours=(1,),
        exclude_own_tx=True,
    )

    # Price-movement events (L=1h primary, training-calibrated 90th pct; plus L=6h, 24h & fixed 0.05)
    cands_1h = compute_market_backward_moves(ref_df, markets, lookback_hours=1)
    theta_1h = calibrate_move_threshold(cands_1h, train_ids, quantile=0.90)
    events_1h = detect_price_movement_events(cands_1h, threshold=theta_1h, cooldown_seconds=3600)
    events_1h_fixed = detect_price_movement_events(cands_1h, threshold=0.05, cooldown_seconds=3600)

    cands_6h = compute_market_backward_moves(ref_df, markets, lookback_hours=6)
    theta_6h = calibrate_move_threshold(cands_6h, train_ids, quantile=0.90)
    events_6h = detect_price_movement_events(cands_6h, threshold=theta_6h, cooldown_seconds=6 * 3600)

    resp_1h = classify_reactive_responses(priced_pri, events_1h, wallet_txs, response_window_sec=3600)
    resp_1h_w6 = classify_reactive_responses(priced_pri, events_1h, wallet_txs, response_window_sec=6 * 3600)
    resp_1h_fixed = classify_reactive_responses(priced_pri, events_1h_fixed, wallet_txs, response_window_sec=3600)
    resp_6h = classify_reactive_responses(priced_pri, events_6h, wallet_txs, response_window_sec=3600)
    resp_1h_alt = classify_reactive_responses(priced_alt, events_1h, wallet_txs, response_window_sec=3600)

    # Corrected positions & Stage 1 ROI scores
    train_pos, eval_pos, _ = fixed_split(markets, positions, split_q)
    roi_t_df, eb_df = _roi_scores_from_training(train_pos, min_markets=5)
    roi_t_min3, _ = _roi_scores_from_training(train_pos, min_markets=3)
    avail_map = outcome_available_ts(markets)
    train_pos_avail = train_pos.copy()
    train_pos_avail["avail"] = train_pos_avail["condition_id"].map(avail_map)
    roi_avail_by_wallet = train_pos_avail.groupby("wallet")["avail"].max()

    # Primary horizon = 24h (and 1h reported in persistence & robustness)
    cov_row = {
        "sample": sample_name,
        "total_executions": int(len(execs)),
        "exposure_increasing_execs": int(len(exp_inc)),
        "markets": int(markets["condition_id"].nunique()),
        "events": int(markets["event_slug"].nunique()),
        "train_markets": int(len(train_ids)),
        "eval_markets": int(len(eval_ids)),
        "p_pre_matched_rate": float(priced_pri["p_pre"].notna().mean()),
        "A_1h_matched_rate": float(priced_pri["A_1h"].notna().mean()),
        "A_24h_matched_rate": float(priced_pri["A_24h"].notna().mean()),
        "own_tx_excluded_rate": float(priced_pri["own_tx_excluded"].mean()),
        "theta_1h_p90": float(theta_1h),
        "events_1h_count": int(len(events_1h)),
        "reactive_responses_1h": int(len(resp_1h)),
        "momentum_share": float((resp_1h["response_type"] == "momentum").mean()) if len(resp_1h) else np.nan,
        "delay_p25_sec": float(resp_1h["response_delay_sec"].quantile(0.25)) if len(resp_1h) else np.nan,
        "delay_p50_sec": float(resp_1h["response_delay_sec"].quantile(0.50)) if len(resp_1h) else np.nan,
        "delay_p75_sec": float(resp_1h["response_delay_sec"].quantile(0.75)) if len(resp_1h) else np.nan,
    }

    pers_rows = []
    matrix_rows = []
    profile_rows = []
    rob_rows = []

    for h in (24, 1):
        a_col = f"A_{h}h"
        # Training & evaluation market-level aggregation
        tr_A_exec = priced_pri[priced_pri["condition_id"].isin(train_ids)].copy()
        ev_A_exec = priced_pri[priced_pri["condition_id"].isin(eval_ids)].copy()

        tr_mkt_A = aggregate_to_market_level(tr_A_exec, a_col, markets)
        sc_A = wallet_scores_from_markets(tr_mkt_A, min_markets=5)
        elig_A = sc_A[sc_A["eligible"]].copy()

        # Enforce strict markout availability in evaluation
        avail_A = elig_A.set_index("wallet")["latest_target_ts"]
        ev_A_exec_pit = enforce_evaluation_chronology(ev_A_exec, avail_A)
        ev_mkt_A = aggregate_to_market_level(ev_A_exec_pit, a_col, markets)

        # Reactive
        tr_R_exec = resp_1h[resp_1h["condition_id"].isin(train_ids)].copy()
        ev_R_exec = resp_1h[resp_1h["condition_id"].isin(eval_ids)].copy()
        tr_mkt_R = aggregate_to_market_level(tr_R_exec, a_col, markets)
        sc_R = wallet_scores_from_markets(tr_mkt_R, min_markets=5)
        elig_R = sc_R[sc_R["eligible"]].copy()

        avail_R = elig_R.set_index("wallet")["latest_target_ts"]
        ev_R_exec_pit = enforce_evaluation_chronology(ev_R_exec, avail_R)
        ev_mkt_R = aggregate_to_market_level(ev_R_exec_pit, a_col, markets)

        # H2a: A -> Future A
        res_h2a = _spearman_ci_and_perm(ev_mkt_A, elig_A, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
        pers_rows.append({"sample": sample_name, "horizon_h": h, "hypothesis": "H2a_A_persistence (exploratory)", **res_h2a})

        # H2b: R -> Future R
        res_h2b = _spearman_ci_and_perm(ev_mkt_R, elig_R, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
        pers_rows.append({"sample": sample_name, "horizon_h": h, "hypothesis": "H2b_R_persistence (exploratory)", **res_h2b})

        # H2c contemporaneous: corr(S_A_train, S_R_train)
        both_tr = elig_A[["wallet", "S_score"]].merge(
            elig_R[["wallet", "S_score"]], on="wallet", suffixes=("_A", "_R")
        )
        if len(both_tr) >= 3:
            r_c, _ = spearman(both_tr["S_score_A"], both_tr["S_score_R"])
            p_c = finite_label_permutation_distribution(
                both_tr["S_score_A"].to_numpy(float),
                both_tr["S_score_R"].to_numpy(float),
                n_sims=N_SIMS,
                seed=SEED,
            )["two_sided_p"]
        else:
            r_c, p_c = np.nan, np.nan
        pers_rows.append({
            "sample": sample_name,
            "horizon_h": h,
            "hypothesis": "H2c_contemp_A_vs_R (exploratory)",
            "wallets": int(len(both_tr)),
            "eval_markets": np.nan,
            "eval_events": np.nan,
            "rho": float(r_c),
            "ci_low": np.nan,
            "ci_high": np.nan,
            "perm_p": float(p_c),
            "high_low_gap": np.nan,
        })

        # Primary 24h diagnostics, 3x2 matrix, profiles, and trend regression
        if h == 24:
            cov_row.update({
                "wallets_A_eligible": int(len(elig_A)),
                "wallets_A_insuff_n": int((sc_A["exclusion_reason"] == "insufficient_markets").sum()),
                "wallets_A_zero_var": int((sc_A["exclusion_reason"] == "zero_variance").sum()),
                "wallets_A_median_train_mkts": float(elig_A["n_markets"].median()) if len(elig_A) else np.nan,
                "wallets_R_eligible": int(len(elig_R)),
                "wallets_R_insuff_n": int((sc_R["exclusion_reason"] == "insufficient_markets").sum()),
                "wallets_R_zero_var": int((sc_R["exclusion_reason"] == "zero_variance").sum()),
                "wallets_R_median_train_mkts": float(elig_R["n_markets"].median()) if len(elig_R) else np.nan,
                "wallets_both_eligible": int(len(both_tr)),
                "eval_A_exec_before_pit": int(len(ev_A_exec)),
                "eval_A_exec_after_pit": int(len(ev_A_exec_pit)),
                "eval_R_exec_before_pit": int(len(ev_R_exec)),
                "eval_R_exec_after_pit": int(len(ev_R_exec_pit)),
            })

            # Trend control regression
            treg = anticipatory_trend_regression(priced_pri, markets, horizon=24, prior_lag=1)
            rob_rows.append({
                "sample": sample_name,
                "check": "trend_control_reg_A24h",
                "wallets": treg["n_obs"],
                "rho": treg["prior_move_coef"],
                "ci_low": treg["prior_move_coef"] - 1.96 * treg["prior_move_se"] if np.isfinite(treg["prior_move_se"]) else np.nan,
                "ci_high": treg["prior_move_coef"] + 1.96 * treg["prior_move_se"] if np.isfinite(treg["prior_move_se"]) else np.nan,
                "perm_p": np.nan,
                "note": f"mean_A={treg['mean_A']:.4f}, t={treg.get('prior_move_t', np.nan):.2f}, mkts={treg['n_markets']}",
            })

            # 3x2 cross-skill matrix (use joint availability for fair cross-predictor evaluation)
            ev_A_all = aggregate_to_market_level(ev_A_exec, a_col, markets)
            ev_R_all = aggregate_to_market_level(ev_R_exec, a_col, markets)
            # Filter evaluation market rows to wallet's PIT availability per predictor
            ev_A_for_R = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_exec, avail_R), a_col, markets)
            ev_R_for_A = aggregate_to_market_level(enforce_evaluation_chronology(ev_R_exec, avail_A), a_col, markets)
            ev_A_for_ROI = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_exec, roi_avail_by_wallet), a_col, markets)
            ev_R_for_ROI = aggregate_to_market_level(enforce_evaluation_chronology(ev_R_exec, roi_avail_by_wallet), a_col, markets)

            cells = [
                ("Anticipatory S_A", "Future A (24h)", ev_mkt_A, elig_A),
                ("Anticipatory S_A", "Future R (24h)", ev_R_for_A, elig_A),
                ("Reactive S_R", "Future A (24h)", ev_A_for_R, elig_R),
                ("Reactive S_R", "Future R (24h)", ev_mkt_R, elig_R),
                ("Economic ROI_t", "Future A (24h)", ev_A_for_ROI, roi_t_df),
                ("Economic ROI_t", "Future R (24h)", ev_R_for_ROI, roi_t_df),
                ("Economic EB (alt)", "Future A (24h)", ev_A_for_ROI, eb_df),
                ("Economic EB (alt)", "Future R (24h)", ev_R_for_ROI, eb_df),
            ]
            for pred_name, targ_name, targ_mkt, pred_df in cells:
                r_cell = _spearman_ci_and_perm(targ_mkt, pred_df, "S_score", 3, N_BOOT, N_SIMS, SEED, "two-sided")
                matrix_rows.append({"sample": sample_name, "predictor": pred_name, "target": targ_name, **r_cell})

            # Paired comparisons on identical eligible wallets
            avail_both = pd.concat([avail_A, avail_R], axis=1).max(axis=1)
            ev_A_joint = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_exec, avail_both), a_col, markets)
            ev_R_joint = aggregate_to_market_level(enforce_evaluation_chronology(ev_R_exec, avail_both), a_col, markets)
            p_aa_ra = paired_cross_skill_comparison(ev_A_joint, elig_A, elig_R, "S_score", "S_score", 3, N_BOOT, SEED)
            p_rr_ar = paired_cross_skill_comparison(ev_R_joint, elig_R, elig_A, "S_score", "S_score", 3, N_BOOT, SEED)
            rob_rows.append({
                "sample": sample_name,
                "check": "paired_diff_(A->A)-(R->A)",
                "wallets": p_aa_ra["wallets"],
                "rho": p_aa_ra["diff"],
                "ci_low": p_aa_ra["ci_low"],
                "ci_high": p_aa_ra["ci_high"],
                "perm_p": np.nan,
                "note": f"rho_A={p_aa_ra['rho_a']:.3f}, rho_R={p_aa_ra['rho_b']:.3f}",
            })
            rob_rows.append({
                "sample": sample_name,
                "check": "paired_diff_(R->R)-(A->R)",
                "wallets": p_rr_ar["wallets"],
                "rho": p_rr_ar["diff"],
                "ci_low": p_rr_ar["ci_low"],
                "ci_high": p_rr_ar["ci_high"],
                "perm_p": np.nan,
                "note": f"rho_R={p_rr_ar['rho_a']:.3f}, rho_A={p_rr_ar['rho_b']:.3f}",
            })

            # 2x2 Wallet Profiles
            prof = build_wallet_profiles(sc_A, sc_R, ev_A_joint, ev_R_joint, train_pos, eval_pos)
            if not prof.empty:
                prof.insert(0, "sample", sample_name)
                profile_rows.append(prof)

            # Additional robustness specifications
            # 1) min_n = 3
            sc_A_m3 = wallet_scores_from_markets(tr_mkt_A, min_markets=3)
            elig_A_m3 = sc_A_m3[sc_A_m3["eligible"]]
            ev_A_m3 = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_exec, elig_A_m3.set_index("wallet")["latest_target_ts"]), a_col, markets)
            r_m3 = _spearman_ci_and_perm(ev_A_m3, elig_A_m3, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
            rob_rows.append({"sample": sample_name, "check": "H2a_min_n=3", "wallets": r_m3["wallets"], "rho": r_m3["rho"], "ci_low": r_m3["ci_low"], "ci_high": r_m3["ci_high"], "perm_p": r_m3["perm_p"], "note": ""})

            sc_R_m3 = wallet_scores_from_markets(tr_mkt_R, min_markets=3)
            elig_R_m3 = sc_R_m3[sc_R_m3["eligible"]]
            ev_R_m3 = aggregate_to_market_level(enforce_evaluation_chronology(ev_R_exec, elig_R_m3.set_index("wallet")["latest_target_ts"]), a_col, markets)
            r_rm3 = _spearman_ci_and_perm(ev_R_m3, elig_R_m3, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
            rob_rows.append({"sample": sample_name, "check": "H2b_min_n=3", "wallets": r_rm3["wallets"], "rho": r_rm3["rho"], "ci_low": r_rm3["ci_low"], "ci_high": r_rm3["ci_high"], "perm_p": r_rm3["perm_p"], "note": ""})

            # 2) Execution-price markout (exec_markout_24h)
            tr_mkt_exec = aggregate_to_market_level(tr_A_exec, "exec_markout_24h", markets)
            sc_exec = wallet_scores_from_markets(tr_mkt_exec, min_markets=5)
            elig_exec = sc_exec[sc_exec["eligible"]]
            ev_mkt_exec = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_exec, elig_exec.set_index("wallet")["latest_target_ts"]), "exec_markout_24h", markets)
            r_exec = _spearman_ci_and_perm(ev_mkt_exec, elig_exec, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
            rob_rows.append({"sample": sample_name, "check": "H2a_exec_markout_24h", "wallets": r_exec["wallets"], "rho": r_exec["rho"], "ci_low": r_exec["ci_low"], "ci_high": r_exec["ci_high"], "perm_p": r_exec["perm_p"], "note": ""})

            # 3) Alternative tolerance (30m / 4h)
            tr_mkt_alt = aggregate_to_market_level(priced_alt[priced_alt["condition_id"].isin(train_ids)], "A_24h", markets)
            sc_alt = wallet_scores_from_markets(tr_mkt_alt, min_markets=5)
            elig_alt = sc_alt[sc_alt["eligible"]]
            ev_mkt_alt = aggregate_to_market_level(enforce_evaluation_chronology(priced_alt[priced_alt["condition_id"].isin(eval_ids)], elig_alt.set_index("wallet")["latest_target_ts"]), "A_24h", markets)
            r_alt = _spearman_ci_and_perm(ev_mkt_alt, elig_alt, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
            rob_rows.append({"sample": sample_name, "check": "H2a_alt_tolerance_30m_4h", "wallets": r_alt["wallets"], "rho": r_alt["rho"], "ci_low": r_alt["ci_low"], "ci_high": r_alt["ci_high"], "perm_p": r_alt["perm_p"], "note": ""})

            # 4) Reactive: L=6h, W=6h, and fixed threshold 0.05
            for rname, rdf in [("H2b_L=6h", resp_6h), ("H2b_W=6h", resp_1h_w6), ("H2b_fixed_theta=0.05", resp_1h_fixed)]:
                tr_r = aggregate_to_market_level(rdf[rdf["condition_id"].isin(train_ids)], "A_24h", markets)
                sc_r = wallet_scores_from_markets(tr_r, min_markets=5)
                el_r = sc_r[sc_r["eligible"]]
                ev_r = aggregate_to_market_level(enforce_evaluation_chronology(rdf[rdf["condition_id"].isin(eval_ids)], el_r.set_index("wallet")["latest_target_ts"]), "A_24h", markets)
                rr = _spearman_ci_and_perm(ev_r, el_r, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
                rob_rows.append({"sample": sample_name, "check": rname, "wallets": rr["wallets"], "rho": rr["rho"], "ci_low": rr["ci_low"], "ci_high": rr["ci_high"], "perm_p": rr["perm_p"], "note": ""})

            # 5) Momentum vs Contrarian conditional reactive persistence
            for rtype in ("momentum", "contrarian"):
                sub = resp_1h[resp_1h["response_type"] == rtype]
                tr_sub = aggregate_to_market_level(sub[sub["condition_id"].isin(train_ids)], "A_24h", markets)
                sc_sub = wallet_scores_from_markets(tr_sub, min_markets=5)
                el_sub = sc_sub[sc_sub["eligible"]]
                ev_sub = aggregate_to_market_level(enforce_evaluation_chronology(sub[sub["condition_id"].isin(eval_ids)], el_sub.set_index("wallet")["latest_target_ts"]), "A_24h", markets)
                rsub = _spearman_ci_and_perm(ev_sub, el_sub, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
                rob_rows.append({"sample": sample_name, "check": f"H2b_{rtype}_only", "wallets": rsub["wallets"], "rho": rsub["rho"], "ci_low": rsub["ci_low"], "ci_high": rsub["ci_high"], "perm_p": rsub["perm_p"], "note": ""})

    return {
        "coverage": cov_row,
        "persistence": pers_rows,
        "matrix": matrix_rows,
        "profiles": pd.concat(profile_rows, ignore_index=True) if profile_rows else pd.DataFrame(),
        "robustness": rob_rows,
    }


def main() -> None:
    outdir = ROOT / "output" / "stage2"
    outdir.mkdir(parents=True, exist_ok=True)

    cov_all, pers_all, mat_all, prof_all, rob_all = [], [], [], [], []
    for sample_name, (mpath, ddir, sq) in SAMPLES.items():
        res = analyze_sample(sample_name, ROOT / mpath, ROOT / ddir, sq)
        cov_all.append(res["coverage"])
        pers_all.extend(res["persistence"])
        mat_all.extend(res["matrix"])
        if not res["profiles"].empty:
            prof_all.append(res["profiles"])
        rob_all.extend(res["robustness"])

    t_cov = pd.DataFrame(cov_all)
    t_pers = pd.DataFrame(pers_all)
    t_mat = pd.DataFrame(mat_all)
    t_prof = pd.concat(prof_all, ignore_index=True) if prof_all else pd.DataFrame()
    t_rob = pd.DataFrame(rob_all)

    t_cov.to_csv(outdir / "table_coverage.csv", index=False)
    t_pers.to_csv(outdir / "table_skill_persistence.csv", index=False)
    t_mat.to_csv(outdir / "table_cross_skill_matrix.csv", index=False)
    t_prof.to_csv(outdir / "table_wallet_profiles.csv", index=False)
    t_rob.to_csv(outdir / "table_robustness.csv", index=False)

    print("\n--- Coverage ---")
    print(t_cov.to_string(index=False))
    print("\n--- Persistence ---")
    print(t_pers.to_string(index=False))
    print("\n--- Cross-Skill Matrix ---")
    print(t_mat.to_string(index=False))


if __name__ == "__main__":
    main()
