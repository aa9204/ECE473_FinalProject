"""Generate concise visualizations for Stage 3 Preflight Report."""
from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "output" / "stage3_preflight"


def plot_attrition_and_coverage() -> None:
    df = pd.read_csv(OUT_DIR / "table_sample_selection.csv")
    pops = [
        "Stage 1 ROI_t historical-eligible",
        "Stage 1 ROI_t evaluated",
        "Stage 2 D historical-eligible (24h)",
        "Stage 2 A_clean historical-eligible (24h)",
        "Stage 2 R historical-eligible (24h)",
    ]
    short = ["S1 Hist", "S1 Eval", "S2 D", "S2 A_clean", "S2 R (24h)"]
    sub = df[df["population"].isin(pops)].copy()

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2), sharey=True)
    x = np.arange(len(pops))
    w = 0.36
    for ax, sample in zip(axes, ["US", "Non-US", "GE"]):
        s_df = sub[sub["sample"] == sample].set_index("population").reindex(pops)
        w_pct = s_df["pct_wallets"].fillna(0.0).to_numpy()
        v_pct = (s_df["share_total_volume"].fillna(0.0) * 100.0).to_numpy()
        ax.bar(x - w / 2, w_pct, width=w, label="% of Wallets", color="#4C78A8")
        ax.bar(x + w / 2, v_pct, width=w, label="% of Volume", color="#F58518")
        ax.set_title(sample, fontsize=11, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(short, rotation=25, ha="right", fontsize=9)
        ax.grid(axis="y", alpha=0.3)
        for i, (wp, vp) in enumerate(zip(w_pct, v_pct)):
            ax.text(i - w / 2, wp + 1.0, f"{wp:.1f}%", ha="center", va="bottom", fontsize=7.5)
            ax.text(i + w / 2, vp + 1.0, f"{vp:.1f}%", ha="center", va="bottom", fontsize=7.5)
    axes[0].set_ylabel("Share of Total (%)")
    axes[0].set_ylim(0, 72)
    axes[0].legend(loc="upper right", fontsize=8.5)
    fig.suptitle("Wallet Coverage vs. Trading-Volume Coverage Across Eligible Populations", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_stage1_attrition_and_coverage.png", dpi=160)
    plt.close(fig)


def plot_specialization() -> None:
    df = pd.read_csv(OUT_DIR / "table_wallet_specialization.csv")
    sub = df[df["analysis"] == "specialization_by_activity"].copy()
    tiers = ["1 market", "2-4 markets", "5-9 markets", ">=10 markets"]
    sub = sub[sub["group"].isin(tiers)]

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), sharey=True)
    x = np.arange(len(tiers))
    w = 0.25
    for idx, (col, title) in enumerate([
        ("mean_topic_vol_hhi", "Mean Topic Volume HHI"),
        ("median_event_vol_hhi", "Median Event Volume HHI"),
    ]):
        ax = axes[idx]
        for j, (sample, color) in enumerate([("US", "#4C78A8"), ("Non-US", "#F58518"), ("GE", "#54A24B")]):
            s = sub[sub["sample"] == sample].set_index("group").reindex(tiers)
            ax.bar(x + (j - 1) * w, s[col].to_numpy(), width=w, label=sample, color=color)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(tiers, fontsize=9)
        ax.set_ylim(0, 1.12)
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("HHI (1.0 = Fully Concentrated)")
    axes[0].legend(loc="lower left", fontsize=8.5)
    fig.suptitle("Wallet Specialization by Activity Tier (Topic vs. Underlying Event)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_wallet_specialization.png", dpi=160)
    plt.close(fig)


