"""Figures 1-3 for the report extensions (static PNG + PDF, 300 dpi).

Palette: reference categorical order (blue, orange, aqua, yellow) by entity (policy), fixed; every
series is also legend- and direct-labeled so identity never relies on color alone.
Outputs: output/report_extensions/figures/.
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
R = ROOT / "output" / "report_extensions"
FIG = R / "figures"
COL = {"econ": "#257de0", "dir": "#f47230", "adaptive": "#00b894", "combined": "#f2a600"}
NAME = {"econ": "Economic (ROI-t)", "dir": "Directional (D-t)", "adaptive": "Adaptive (switch)", "combined": "Combined"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "legend.frameon": False})


def _save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def fig1():
    samples = [("Non-US", "nonus"), ("US", "us")]
    fig, axes = plt.subplots(2, 3, figsize=(11, 6.4))
    for row, (label, suf) in enumerate(samples):
        cur = pd.read_csv(R / "b" / f"table_b_coverage_curves_{suf}.csv")
        met = pd.read_csv(R / "b" / f"table_b_metrics_{suf}.csv")
        prim = pd.read_csv(R / "b" / f"table_b_primary_endpoints_{suf}.csv")
        attr = pd.read_csv(R / "b" / f"table_b_reference_attrition_{suf}.csv").iloc[0]
        # (a) cumulative coverage among econ-ref positives
        ax = axes[row, 0]
        curves = {pol: cur[(cur["policy"] == pol) & (cur["group"] == "econ_ref_pos")] for pol in ("econ", "dir", "adaptive")}
        same = np.allclose(curves["econ"]["coverage"].to_numpy(), curves["adaptive"]["coverage"].to_numpy())
        for pol, c in curves.items():
            # econ drawn wide underneath, adaptive dashed on top, so coinciding curves stay visible
            style = {"econ": dict(lw=3.6), "dir": dict(lw=2), "adaptive": dict(lw=1.8, ls=(0, (4, 2)))}[pol]
            ax.plot(c["day"], c["coverage"], color=COL[pol], label=NAME[pol], **style)
            if same and pol == "adaptive":
                continue
            lab = "Economic =\nAdaptive" if same and pol == "econ" else NAME[pol].split(" ")[0]
            ax.text(61, c["coverage"].iloc[-1], lab, color=INK, va="center", fontsize=7.5)
        ax.set_xlim(0, 72)
        ax.set_ylim(0, None)
        ax.set_xlabel("Days since wallet's first trade")
        ax.set_ylabel("Share flagged (cumulative)")
        ax.set_title(f"{label}: coverage of econ-ref positives\n(n = {int(attr['econ_ref_pos'])} of {int(attr['econ_ref_eligible'])} label-eligible; "
                     f"{int(attr['n_test_active'])} test active)", fontsize=8.5, color=INK, loc="left")
        if row == 0:
            ax.legend(loc="upper left", fontsize=7.5)
        # (b) delta RMST vs econ
        ax = axes[row, 1]
        p = prim[prim["target_rate"] == 0.10].set_index("comparison")
        comps = [("adaptive_vs_econ", "adaptive"), ("dir_vs_econ", "dir"), ("combined_vs_econ", "combined")]
        for k, (cname, pol) in enumerate(comps):
            if cname not in p.index:
                continue
            r = p.loc[cname]
            ax.errorbar(r["delta_rmst_days"], k, xerr=[[r["delta_rmst_days"] - r["delta_rmst_ci_low"]], [r["delta_rmst_ci_high"] - r["delta_rmst_days"]]],
                        fmt="o", ms=7, color=COL[pol], ecolor=COL[pol], elinewidth=2, capsize=0)
        ax.axvline(0, color=INK2, lw=1)
        ax.axvline(7, color=INK2, lw=1, ls="--")
        ax.text(7, 2.45, " 7-day benchmark", fontsize=7, color=INK2)
        ax.set_yticks(range(3), [NAME[c[1]] for c in comps])
        ax.set_ylim(-0.6, 2.7)
        ax.invert_yaxis()
        ax.set_xlabel("Days earlier than economic detector\n(Δ restricted mean time to flag, econ-ref positives, 95% CI)")
        v = p.loc["adaptive_vs_econ", "verdict"]
        ax.set_title(f"{label}: timely detection\n(primary verdict: {v})", fontsize=8.5, color=INK, loc="left")
        # (c) post-flag clipped ROI
        ax = axes[row, 2]
        m = met[(met["target_rate"] == 0.10) & (met["population"] == "active")]
        for k, pol in enumerate(("econ", "dir", "adaptive", "combined")):
            a = m[(m["policy"] == pol) & (m["metric"] == "postflag_mean_clipped_roi")].iloc[0]
            cc = m[(m["policy"] == pol) & (m["metric"] == "matched_control_mean_clipped_roi")].iloc[0]
            ax.errorbar(k, a["estimate"], yerr=[[a["estimate"] - a["ci_low"]], [a["ci_high"] - a["estimate"]]], fmt="o", ms=7,
                        color=COL[pol], elinewidth=2, capsize=0)
            ax.plot([k - 0.25, k + 0.25], [cc["estimate"]] * 2, color=INK2, lw=1.5)
            ax.text(k + 0.08, a["estimate"], f" n={int(a['n'])}", fontsize=6.5, color=INK2, va="bottom")
        e0 = m[(m["policy"] == "econ") & (m["metric"] == "postflag_mean_clipped_roi")]["estimate"].iloc[0]
        ax.axhspan(e0 - 0.05, e0, color="#dddddd", alpha=0.5, lw=0)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_xticks(range(4), ["Econ", "Dir", "Adaptive", "Comb."])
        ax.set_ylabel("Post-flag mean gross ROI, clipped [-1, 5]")
        ax.set_title(f"{label}: future economic performance\n(dots: flagged; dashes: matched unflagged; band: 5-pp margin)",
                     fontsize=8.5, color=INK, loc="left")
    fig.suptitle("Figure 1. Economic vs directional vs adaptive detection at a 10% validation flagging rate (test cohorts; event-block / wallet bootstrap 95% CIs)\n"
                 "Reference labels use post-window activity and are not verified informed-trader labels; ROI is a predictive measure, not executable copy-trading PnL.",
                 fontsize=8, color=INK2, y=1.02)
    fig.tight_layout()
    _save(fig, "fig1_adaptive_detection")


def fig2():
    eq = pd.read_csv(R / "c" / "table_c_equilibrium_grid.csv")
    mats = pd.read_csv(R / "c" / "table_c_input_matrices.csv")
    eq = eq[(eq["reference_set"] == "econ_ref_pos") & (eq["g_dir"] == 1.0)]
    specs = [("detection_only", "d", "Detection-only payoffs (x = d)"),
             ("timing_adjusted_detected_identity", "A_det", "Timing-adjusted payoffs (x = A, detected identity)")]
    obs_order = sorted(eq["observer_support"].unique(), key=lambda s: (s.count("+"), s))
    tr_order = sorted(eq["trader_support"].unique(), key=lambda s: (s.count("+"), s))
    palette = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
    fig, axes = plt.subplots(2, 3, figsize=(12, 7.2), gridspec_kw={"width_ratios": [0.9, 1, 1]})
    n_ref = int(mats.query("reference_set == 'econ_ref_pos'")["n_wallets"].iloc[0])
    for row, (spec, q, title) in enumerate(specs):
        M = mats[(mats["reference_set"] == "econ_ref_pos") & (mats["quantity"] == q)].pivot(index="trader", columns="observer", values="value")
        M = M.loc[["Reveal", "Hide-resolution", "Hide-entered"], ["Econ", "Dir", "Adaptive"]].astype(float)
        K = mats[(mats["reference_set"] == "econ_ref_pos") & (mats["quantity"] == "Kbar_identities_window")].set_index("trader")["value"].astype(float)
        ax = axes[row, 0]
        ax.imshow(M.to_numpy(), cmap="Blues", vmin=0, vmax=max(0.05, float(np.nanmax(M.to_numpy()))), aspect="auto")
        for i in range(3):
            for j in range(3):
                v = M.to_numpy()[i, j]
                ax.text(j, i, (f"{v:.3f}" if 0 < v < 0.01 else f"{v:.2f}"), ha="center", va="center", fontsize=8,
                        color="white" if v > 0.6 * np.nanmax(M.to_numpy()) else INK)
        ax.set_xticks(range(3), M.columns)
        ax.set_yticks(range(3), [f"{t}\n(K̄={K[t]:.2f})" for t in M.index])
        ax.grid(False)
        ax.set_title(f"{'d(a,j)' if q == 'd' else 'A(a,j)'}: measured inputs\n(econ-ref positives, n={n_ref})", fontsize=8.5, loc="left", color=INK)
        sub = eq[eq["spec"] == spec]
        for col, (field, order, lab) in enumerate((("observer_support", obs_order, "Observer equilibrium support"),
                                                  ("trader_support", tr_order, "Trader equilibrium support")), start=1):
            ax = axes[row, col]
            codes = sub[field].map({s: i for i, s in enumerate(order)})
            grid = sub.assign(code=codes).pivot(index="w_over_G", columns="kappa_over_L", values="code")
            cmap = matplotlib.colors.ListedColormap(palette[:len(order)] if len(order) <= 8 else palette + ["#999999"] * (len(order) - 8))
            ax.imshow(grid.to_numpy(), origin="lower", aspect="auto", cmap=cmap, vmin=-0.5, vmax=len(order) - 0.5,
                      extent=[grid.columns.min(), grid.columns.max(), grid.index.min(), grid.index.max()], interpolation="nearest")
            multi = sub[sub["n_extreme_equilibria"] > 1]
            ax.scatter(multi["kappa_over_L"], multi["w_over_G"], s=3, color="white", marker="x", lw=0.5)
            present = [s for s in order if (sub[field] == s).any()]
            handles = [matplotlib.patches.Patch(color=palette[order.index(s) % 8], label=s) for s in present]
            ax.legend(handles=handles, fontsize=6.3, loc="upper left", bbox_to_anchor=(1.0, 1.0))
            ax.grid(False)
            ax.set_xlabel("Per-identity concealment cost κ/L (hypothetical)")
            ax.set_ylabel("Monitoring cost w/G (hypothetical)")
            ax.set_title(f"{title}\n{lab} (× = multiple extreme equilibria)", fontsize=8.2, loc="left", color=INK)
    fig.suptitle("Figure 2. Extended 3×4 Hide-or-Watch game with empirically measured reference-label detection inputs (Non-US test cohort).\n"
                 "Payoff parameters are hypothetical; equilibria are conditional illustrations, not descriptions of Polymarket behavior.",
                 fontsize=8, color=INK2, y=1.02)
    fig.tight_layout()
    _save(fig, "fig2_extended_game")


def fig3():
    rec = pd.read_csv(R / "a" / "table_a_recovery.csv")
    down = pd.read_csv(R / "a" / "table_a_downstream_recall.csv").set_index("method")
    pair = pd.read_csv(R / "a" / "table_a_pairwise_linkage.csv")
    pr = pd.read_csv(R / "a" / "table_a_pr_curves_test.csv")
    info = json.loads((R / "a" / "a_design_info.json").read_text())
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    ax = axes[0]
    labels = [("Unfragmented\n(1 by construction)", 1.0), ("Fragmented,\nno linkage", down.loc["fragmented_no_linkage", "recall"]),
              ("Simple\nsimilarity", down.loc["s_simple", "recall"]), ("Logistic\nregression", down.loc["s_logit", "recall"]),
              ("Oracle\nlinkage", down.loc["oracle_linkage", "recall"])]
    n = int(rec["n_positive_sources"].iloc[0])
    cols = ["#999999", "#999999", COL["dir"], COL["adaptive"], "#999999"]
    for k, ((lab, v), c) in enumerate(zip(labels, cols)):
        se = np.sqrt(max(v * (1 - v), 1e-9) / max(n, 1))
        ax.bar(k, v, color=c, width=0.6)
        ax.errorbar(k, v, yerr=1.96 * se, color=INK, capsize=0, lw=1.2)
        ax.text(k, v + 1.96 * se + 0.02, f"{v:.2f}", ha="center", fontsize=8, color=INK)
    clean = [down.loc[m, "recall_without_false_owner_chain"] for m in ("s_simple", "s_logit")]
    ax.plot([2, 3], clean, ls="none", marker="D", ms=7, mfc="white", mec=INK, mew=1.4,
            label="recall counting only chains with no other owner's history")
    for k, v in zip((2, 3), clean):
        ax.text(k + 0.12, v, f"{v:.2f}", va="center", fontsize=7.5, color=INK)
    ax.legend(loc="lower left", fontsize=7, bbox_to_anchor=(0, -0.42))
    ax.set_xticks(range(5), [l for l, _ in labels])
    ax.set_ylim(0, 1.15)
    ax.set_ylabel("Recall of econ-detector positives\n(flagged within 60 days)")
    txt = []
    for r in rec.itertuples():
        nm = "Simple" if r.method == "s_simple" else "Logistic"
        txt.append(f"{nm}: recovery {r.recovery:.2f} [{r.recovery_ci_low:.2f}, {r.recovery_ci_high:.2f}], test FLR {r.realized_test_flr:.4f} → {r.verdict}")
    ax.set_title(f"Downstream recall, test sources (n = {n} positives; normal-approx. 95% CI)\n" + "\n".join(txt), fontsize=7.8, loc="left", color=INK)
    ax = axes[1]
    for m, c, nm in (("s_simple", COL["dir"], "Simple similarity"), ("s_logit", COL["adaptive"], "Logistic regression"),
                     ("s_activity_only", "#999999", "Activity-only (leakage check)")):
        s = pr[pr["method"] == m]
        auc = pair.query("method == @m and split == 'test'")["pr_auc"].iloc[0]
        ax.plot(s["recall"], s["precision"], color=c, lw=2, label=f"{nm} (AP = {auc:.1e})")
    prev = pair.query("split == 'test'")["prevalence"].iloc[0]
    ncand = int(pair.query("split == 'test'")["n_candidates"].iloc[0])
    ax.axhline(prev, color=INK2, lw=1, ls="--")
    ax.text(0.98, prev, f"base rate {prev:.4f}", ha="right", va="bottom", fontsize=7, color=INK2)
    ax.set_xlabel("Pairwise recall (true consecutive fragments)")
    ax.set_ylabel("Pairwise precision")
    ax.set_yscale("log")
    ax.legend(fontsize=7.2, loc="upper right")
    ax.set_title(f"Pairwise linkage, test candidate pool ({ncand:,} pairs; {int(pair.query('split==\"test\"')['n_pos'].iloc[0])} true links)\n"
                 f"blocking: {info['within_7d_candidate_window']}/{info['true_consecutive_pairs']} true pairs inside the 7-day window",
                 fontsize=7.8, loc="left", color=INK)
    fig.suptitle("Figure 3. Behavioral linkage against synthetic resolution-aware identity rotation (Non-US; train = validation-cohort sources, test = test-cohort sources).\n"
                 "Synthetic source-history recovery only; says nothing about real-world common ownership.", fontsize=8, color=INK2, y=1.04)
    fig.tight_layout()
    _save(fig, "fig3_linkage")


if __name__ == "__main__":
    import sys
    for f in (sys.argv[1:] or ["fig1", "fig2", "fig3"]):
        globals()[f]()
