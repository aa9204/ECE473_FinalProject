"""Generate the three primary figures for the adversarial detector trade-off report."""
from __future__ import annotations

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def make_tradeoff_figures(out_dir: Path | None = None) -> list[Path]:
    if out_dir is None:
        out_dir = ROOT / "output" / "adversarial" / "detector_tradeoff"
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    t1_w = pd.read_csv(out_dir / "table_task1_wallet_latency.csv", dtype={"wallet": str})
    t2 = pd.read_csv(out_dir / "table_task2_policy_tradeoff.csv")
    t3 = pd.read_csv(out_dir / "table_task3_rotation_summary.csv")

    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.25})
    saved: list[Path] = []

    # ------------------------------------------------------------------
    # Figure 1: Detection latency and activity before eligibility
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8))

    det = t1_w[t1_w["status"] == "detected_p90"]
    elig_nd = t1_w[t1_w["status"] == "eligible_never_detected"]

    # Left: Days to eligibility distribution
    bins = np.linspace(0, 180, 25)
    ax1.hist(elig_nd["days_to_elig"].dropna().clip(upper=180), bins=bins, alpha=0.55,
             color="#4393c3", density=True, label=f"Eligible, never detected (n={len(elig_nd):,})")
    ax1.hist(det["days_to_elig"].dropna().clip(upper=180), bins=bins, alpha=0.65,
             color="#b2182b", density=True, label=f"Detected p90 (n={len(det):,})")
    ax1.axvline(det["days_to_elig"].median(), color="#b2182b", linestyle="--", linewidth=1.4,
                label=f"Detected median: {det['days_to_elig'].median():.1f}d")
    ax1.set_xlabel("Days from First Observed Trade to Eligibility (n >= 3)")
    ax1.set_ylabel("Density")
    ax1.set_title("A. Time-to-Eligibility Distribution (Non-US Cohort)")
    ax1.legend(fontsize=8)

    # Right: Fraction of executions & BUY capital before eligibility
    cats = ["Executions\nBefore Elig.", "Markets\nBefore Elig.", "BUY Capital\nBefore Elig."]
    det_vals = [
        det["frac_execs_before_elig"].median() * 100.0,
        det["frac_markets_before_elig"].median() * 100.0,
        det["frac_cap_before_elig"].median() * 100.0,
    ]
    nd_vals = [
        elig_nd["frac_execs_before_elig"].median() * 100.0,
        elig_nd["frac_markets_before_elig"].median() * 100.0,
        elig_nd["frac_cap_before_elig"].median() * 100.0,
    ]
    x = np.arange(len(cats))
    ax2.bar(x - 0.18, det_vals, width=0.35, color="#b2182b", alpha=0.85, label="Detected p90")
    ax2.bar(x + 0.18, nd_vals, width=0.35, color="#4393c3", alpha=0.85, label="Eligible, never detected")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats)
    ax2.set_ylim(0, 80)
    ax2.set_ylabel("Median Pre-Eligibility Share (%)")
    ax2.set_title("B. Share of Wallet Activity Occurring Before Eligibility")
    for xi, dv, nv in zip(x, det_vals, nd_vals):
        ax2.text(xi - 0.18, dv + 1.5, f"{dv:.1f}%", ha="center", fontsize=8)
        ax2.text(xi + 0.18, nv + 1.5, f"{nv:.1f}%", ha="center", fontsize=8)
    ax2.legend(fontsize=8)

    fig.suptitle("Figure 1: Non-US Cohort Detection Latency and Pre-Eligibility Activity (k = 3)",
                 fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    p1 = fig_dir / "fig1_detection_latency_and_pre_elig_activity.png"
    fig.savefig(p1, dpi=160)
    plt.close(fig)
    saved.append(p1)

    # ------------------------------------------------------------------
    # Figure 2: Detection speed vs out-of-sample performance across policies
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.0))
    colors = {"roi_t": "#b2182b", "eb_skill": "#2166ac", "raw_mean_roi": "#1b7837"}
    labels_est = {"roi_t": "ROI_t", "eb_skill": "Empirical Bayes (eb_skill)", "raw_mean_roi": "Raw Mean ROI"}

    full_df = t2[t2["sample_scope"] == "full_policy_sample"]
    comm_df = t2[t2["sample_scope"] == "common_eligible_n10_sample"]

    for est in ("roi_t", "eb_skill", "raw_mean_roi"):
        sub_f = full_df[full_df["estimator"] == est].sort_values("min_markets")
        ax1.plot(sub_f["median_days_to_p90_detect"], sub_f["oos_spearman_gross_roi"],
                 marker="o", linewidth=1.8, color=colors[est], label=labels_est[est])
        for r in sub_f.itertuples():
            ax1.annotate(f"k={r.min_markets}", (r.median_days_to_p90_detect, r.oos_spearman_gross_roi),
                         textcoords="offset points", xytext=(5, 4), fontsize=7.5, color=colors[est])

        sub_c = comm_df[comm_df["estimator"] == est].sort_values("min_markets")
        ax2.plot(sub_c["median_days_to_p90_detect"], sub_c["p90_minus_ord_roi_gap"],
                 marker="s", linewidth=1.8, color=colors[est], label=labels_est[est])
        for r in sub_c.itertuples():
            ax2.annotate(f"k={r.min_markets}", (r.median_days_to_p90_detect, r.p90_minus_ord_roi_gap),
                         textcoords="offset points", xytext=(5, 4), fontsize=7.5, color=colors[est])

    ax1.set_xlabel("Median Days to p90 Detection")
    ax1.set_ylabel("OOS Spearman rho (PIT Score vs Future Gross ROI)")
    ax1.set_title("A. Speed vs. Ranking Performance (Full Policy Sample)")
    ax1.legend(fontsize=8)

    ax2.set_xlabel("Median Days to p90 Detection")
    ax2.set_ylabel("p90 Detected minus Ordinary IQR Future Gross ROI")
    ax2.set_title("B. Speed vs. Selection Spread (Common n>=10 Sample)")
    ax2.legend(fontsize=8)

    fig.suptitle("Figure 2: Detection Speed vs. Out-of-Sample Performance Across Observer Policies",
                 fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    p2 = fig_dir / "fig2_speed_vs_oos_performance.png"
    fig.savefig(p2, dpi=160)
    plt.close(fig)
    saved.append(p2)

    # ------------------------------------------------------------------
    # Figure 3: Required identity count vs detector minimum-history requirement
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8))
    ks = t3["min_markets_k"].to_numpy()
    ax1.plot(ks, t3["mean_ids_entered"], marker="o", linewidth=1.8, color="#b2182b", label="Entered-market rotation (<k entered)")
    ax1.plot(ks, t3["mean_ids_resolved"], marker="s", linewidth=1.8, color="#2166ac", label="Resolved-market rotation (<k resolved)")
    ax1.plot(ks, t3["mean_ids_score_triggered"], marker="^", linewidth=1.8, color="#1b7837", label="Score-triggered rotation (p90 ROI_t)")
    ax1.set_xticks(ks)
    ax1.set_xlabel("Detector Minimum-History Requirement (k)")
    ax1.set_ylabel("Mean Required Identities per Wallet")
    ax1.set_title("A. Mean Identities Required (368 Detected Wallets)")
    ax1.legend(fontsize=8)

    ax2.plot(ks, t3["max_ids_entered"], marker="o", linewidth=1.8, color="#b2182b", label="Entered-market rotation")
    ax2.plot(ks, t3["max_ids_resolved"], marker="s", linewidth=1.8, color="#2166ac", label="Resolved-market rotation")
    ax2.plot(ks, t3["max_ids_score_triggered"], marker="^", linewidth=1.8, color="#1b7837", label="Score-triggered rotation")
    ax2.set_xticks(ks)
    ax2.set_yscale("log")
    ax2.set_xlabel("Detector Minimum-History Requirement (k)")
    ax2.set_ylabel("Max Required Identities (log scale)")
    ax2.set_title("B. Worst-Case (Highest-Activity) Wallet Identity Burden")
    ax2.legend(fontsize=8)

    fig.suptitle("Figure 3: Mechanical Identity-Rotation Burden vs. Detector Minimum-History Threshold",
                 fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    p3 = fig_dir / "fig3_identity_rotation_vs_min_history.png"
    fig.savefig(p3, dpi=160)
    plt.close(fig)
    saved.append(p3)

    return saved


if __name__ == "__main__":
    for p in make_tradeoff_figures():
        print("Saved:", p)
