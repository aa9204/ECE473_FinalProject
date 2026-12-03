"""Export finalized presentation-ready PNG (300 dpi) and PDF figures.

Reads existing saved CSV tables and writes finalized figures to
output/adversarial/game/figures_final/ without overwriting existing figures.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
GAME_DIR = ROOT / "output" / "adversarial" / "game"
TRADEOFF_DIR = ROOT / "output" / "adversarial" / "detector_tradeoff"
FINAL_FIG_DIR = GAME_DIR / "figures_final"

# Presentation palette
NAVY = "#0F2744"
SLATE = "#3B5570"
PALE_BG = "#F7FAFD"
WHITE = "#FFFFFF"
BLUE = "#2563EB"
TEAL = "#0D9488"
AMBER = "#D97706"
CORAL = "#DC2626"
LIGHT_BLUE = "#DBEAFE"
LIGHT_TEAL = "#CCFBF1"
LIGHT_AMBER = "#FEF3C7"
LIGHT_CORAL = "#FEE2E2"
GRID_COLOR = "#D8E2EE"


def _style_ax(ax: plt.Axes, bg: str = WHITE) -> None:
    ax.set_facecolor(bg)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(NAVY)
        ax.spines[spine].set_linewidth(0.9)
    ax.tick_params(colors=NAVY, labelsize=10)
    ax.xaxis.label.set_color(NAVY)
    ax.yaxis.label.set_color(NAVY)
    ax.title.set_color(NAVY)


def _save_both(fig: plt.Figure, stem: str) -> tuple[Path, Path]:
    png_path = FINAL_FIG_DIR / f"{stem}.png"
    pdf_path = FINAL_FIG_DIR / f"{stem}.pdf"
    fig.savefig(png_path, dpi=300, bbox_inches="tight", pad_inches=0.18)
    fig.savefig(pdf_path, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return png_path, pdf_path


def export_final_figures() -> list[Path]:
    FINAL_FIG_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # ------------------------------------------------------------------
    # Figure 1: Empirical Economic Coverage & Latency (Non-US)
    # ------------------------------------------------------------------
    t2 = pd.read_csv(TRADEOFF_DIR / "table_task2_policy_tradeoff.csv")
    t2_roi = t2[
        (t2["sample_scope"] == "full_policy_sample") & (t2["estimator"] == "roi_t")
    ].sort_values("min_markets")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.0), facecolor=PALE_BG)
    fig.subplots_adjust(wspace=0.30, top=0.81, bottom=0.20, left=0.07, right=0.90)

    _style_ax(ax1, WHITE)
    labels = [
        "Wallets\n(Ever Elig.)",
        "Executions\n(Ever Elig.)",
        "BUY Capital\n(Ever Elig.)",
        "Executions\n(Point-in-Time)",
        "BUY Capital\n(Point-in-Time)",
    ]
    vals = [4.40, 63.86, 57.96, 44.44, 40.74]
    colors = [SLATE, BLUE, BLUE, TEAL, TEAL]
    bars = ax1.bar(range(len(labels)), vals, color=colors, width=0.60, edgecolor=NAVY, linewidth=0.6)
    ax1.set_xticks(range(len(labels)))
    ax1.set_xticklabels(labels, fontsize=9)
    ax1.set_ylim(0, 78)
    ax1.set_ylabel("Share of Non-US Cohort (%)", fontsize=10.5, fontweight="bold")
    ax1.set_title("A. Cohort Coverage at k = 3 (53,136 Wallets)", fontsize=11.5, fontweight="bold", pad=10)
    ax1.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.set_axisbelow(True)
    for bar, v in zip(bars, vals):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            v + 1.5,
            f"{v:.1f}%",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color=NAVY,
        )

    _style_ax(ax2, WHITE)
    ks = t2_roi["min_markets"].to_numpy()
    pit_exec_pct = 100.0 * t2_roi["exec_coverage"].to_numpy()
    lat_days = t2_roi["median_days_to_p90_detect"].to_numpy()
    l1 = ax2.plot(ks, pit_exec_pct, marker="o", color=TEAL, linewidth=2.4, markersize=7, label="PIT Execution Coverage (%)")
    ax2.set_xlabel("Minimum Resolved Markets (k)", fontsize=10.5, fontweight="bold")
    ax2.set_ylabel("Point-in-Time Execution Coverage (%)", fontsize=10.5, fontweight="bold", color=TEAL)
    ax2.tick_params(axis="y", colors=TEAL)
    ax2.set_xticks(ks)
    ax2.set_ylim(15, 60)
    ax2.grid(color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax2.set_axisbelow(True)

    ax2_r = ax2.twinx()
    ax2_r.spines["top"].set_visible(False)
    ax2_r.spines["left"].set_visible(False)
    ax2_r.spines["right"].set_color(AMBER)
    ax2_r.spines["right"].set_linewidth(0.9)
    l2 = ax2_r.plot(ks, lat_days, marker="s", linestyle="--", color=AMBER, linewidth=2.2, markersize=6.5, label="Median Days to p90")
    ax2_r.set_ylabel("Median Days to p90 Detection", fontsize=10.5, fontweight="bold", color=AMBER, labelpad=10)
    ax2_r.tick_params(axis="y", colors=AMBER, labelsize=10)
    ax2_r.set_ylim(25, 80)
    ax2.set_title("B. Coverage vs. Latency Across k (ROI_t)", fontsize=11.5, fontweight="bold", pad=10)
    lines = l1 + l2
    ax2.legend(lines, [l.get_label() for l in lines], loc="center right", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    fig.suptitle("Empirical Coverage and Detection Latency (Non-US)", fontsize=13.5, fontweight="bold", color=NAVY, y=0.95)
    fig.text(
        0.5,
        0.02,
        "Source: Non-US rolling detector (53,136 wallets; 197 Non-US + 22 Pre markets). "
        "Note: Detection latency is conditional on eventual p90 detection; wallet samples vary across k.",
        ha="center",
        fontsize=8.5,
        color=SLATE,
    )
    saved.extend(_save_both(fig, "fig1_empirical_economic_coverage_final"))

    # ------------------------------------------------------------------
    # Figure 2: Baseline Hide-or-Watch Equilibrium Regions
    # ------------------------------------------------------------------
    d1_base, dK_base = 0.75, 0.25
    dd_base = d1_base - dK_base

    fig, ax = plt.subplots(figsize=(8.6, 6.0), facecolor=PALE_BG)
    fig.subplots_adjust(top=0.86, bottom=0.17, left=0.14, right=0.96)
    _style_ax(ax, WHITE)

    c_max, w_max = 0.85, 1.00
    ax.add_patch(mpatches.Rectangle((0, d1_base), c_max, w_max - d1_base, facecolor=LIGHT_BLUE, alpha=0.75))
    ax.add_patch(mpatches.Rectangle((dd_base, 0), c_max - dd_base, d1_base, facecolor=LIGHT_TEAL, alpha=0.75))
    ax.add_patch(mpatches.Rectangle((0, 0), dd_base, dK_base, facecolor=LIGHT_CORAL, alpha=0.75))
    ax.add_patch(mpatches.Rectangle((0, dK_base), dd_base, dd_base, facecolor=LIGHT_AMBER, alpha=0.85))

    ax.axhline(d1_base, color=NAVY, linewidth=1.8, linestyle="-")
    ax.plot([0, dd_base], [dK_base, dK_base], color=NAVY, linewidth=1.8, linestyle="-")
    ax.plot([dd_base, dd_base], [0, d1_base], color=NAVY, linewidth=1.8, linestyle="-")

    for h_val in [0.25, 0.50, 0.75]:
        w_line = d1_base - h_val * dd_base
        ax.plot([0, dd_base], [w_line, w_line], color=AMBER, linewidth=1.0, linestyle=":")
        ax.text(dd_base - 0.015, w_line + 0.012, f"h* = {h_val:.2f}", ha="right", va="bottom", fontsize=8.5, color=NAVY, fontweight="bold")

    ax.text(0.425, 0.875, "(Reveal, Ignore)\nh* = 0,  m* = 0\nU_T = E,  U_O = 0", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.text(0.675, 0.375, "(Reveal, Watch)\nh* = 0,  m* = 1\nU_T = E - L d_1", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.text(0.25, 0.125, "(Hide, Watch)\nh* = 1,  m* = 1\nU_T = E - c - L d_K", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.text(
        0.20,
        0.50,
        "Interior MSNE\nh* = (d_1 - w/G) / (d_1 - d_K)\nm* = (c/L) / (d_1 - d_K)",
        ha="center",
        va="center",
        fontsize=9.8,
        fontweight="bold",
        color=NAVY,
        bbox=dict(boxstyle="round,pad=0.35", facecolor=WHITE, edgecolor=AMBER, alpha=0.92),
    )

    ax.set_xlim(0, c_max)
    ax.set_ylim(0, w_max)
    ax.set_xticks([0.0, 0.25, 0.50, 0.75])
    ax.set_xticklabels(["0.00", "0.25", "0.50\n(d_1 - d_K)", "0.75"])
    ax.set_yticks([0.0, 0.25, 0.50, 0.75, 1.0])
    ax.set_yticklabels(["0.00", "0.25 (d_K)", "0.50", "0.75 (d_1)", "1.00"])
    ax.set_xlabel("Normalized Concealment Cost (c / L)", fontsize=11, fontweight="bold", labelpad=6)
    ax.set_ylabel("Normalized Monitoring Cost (w / G)", fontsize=11, fontweight="bold", labelpad=6)

    fig.suptitle("Baseline Hide-or-Watch Equilibrium Regions", fontsize=13.5, fontweight="bold", color=NAVY, y=0.95)
    fig.text(
        0.5,
        0.02,
        "Hypothetical parameters: d_1 = 0.75, d_K = 0.25; normalized costs c/L and w/G are illustrative. "
        "Note: Boundary lines admit multiple equilibria.",
        ha="center",
        fontsize=8.5,
        color=SLATE,
    )
    saved.extend(_save_both(fig, "fig2_theoretical_equilibrium_regions_final"))

    # ------------------------------------------------------------------
    # Figure 3: Detector Design Comparative Statics
    # ------------------------------------------------------------------
    sweep_df = pd.read_csv(GAME_DIR / "table_detector_design_sweeps.csv")
    w_val = 0.50

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.0), facecolor=PALE_BG)
    fig.subplots_adjust(wspace=0.25, top=0.81, bottom=0.18, left=0.07, right=0.97)

    _style_ax(ax1, WHITE)
    sub_a = sweep_df[sweep_df["experiment"] == "vary_d1_fixed_dK_0.25"]
    ax1.plot(sub_a["d1"], sub_a["h_star"], color=CORAL, linewidth=2.5, label="Trader Hide Prob. (h*)")
    ax1.plot(sub_a["d1"], sub_a["m_star"], color=BLUE, linewidth=2.2, linestyle="--", label="Observer Watch Prob. (m*)")
    ax1.axvline(w_val, color=SLATE, linestyle=":", linewidth=1.2)
    ax1.text(w_val + 0.01, 0.90, "w/G = 0.50\n(MSNE starts)", fontsize=8.5, color=SLATE)
    ax1.set_xlim(0.25, 0.95)
    ax1.set_ylim(-0.04, 1.08)
    ax1.set_xlabel("Unfragmented Detection Probability (d_1)", fontsize=10.5, fontweight="bold")
    ax1.set_ylabel("Equilibrium Probability", fontsize=10.5, fontweight="bold")
    ax1.set_title("A. Improving d_1 Alone (d_K = 0.25)", fontsize=11.5, fontweight="bold", pad=10)
    ax1.grid(color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.legend(loc="lower right", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    _style_ax(ax2, WHITE)
    sub_b = sweep_df[sweep_df["experiment"] == "vary_dK_fixed_d1_0.75"]
    ax2.plot(sub_b["dK"], sub_b["h_star"], color=CORAL, linewidth=2.5, label="Trader Hide Prob. (h*)")
    ax2.plot(sub_b["dK"], sub_b["m_star"], color=BLUE, linewidth=2.2, linestyle="--", label="Observer Watch Prob. (m*)")
    ax2.axvline(0.50, color=SLATE, linestyle=":", linewidth=1.2)
    ax2.axvline(0.55, color=TEAL, linestyle=":", linewidth=1.2)
    ax2.text(0.48, 0.14, "d_K = w/G\n(Hide, Watch)", ha="right", fontsize=8.3, color=SLATE)
    ax2.text(0.56, 0.62, "d_1 - d_K = c/L\n(Reveal, Watch)", ha="left", fontsize=8.3, color=TEAL)
    ax2.set_xlim(0.0, 0.74)
    ax2.set_ylim(-0.04, 1.08)
    ax2.set_xlabel("Fragmented Detection Probability (d_K)", fontsize=10.5, fontweight="bold")
    ax2.set_ylabel("Equilibrium Probability", fontsize=10.5, fontweight="bold")
    ax2.set_title("B. Improving d_K Alone (d_1 = 0.75)", fontsize=11.5, fontweight="bold", pad=10)
    ax2.grid(color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax2.legend(loc="upper left", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    fig.suptitle("Detector Design Comparative Statics", fontsize=13.5, fontweight="bold", color=NAVY, y=0.95)
    fig.text(
        0.5,
        0.02,
        "Hypothetical parameters: c/L = 0.20, w/G = 0.50 (illustrative modeling inputs). "
        "Note: Threshold boundaries admit multiple equilibria.",
        ha="center",
        fontsize=8.5,
        color=SLATE,
    )
    saved.extend(_save_both(fig, "fig3_theoretical_detector_design_final"))

    # ------------------------------------------------------------------
    # Figure 4: Endogenous Identity Count K in {1, 2, 4}
    # ------------------------------------------------------------------
    k_df = pd.read_csv(GAME_DIR / "table_endogenous_k_equilibria.csv")
    kappa_grid = np.sort(k_df["kappa_over_L"].unique())
    w_grid_k = np.sort(k_df["w_over_G"].unique())
    piv = k_df.pivot(index="w_over_G", columns="kappa_over_L", values="expected_K")
    exp_k_mat = piv.to_numpy()
    d_sched = {1: 0.80, 2: 0.45, 4: 0.20}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.0), facecolor=PALE_BG)
    fig.subplots_adjust(wspace=0.26, top=0.81, bottom=0.18, left=0.07, right=0.94)

    _style_ax(ax1, WHITE)
    m_vals = np.linspace(0.0, 1.0, 201)
    for k_ratio, col, ls in [(0.08, CORAL, "-"), (0.15, AMBER, "--"), (0.25, BLUE, "-.")]:
        k_stars = []
        for m in m_vals:
            payoffs = {k: 1.0 - k_ratio * (k - 1) - float(m) * d for k, d in d_sched.items()}
            best_u = max(payoffs.values())
            k_stars.append(max(k for k, u in payoffs.items() if abs(u - best_u) <= 1e-12))
        ax1.step(m_vals, k_stars, where="post", color=col, linestyle=ls, linewidth=2.3, label=f"kappa/L = {k_ratio:.2f}")
    ax1.set_yticks([1, 2, 4])
    ax1.set_ylim(0.7, 4.4)
    ax1.set_xlim(0.0, 1.0)
    ax1.set_xlabel("Observer Monitoring Probability (m)", fontsize=10.5, fontweight="bold")
    ax1.set_ylabel("Optimal Identity Count K*(m)", fontsize=10.5, fontweight="bold")
    ax1.set_title("A. Best-Response K*(m)", fontsize=11.5, fontweight="bold", pad=10)
    ax1.grid(color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.legend(loc="upper left", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    _style_ax(ax2, WHITE)
    im = ax2.imshow(
        exp_k_mat,
        origin="lower",
        aspect="auto",
        extent=[kappa_grid[0], kappa_grid[-1], w_grid_k[0], w_grid_k[-1]],
        cmap="YlOrRd",
        vmin=1.0,
        vmax=4.0,
    )
    cbar = fig.colorbar(im, ax=ax2, pad=0.03)
    cbar.set_label("Equilibrium Expected Identities E[K*]", fontsize=9.5, color=NAVY, fontweight="bold")
    cbar.ax.tick_params(colors=NAVY, labelsize=9)
    ax2.axhline(0.80, color=NAVY, linewidth=1.2, linestyle=":")
    ax2.axhline(0.45, color=NAVY, linewidth=1.2, linestyle=":")
    ax2.axhline(0.20, color=NAVY, linewidth=1.2, linestyle=":")
    ax2.set_xlabel("Normalized Marginal Identity Cost (kappa / L)", fontsize=10.5, fontweight="bold")
    ax2.set_ylabel("Normalized Monitoring Cost (w / G)", fontsize=10.5, fontweight="bold")
    ax2.set_title("B. Equilibrium E[K*] Over Cost Ratios", fontsize=11.5, fontweight="bold", pad=10)

    fig.suptitle("Endogenous Identity Count K in {1, 2, 4}", fontsize=13.5, fontweight="bold", color=NAVY, y=0.95)
    fig.text(
        0.5,
        0.02,
        "Hypothetical detection schedule (d_1, d_2, d_4) = (0.80, 0.45, 0.20) and cost ratios kappa/L, w/G are illustrative. "
        "Note: Regime boundaries admit multiple equilibria.",
        ha="center",
        fontsize=8.5,
        color=SLATE,
    )
    saved.extend(_save_both(fig, "fig4_theoretical_optimal_k_final"))

    return saved


if __name__ == "__main__":
    paths = export_final_figures()
    for p in paths:
        print(p)
