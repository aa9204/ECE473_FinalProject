"""Stage 2 v2 runner: Mutually exclusive D / A_clean / R contexts, 1h+24h matrices, and momentum-adjusted persistence."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s31_dynamic_skill import outcome_available_ts
from s33_phase1e_results import (
    finite_label_permutation_distribution,
    spearman,
)
from s34_phase1e_estimator_robustness import fixed_split, original_roi_tstat
from stage2_prices import (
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
    assign_trading_contexts,
    enforce_evaluation_chronology,
    filter_exposure_increasing,
    fit_and_apply_momentum_benchmark,
    holm_bonferroni,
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


def _roi_t_from_training(train_pos: pd.DataFrame, min_markets: int = 5) -> pd.DataFrame:
    rows = []
    for w, grp in train_pos.groupby("wallet"):
        if grp["condition_id"].nunique() >= min_markets:
            rows.append({"wallet": str(w).lower(), "S_score": original_roi_tstat(grp["gross_roi"])})
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["wallet", "S_score"])


def analyze_sample_v2(
    sample_name: str,
    markets_path: Path,
    data_dir: Path,
    split_q: float,
) -> dict:
    print(f"\n=== Stage 2 v2: {sample_name} (split={split_q}) ===")
    markets = pd.read_csv(markets_path)
    markets["condition_id"] = markets["condition_id"].astype(str)
    if "event_slug" not in markets:
        markets["event_slug"] = markets["condition_id"]
    markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
    markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")

    cutoff = float(markets["resolution_ts"].quantile(split_q))
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])
    eval_ids = set(markets.loc[markets["resolution_ts"] > cutoff, "condition_id"])

    execs = pd.read_csv(data_dir / "executions.csv.gz", dtype={"token_id": str})
    positions = pd.read_csv(data_dir / "positions.csv.gz")

    ref_df, wallet_txs = build_market_price_series(execs)
    exp_inc = filter_exposure_increasing(execs)
    exp_inc = exp_inc.merge(
        markets[["condition_id", "resolution_ts", "event_slug", "start_ts"]].drop_duplicates("condition_id"),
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

    # Verify exact zero execution overlap between A_clean and R
    idx_ac = set(ctx_df.index[ctx_df["trading_context"] == "A_clean"])
    idx_r = set(ctx_df.index[ctx_df["trading_context"] == "R"])
    overlap_ac_r = len(idx_ac & idx_r)
    assert overlap_ac_r == 0, f"Overlap between A_clean and R must be zero, got {overlap_ac_r}"

    # Stage 1 ROI_t and availability
    train_pos, _, _ = fixed_split(markets, positions, split_q)
    roi_t_df = _roi_t_from_training(train_pos, min_markets=5)
    avail_map = outcome_available_ts(markets)
    train_pos_avail = train_pos.copy()
    train_pos_avail["avail"] = train_pos_avail["condition_id"].map(avail_map)
    roi_avail = train_pos_avail.groupby("wallet")["avail"].max()
    roi_avail.index = roi_avail.index.astype(str).str.lower()

    # Coverage diagnostics
    n_D = int(len(ctx_df))
    n_ac = int((ctx_df["trading_context"] == "A_clean").sum())
    n_r = int((ctx_df["trading_context"] == "R").sum())
    n_un_ev = int((ctx_df["trading_context"] == "unclassified_event_participant").sum())
    n_un_bw = int((ctx_df["trading_context"] == "unclassified_missing_backward").sum())

    mkts_ac = set(ctx_df.loc[ctx_df["trading_context"] == "A_clean", "condition_id"])
    mkts_r = set(ctx_df.loc[ctx_df["trading_context"] == "R", "condition_id"])
    mkt_overlap_share = float(len(mkts_ac & mkts_r) / len(mkts_r)) if mkts_r else np.nan

    cov_row = {
        "sample": sample_name,
        "D_execs": n_D,
        "A_clean_execs": n_ac,
        "R_execs": n_r,
        "unclassified_event_participant": n_un_ev,
        "unclassified_missing_backward": n_un_bw,
        "A_clean_R_exec_overlap": overlap_ac_r,
        "markets_A_clean": int(len(mkts_ac)),
        "markets_R": int(len(mkts_r)),
        "markets_shared_A_clean_R": int(len(mkts_ac & mkts_r)),
        "share_R_markets_also_in_A_clean": mkt_overlap_share,
        "theta_1h_p90": float(theta_1h),
        "events_1h": int(len(events_1h)),
    }

    pers_rows = []
    mat_rows = []
    mom_rows = []

    tr_all = ctx_df[ctx_df["condition_id"].isin(train_ids)].copy()
    ev_all = ctx_df[ctx_df["condition_id"].isin(eval_ids)].copy()

    for h in (24, 1):
        a_col = f"A_{h}h"

        # Momentum-adjusted training-only benchmark for D and A_clean
        tr_mom_D, ev_mom_D, mom_info = fit_and_apply_momentum_benchmark(tr_all, ev_all, markets, horizon=h, prior_lag=1)
        resid_col = f"resid_{a_col}"

        def _prep_dim(sub_tr: pd.DataFrame, sub_ev: pd.DataFrame, col: str):
            tr_mkt = aggregate_to_market_level(sub_tr, col, markets)
            sc = wallet_scores_from_markets(tr_mkt, min_markets=5)
            elig = sc[sc["eligible"]].copy()
            avail = elig.set_index("wallet")["latest_target_ts"]
            ev_pit = enforce_evaluation_chronology(sub_ev, avail)
            ev_mkt = aggregate_to_market_level(ev_pit, col, markets)
            return sc, elig, avail, ev_mkt

        sc_D, elig_D, avail_D, ev_mkt_D = _prep_dim(tr_all, ev_all, a_col)
        sc_A, elig_A, avail_A, ev_mkt_A = _prep_dim(
            tr_all[tr_all["trading_context"] == "A_clean"],
            ev_all[ev_all["trading_context"] == "A_clean"],
            a_col,
        )
        sc_R, elig_R, avail_R, ev_mkt_R = _prep_dim(
            tr_all[tr_all["trading_context"] == "R"],
            ev_all[ev_all["trading_context"] == "R"],
            a_col,
        )

        if h == 24:
            cov_row.update({
                "train_wallets_D": int(len(elig_D)),
                "train_wallets_A_clean": int(len(elig_A)),
                "train_wallets_R_24h": int(len(elig_R)),
                "train_wallets_both_A_clean_R_24h": int(len(set(elig_A["wallet"]) & set(elig_R["wallet"]))),
            })
        else:
            cov_row.update({
                "train_wallets_R_1h": int(len(elig_R)),
                "train_wallets_both_A_clean_R_1h": int(len(set(elig_A["wallet"]) & set(elig_R["wallet"]))),
            })

        # Upper-tail persistence tests (H2_D, H2_A_clean, H2_R)
        for dim_name, elig_df, ev_mkt_df in [
            ("D -> Future D", elig_D, ev_mkt_D),
            ("A_clean -> Future A_clean", elig_A, ev_mkt_A),
            ("R -> Future R", elig_R, ev_mkt_R),
        ]:
            r_p = _spearman_ci_and_perm(ev_mkt_df, elig_df, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
            pers_rows.append({"sample": sample_name, "horizon_h": h, "dimension": dim_name, "test_type": "upper_tail_persistence", **r_p})

        # Cross-dimensional tests (two-sided) at both 1h and 24h
        ev_A_raw = ev_all[ev_all["trading_context"] == "A_clean"]
        ev_R_raw = ev_all[ev_all["trading_context"] == "R"]

        ev_R_for_A = aggregate_to_market_level(enforce_evaluation_chronology(ev_R_raw, avail_A), a_col, markets)
        ev_A_for_R = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_raw, avail_R), a_col, markets)
        ev_A_for_ROI = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_raw, roi_avail), a_col, markets)
        ev_R_for_ROI = aggregate_to_market_level(enforce_evaluation_chronology(ev_R_raw, roi_avail), a_col, markets)

        for pred_name, targ_name, pred_df, targ_mkt in [
            ("A_clean", f"Future R ({h}h)", elig_A, ev_R_for_A),
            ("R", f"Future A_clean ({h}h)", elig_R, ev_A_for_R),
            ("Stage 1 ROI_t", f"Future A_clean ({h}h)", roi_t_df, ev_A_for_ROI),
            ("Stage 1 ROI_t", f"Future R ({h}h)", roi_t_df, ev_R_for_ROI),
        ]:
            r_m = _spearman_ci_and_perm(targ_mkt, pred_df, "S_score", 3, N_BOOT, N_SIMS, SEED, "two-sided")
            mat_rows.append({"sample": sample_name, "horizon_h": h, "predictor": pred_name, "target": targ_name, "test_type": "two_sided_association", **r_m})

        # Contemporaneous A_clean vs R in training
        both_tr = elig_A[["wallet", "S_score"]].merge(elig_R[["wallet", "S_score"]], on="wallet", suffixes=("_A", "_R"))
        if len(both_tr) >= 3:
            r_c, _ = spearman(both_tr["S_score_A"], both_tr["S_score_R"])
            p_c = finite_label_permutation_distribution(both_tr["S_score_A"].to_numpy(float), both_tr["S_score_R"].to_numpy(float), n_sims=N_SIMS, seed=SEED)["two_sided_p"]
        else:
            r_c, p_c = np.nan, np.nan
        mat_rows.append({
            "sample": sample_name,
            "horizon_h": h,
            "predictor": "Contemp A_clean",
            "target": f"Contemp R ({h}h)",
            "test_type": "two_sided_association",
            "wallets": int(len(both_tr)),
            "eval_markets": np.nan,
            "eval_events": np.nan,
            "rho": float(r_c),
            "ci_low": np.nan,
            "ci_high": np.nan,
            "perm_p": float(p_c),
            "high_low_gap": np.nan,
        })

        # Matched-sample paired comparisons on identical eligible wallets
        avail_both = pd.concat([avail_A, avail_R], axis=1).max(axis=1)
        ev_A_joint = aggregate_to_market_level(enforce_evaluation_chronology(ev_A_raw, avail_both), a_col, markets)
        ev_R_joint = aggregate_to_market_level(enforce_evaluation_chronology(ev_R_raw, avail_both), a_col, markets)
        p_aa_ra = paired_cross_skill_comparison(ev_A_joint, elig_A, elig_R, "S_score", "S_score", 3, N_BOOT, SEED)
        p_rr_ar = paired_cross_skill_comparison(ev_R_joint, elig_R, elig_A, "S_score", "S_score", 3, N_BOOT, SEED)
        mat_rows.append({
            "sample": sample_name,
            "horizon_h": h,
            "predictor": "Paired (A_clean->A_clean)-(R->A_clean)",
            "target": f"Future A_clean ({h}h)",
            "test_type": "matched_paired_diff",
            "wallets": p_aa_ra["wallets"],
            "eval_markets": np.nan,
            "eval_events": np.nan,
            "rho": p_aa_ra["diff"],
            "ci_low": p_aa_ra["ci_low"],
            "ci_high": p_aa_ra["ci_high"],
            "perm_p": np.nan,
            "high_low_gap": np.nan,
        })
        mat_rows.append({
            "sample": sample_name,
            "horizon_h": h,
            "predictor": "Paired (R->R)-(A_clean->R)",
            "target": f"Future R ({h}h)",
            "test_type": "matched_paired_diff",
            "wallets": p_rr_ar["wallets"],
            "eval_markets": np.nan,
            "eval_events": np.nan,
            "rho": p_rr_ar["diff"],
            "ci_low": p_rr_ar["ci_low"],
            "ci_high": p_rr_ar["ci_high"],
            "perm_p": np.nan,
            "high_low_gap": np.nan,
        })

        # Momentum-adjusted residual persistence for D and A_clean
        _, elig_mD, _, ev_mkt_mD = _prep_dim(tr_mom_D, ev_mom_D, resid_col)
        _, elig_mA, _, ev_mkt_mA = _prep_dim(
            tr_mom_D[tr_mom_D["trading_context"] == "A_clean"],
            ev_mom_D[ev_mom_D["trading_context"] == "A_clean"],
            resid_col,
        )
        for dname, el_df, ev_df in [("D_resid -> Future D_resid", elig_mD, ev_mkt_mD), ("A_clean_resid -> Future A_clean_resid", elig_mA, ev_mkt_mA)]:
            rm = _spearman_ci_and_perm(ev_df, el_df, "S_score", 3, N_BOOT, N_SIMS, SEED, "greater")
            mom_rows.append({"sample": sample_name, "horizon_h": h, "dimension": dname, "train_prior_coef": mom_info.get("prior_coef", np.nan), **rm})

    return {"coverage": cov_row, "persistence": pers_rows, "matrix": mat_rows, "momentum": mom_rows}


def main() -> None:
    outdir = ROOT / "output" / "stage2" / "v2"
    outdir.mkdir(parents=True, exist_ok=True)

    cov_all, pers_all, mat_all, mom_all = [], [], [], []
    for sample_name, (mpath, ddir, sq) in SAMPLES.items():
        res = analyze_sample_v2(sample_name, ROOT / mpath, ROOT / ddir, sq)
        cov_all.append(res["coverage"])
        pers_all.extend(res["persistence"])
        mat_all.extend(res["matrix"])
        mom_all.extend(res["momentum"])

    t_cov = pd.DataFrame(cov_all)
    t_pers = pd.DataFrame(pers_all)
    t_mat = pd.DataFrame(mat_all)
    t_mom = pd.DataFrame(mom_all)

    # Separate Holm-Bonferroni families:
    # Family 1: Upper-tail persistence tests (D, A_clean, R across samples & horizons)
    t_pers["perm_p_holm"] = holm_bonferroni(t_pers["perm_p"].to_numpy(float))

    # Family 2: Two-sided cross-dimensional association tests
    assoc_mask = t_mat["test_type"] == "two_sided_association"
    t_mat["perm_p_holm"] = np.nan
    t_mat.loc[assoc_mask, "perm_p_holm"] = holm_bonferroni(t_mat.loc[assoc_mask, "perm_p"].to_numpy(float))

    # Family 3: Momentum-adjusted upper-tail residual persistence
    t_mom["perm_p_holm"] = holm_bonferroni(t_mom["perm_p"].to_numpy(float))

    t_cov.to_csv(outdir / "table_coverage_v2.csv", index=False)
    t_pers.to_csv(outdir / "table_persistence_v2.csv", index=False)
    t_mat.to_csv(outdir / "table_cross_skill_matrix_v2.csv", index=False)
    t_mom.to_csv(outdir / "table_momentum_adjusted_v2.csv", index=False)

    print("\n--- Coverage v2 ---")
    print(t_cov.to_string(index=False))
    print("\n--- Persistence v2 (Upper-Tail Family) ---")
    print(t_pers.to_string(index=False))
    print("\n--- Momentum-Adjusted Residual Persistence v2 ---")
    print(t_mom.to_string(index=False))


if __name__ == "__main__":
    main()