def plot_economic_vs_directional() -> None:
    df = pd.read_csv(OUT_DIR / "table_economic_directional_relationship.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.4))

    # Left: Out-of-sample wallet-level correlations (US vs Non-US)
    pairs = [
        ("hist_dir_vs_future_dir", "D_24h", "D -> Fut D"),
        ("hist_dir_vs_future_roi", "D_24h", "D -> Fut ROI"),
        ("hist_dir_vs_future_dir", "A_clean_24h", "A_clean -> Fut D"),
        ("hist_dir_vs_future_roi", "A_clean_24h", "A_clean -> Fut ROI"),
        ("hist_roi_vs_future_dir", "ROI_t", "ROI_t -> Fut D"),
        ("hist_roi_vs_future_roi", "ROI_t", "ROI_t -> Fut ROI"),
    ]
    x = np.arange(len(pairs))
    w = 0.36
    for j, (sample, color) in enumerate([("US", "#4C78A8"), ("Non-US", "#F58518")]):
        vals = []
        for ana, xvar, _ in pairs:
            m = df[(df["sample"] == sample) & (df["analysis"] == ana) & (df["x_var"] == xvar)]
            vals.append(float(m["spearman_rho"].iloc[0]) if not m.empty else 0.0)
        axes[0].bar(x + (j - 0.5) * w, vals, width=w, label=sample, color=color)
    axes[0].axhline(0, color="black", linewidth=0.8)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([p[2] for p in pairs], rotation=25, ha="right", fontsize=8.5)
    axes[0].set_ylabel("Spearman rho")
    axes[0].set_title("Wallet-Level OOS: Directional vs. Economic", fontsize=10.5, fontweight="bold")
    axes[0].legend(fontsize=8.5)
    axes[0].grid(axis="y", alpha=0.3)

    # Right: Position-level Spearman rho with A_24h
    pos_vars = ["M_exec_24h", "gross_roi", "entry_price", "gross_capital", "holding_hours", "closed_out_flag"]
    pos_labels = ["Exec Markout", "Gross ROI", "Entry Price", "Position Size", "Hold Hours", "Closed Out"]
    xp = np.arange(len(pos_vars))
    w2 = 0.25
    for j, (sample, color) in enumerate([("US", "#4C78A8"), ("Non-US", "#F58518"), ("GE", "#54A24B")]):
        sub = df[(df["sample"] == sample) & (df["analysis"] == "position_level_A24h_relationships")].set_index("y_var")
        vals = [float(sub.loc[v, "spearman_rho"]) if v in sub.index else 0.0 for v in pos_vars]
        axes[1].bar(xp + (j - 1) * w2, vals, width=w2, label=sample, color=color)
    axes[1].axhline(0, color="black", linewidth=0.8)
    axes[1].set_xticks(xp)
    axes[1].set_xticklabels(pos_labels, rotation=25, ha="right", fontsize=8.5)
    axes[1].set_ylabel("Spearman rho with A_24h")
    axes[1].set_title("Position-Level Correlates of A_24h", fontsize=10.5, fontweight="bold")
    axes[1].legend(fontsize=8.5)
    axes[1].grid(axis="y", alpha=0.3)

    fig.suptitle("Economic vs. Directional Performance Relationships", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig3_economic_vs_directional.png", dpi=160)
    plt.close(fig)


def plot_behavior_coverage() -> None:
    df = pd.read_csv(OUT_DIR / "table_behavior_feature_coverage.csv")
    feats = [
        "usdc", "p0", "exposure_before", "recent_usdc_24h", "hours_to_scheduled_end",
        "rel_exec_size_vs_24h_mkt", "volatility_24h", "mkt_dir_imbalance_1h",
        "time_since_prev_exec_sec", "build_speed_shares_per_hr", "prior_move_1h",
    ]
    sub = df[df["feature"].isin(feats)].copy()
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    x = np.arange(len(feats))
    w = 0.25
    for j, (sample, color) in enumerate([("US", "#4C78A8"), ("Non-US", "#F58518"), ("GE", "#54A24B")]):
        s = sub[sub["sample"] == sample].set_index("feature").reindex(feats)
        ax.bar(x + (j - 1) * w, s["coverage_unscored_pct"].to_numpy(), width=w, label=f"{sample} (Unscored Wallets)", color=color)
    ax.set_xticks(x)
    ax.set_xticklabels(feats, rotation=30, ha="right", fontsize=8.5)
    ax.set_ylabel("Feature Coverage (%)")
    ax.set_ylim(0, 108)
    ax.set_title("Causal Behavioral Feature Coverage Among Unscored Wallets", fontsize=11.5, fontweight="bold")
    ax.legend(loc="upper right", fontsize=8.5)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig4_behavior_feature_coverage.png", dpi=160)
    plt.close(fig)


def main() -> None:
    plot_attrition_and_coverage()
    plot_specialization()
    plot_economic_vs_directional()
    plot_behavior_coverage()
    print("Generated 4 preflight figures in", OUT_DIR)


if __name__ == "__main__":
    main()
