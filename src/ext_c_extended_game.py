"""Extension C: 3x4 Hide-or-Watch game with empirically measured (reference-label) detection inputs.

Trader:  Reveal | Hide-resolution (resolution-aware rotation, k=3) | Hide-entered (<=2 entered
         markets per identity).
Observer: Ignore | Econ | Dir | Adaptive (Extension B policies, validation thresholds at 10%).

Inputs (Non-US test active cohort; requires ext_b_adaptive_detection.py caches):
  d(a,j)  = share of reference wallets with any identity flagged within the 60-day window;
  A(a,j)  = mean share of the wallet's observed BUY capital executed after the first flag by the
            flagged identity (primary) / by all of its identities (optimistic sensitivity);
  K̄_a    = mean number of identities that enter >=1 market within the window.
Payoffs:  U_T = E - kappa*(K̄_a - 1) - L*x(a,j);  U_O = G_j*x(a,j) - w (Ignore: 0), x in {d, A}.
E, L, G, kappa, w are hypothetical. Reference labels are NOT informed-trader ground truth.

Outputs: output/report_extensions/c/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ext_detection import (  # noqa: E402
    DAY, dir_evidence, econ_evidence, first_flags, fragment_map, remaining_capital_share, score_paths, window_paths,
)
from ext_game_solver import solve  # noqa: E402

CACHE = ROOT / "output" / "report_extensions" / "cache"
OUT = ROOT / "output" / "report_extensions" / "c"
SEED = 20261208
WINDOW = 60.0
RATE = 0.10
TRADER = ("Reveal", "Hide-resolution", "Hide-entered")
SCHEMES = {"Reveal": "none", "Hide-resolution": "resolved", "Hide-entered": "entered"}
OBSERVER = ("Ignore", "Econ", "Dir", "Adaptive")
POLICY_OF = {"Econ": "econ", "Dir": "dir", "Adaptive": "adaptive"}
N_BOOT = 200
KAPPA_GRID = np.linspace(0.0, 0.30, 41)
W_GRID = np.linspace(0.0, 1.0, 41)


def market_availability(sample: str) -> pd.Series:
    f = {"Non-US": "markets_nonus.csv", "US": "markets.csv"}[sample]
    m = pd.read_csv(ROOT / "data" / "interim" / f, dtype={"condition_id": str})
    avail = pd.to_numeric(m.get("closed_ts"), errors="coerce").fillna(pd.to_numeric(m["resolution_ts"], errors="coerce"))
    return pd.Series(avail.to_numpy(float), index=m["condition_id"].astype(str))


def measure(sample: str, wallets: pd.Index, taus: dict, cohorts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-wallet detection / actionable-capital outcomes under each trader action and policy."""
    econ_raw = pd.read_csv(CACHE / f"{sample}_econ.csv.gz", dtype={"wallet": str, "condition_id": str})
    priced = pd.read_csv(CACHE / f"{sample}_priced.csv.gz", dtype={"wallet": str, "condition_id": str})
    execs = pd.read_csv(CACHE / f"{sample}_execs.csv.gz", dtype={"wallet": str, "condition_id": str})
    econ = econ_evidence(econ_raw)
    econ = econ[econ["wallet"].isin(wallets)]
    dirn = dir_evidence(priced)
    dirn = dirn[dirn["wallet"].isin(wallets)]
    ex = execs[execs["wallet"].isin(wallets)].copy()
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce").astype(float)

    # one row per wallet-market (all markets traded; trader knows its own markets' resolution times)
    entries = ex.groupby(["wallet", "condition_id"], as_index=False)["timestamp"].min().rename(columns={"timestamp": "entry_ts"})
    entries["outcome_available_ts"] = entries["condition_id"].map(market_availability(sample))
    start = cohorts.loc[wallets, "first_ts"]

    rows, kbar = [], []
    for action in TRADER:
        fm = fragment_map(entries, SCHEMES[action])
        key = fm.set_index(["wallet", "condition_id"])["identity"]
        e_id = econ.join(key, on=["wallet", "condition_id"]).dropna(subset=["identity"])
        d_id = dirn.join(key, on=["wallet", "condition_id"]).dropna(subset=["identity"])
        paths = score_paths(e_id.drop(columns="wallet").rename(columns={"identity": "wallet"}),
                            d_id.drop(columns="wallet").rename(columns={"identity": "wallet"}))
        id_to_source = fm.drop_duplicates("identity").set_index("identity")["wallet"]
        wp = window_paths(paths, id_to_source, start, WINDOW)
        win_entries = entries.join(key, on=["wallet", "condition_id"])
        win_entries = win_entries[win_entries["entry_ts"] <= win_entries["wallet"].map(start) + WINDOW * DAY]
        k = win_entries.groupby("wallet")["identity"].nunique().reindex(wallets).fillna(1)
        kbar.append(pd.DataFrame({"wallet": wallets, "action": action, "identities_window": k.to_numpy()}))
        buys = ex[ex["side"].eq("BUY")].join(key, on=["wallet", "condition_id"]).rename(columns={"wallet": "source", "usdc": "buy_usdc"})
        total = cohorts.loc[wallets, "total_buy"]
        for obs in OBSERVER[1:]:
            pol = POLICY_OF[obs]
            f = first_flags(wp, pol, taus[f"{pol}|{RATE}"])
            ac = remaining_capital_share(f, buys, total)
            det = pd.Series(0.0, index=wallets)
            det.loc[det.index.intersection(f["source"])] = 1.0
            fd = f.set_index("source")["flag_days"].astype(float).reindex(wallets)
            rows.append(pd.DataFrame({"wallet": wallets, "action": action, "observer": obs, "detected": det.to_numpy(),
                                      "flag_days": fd.to_numpy(), "A_detected_identity": ac.remaining_detected_identity.reindex(wallets).to_numpy(),
                                      "A_all_identities": ac.remaining_all_identities.reindex(wallets).to_numpy()}))
    return pd.concat(rows, ignore_index=True), pd.concat(kbar, ignore_index=True)


