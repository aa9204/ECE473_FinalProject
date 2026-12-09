"""Extension A2 multipanel figure (aggregate data only; no wallet-level information).

Panels: (a) real-wallet evidence coverage by modality; (b) real-wallet verified-control recovery
(Track 1A, exploratory, n = 5 positive pairs); (c) real-wallet association (Track 1B);
(d) synthetic contamination-free recovery surface (evidence-only rule); (e) synthetic downstream
recall incl. the blocking ceiling. Real-wallet panels have a white background, synthetic panels a
tinted background and an explicit SYNTHETIC tag.
Writes output/report_extensions/figures/fig4_a2_multimodal_linkage.{png,pdf}.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
A2 = ROOT / "output" / "report_extensions" / "a2"
FIG = ROOT / "output" / "report_extensions" / "figures"
INK, INK2, GRID = "#222222", "#666666", "#e6e6e6"
COL = {"behavioral": "#257de0", "financial": "#f47230", "offchain": "#9b59b6", "combined": "#00b894", "none": "#999999"}
SYN_BG = "#f4f6fb"
plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6, "legend.frameon": False})


def tag(ax, text, synthetic):
    ax.text(0.0, 1.02, text, transform=ax.transAxes, fontsize=7, fontweight="bold",
            color="#5b6b8c" if synthetic else "#1d6b3a", va="bottom")
    if synthetic:
        ax.set_facecolor(SYN_BG)


def main() -> None:
    cov = json.loads((A2 / "a2_track1_coverage.json").read_text())
    ctrl = json.loads((A2 / "a2_control_summary.json").read_text())
    meth = pd.read_csv(A2 / "table_a2_track1a_methods.csv")
    t1b = pd.read_csv(A2 / "table_a2_track1b_association.csv").set_index("pair_set")
    grid = pd.read_csv(A2 / "table_a2_track2_grid.csv")
    ceil = pd.read_csv(A2 / "table_a2_track2_ceiling.csv").iloc[0]
    calp = A2 / "table_a2_track2_calibrated.csv"
    cal = pd.read_csv(calp) if calp.exists() else None

    fig = plt.figure(figsize=(13.5, 8.4))
    gs = fig.add_gridspec(2, 6, hspace=0.75, wspace=1.35)
    # (a) coverage
    ax = fig.add_subplot(gs[0, 0:2])
    U = cov["universe_wallets"]
    items = [("Verified controller\n(on-chain, contract-enforced)", ctrl["control_verified"] / ctrl["wallets"], "combined"),
             ("Public profile\n(account id, createdAt)", ctrl["profile_200"] / ctrl["wallets"], "offchain"),
             ("Any funding record\n(earliest 100 stablecoin in)", cov["wallets_with_F1"] / U, "financial"),
             ("Non-infrastructure,\nnon-settlement funder", cov["wallets_with_noninfra_funder"] / U, "financial")]
    for k, (lab, v, c) in enumerate(items):
        ax.barh(k, v, color=COL[c], height=0.6)
        ax.text(v + 0.01, k, f"{100 * v:.1f}%", va="center", fontsize=7.5, color=INK)
    ax.set_yticks(range(len(items)), [i[0] for i in items], fontsize=7.2)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.18)
    ax.set_xlabel(f"Share of {U:,} Non-US active-cohort wallets")
    ax.set_title("(a) Evidence coverage", loc="left", fontsize=9, color=INK, pad=14)
    tag(ax, "REAL WALLETS", False)
    # (b) Track 1A
    ax = fig.add_subplot(gs[0, 2:4])
    order = [("A1_behavioral_logit", "Behavioral", "behavioral"), ("A2_financial_logit", "Financial", "financial"),
             ("A2_rule_direct_or_shared_funder", "Fin.\nrule", "financial"), ("A4_behav_fin_logit", "Behav.\n+fin.", "combined"),
             ("A3_rule_shared_account_id_retrospective", "Account\nid*", "offchain")]
    m = meth.set_index("method")
    for k, (key, lab, c) in enumerate(order):
        if key not in m.index:
            continue
        r = m.loc[key]
        ax.bar(k, r["pos_recall"], color=COL[c], width=0.6)
        lo, hi = r["pos_recall_ci_low"], r["pos_recall_ci_high"]
        ax.errorbar(k, r["pos_recall"], yerr=[[r["pos_recall"] - lo], [hi - r["pos_recall"]]], color=INK, lw=1.1, capsize=0)
        ax.text(k, min(hi, 1.0) + 0.04, f"{int(r['n_pos_flagged'])}/{int(r['n_pos'])}\n{100 * r['comparison_flag_rate']:.0f}%",
                ha="center", fontsize=6.5, color=INK2)
    ax.set_xticks(range(len(order)), [o[1] for o in order], fontsize=7.2)
    ax.set_ylim(0, 1.35)
    ax.set_ylabel("Verified-control pairs recovered")
    ax.set_title(f"(b) Recovering verified shared control\n{ctrl['verified_shared_control_pairs']} positive pairs; exploratory (prereg min. 30)",
                 loc="left", fontsize=8.5, color=INK, pad=14)
    tag(ax, "REAL WALLETS", False)
    ax.text(0.0, -0.30, "Labels: pairs recovered / comparison-pair flag rate at the 0.1% calibration.\n*Account id coincides with the control relation (agreement, not independent evidence); retrospective.",
            transform=ax.transAxes, ha="left", va="top", fontsize=6.2, color=INK2)
    # (c) Track 1B
    ax = fig.add_subplot(gs[0, 4:6])
    cols = [("direct_transfer_rate", "Direct non-settlement\ntransfer"), ("shared_funder_rate", "Shared first\nlow-degree funder"),
            ("shared_account_id_rate_retrospective", "Shared account id\n(retrospective)")]
    x = np.arange(len(cols))
    for off, (ps, lab, c) in zip((-0.18, 0.18), (("1B_high", "High behavioral similarity", "behavioral"), ("1B_random", "Matched random", "none"))):
        if ps in t1b.index:
            vals = [t1b.loc[ps, k] for k, _ in cols]
            vals = [100 * v for v in vals]
            ax.bar(x + off, vals, width=0.34, color=COL[c], label=f"{lab} (n={int(t1b.loc[ps, 'pairs'])})")
            for xi, v in zip(x + off, vals):
                ax.text(xi, v, f"{v:.1f}%", ha="center", va="bottom", fontsize=6.3, color=INK)
    ax.set_xticks(x, [c[1] for c in cols], fontsize=7)
    ax.set_ylabel("Pairs with evidence (%)")
    ax.set_ylim(0, 0.45)
    ax.legend(fontsize=6.8, loc="upper right")
    ax.set_title("(c) Association among real wallets\n(evidence of association, not ownership)", loc="left", fontsize=8.5, color=INK, pad=14)
    tag(ax, "REAL WALLETS", False)
    # (d) synthetic surface (evidence-only, m=0)
    ax = fig.add_subplot(gs[1, 0:3])
    g = grid[(grid["rule"] == "evidence_only") & (grid["missingness"] == 0.0)]
    pv = g.pivot(index="p_bg", columns="p_true", values="cf_recovery").sort_index(ascending=False)
    lb = g.pivot(index="p_bg", columns="p_true", values="cf_recovery_ci_low").sort_index(ascending=False)
    vmax = 0.3
    im = ax.imshow(np.clip(pv.to_numpy(), -vmax, vmax), cmap="RdBu", vmin=-vmax, vmax=vmax, aspect="auto")
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            v = pv.iat[i, j]
            ok = v >= 0.25 and lb.iat[i, j] > 0
            ax.text(j, i, f"{v:.2f}" + ("*" if ok else ""), ha="center", va="center", fontsize=6.8,
                    color="white" if abs(v) > 0.2 else INK, fontweight="bold" if ok else "normal")
    ax.set_xticks(range(pv.shape[1]), [f"{c:g}" for c in pv.columns])
    ax.set_yticks(range(pv.shape[0]), [f"{r:g}" for r in pv.index])
    ax.set_xlabel("p_true: share of true fragment links carrying financial evidence (simulated)")
    ax.set_ylabel("p_bg: false-pair evidence rate")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
    cb.set_label("clipped at ±0.3", fontsize=6.5)
    ax.set_title("(d) Contamination-free recovery\n(evidence-only linking, no missingness; * = meets target ≥ 0.25, CI > 0)",
                 loc="left", fontsize=8.3, color=INK, pad=14)
    tag(ax, "SYNTHETIC (simulated evidence; Extension A fragmentation benchmark)", True)
    # (e) synthetic downstream recall
    ax = fig.add_subplot(gs[1, 3:6])
    bars = [("No\nlinkage", ceil["R_fragmented"], ceil["R_fragmented"], "none"),
            ("Behavioral\n(Ext. A)", 0.622222, 0.444444, "behavioral")]
    if cal is not None:
        for rule, lab in (("or", "Calib. evid.\nOR behav."), ("evidence_only", "Calib.\nevidence\nonly")):
            r = cal[cal["rule"] == rule]
            if len(r):
                bars.append((lab, r["recall"].iloc[0], r["cf_recall"].iloc[0], "financial"))
    bars += [("Perfect\nevidence\n(ceiling)", ceil["recall"], ceil["cf_recall"], "combined"), ("Oracle", ceil["R_oracle"], ceil["R_oracle"], "none")]
    for k, (lab, rec, cf, c) in enumerate(bars):
        ax.bar(k, rec, color=COL[c], width=0.6)
        ax.plot(k, cf, marker="D", ms=6.5, mfc="white", mec=INK, mew=1.3, ls="none", label="contamination-free recall" if k == 0 else None)
        ax.text(k, rec + 0.02, f"{rec:.2f}", ha="center", fontsize=7, color=INK)
    ax.axhline(ceil["R_fragmented"] + 0.25 * (ceil["R_oracle"] - ceil["R_fragmented"]), color=INK2, ls="--", lw=1)
    ax.text(-0.45, ceil["R_fragmented"] + 0.25 * (ceil["R_oracle"] - ceil["R_fragmented"]) + 0.015, "25% recovery target",
            ha="left", fontsize=6.8, color=INK2)
    ax.set_xticks(range(len(bars)), [b[0] for b in bars], fontsize=6.6)
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Recall of econ-detector positives\n(135 test sources)")
    ax.legend(fontsize=7, loc="upper left", bbox_to_anchor=(0.0, 0.93))
    ax.set_title(f"(e) Downstream detection under synthetic fragmentation\nperfect in-window evidence caps recovery at {ceil['cf_recovery_ceiling']:.3f}",
                 loc="left", fontsize=8.5, color=INK, pad=14)
    tag(ax, "SYNTHETIC (simulated evidence)", True)
    fig.suptitle("Figure 4. Can on-chain and off-chain evidence improve wallet linkage beyond behavioral similarity? (Non-US)\n"
                 "Real-wallet panels: shared control is not common ownership; associations are not ownership. Synthetic panels are conditional on simulation assumptions.",
                 fontsize=8.5, color=INK2, y=1.0)
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig4_a2_multimodal_linkage.{ext}", dpi=220, bbox_inches="tight")
    print("saved")


if __name__ == "__main__":
    main()
