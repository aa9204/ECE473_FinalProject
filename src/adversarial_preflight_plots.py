"""Generate interpretable visualizations for the adversarial preflight."""
from __future__ import annotations

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adversarial_preflight import prepare_eligible_positions  # noqa: E402


def _to_dt(ts: pd.Series | np.ndarray) -> pd.Series:
    return pd.to_datetime(ts, unit="s", utc=True)


def _short(w: str) -> str:
    return f"{w[:6]}..{w[-4:]}"


def make_figures(out_dir: Path | None = None) -> list[Path]:
    if out_dir is None:
        out_dir = ROOT / "output" / "adversarial" / "preflight"
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    sel = pd.read_csv(out_dir / "table_wallet_selection.csv", dtype={"wallet": str})
    tl = pd.read_csv(out_dir / "table_wallet_case_studies.csv", dtype={"wallet": str, "condition_id": str})
    det = pd.read_csv(out_dir / "table_detection_timeline.csv", dtype={"wallet": str})

    m_nonus = pd.read_csv(ROOT / "data" / "interim" / "markets_nonus.csv", dtype={"condition_id": str})
    m_pre = pd.read_csv(ROOT / "data" / "interim" / "markets_pre.csv", dtype={"condition_id": str})
    markets = pd.concat([m_pre, m_nonus], ignore_index=True).drop_duplicates("condition_id")

    p_nonus = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "nonus" / "positions.csv.gz",
        dtype={"wallet": str, "condition_id": str},
    )
    p_pre = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "pre" / "positions.csv.gz",
        dtype={"wallet": str, "condition_id": str},
    )
    positions = pd.concat([p_pre, p_nonus], ignore_index=True)
    pos_elig = prepare_eligible_positions(positions, markets)

    saved: list[Path] = []
    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.25})

    # ------------------------------------------------------------------
    # Figure 1: Wallet skill-score timelines (top 6 pairs by pair_id)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(3, 2, figsize=(13, 10), sharex=False)
    axes = axes.flatten()
    for idx, pair_id in enumerate(range(1, 7)):
        ax = axes[idx]
        p_sub = sel[sel["pair_id"] == pair_id]
        h_w = p_sub.loc[p_sub["group"] == "high_roi_t", "wallet"].iloc[0]
        o_w = p_sub.loc[p_sub["group"] == "matched_ordinary", "wallet"].iloc[0]

        for w, label, color in [
            (h_w, f"High ROI_t ({_short(h_w)})", "#b2182b"),
            (o_w, f"Matched ({_short(o_w)})", "#2166ac"),
        ]:
            g = tl[(tl["wallet"] == w) & tl["roi_t_pct_pit"].notna()].sort_values("timestamp")
            if not g.empty:
                ax.step(_to_dt(g["timestamp"]), g["roi_t_pct_pit"] * 100.0, where="post",
                        label=label, color=color, linewidth=1.6)
            d_row = det[det["wallet"] == w].iloc[0]
            if np.isfinite(d_row["first_eligible_n3_ts"]):
                ax.axvline(_to_dt(d_row["first_eligible_n3_ts"]), color=color,
                           linestyle=":", alpha=0.6, linewidth=1.0)
            if w == h_w and np.isfinite(d_row["first_detect_roi_t_p90_ts"]):
                ax.scatter([_to_dt(d_row["first_detect_roi_t_p90_ts"])], [90.0],
                           color=color, zorder=5, s=35, marker="D")

        for pct, ls in [(80, "--"), (90, "-."), (95, ":")]:
            ax.axhline(pct, color="gray", linestyle=ls, linewidth=0.9, alpha=0.7)
        ax.set_ylim(-2, 104)
        ax.set_ylabel("PIT ROI_t Percentile (%)")
        ax.set_title(f"Pair {pair_id}: High ROI_t vs Matched Ordinary")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        ax.legend(loc="lower right", fontsize=7.5)

    fig.suptitle("Figure 1: Point-in-Time ROI_t Percentile Timelines (Illustrative 80/90/95% Thresholds)",
                 fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    p1 = fig_dir / "fig1_skill_score_timelines.png"
    fig.savefig(p1, dpi=160)
    plt.close(fig)
    saved.append(p1)

    # ------------------------------------------------------------------
    # Figure 2: Cumulative gross PnL timelines (top 6 pairs)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(3, 2, figsize=(13, 10), sharex=False)
    axes = axes.flatten()
    for idx, pair_id in enumerate(range(1, 7)):
        ax = axes[idx]
        p_sub = sel[sel["pair_id"] == pair_id]
        h_w = p_sub.loc[p_sub["group"] == "high_roi_t", "wallet"].iloc[0]
        o_w = p_sub.loc[p_sub["group"] == "matched_ordinary", "wallet"].iloc[0]

        for w, label, color in [
            (h_w, f"High ROI_t ({_short(h_w)})", "#b2182b"),
            (o_w, f"Matched ({_short(o_w)})", "#2166ac"),
        ]:
            pw = pos_elig[pos_elig["wallet"] == w].sort_values("outcome_available_ts")
            if not pw.empty:
                cum_pnl = pw["gross_pnl"].cumsum()
                ax.step(_to_dt(pw["outcome_available_ts"]), cum_pnl, where="post",
                        label=label, color=color, linewidth=1.6)
            d_row = det[det["wallet"] == w].iloc[0]
            if w == h_w and np.isfinite(d_row["first_detect_roi_t_p90_ts"]):
                ax.axvline(_to_dt(d_row["first_detect_roi_t_p90_ts"]), color=color,
                           linestyle="--", alpha=0.8, linewidth=1.1, label="High p90 detect")

        ax.axhline(0, color="black", linewidth=0.7, alpha=0.5)
        ax.set_ylabel("Cumulative Gross PnL (USDC)")
        ax.set_title(f"Pair {pair_id}: Realized Gross PnL by Outcome Availability")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        ax.legend(loc="best", fontsize=7.5)

    fig.suptitle("Figure 2: Cumulative Gross PnL Timelines (Observed Trade Histories Only)",
                 fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    p2 = fig_dir / "fig2_cumulative_gross_pnl.png"
    fig.savefig(p2, dpi=160)
    plt.close(fig)
    saved.append(p2)

    # ------------------------------------------------------------------
    # Figure 3: Historical resolved-market counts over time
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, grp, title, color in [
        (ax1, "high_roi_t", "High ROI_t Wallets (n=10)", "#b2182b"),
        (ax2, "matched_ordinary", "Matched Ordinary Wallets (n=10)", "#2166ac"),
    ]:
        sub_w = sel[sel["group"] == grp]["wallet"].tolist()
        for w in sub_w:
            g = tl[tl["wallet"] == w].sort_values("timestamp")
            ax.step(_to_dt(g["timestamp"]), g["n_markets_pit"], where="post",
                    alpha=0.75, linewidth=1.3, label=_short(w))
        ax.axhline(3, color="black", linestyle="--", linewidth=1.1, label="Rolling floor (n=3)")
        ax.axhline(5, color="gray", linestyle=":", linewidth=1.1, label="Fixed floor (n=5)")
        ax.set_title(title)
        ax.set_xlabel("Decision Timestamp (UTC)")
        ax.set_ylabel("Eligible Resolved Markets (n_markets_pit)")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        ax.legend(loc="upper left", fontsize=7, ncol=2)

    fig.suptitle("Figure 3: Historical Resolved-Market Counts Over Time", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    p3 = fig_dir / "fig3_historical_resolved_markets.png"
    fig.savefig(p3, dpi=160)
    plt.close(fig)
    saved.append(p3)

    # ------------------------------------------------------------------
    # Figure 4: Detailed position accumulation plots for selected episodes
    # ------------------------------------------------------------------
    ep_counts = (
        tl[tl["position_episode_id"].notna()]
        .groupby(["wallet", "condition_id", "position_episode_id", "group"])
        .agg(
            n_exec=("timestamp", "size"),
            span=("timestamp", lambda s: float(s.max() - s.min())),
        )
        .reset_index()
    )
    high_eps = ep_counts[(ep_counts["group"] == "high_roi_t") & (ep_counts["n_exec"] >= 4) & (ep_counts["span"] > 60)].sort_values("n_exec", ascending=False).head(2)
    ord_eps = ep_counts[(ep_counts["group"] == "matched_ordinary") & (ep_counts["n_exec"] >= 4) & (ep_counts["span"] > 60)].sort_values("n_exec", ascending=False).head(2)
    chosen_eps = pd.concat([high_eps, ord_eps], ignore_index=True)

    fig, axes = plt.subplots(2, 2, figsize=(13, 8.5))
    axes = axes.flatten()
    for idx, ep_row in chosen_eps.iterrows():
        ax = axes[idx]
        g = tl[
            (tl["wallet"] == ep_row["wallet"])
            & (tl["condition_id"] == ep_row["condition_id"])
            & (tl["position_episode_id"] == ep_row["position_episode_id"])
        ].sort_values(["timestamp", "execution_sequence"])
        dt = _to_dt(g["timestamp"])
        ax.step(dt, g["exposure_after"], where="post", color="#1b7837", linewidth=1.8, label="Exposure after (shares)")
        ax.axhline(0, color="black", linewidth=0.7, alpha=0.4)
        ax.set_ylabel("Signed Outcome-0 Exposure (shares)", color="#1b7837")
        ax.tick_params(axis="y", labelcolor="#1b7837")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
        plt.setp(ax.get_xticklabels(), rotation=20, ha="right", fontsize=7.5)

        ax_p = ax.twinx()
        ax_p.scatter(dt, g["p0"], color="#762a83", s=28, zorder=5, label="Observed tx price (p0)")
        ax_p.set_ylim(-0.05, 1.05)
        ax_p.set_ylabel("Observed Tx Price p0 (not bid-ask quote)", color="#762a83")
        ax_p.tick_params(axis="y", labelcolor="#762a83")
        ax_p.grid(False)

        q_short = str(g["question"].iloc[0])[:42]
        ax.set_title(f"{ep_row['group']} | {_short(ep_row['wallet'])}\n{q_short}...")

    fig.suptitle("Figure 4: Position Accumulation Episodes (Reconstructed Exposure & Observed Transaction Prices)",
                 fontsize=11.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    p4 = fig_dir / "fig4_position_accumulation_episodes.png"
    fig.savefig(p4, dpi=160)
    plt.close(fig)
    saved.append(p4)

    # ------------------------------------------------------------------
    # Figure 5: Summary of detection latency across selected wallets
    # ------------------------------------------------------------------
    h_det = det[det["group"] == "high_roi_t"].sort_values("pair_id")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    y = np.arange(len(h_det))
    labels = [f"P{r.pair_id}: {_short(r.wallet)}" for r in h_det.itertuples()]
    ax1.barh(y - 0.18, h_det["latency_days_to_elig_n3"], height=0.35, color="#4393c3", label="Days to n>=3 eligibility")
    ax1.barh(y + 0.18, h_det["latency_days_to_detect_p90"], height=0.35, color="#d6604d", label="Days to p90 ROI_t detection")
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels)
    ax1.invert_yaxis()
    ax1.set_xlabel("Days from First Observed Trade")
    ax1.set_title("Detection Latency (High ROI_t Wallets)")
    ax1.legend(loc="lower right", fontsize=8)

    cap_share = (h_det["capital_before_detect_p90"] / h_det["total_buy_capital"].replace(0, np.nan)).fillna(0.0) * 100.0
    ax2.barh(y, cap_share, color="#b2182b", alpha=0.85)
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 105)
    ax2.set_xlabel("Share of Total Gross BUY Capital Committed Before p90 Detection (%)")
    ax2.set_title("Pre-Detection Capital Commitment Share")

    fig.suptitle("Figure 5: Detection Latency and Pre-Detection Capital Commitment", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    p5 = fig_dir / "fig5_detection_latency_summary.png"
    fig.savefig(p5, dpi=160)
    plt.close(fig)
    saved.append(p5)

    return saved


if __name__ == "__main__":
    paths = make_figures()
    for p in paths:
        print("Saved:", p)
