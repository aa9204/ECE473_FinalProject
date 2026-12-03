"""Generate Stage 3 validation visualizations with 95% confidence intervals."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "output" / "stage3"


def plot_updated_stage3_results() -> None:
    inf_a = pd.read_csv(OUT_DIR / "table_stage3a_coefficient_inference.csv")
    perf_b = pd.read_csv(OUT_DIR / "table_stage3b_predictive_performance.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.2), dpi=180)

    # Panel A: Stage 3A Train-Split Standardized Betas with 95% Two-Way Clustered CIs
    beh_order = [
        ("abs_exposure_before", "Abs Exp Before"),
        ("log_build_speed", "Build Speed"),
        ("log_usdc", "Log USDC"),
        ("log_rel_exec_size", "Rel Exec Size"),
        ("prior_red_or_rev", "Prior Red/Rev"),
        ("same_dir_streak", "Same-Dir Streak"),
    ]
    sub_a = inf_a[(inf_a["split"] == "train_split_only") & (inf_a["score_type"] == "D_24h_primary")].copy()
    samples = [("US", "#4C72B0"), ("Non-US", "#DD8452"), ("GE", "#55A868")]
    x = np.arange(len(beh_order))
    w = 0.25

    for i, (s_name, color) in enumerate(samples):
        betas, err_lo, err_hi = [], [], []
        for b_var, _ in beh_order:
            row = sub_a[(sub_a["sample"] == s_name) & (sub_a["behavior_var"] == b_var)]
            if len(row) == 1:
                b = float(row["beta_std"].iloc[0])
                lo = float(row["ci_low_95"].iloc[0])
                hi = float(row["ci_high_95"].iloc[0])
                betas.append(b)
                err_lo.append(max(b - lo, 0.0))
                err_hi.append(max(hi - b, 0.0))
            else:
                betas.append(0.0)
                err_lo.append(0.0)
                err_hi.append(0.0)
        ax1.bar(
            x + (i - 1) * w,
            betas,
            width=w,
            color=color,
            label=s_name,
            yerr=[err_lo, err_hi],
            capsize=2.5,
            error_kw={"elinewidth": 1.0, "ecolor": "#222222"},
        )

    ax1.axhline(0.0, color="black", linewidth=0.9)
    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in beh_order], rotation=22, ha="right", fontsize=9)
    ax1.set_ylabel("Standardized Beta (PIT D_24h)", fontsize=10)
    ax1.set_title("Stage 3A: Behavioral Correlates of PIT D_24h (Train Split, 95% CI)", fontsize=11, fontweight="bold")
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(loc="upper right", fontsize=8.5)

    # Panel B: Stage 3B Broad-Coverage Spearman rho with 95% Event-Block Bootstrap CIs
    models = ["M0", "M2_flow", "M2_skill_beh", "M2_all_beh"]
    series_cfg = [
        ("US", "y_1h", "US y_1h", "#4C72B0"),
        ("US", "y_24h", "US y_24h", "#64B5CD"),
        ("Non-US", "y_1h", "Non-US y_1h", "#DD8452"),
        ("Non-US", "y_24h", "Non-US y_24h", "#C44E52"),
    ]
    sub_b = perf_b[perf_b["comparison"] == "B_broad_all"].copy()
    xb = np.arange(len(models))
    wb = 0.19

    for i, (s_name, tgt, lbl, color) in enumerate(series_cfg):
        rhos, err_lo, err_hi = [], [], []
        for m_name in models:
            row = sub_b[(sub_b["sample"] == s_name) & (sub_b["target"] == tgt) & (sub_b["model"] == m_name)]
            if len(row) == 1:
                r = float(row["spearman_rho"].iloc[0])
                lo = float(row["rho_ci_low_95"].iloc[0])
                hi = float(row["rho_ci_high_95"].iloc[0])
                rhos.append(r)
                err_lo.append(max(r - lo, 0.0))
                err_hi.append(max(hi - r, 0.0))
            else:
                rhos.append(0.0)
                err_lo.append(0.0)
                err_hi.append(0.0)
        ax2.bar(
            xb + (i - 1.5) * wb,
            rhos,
            width=wb,
            color=color,
            label=lbl,
            yerr=[err_lo, err_hi],
            capsize=2.5,
            error_kw={"elinewidth": 1.0, "ecolor": "#222222"},
        )

    ax2.axhline(0.0, color="black", linewidth=0.9)
    ax2.set_xticks(xb)
    ax2.set_xticklabels(models, fontsize=9.5)
    ax2.set_ylabel("Out-of-Sample Spearman rho", fontsize=10)
    ax2.set_title("Stage 3B: Broad-Coverage Predictability (95% Event-Block CI)", fontsize=11, fontweight="bold")
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(loc="upper left", fontsize=8.5)

    plt.tight_layout()
    out_path = OUT_DIR / "fig_stage3_validation.png"
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print("Saved", out_path)


def plot_validation_diagnostics() -> None:
    ctrl = pd.read_csv(OUT_DIR / "table_stage3a_confounding_controls.csv")
    quant = pd.read_csv(OUT_DIR / "table_stage3b_signal_quantiles.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.2), dpi=180)

    # Panel A: Confounding Controls (Non-US & US full_sample: Spec0 vs Spec3 vs log_prior_usdc)
    beh_list = [
        ("abs_exposure_before", "Abs Exp Before"),
        ("log_build_speed", "Build Speed"),
        ("log_usdc", "Log USDC"),
        ("log_rel_exec_size", "Rel Exec Size"),
        ("prior_red_or_rev", "Prior Red/Rev"),
        ("same_dir_streak", "Same-Dir Streak"),
    ]
    sub_c = ctrl[(ctrl["split"] == "full_sample") & (ctrl["sample"] == "Non-US")].copy()
    specs = [
        ("D_24h_primary", "Spec0_baseline", "D_24h (Spec0 Baseline)", "#4C72B0"),
        ("D_24h_primary", "Spec3_plus_event_fe", "D_24h (Spec3 + Activity & Event FE)", "#DD8452"),
        ("log_prior_usdc_horserace", "Spec3_plus_event_fe", "Wallet Prior USDC (Spec3 Horse Race)", "#55A868"),
    ]
    x = np.arange(len(beh_list))
    w = 0.25
    for i, (st, sp, lbl, color) in enumerate(specs):
        vals, elo, ehi = [], [], []
        for b_var, _ in beh_list:
            row = sub_c[(sub_c["score_type"] == st) & (sub_c["control_spec"] == sp) & (sub_c["behavior_var"] == b_var)]
            if len(row) == 1:
                b = float(row["beta_std"].iloc[0])
                lo = float(row["ci_low_95"].iloc[0])
                hi = float(row["ci_high_95"].iloc[0])
                vals.append(b)
                elo.append(max(b - lo, 0.0))
                ehi.append(max(hi - b, 0.0))
            else:
                vals.append(0.0)
                elo.append(0.0)
                ehi.append(0.0)
        ax1.bar(
            x + (i - 1) * w,
            vals,
            width=w,
            color=color,
            label=lbl,
            yerr=[elo, ehi],
            capsize=2.2,
            error_kw={"elinewidth": 0.9, "ecolor": "#222222"},
        )
    ax1.axhline(0.0, color="black", linewidth=0.9)
    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in beh_list], rotation=22, ha="right", fontsize=9)
    ax1.set_ylabel("Standardized Beta (Full Sample, Non-US)", fontsize=10)
    ax1.set_title("Stage 3A Confounding: D_24h vs. Wallet Activity (Non-US)", fontsize=11, fontweight="bold")
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(loc="lower left", fontsize=8)

    # Panel B: Signal Quintiles (B_broad_all, y_1h, M2_flow vs M0 in US and Non-US)
    sub_q = quant[(quant["comparison"] == "B_broad_all") & (quant["target"] == "y_1h") & (quant["quantile"].isin(["Q1", "Q2", "Q3", "Q4", "Q5"]))].copy()
    qs = ["Q1", "Q2", "Q3", "Q4", "Q5"]
    xq = np.arange(len(qs))
    lines = [
        ("US", "M0", "US M0", "#4C72B0", "--"),
        ("US", "M2_flow", "US M2_flow", "#4C72B0", "-"),
        ("Non-US", "M0", "Non-US M0", "#DD8452", "--"),
        ("Non-US", "M2_flow", "Non-US M2_flow", "#DD8452", "-"),
    ]
    for s_name, m_name, lbl, color, ls in lines:
        ys = []
        for q_lbl in qs:
            row = sub_q[(sub_q["sample"] == s_name) & (sub_q["model"] == m_name) & (sub_q["quantile"] == q_lbl)]
            ys.append(float(row["mean_realized_cents"].iloc[0]) if len(row) == 1 else np.nan)
        ax2.plot(xq, ys, marker="o", linestyle=ls, color=color, linewidth=1.8, label=lbl)

    ax2.axhline(0.0, color="black", linewidth=0.9)
    ax2.set_xticks(xq)
    ax2.set_xticklabels(qs, fontsize=9.5)
    ax2.set_ylabel("Mean Realized 1h Price Change (cents / pp)", fontsize=10)
    ax2.set_xlabel("Predicted Signal Quintile (Q1 = Lowest, Q5 = Highest)", fontsize=10)
    ax2.set_title("Stage 3B Economic Relevance: 1h Move by Signal Quintile", fontsize=11, fontweight="bold")
    ax2.grid(alpha=0.3)
    ax2.legend(loc="upper left", fontsize=8.5)

    plt.tight_layout()
    out_path = OUT_DIR / "fig_stage3_validation_diagnostics.png"
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print("Saved", out_path)


def main() -> None:
    plot_updated_stage3_results()
    plot_validation_diagnostics()


if __name__ == "__main__":
    main()
