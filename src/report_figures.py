"""Final-report figures, numbered as in the report (plotting only; no new analysis).

Every value plotted is read from a committed results table; nothing is re-estimated.

    fig1_statistical_observability     <- phase1e/table_1e_stage1_persistence.csv,
                                          stage2/v2/table_persistence_v2.csv,
                                          report_extensions/phase1/table_divergence_baseline.csv
    fig2_prospective_coverage_latency  <- adversarial/game/table_empirical_coverage_k3.csv,
                                          adversarial/detector_tradeoff/table_task{1_latency_summary,2_policy_tradeoff}.csv
    fig3_adaptive_monitoring           <- copy of report_extensions/figures/fig1_adaptive_detection
    fig4_original_game                 <- closed form of the 2x2 game (hypothetical parameters, as in
                                          docs/ADVERSARIAL_GAME_MODEL.md) + adversarial/game/table_detector_design_sweeps.csv
    fig5_extended_game                 <- copy of report_extensions/figures/fig2_extended_game
    fig6_behavioral_linkage            <- copy of report_extensions/figures/fig3_linkage
    fig7_multimodal_linkage            <- copy of report_extensions/figures/fig4_a2_multimodal_linkage

Run after src/ext_figures.py and src/ext_a2_figure.py:  python src/report_figures.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FIG = OUT / "figures" / "report"

BLUE, ORANGE, REF = "#257de0", "#f47230", "#999999"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 8.5, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "savefig.dpi": 200,
})


def _save(fig, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight", metadata={"CreationDate": None} if ext == "pdf" else None)
    plt.close(fig)


def _title(ax, text: str) -> None:
    ax.set_title(text, loc="left", fontsize=9, color=INK)


def fig1() -> None:
    p1e = pd.read_csv(OUT / "phase1e" / "table_1e_stage1_persistence.csv").set_index(["sample", "specification"])
    s2 = pd.read_csv(OUT / "stage2" / "v2" / "table_persistence_v2.csv")
    div = pd.read_csv(OUT / "report_extensions" / "phase1" / "table_divergence_baseline.csv").set_index(["sample", "statistic"])

    rows = []
    for label, key in [("Non-US, fixed split", ("Non-US", "fixed_resolution_split_gross")),
                       ("Non-US, rolling", ("Non-US", "rolling_point_in_time_gross")),
                       ("US, fixed split", ("US", "fixed_resolution_split_gross"))]:
        r = p1e.loc[key]
        rows.append((f"Economic: {label}\n(n = {int(r.wallets)} wallets)", r.rho, r.rho_ci_low, r.rho_ci_high, BLUE))
    d = s2[(s2["sample"] == "US") & (s2.horizon_h == 24) & (s2.dimension == "D -> Future D")].iloc[0]
    rows.append((f"Directional: US, 24h markout\n(n = {int(d.wallets)} wallets)", d.rho, d.ci_low, d.ci_high, ORANGE))

    fig, (a, b) = plt.subplots(1, 2, figsize=(11.5, 4.0), gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.45})
    y = np.arange(len(rows))[::-1]
    for yi, (lab, rho, lo, hi, c) in zip(y, rows):
        a.plot([lo, hi], [yi, yi], color=c, lw=2, solid_capstyle="round")
        a.plot(rho, yi, "o", ms=8, color=c, mec="white", mew=1.5)
        a.text(hi + 0.03, yi, f"ρ = {rho:+.3f}", va="center", fontsize=8.5, color=INK)
    a.axvline(0, color=INK2, lw=0.8)
    a.set_yticks(y, [r[0] for r in rows]); a.set_xlim(-0.35, 0.75)
    a.set_xlabel("Spearman ρ, training-period score vs future performance (95% event-block CI)")
    a.grid(axis="y", visible=False)
    _title(a, "(a) Persistence of measured skill")

    xs = np.arange(2); w = 0.36
    for i, (key, lab, c) in enumerate([("pos_D", "Positive directional score", ORANGE),
                                       ("nonpos_D", "Non-positive directional score", BLUE)]):
        for j, smp in enumerate(["US", "Non-US"]):
            r = div.loc[(smp, f"neg_share_{key}__mean_roi")]
            n = int(div.loc[(smp, f"n_{key}"), "estimate"])
            x = xs[j] + (i - 0.5) * w
            a_ = b.bar(x, 100 * r.estimate, w * 0.94, color=c, label=lab if j == 0 else None)
            b.errorbar(x, 100 * r.estimate, yerr=[[100 * (r.estimate - r.event_block_ci_low)], [100 * (r.event_block_ci_high - r.estimate)]],
                       color=INK, lw=1, capsize=3)
            b.text(x, 100 * r.event_block_ci_high + 2, f"{100 * r.estimate:.1f}%\n(n = {n})", ha="center", va="bottom", fontsize=8, color=INK)
    b.set_xticks(xs, [f"US ({int(div.loc[('US', 'n_all'), 'n_events'])} events)", f"Non-US ({int(div.loc[('Non-US', 'n_all'), 'n_events'])} events)"])
    b.set_ylim(0, 112); b.set_ylabel("Wallets with negative mean ROI (%)")
    b.legend(loc="upper left", ncol=1, fontsize=8)
    b.grid(axis="x", visible=False)
    _title(b, "(b) Directional skill without profit (same evaluation period)")
    fig.text(0.01, -0.05, "Gross ROI; (b) is a contemporaneous association, not a prediction. Error bars in (b): 95% event-block bootstrap CIs. "
             "Sources: phase1e/table_1e_stage1_persistence.csv, stage2/v2/table_persistence_v2.csv, report_extensions/phase1/table_divergence_baseline.csv.",
             fontsize=7, color=INK2)
    _save(fig, "fig1_statistical_observability")


def fig2() -> None:
    cov = pd.read_csv(OUT / "adversarial" / "game" / "table_empirical_coverage_k3.csv")
    t1 = pd.read_csv(OUT / "adversarial" / "detector_tradeoff" / "table_task1_latency_summary.csv").set_index("status")
    t2 = pd.read_csv(OUT / "adversarial" / "detector_tradeoff" / "table_task2_policy_tradeoff.csv")
    t2 = t2[(t2.sample_scope == "full_policy_sample") & (t2.estimator == "roi_t")].sort_values("min_markets")

    fig, (a, b, c) = plt.subplots(1, 3, figsize=(13.5, 4.0), gridspec_kw={"wspace": 0.42, "width_ratios": [1.25, 1, 1]})
    labels = ["Wallets\n(ever\neligible)", "Executions\n(ever\neligible)", "BUY capital\n(ever\neligible)",
              "Executions\n(point-in-\ntime)", "BUY capital\n(point-in-\ntime)"]
    assert [m.split("\\n")[0].split("\n")[0] for m in cov.metric] == ["Observed Wallets", "Executions", "Gross BUY Capital", "Executions", "Gross BUY Capital"]
    a.bar(range(len(cov)), cov.share_pct, 0.62, color=BLUE)
    for i, v in enumerate(cov.share_pct):
        a.text(i, v + 1.5, f"{v:.1f}%", ha="center", fontsize=8.5, color=INK)
    a.set_xticks(range(len(cov)), labels, fontsize=7.2); a.set_ylim(0, 75); a.set_ylabel("Share of Non-US cohort (%)")
    a.grid(axis="x", visible=False)
    _title(a, "(a) Coverage at k = 3 resolved markets\n(53,136 wallets)")

    det, und = t1.loc["detected_p90"], t1.loc["eligible_never_detected"]
    xs = np.arange(2); w = 0.36
    for i, (r, lab, col) in enumerate([(det, f"Detected at p90 (n = {int(det.wallets)})", BLUE),
                                       (und, f"Eligible, never detected (n = {int(und.wallets)})", ORANGE)]):
        vals = [100 * r.median_frac_execs_before_elig, 100 * r.median_frac_cap_before_elig]
        b.bar(xs + (i - 0.5) * w, vals, w * 0.94, color=col, label=lab)
        for x, v in zip(xs + (i - 0.5) * w, vals):
            b.text(x, v + 1.5, f"{v:.1f}%", ha="center", fontsize=8.5, color=INK)
    b.set_xticks(xs, ["Executions", "BUY capital"]); b.set_ylim(0, 85); b.set_ylabel("Median share before eligibility (%)")
    b.legend(loc="upper left", fontsize=7.8); b.grid(axis="x", visible=False)
    _title(b, "(b) Activity before a wallet can be scored")

    xk = np.arange(len(t2))      # evenly spaced k categories
    c.plot(xk, t2.median_days_to_p90_detect, "-o", color=BLUE, lw=2, ms=7, mec="white", mew=1.2,
           label="Median days to p90 detection (detected wallets)")
    for x, (_, r) in zip(xk, t2.iterrows()):
        c.text(x - 0.08, r.median_days_to_p90_detect + 2, f"{r.median_days_to_p90_detect:.1f} d", ha="right", va="bottom", fontsize=7.5, color=INK)
    c.plot(1, det.median_days_to_elig, "D", color=ORANGE, ms=7, mec="white", mew=1.2,
           label="Median days to eligibility, detected wallets (k = 3)")
    c.text(1.12, det.median_days_to_elig - 3.5, f"{det.median_days_to_elig:.1f} d", fontsize=7.5, color=INK, va="center")
    c.set_xlim(-0.75, len(t2) - 0.6); c.set_xticks(xk, [f"{int(r.min_markets)}\n({100 * r.exec_coverage:.0f}%)" for _, r in t2.iterrows()]); c.set_ylim(25, 95); c.set_xlabel("Minimum resolved markets k (point-in-time execution coverage)"); c.set_ylabel("Days from first observed trade")
    c.legend(loc="upper left", fontsize=7.5)
    _title(c, "(c) Latency rises with the history requirement\n(ROI-t detector)")
    fig.text(0.01, -0.12, "Non-US rolling detector (197 Non-US + 22 Pre markets). Latency is conditional on eventual p90 detection; p90 is a rank cutoff, "
             "not a calibrated false-positive rate.\nSources: adversarial/game/table_empirical_coverage_k3.csv, "
             "adversarial/detector_tradeoff/table_task1_latency_summary.csv, table_task2_policy_tradeoff.csv.", fontsize=7, color=INK2)
    _save(fig, "fig2_prospective_coverage_latency")


def fig4() -> None:
    d1, dK = 0.75, 0.25            # hypothetical baseline, docs/ADVERSARIAL_GAME_MODEL.md
    sw = pd.read_csv(OUT / "adversarial" / "game" / "table_detector_design_sweeps.csv")
    sw = sw[sw.experiment == "vary_dK_fixed_d1_0.75"].sort_values("dK")

    fig, (a, b) = plt.subplots(1, 2, figsize=(11.5, 4.3), gridspec_kw={"wspace": 0.32})
    xmax = 0.85
    tint = {"ri": "#e8f1fc", "msne": "#fdf0e8", "hw": "#f3f3f3", "rw": "#eaf7f3"}
    a.add_patch(plt.Rectangle((0, d1), xmax, 1 - d1, color=tint["ri"], lw=0))
    a.add_patch(plt.Rectangle((0, dK), d1 - dK, d1 - dK, color=tint["msne"], lw=0))
    a.add_patch(plt.Rectangle((0, 0), d1 - dK, dK, color=tint["hw"], lw=0))
    a.add_patch(plt.Rectangle((d1 - dK, 0), xmax - (d1 - dK), d1, color=tint["rw"], lw=0))
    for yv in (dK, d1):
        a.plot([0, xmax if yv == d1 else d1 - dK], [yv, yv], color=INK, lw=1.2)
    a.plot([d1 - dK, d1 - dK], [0, d1], color=INK, lw=1.2)
    for h in (0.25, 0.5, 0.75):
        wg = d1 - h * (d1 - dK)
        a.plot([0, d1 - dK], [wg, wg], ":", color=ORANGE, lw=1)
        a.text(d1 - dK - 0.01, wg + 0.012, f"h* = {h:.2f}", ha="right", fontsize=7.5, color=INK)
    kw = dict(ha="center", va="center", fontsize=8.5, color=INK)
    a.text(xmax / 2, (1 + d1) / 2, "(Reveal, Ignore)\nh* = 0, m* = 0", **kw)
    a.text(0.2, 0.56, "Interior mixed equilibrium\nh* = (d₁ − w/G)/(d₁ − d_K)\nm* = (c/L)/(d₁ − d_K)", ha="center", va="center", fontsize=7.8,
           color=INK, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=ORANGE, lw=0.8))
    a.text((d1 - dK) / 2, dK / 2, "(Hide, Watch)\nh* = 1, m* = 1", **kw)
    a.text((d1 - dK + xmax) / 2, d1 / 2, "(Reveal, Watch)\nh* = 0, m* = 1", **kw)
    a.set_xlim(0, xmax); a.set_ylim(0, 1); a.grid(False)
    a.set_xticks([0, 0.25, 0.5, 0.75], ["0", "0.25", "0.50\n= d₁ − d_K", "0.75"])
    a.set_yticks([0, 0.25, 0.5, 0.75, 1], ["0", "0.25 = d_K", "0.50", "0.75 = d₁", "1"])
    a.set_xlabel("Normalized concealment cost c/L"); a.set_ylabel("Normalized monitoring cost w/G")
    _title(a, f"(a) Equilibrium regions (d₁ = {d1}, d_K = {dK})")

    b.plot(sw.dK, sw.h_star, color=ORANGE, lw=2, label="Trader hide probability h*")
    b.plot(sw.dK, sw.m_star, color=BLUE, lw=2, label="Observer watch probability m*")
    msne = sw[sw.regime == "Interior_MSNE"]
    b.axvspan(msne.dK.min(), msne.dK.max(), color=tint["msne"], lw=0)
    b.text((msne.dK.min() + msne.dK.max()) / 2, 1.08, "interior mixed equilibrium", ha="center", fontsize=7.8, color=INK2)
    b.text(0.62, 1.08, "pure equilibria", ha="center", fontsize=7.8, color=INK2)
    b.set_xlim(0, 0.75); b.set_ylim(0, 1.15); b.set_xlabel("Detection probability against a fragmented trader, d_K")
    b.set_ylabel("Equilibrium probability"); b.legend(loc="upper left", bbox_to_anchor=(0.0, 0.93), fontsize=8)
    _title(b, f"(b) Better detection of fragmented traders raises concealment\n(d₁ = 0.75, c/L = 0.20, w/G = 0.50)")
    fig.text(0.01, -0.04, "Theoretical model with hypothetical parameters; it does not describe observed Polymarket behavior. "
             "Region boundaries admit multiple equilibria. Source for (b): adversarial/game/table_detector_design_sweeps.csv.",
             fontsize=7, color=INK2)
    _save(fig, "fig4_original_game")


COPIES = {
    "fig3_adaptive_monitoring": "fig1_adaptive_detection",
    "fig5_extended_game": "fig2_extended_game",
    "fig6_behavioral_linkage": "fig3_linkage",
    "fig7_multimodal_linkage": "fig4_a2_multimodal_linkage",
}


def copies() -> None:
    src = OUT / "report_extensions" / "figures"
    FIG.mkdir(parents=True, exist_ok=True)
    for dst, s in COPIES.items():
        for ext in ("png", "pdf"):
            shutil.copyfile(src / f"{s}.{ext}", FIG / f"{dst}.{ext}")


if __name__ == "__main__":
    fig1(); fig2(); fig4(); copies()
    print("\n".join(sorted(p.name for p in FIG.iterdir())))