def matrices(per: pd.DataFrame, kb: pd.DataFrame, wallets: np.ndarray) -> dict:
    p = per[per["wallet"].isin(wallets)] if wallets is not None else per
    out = {}
    for name, col in (("d", "detected"), ("A_det", "A_detected_identity"), ("A_all", "A_all_identities")):
        M = np.zeros((len(TRADER), len(OBSERVER)))
        g = p.groupby(["action", "observer"])[col].mean()
        for i, a in enumerate(TRADER):
            for j, o in enumerate(OBSERVER[1:], start=1):
                M[i, j] = g.get((a, o), np.nan)
        out[name] = M
    kk = kb[kb["wallet"].isin(wallets)] if wallets is not None else kb
    out["Kbar"] = kk.groupby("action")["identities_window"].mean().reindex(list(TRADER)).to_numpy()
    return out


def payoff_matrices(X: np.ndarray, Kbar: np.ndarray, kappa: float, w: float, g_dir: float = 1.0,
                    E: float = 1.0, L: float = 1.0, G: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    cost = kappa * (Kbar - 1.0)
    A = E - cost[:, None] - L * X
    Gj = np.array([0.0, G, G * g_dir, G])
    wj = np.array([0.0, w, w, w])
    B = Gj[None, :] * X - wj[None, :]
    return A, B


def summarize(eqs, X: np.ndarray, Kbar: np.ndarray, kappa: float) -> dict:
    e = eqs[0]
    obs_label = "+".join(o for o, p in zip(OBSERVER, e.y) if p > 1e-9)
    tr_label = "+".join(t for t, p in zip(TRADER, e.x) if p > 1e-9)
    return {"n_extreme_equilibria": len(eqs), "trader_support": tr_label, "observer_support": obs_label,
            **{f"x_{t}": float(p) for t, p in zip(TRADER, e.x)}, **{f"y_{o}": float(p) for o, p in zip(OBSERVER, e.y)},
            "eq_observability": float(e.x @ X @ e.y), "eq_hide_prob": float(e.x[1:].sum()),
            "eq_expected_identities": float(e.x @ Kbar), "eq_concealment_cost": float(e.x @ (kappa * (Kbar - 1))),
            "u_trader": e.u_row, "u_observer": e.u_col,
            "max_gap": max(max(q.gap_row, q.gap_col) for q in eqs),
            "observer_supports_all_eq": "|".join(sorted({"+".join(o for o, p in zip(OBSERVER, q.y) if p > 1e-9) for q in eqs})),
            "trader_supports_all_eq": "|".join(sorted({"+".join(t for t, p in zip(TRADER, q.x) if p > 1e-9) for q in eqs}))}


def run(sample: str = "Non-US") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    cohorts = pd.read_csv(CACHE / f"{sample}_b_cohorts.csv.gz", index_col=0)
    labels = pd.read_csv(CACHE / f"{sample}_b_labels_test.csv.gz", index_col=0)
    taus = json.loads((CACHE / f"{sample}_b_thresholds.json").read_text())
    flags = pd.read_csv(CACHE / f"{sample}_b_flags_active_test.csv.gz")
    ref_sets = {
        "econ_ref_pos": labels.index[labels["econ_ref"]],
        "dir_ref_pos": labels.index[labels["dir_ref"]],
        "flagged_unfragmented_any": pd.Index(flags.loc[flags["policy"].isin(["econ", "dir", "adaptive"]), "source"].unique()),
    }
    allw = pd.Index(sorted(set().union(*[set(v) for v in ref_sets.values()])))
    per, kb = measure(sample, allw, taus, cohorts)
    per.to_csv(OUT / "table_c_per_wallet_outcomes.csv.gz", index=False)

    mat_rows, eq_rows, boot_rows = [], [], []
    for ref, wl in ref_sets.items():
        M = matrices(per, kb, np.asarray(wl))
        for name in ("d", "A_det", "A_all"):
            for i, a in enumerate(TRADER):
                for j, o in enumerate(OBSERVER):
                    mat_rows.append({"reference_set": ref, "n_wallets": len(wl), "quantity": name, "trader": a, "observer": o,
                                     "value": M[name][i, j]})
        for i, a in enumerate(TRADER):
            mat_rows.append({"reference_set": ref, "n_wallets": len(wl), "quantity": "Kbar_identities_window", "trader": a,
                             "observer": "", "value": M["Kbar"][i]})
        # bootstrap the input matrices (wallet resampling)
        wl_arr = np.asarray(wl)
        boots = []
        for b in range(N_BOOT):
            pick = rng.choice(wl_arr, size=len(wl_arr), replace=True)
            p = per.set_index("wallet").loc[pick].reset_index()
            boots.append(matrices(p, kb.set_index("wallet").loc[pick].reset_index(), None))
        for name in ("d", "A_det", "A_all"):
            arr = np.stack([bb[name] for bb in boots])
            for i, a in enumerate(TRADER):
                for j, o in enumerate(OBSERVER[1:], start=1):
                    mat_rows.append({"reference_set": ref, "n_wallets": len(wl), "quantity": f"{name}_ci95", "trader": a, "observer": o,
                                     "value": f"[{np.nanquantile(arr[:, i, j], .025):.3f}, {np.nanquantile(arr[:, i, j], .975):.3f}]"})

        specs = {"detection_only": M["d"], "timing_adjusted_detected_identity": M["A_det"], "timing_adjusted_all_identities": M["A_all"]}
        for spec, X in specs.items():
            for g_dir in (1.0, 0.5):
                if ref != "econ_ref_pos" and g_dir != 1.0:
                    continue
                for kappa in KAPPA_GRID:
                    for w in W_GRID:
                        Ap, Bp = payoff_matrices(X, M["Kbar"], kappa, w, g_dir)
                        eqs = solve(Ap, Bp)
                        eq_rows.append({"reference_set": ref, "spec": spec, "g_dir": g_dir, "kappa_over_L": kappa, "w_over_G": w,
                                        **summarize(eqs, X, M["Kbar"], kappa)})
            # uncertainty propagation at 3 representative points
            if ref == "econ_ref_pos":
                key = {"detection_only": "d", "timing_adjusted_detected_identity": "A_det", "timing_adjusted_all_identities": "A_all"}[spec]
                for kappa, w in ((0.02, 0.05), (0.05, 0.2), (0.10, 0.1)):
                    base = summarize(solve(*payoff_matrices(X, M["Kbar"], kappa, w)), X, M["Kbar"], kappa)
                    same_obs, same_tr, obsv = 0, 0, []
                    for bb in boots:
                        Xb = np.nan_to_num(bb[key])
                        s = summarize(solve(*payoff_matrices(Xb, bb["Kbar"], kappa, w)), Xb, bb["Kbar"], kappa)
                        same_obs += s["observer_support"] == base["observer_support"]
                        same_tr += s["trader_support"] == base["trader_support"]
                        obsv.append(s["eq_observability"])
                    boot_rows.append({"spec": spec, "kappa_over_L": kappa, "w_over_G": w, "base_trader_support": base["trader_support"],
                                      "base_observer_support": base["observer_support"], "base_observability": base["eq_observability"],
                                      "share_draws_same_observer_support": same_obs / N_BOOT,
                                      "share_draws_same_trader_support": same_tr / N_BOOT,
                                      "observability_ci_low": float(np.quantile(obsv, .025)), "observability_ci_high": float(np.quantile(obsv, .975))})

    eqdf = pd.DataFrame(eq_rows)
    pd.DataFrame(mat_rows).to_csv(OUT / "table_c_input_matrices.csv", index=False)
    eqdf.to_csv(OUT / "table_c_equilibrium_grid.csv", index=False)
    pd.DataFrame(boot_rows).to_csv(OUT / "table_c_uncertainty_propagation.csv", index=False)

    # ---- comparative static: does raising fragmented detection raise hiding? (interior mixed eqs)
    cs_rows = []
    M = matrices(per, kb, np.asarray(ref_sets["econ_ref_pos"]))
    for spec, X in (("detection_only", M["d"]), ("timing_adjusted_detected_identity", M["A_det"])):
        for kappa in KAPPA_GRID[1::4]:
            for w in W_GRID[1::4]:
                e0 = solve(*payoff_matrices(X, M["Kbar"], kappa, w))
                if len(e0) != 1 or e0[0].x.max() > 1 - 1e-9:
                    continue
                X1 = X.copy()
                X1[1:, 1:] = np.minimum(1.0, X1[1:, 1:] + 0.01)  # improve detection of both hiding actions
                e1 = solve(*payoff_matrices(X1, M["Kbar"], kappa, w))
                if len(e1) != 1:
                    continue
                cs_rows.append({"spec": spec, "kappa_over_L": kappa, "w_over_G": w,
                                "hide_prob_before": float(e0[0].x[1:].sum()), "hide_prob_after": float(e1[0].x[1:].sum()),
                                "same_supports": bool(((e0[0].x > 1e-9) == (e1[0].x > 1e-9)).all() and ((e0[0].y > 1e-9) == (e1[0].y > 1e-9)).all())})
    pd.DataFrame(cs_rows).to_csv(OUT / "table_c_comparative_static.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(pd.DataFrame(mat_rows).query("reference_set == 'econ_ref_pos' and quantity in ['d','A_det','A_all','Kbar_identities_window']")
              .pivot_table(index=["quantity", "trader"], columns="observer", values="value", aggfunc="first"))
        print(pd.DataFrame(boot_rows).to_string(index=False))


if __name__ == "__main__":
    run(*(sys.argv[1:] or ["Non-US"]))
