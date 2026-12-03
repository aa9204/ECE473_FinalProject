"""Standalone reproducible game-theoretic analysis for Hide-or-Watch and endogenous K.

Implements:
1. Exact analytical solver for the 2x2 simultaneous Hide-or-Watch game.
2. Comparative statics and detector-design sweeps (d_1, d_K, uniform shifts, gap compression).
3. Endogenous identity-count extension K in {1, 2, 4} (illustrative detection schedule).
4. Presentation-ready figures and result tables under output/adversarial/game/.

Empirical motivation numbers are read from existing Non-US rolling detector outputs
where available (output/adversarial/detector_tradeoff/table_task2_policy_tradeoff.csv and
table_task1_latency_summary.csv) alongside the completed Non-US rolling coverage summary.
Economic payoff parameters (E, L, G, c, w, kappa) and K in {1, 2, 4} detection
probabilities are hypothetical modeling inputs, not empirically identified quantities.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "output" / "adversarial" / "game"
TRADEOFF_DIR = ROOT / "output" / "adversarial" / "detector_tradeoff"

# Presentation palette: clean white/pale-blue background, navy text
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


@dataclass(frozen=True)
class BaselineEquilibrium:
    regime: str
    h_star: float
    m_star: float
    u_trader: float
    u_observer: float
    br_gap_trader: float
    br_gap_observer: float


def trader_best_response_set(
    m: float, L: float, c: float, d1: float, dK: float, tol: float = 1e-12
) -> tuple[float, float]:
    """Return interval [h_min, h_max] of best-response Hide probabilities given m."""
    diff = m * L * (d1 - dK) - c
    if diff > tol:
        return (1.0, 1.0)
    if diff < -tol:
        return (0.0, 0.0)
    return (0.0, 1.0)


def observer_best_response_set(
    h: float, G: float, w: float, d1: float, dK: float, tol: float = 1e-12
) -> tuple[float, float]:
    """Return interval [m_min, m_max] of best-response Watch probabilities given h."""
    diff = G * (d1 - h * (d1 - dK)) - w
    if diff > tol:
        return (1.0, 1.0)
    if diff < -tol:
        return (0.0, 0.0)
    return (0.0, 1.0)


def baseline_payoffs(
    h: float, m: float, E: float, L: float, G: float, c: float, w: float, d1: float, dK: float
) -> tuple[float, float]:
    """Compute expected payoffs (U_T, U_O) for mixed strategies (h, m)."""
    u_t = (1.0 - h) * (E - m * L * d1) + h * (E - c - m * L * dK)
    u_o = m * (G * ((1.0 - h) * d1 + h * dK) - w)
    return float(u_t), float(u_o)


def verify_baseline_equilibrium(
    h: float, m: float, E: float, L: float, G: float, c: float, w: float, d1: float, dK: float
) -> tuple[float, float]:
    """Return (trader_regret, observer_regret) >= 0; 0 means exact Nash equilibrium."""
    u_t, u_o = baseline_payoffs(h, m, E, L, G, c, w, d1, dK)
    u_t_rev, _ = baseline_payoffs(0.0, m, E, L, G, c, w, d1, dK)
    u_t_hide, _ = baseline_payoffs(1.0, m, E, L, G, c, w, d1, dK)
    _, u_o_watch = baseline_payoffs(h, 1.0, E, L, G, c, w, d1, dK)
    _, u_o_ign = baseline_payoffs(h, 0.0, E, L, G, c, w, d1, dK)
    gap_t = max(0.0, max(u_t_rev, u_t_hide) - u_t)
    gap_o = max(0.0, max(u_o_watch, u_o_ign) - u_o)
    return float(gap_t), float(gap_o)


def solve_baseline_game(
    E: float,
    L: float,
    G: float,
    c: float,
    w: float,
    d1: float,
    dK: float,
    tol: float = 1e-12,
) -> BaselineEquilibrium:
    """Solve the 2x2 simultaneous Hide-or-Watch game analytically.

    Handles interior regions, pure-strategy regions, and boundary cases
    including d1 == dK, c == 0, and w == 0. On indifference boundaries where
    a continuum of equilibria exists, returns a canonical representative
    equilibrium and flags the boundary regime.
    """
    if L <= 0 or G <= 0:
        raise ValueError("L and G must be strictly positive.")
    if not (0.0 <= dK <= d1 <= 1.0):
        raise ValueError("Require 0 <= dK <= d1 <= 1.")
    if c < 0 or w < 0:
        raise ValueError("Costs c and w must be non-negative.")

    delta_d = d1 - dK
    w_norm = w / G
    c_norm = c / L

    # Boundary: d1 == dK (concealment is ineffective)
    if delta_d <= tol:
        if c > tol:
            h_star = 0.0
            if w_norm > d1 + tol:
                regime, m_star = "Reveal_Ignore", 0.0
            elif w_norm < d1 - tol:
                regime, m_star = "Reveal_Watch", 1.0
            else:
                regime, m_star = "Boundary_Reveal_Indiff_O", 0.0
        else:
            # c == 0 and d1 == dK: Trader always indifferent
            h_star = 0.0
            if w_norm > d1 + tol:
                regime, m_star = "Boundary_c0_Ignore", 0.0
            elif w_norm < d1 - tol:
                regime, m_star = "Boundary_c0_Watch", 1.0
            else:
                regime, m_star = "Boundary_c0_Indiff", 0.0
    elif c <= tol:
        # Boundary: c == 0, d1 > dK
        if w_norm < dK - tol:
            regime, h_star, m_star = "Hide_Watch", 1.0, 1.0
        elif w_norm > d1 + tol:
            regime, h_star, m_star = "Boundary_c0_Ignore", 1.0, 0.0
        else:
            # Semi-mixed continuum {(h, 0) : h >= h_thresh}
            h_thresh = float(np.clip((d1 - w_norm) / delta_d, 0.0, 1.0))
            regime, h_star, m_star = "Boundary_c0_SemiMixed", h_thresh, 0.0
    else:
        # Standard positive-cost case: c > 0, d1 > dK
        if w_norm > d1 + tol:
            regime, h_star, m_star = "Reveal_Ignore", 0.0, 0.0
        elif c_norm > delta_d + tol and w_norm < d1 - tol:
            regime, h_star, m_star = "Reveal_Watch", 0.0, 1.0
        elif c_norm < delta_d - tol and w_norm < dK - tol:
            regime, h_star, m_star = "Hide_Watch", 1.0, 1.0
        elif c_norm < delta_d - tol and dK + tol < w_norm < d1 - tol:
            regime = "Interior_MSNE"
            h_star = (d1 - w_norm) / delta_d
            m_star = c_norm / delta_d
        else:
            # Threshold boundary: pick canonical valid NE on the boundary
            if abs(w_norm - d1) <= tol:
                regime, h_star, m_star = "Boundary_w_eq_Gd1", 0.0, 0.0
            elif abs(w_norm - dK) <= tol:
                regime, h_star, m_star = "Boundary_w_eq_GdK", 1.0, 1.0
            else:
                # c_norm == delta_d and w_norm < d1
                regime, h_star, m_star = "Boundary_c_eq_Ldd", 0.0, 1.0

    u_t, u_o = baseline_payoffs(h_star, m_star, E, L, G, c, w, d1, dK)
    gap_t, gap_o = verify_baseline_equilibrium(h_star, m_star, E, L, G, c, w, d1, dK)
    return BaselineEquilibrium(
        regime=regime,
        h_star=float(h_star),
        m_star=float(m_star),
        u_trader=float(u_t),
        u_observer=float(u_o),
        br_gap_trader=float(gap_t),
        br_gap_observer=float(gap_o),
    )


def interior_msne_comparative_statics(
    L: float, G: float, c: float, w: float, d1: float, dK: float
) -> dict[str, float]:
    """Analytical partial derivatives in the interior MSNE region."""
    dd = d1 - dK
    if dd <= 0:
        raise ValueError("Require d1 > dK.")
    w_norm = w / G
    return {
        "h_star": (d1 - w_norm) / dd,
        "m_star": c / (L * dd),
        "dh_dc": 0.0,
        "dm_dc": 1.0 / (L * dd),
        "duT_dc": -d1 / dd,
        "dh_dL": 0.0,
        "dm_dL": -c / (L ** 2 * dd),
        "duT_dL": 0.0,
        "dh_dw": -1.0 / (G * dd),
        "dh_dG": w / (G ** 2 * dd),
        "dh_dd1": (w_norm - dK) / (dd ** 2),
        "dm_dd1": -c / (L * dd ** 2),
        "duT_dd1": (c * dK) / (dd ** 2),
        "dh_ddK": (d1 - w_norm) / (dd ** 2),
        "dm_ddK": c / (L * dd ** 2),
        "duT_ddK": -(c * d1) / (dd ** 2),
        "dh_ddelta_uniform": 1.0 / dd,
        "dm_ddelta_uniform": 0.0,
        "duT_ddelta_uniform": -c / dd,
    }


def solve_endogenous_k_best_response(
    m: float, E: float, L: float, kappa: float, d_by_k: dict[int, float]
) -> list[int]:
    """Return all K in d_by_k maximizing U_T(K, m) = E - kappa*(K-1) - m*L*d_K."""
    payoffs = {k: E - kappa * (k - 1) - m * L * d for k, d in d_by_k.items()}
    best_u = max(payoffs.values())
    return sorted(k for k, u in payoffs.items() if abs(u - best_u) <= 1e-12)


@dataclass(frozen=True)
class FiniteKEquilibrium:
    regime: str
    probs: dict[int, float]
    m_star: float
    expected_k: float
    u_trader: float
    u_observer: float
    br_gap_trader: float
    br_gap_observer: float


def verify_finite_k_equilibrium(
    probs: dict[int, float],
    m: float,
    E: float,
    L: float,
    G: float,
    kappa: float,
    w: float,
    d_by_k: dict[int, float],
) -> tuple[float, float]:
    """Compute (trader_regret, observer_regret) for finite-K simultaneous game."""
    ks = sorted(d_by_k.keys())
    u_k = {k: E - kappa * (k - 1) - m * L * d_by_k[k] for k in ks}
    u_t = sum(probs[k] * u_k[k] for k in ks)
    best_t = max(u_k.values())
    gap_t = max(0.0, best_t - u_t)

    exp_d = sum(probs[k] * d_by_k[k] for k in ks)
    u_o_watch = G * exp_d - w
    u_o = m * u_o_watch
    gap_o = max(0.0, max(u_o_watch, 0.0) - u_o)
    return float(gap_t), float(gap_o)


def solve_finite_k_game(
    E: float,
    L: float,
    G: float,
    kappa: float,
    w: float,
    d_by_k: dict[int, float] | None = None,
    tol: float = 1e-10,
) -> list[FiniteKEquilibrium]:
    """Solve all Nash equilibria of the finite-K simultaneous game (default K in {1,2,4}).

    Enumerates m = 0, m = 1, and interior m in (0, 1) where at least two K values
    tie as best responses for the Trader.
    """
    if d_by_k is None:
        # Illustrative diminishing-reduction schedule (not empirically estimated)
        d_by_k = {1: 0.80, 2: 0.45, 4: 0.20}
    ks = sorted(d_by_k.keys())
    candidates: list[FiniteKEquilibrium] = []

    def _add(regime: str, probs: dict[int, float], m_val: float) -> None:
        gt, go = verify_finite_k_equilibrium(probs, m_val, E, L, G, kappa, w, d_by_k)
        if gt <= 1e-9 and go <= 1e-9:
            u_t = sum(probs[k] * (E - kappa * (k - 1) - m_val * L * d_by_k[k]) for k in ks)
            exp_d = sum(probs[k] * d_by_k[k] for k in ks)
            u_o = m_val * (G * exp_d - w)
            exp_k = sum(probs[k] * k for k in ks)
            candidates.append(
                FiniteKEquilibrium(
                    regime=regime,
                    probs=probs,
                    m_star=float(m_val),
                    expected_k=float(exp_k),
                    u_trader=float(u_t),
                    u_observer=float(u_o),
                    br_gap_trader=gt,
                    br_gap_observer=go,
                )
            )

    # 1. Pure m = 0 (Ignore)
    br0 = solve_endogenous_k_best_response(0.0, E, L, kappa, d_by_k)
    for k in br0:
        probs = {kk: (1.0 if kk == k else 0.0) for kk in ks}
        _add(f"Pure_K{k}_Ignore", probs, 0.0)

    # 2. Pure m = 1 (Watch)
    br1 = solve_endogenous_k_best_response(1.0, E, L, kappa, d_by_k)
    for k in br1:
        probs = {kk: (1.0 if kk == k else 0.0) for kk in ks}
        _add(f"Pure_K{k}_Watch", probs, 1.0)

    # 3. Pairwise trader indifference points m_ij in (0, 1)
    for i_idx in range(len(ks)):
        for j_idx in range(i_idx + 1, len(ks)):
            ki, kj = ks[i_idx], ks[j_idx]
            dd = d_by_k[ki] - d_by_k[kj]
            if abs(dd) <= tol:
                continue
            m_ij = (kappa * (kj - ki)) / (L * dd)
            if tol < m_ij < 1.0 - tol:
                br_m = solve_endogenous_k_best_response(m_ij, E, L, kappa, d_by_k)
                if ki in br_m and kj in br_m:
                    w_norm = w / G
                    # p * d_ki + (1 - p) * d_kj = w / G
                    p_i = (w_norm - d_by_k[kj]) / (d_by_k[ki] - d_by_k[kj])
                    if -tol <= p_i <= 1.0 + tol:
                        p_i = float(np.clip(p_i, 0.0, 1.0))
                        probs = {kk: 0.0 for kk in ks}
                        probs[ki] = p_i
                        probs[kj] = 1.0 - p_i
                        _add(f"Mixed_K{ki}_K{kj}", probs, m_ij)

    # Deduplicate by rounded (probs, m_star)
    unique: list[FiniteKEquilibrium] = []
    seen: set[tuple] = set()
    for eq in candidates:
        key = (tuple(round(eq.probs[k], 7) for k in ks), round(eq.m_star, 7))
        if key not in seen:
            seen.add(key)
            unique.append(eq)
    return unique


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


def generate_figures_and_tables(out_dir: Path | None = None) -> dict[str, Path]:
    """Generate the 4 presentation-ready figures and supporting CSV tables."""
    out = out_dir or DEFAULT_OUT_DIR
    fig_dir = out / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    outputs: dict[str, Path] = {}

    # ------------------------------------------------------------------
    # Table 1 & Figure 1: Empirical Coverage (Non-US Rolling Detector)
    # ------------------------------------------------------------------
    cov_rows = [
        {"metric": "Observed Wallets\n(Ever Eligible, k=3)", "share_pct": 4.40, "group": "Wallets", "source": "Empirical (table_task2)"},
        {"metric": "Executions\n(Ever Eligible, k=3)", "share_pct": 63.86, "group": "Ever-Eligible Activity", "source": "Empirical (rolling summary)"},
        {"metric": "Gross BUY Capital\n(Ever Eligible, k=3)", "share_pct": 57.96, "group": "Ever-Eligible Activity", "source": "Empirical (rolling summary)"},
        {"metric": "Executions\n(Point-in-Time, k=3)", "share_pct": 44.44, "group": "Point-in-Time Activity", "source": "Empirical (table_task2)"},
        {"metric": "Gross BUY Capital\n(Point-in-Time, k=3)", "share_pct": 40.74, "group": "Point-in-Time Activity", "source": "Empirical (rolling summary)"},
    ]
    cov_df = pd.DataFrame(cov_rows)
    cov_csv = out / "table_empirical_coverage_k3.csv"
    cov_df.to_csv(cov_csv, index=False)
    outputs["table_empirical_coverage"] = cov_csv

    # Load trade-off table for Panel B
    tradeoff_csv = TRADEOFF_DIR / "table_task2_policy_tradeoff.csv"
    t2 = pd.read_csv(tradeoff_csv)
    t2_roi = t2[(t2["sample_scope"] == "full_policy_sample") & (t2["estimator"] == "roi_t")].sort_values("min_markets")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8), facecolor=PALE_BG)
    fig.subplots_adjust(wspace=0.28, top=0.82, bottom=0.18, left=0.07, right=0.97)

    # Panel A: k = 3 Coverage Gap
    _style_ax(ax1, WHITE)
    labels = ["Wallets\n(Ever Elig.)", "Executions\n(Ever Elig.)", "BUY Capital\n(Ever Elig.)", "Executions\n(Point-in-Time)", "BUY Capital\n(Point-in-Time)"]
    vals = [4.40, 63.86, 57.96, 44.44, 40.74]
    colors = [SLATE, BLUE, BLUE, TEAL, TEAL]
    bars = ax1.bar(range(len(labels)), vals, color=colors, width=0.62, edgecolor=NAVY, linewidth=0.6)
    ax1.set_xticks(range(len(labels)))
    ax1.set_xticklabels(labels, fontsize=9)
    ax1.set_ylim(0, 78)
    ax1.set_ylabel("Share of Non-US Cohort (%)", fontsize=10.5, fontweight="bold")
    ax1.set_title("A. Cohort Coverage at k = 3 (53,136 Wallets)", fontsize=11.5, fontweight="bold", pad=10)
    ax1.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.set_axisbelow(True)
    for bar, v in zip(bars, vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=NAVY)

    # Panel B: Minimum-history k sweep (ROI_t)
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
    l2 = ax2_r.plot(ks, lat_days, marker="s", linestyle="--", color=AMBER, linewidth=2.2, markersize=6.5, label="Median Days to p90")
    ax2_r.set_ylabel("Median Days to p90 Detection", fontsize=10.5, fontweight="bold", color=AMBER)
    ax2_r.tick_params(axis="y", colors=AMBER, labelsize=10)
    ax2_r.set_ylim(25, 80)
    ax2.set_title("B. Coverage vs. Latency Across Minimum History k", fontsize=11.5, fontweight="bold", pad=10)
    lines = l1 + l2
    ax2.legend(lines, [l.get_label() for l in lines], loc="center right", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    fig.suptitle("EMPIRICAL: Few Wallets Are Eligible, Yet Eligible Wallets Drive Most Volume — With Long Detection Latency", fontsize=13, fontweight="bold", color=NAVY, y=0.95)
    fig.text(0.5, 0.02, "Source: Completed Non-US rolling detector (53,136 wallets; 197 Non-US + 22 Pre markets). Latency shown for ROI_t p90.", ha="center", fontsize=8.5, color=SLATE)
    fig1_path = fig_dir / "fig1_empirical_economic_coverage.png"
    fig.savefig(fig1_path, dpi=220)
    plt.close(fig)
    outputs["fig1_empirical_economic_coverage"] = fig1_path

    # ------------------------------------------------------------------
    # Table 2 & Figure 2: Baseline Equilibrium Regions
    # ------------------------------------------------------------------
    d1_base, dK_base = 0.75, 0.25
    dd_base = d1_base - dK_base

    fig, ax = plt.subplots(figsize=(8.2, 5.8), facecolor=PALE_BG)
    fig.subplots_adjust(top=0.84, bottom=0.14, left=0.12, right=0.95)
    _style_ax(ax, WHITE)

    c_max, w_max = 0.85, 1.00
    # Shade regions
    ax.add_patch(mpatches.Rectangle((0, d1_base), c_max, w_max - d1_base, facecolor=LIGHT_BLUE, alpha=0.75))
    ax.add_patch(mpatches.Rectangle((dd_base, 0), c_max - dd_base, d1_base, facecolor=LIGHT_TEAL, alpha=0.75))
    ax.add_patch(mpatches.Rectangle((0, 0), dd_base, dK_base, facecolor=LIGHT_CORAL, alpha=0.75))
    ax.add_patch(mpatches.Rectangle((0, dK_base), dd_base, dd_base, facecolor=LIGHT_AMBER, alpha=0.85))

    # Boundary lines
    ax.axhline(d1_base, color=NAVY, linewidth=1.8, linestyle="-")
    ax.plot([0, dd_base], [dK_base, dK_base], color=NAVY, linewidth=1.8, linestyle="-")
    ax.plot([dd_base, dd_base], [0, d1_base], color=NAVY, linewidth=1.8, linestyle="-")

    # Contours of h* inside MSNE
    w_grid = np.linspace(dK_base + 0.02, d1_base - 0.02, 5)
    for h_val in [0.25, 0.50, 0.75]:
        w_line = d1_base - h_val * dd_base
        ax.plot([0, dd_base], [w_line, w_line], color=AMBER, linewidth=1.0, linestyle=":")
        ax.text(dd_base - 0.015, w_line + 0.012, f"h* = {h_val:.2f}", ha="right", va="bottom", fontsize=8.5, color=NAVY, fontweight="bold")

    ax.text(0.425, 0.875, "(Reveal, Ignore)\nh* = 0,  m* = 0\nU_T = E,  U_O = 0", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.text(0.675, 0.375, "(Reveal, Watch)\nh* = 0,  m* = 1\nU_T = E - L d_1", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.text(0.25, 0.125, "(Hide, Watch)\nh* = 1,  m* = 1\nU_T = E - c - L d_K", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.text(0.20, 0.50, "Interior MSNE\nh* = (d_1 - w/G) / (d_1 - d_K)\nm* = (c/L) / (d_1 - d_K)", ha="center", va="center", fontsize=10, fontweight="bold", color=NAVY, bbox=dict(boxstyle="round,pad=0.35", facecolor=WHITE, edgecolor=AMBER, alpha=0.9))

    ax.set_xlim(0, c_max)
    ax.set_ylim(0, w_max)
    ax.set_xlabel("Normalized Concealment Cost (c / L)", fontsize=11, fontweight="bold")
    ax.set_ylabel("Normalized Monitoring Cost (w / G)", fontsize=11, fontweight="bold")
    ax.text(dd_base, -0.055, "d_1 - d_K", ha="center", va="top", fontsize=9.5, fontweight="bold", color=NAVY, transform=ax.get_xaxis_transform())
    ax.text(-0.02, d1_base, "d_1", ha="right", va="center", fontsize=9.5, fontweight="bold", color=NAVY, transform=ax.get_yaxis_transform())
    ax.text(-0.02, dK_base, "d_K", ha="right", va="center", fontsize=9.5, fontweight="bold", color=NAVY, transform=ax.get_yaxis_transform())

    fig.suptitle("THEORETICAL: Baseline Hide-or-Watch Equilibrium Regions (d_1 = 0.75, d_K = 0.25)", fontsize=12.5, fontweight="bold", color=NAVY, y=0.94)
    fig.text(0.5, 0.02, "Model regions over hypothetical normalized costs c/L and w/G. Interior MSNE exists iff 0 < c/L < d_1 - d_K and d_K < w/G < d_1.", ha="center", fontsize=8.5, color=SLATE)
    fig2_path = fig_dir / "fig2_theoretical_equilibrium_regions.png"
    fig.savefig(fig2_path, dpi=220)
    plt.close(fig)
    outputs["fig2_theoretical_equilibrium_regions"] = fig2_path

    # ------------------------------------------------------------------
    # Table 3 & Figure 3: Detector Design and Concealment
    # ------------------------------------------------------------------
    E_val, L_val, G_val = 1.0, 1.0, 1.0
    c_val, w_val = 0.20, 0.50

    sweep_rows = []
    # Sweep A: vary d1 holding dK = 0.25
    d1_grid = np.linspace(0.26, 0.95, 140)
    for d1 in d1_grid:
        eq = solve_baseline_game(E_val, L_val, G_val, c_val, w_val, float(d1), 0.25)
        sweep_rows.append({"experiment": "vary_d1_fixed_dK_0.25", "d1": float(d1), "dK": 0.25, "regime": eq.regime, "h_star": eq.h_star, "m_star": eq.m_star, "u_trader": eq.u_trader})

    # Sweep B: vary dK holding d1 = 0.75
    dK_grid = np.linspace(0.0, 0.74, 149)
    for dK in dK_grid:
        eq = solve_baseline_game(E_val, L_val, G_val, c_val, w_val, 0.75, float(dK))
        sweep_rows.append({"experiment": "vary_dK_fixed_d1_0.75", "d1": 0.75, "dK": float(dK), "regime": eq.regime, "h_star": eq.h_star, "m_star": eq.m_star, "u_trader": eq.u_trader})

    # Sweep C: uniform shift (d1 + delta, dK + delta) from (0.45, 0.15)
    delta_grid = np.linspace(0.0, 0.45, 91)
    for delta in delta_grid:
        eq = solve_baseline_game(E_val, L_val, G_val, c_val, w_val, 0.45 + float(delta), 0.15 + float(delta))
        sweep_rows.append({"experiment": "uniform_shift_delta", "d1": 0.45 + float(delta), "dK": 0.15 + float(delta), "regime": eq.regime, "h_star": eq.h_star, "m_star": eq.m_star, "u_trader": eq.u_trader})

    sweep_df = pd.DataFrame(sweep_rows)
    sweep_csv = out / "table_detector_design_sweeps.csv"
    sweep_df.to_csv(sweep_csv, index=False)
    outputs["table_detector_design_sweeps"] = sweep_csv

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8), facecolor=PALE_BG)
    fig.subplots_adjust(wspace=0.25, top=0.81, bottom=0.16, left=0.07, right=0.97)

    # Panel A: Varying d1 (fixed dK = 0.25)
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
    ax1.set_title("A. Improving d_1 Alone (d_K = 0.25) Increases Concealment", fontsize=11, fontweight="bold", pad=10)
    ax1.grid(color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.legend(loc="lower right", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    # Panel B: Varying dK (fixed d1 = 0.75)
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
    ax2.set_title("B. Improving d_K Alone (d_1 = 0.75) Raises h* Until Threshold", fontsize=11, fontweight="bold", pad=10)
    ax2.grid(color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax2.legend(loc="upper left", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    fig.suptitle("THEORETICAL: Better Detection Can Unintentionally Increase Equilibrium Concealment (c/L = 0.20, w/G = 0.50)", fontsize=12.5, fontweight="bold", color=NAVY, y=0.95)
    fig.text(0.5, 0.02, "Comparative statics of the baseline Hide-or-Watch model under hypothetical parameters c/L = 0.20, w/G = 0.50.", ha="center", fontsize=8.5, color=SLATE)
    fig3_path = fig_dir / "fig3_theoretical_detector_design.png"
    fig.savefig(fig3_path, dpi=220)
    plt.close(fig)
    outputs["fig3_theoretical_detector_design"] = fig3_path

    # ------------------------------------------------------------------
    # Table 4 & Figure 4: Endogenous Identity Choice K in {1, 2, 4}
    # ------------------------------------------------------------------
    d_sched = {1: 0.80, 2: 0.45, 4: 0.20}
    kappa_grid = np.linspace(0.02, 0.40, 39)
    w_grid_k = np.linspace(0.05, 0.90, 35)
    eq_rows = []
    exp_k_mat = np.zeros((len(w_grid_k), len(kappa_grid)))
    for i, w_v in enumerate(w_grid_k):
        for j, k_v in enumerate(kappa_grid):
            eqs = solve_finite_k_game(1.0, 1.0, 1.0, float(k_v), float(w_v), d_sched)
            # Pick primary equilibrium (unique in generic parameter space)
            eq0 = eqs[0]
            exp_k_mat[i, j] = eq0.expected_k
            eq_rows.append({
                "kappa_over_L": float(k_v),
                "w_over_G": float(w_v),
                "n_equilibria": len(eqs),
                "regime": eq0.regime,
                "expected_K": eq0.expected_k,
                "m_star": eq0.m_star,
                "p_K1": eq0.probs[1],
                "p_K2": eq0.probs[2],
                "p_K4": eq0.probs[4],
                "br_gap_trader": eq0.br_gap_trader,
                "br_gap_observer": eq0.br_gap_observer,
            })

    k_df = pd.DataFrame(eq_rows)
    k_csv = out / "table_endogenous_k_equilibria.csv"
    k_df.to_csv(k_csv, index=False)
    outputs["table_endogenous_k_equilibria"] = k_csv

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8), facecolor=PALE_BG)
    fig.subplots_adjust(wspace=0.26, top=0.81, bottom=0.16, left=0.07, right=0.95)

    # Panel A: Trader Best-Response K*(m)
    _style_ax(ax1, WHITE)
    m_vals = np.linspace(0.0, 1.0, 201)
    for k_ratio, col, ls in [(0.08, CORAL, "-"), (0.15, AMBER, "--"), (0.25, BLUE, "-.")]:
        k_stars = [max(solve_endogenous_k_best_response(float(m), 1.0, 1.0, k_ratio, d_sched)) for m in m_vals]
        ax1.step(m_vals, k_stars, where="post", color=col, linestyle=ls, linewidth=2.3, label=f"kappa/L = {k_ratio:.2f}")
    ax1.set_yticks([1, 2, 4])
    ax1.set_ylim(0.7, 4.4)
    ax1.set_xlim(0.0, 1.0)
    ax1.set_xlabel("Observer Monitoring Probability (m)", fontsize=10.5, fontweight="bold")
    ax1.set_ylabel("Optimal Identity Count K*(m)", fontsize=10.5, fontweight="bold")
    ax1.set_title("A. Best-Response K*(m) Under Diminishing Detection Drops", fontsize=11, fontweight="bold", pad=10)
    ax1.grid(color=GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.legend(loc="upper left", frameon=True, facecolor=WHITE, edgecolor=GRID_COLOR, fontsize=9)

    # Panel B: Equilibrium E[K*] Heatmap over (kappa/L, w/G)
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
    ax2.set_title("B. Equilibrium E[K*] Across Cost Parameters", fontsize=11, fontweight="bold", pad=10)

    fig.suptitle("THEORETICAL EXTENSION: Endogenous Identity Count K in {1, 2, 4} (Illustrative d = (0.80, 0.45, 0.20))", fontsize=12.5, fontweight="bold", color=NAVY, y=0.95)
    fig.text(0.5, 0.02, "Illustrative detection probabilities (0.80, 0.45, 0.20) are modeling assumptions, not empirical or synthetic estimates.", ha="center", fontsize=8.5, color=SLATE)
    fig4_path = fig_dir / "fig4_theoretical_optimal_k.png"
    fig.savefig(fig4_path, dpi=220)
    plt.close(fig)
    outputs["fig4_theoretical_optimal_k"] = fig4_path

    return outputs


def main() -> None:
    outputs = generate_figures_and_tables()
    for name, path in outputs.items():
        print(f"{name}: {path}")


if __name__ == "__main__":
    main()
