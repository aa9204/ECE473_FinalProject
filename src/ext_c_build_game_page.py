"""Build the interactive 3x4 Ghost-vs-Hunter page from the Extension C outputs.

Reads output/report_extensions/c/table_c_input_matrices.csv and table_c_equilibrium_grid.csv
(produced by ext_c_extended_game.py with the validated vertex-enumeration solver), checks every
embedded equilibrium against the payoff definition, and writes a single self-contained HTML file:
output/report_extensions/game/catch_me_if_you_can_3x4.html

No equilibrium is computed in the browser: the page looks up the solver's results on the same
41x41 (kappa/L, w/G) grid, so the page and the report tables cannot disagree.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ext_c_extended_game import KAPPA_GRID, OBSERVER, TRADER, W_GRID, payoff_matrices  # noqa: E402

C = ROOT / "output" / "report_extensions" / "c"
OUT = ROOT / "output" / "report_extensions" / "game"
TEMPLATE = ROOT / "src" / "templates" / "ext_c_game_template.html"
REF = "econ_ref_pos"
SPEC_X = {"detection_only": "d", "timing_adjusted_detected_identity": "A_det", "timing_adjusted_all_identities": "A_all"}


def main() -> None:
    m = pd.read_csv(C / "table_c_input_matrices.csv")
    m = m[m["reference_set"] == REF]
    n_wallets = int(m["n_wallets"].iloc[0])
    kb = m[m["quantity"] == "Kbar_identities_window"].set_index("trader")["value"].astype(float).reindex(TRADER).to_numpy()
    X, CI = {}, {}
    for q in ("d", "A_det", "A_all"):
        t = m[m["quantity"] == q].pivot(index="trader", columns="observer", values="value").astype(float)
        X[q] = t.reindex(index=TRADER, columns=OBSERVER).fillna(0.0).to_numpy()
        c = m[m["quantity"] == f"{q}_ci95"].pivot(index="trader", columns="observer", values="value")
        CI[q] = c.reindex(index=TRADER, columns=OBSERVER).astype(object).fillna("[0, 0]").to_numpy().tolist()

    g = pd.read_csv(C / "table_c_equilibrium_grid.csv")
    g = g[g["reference_set"] == REF].sort_values(["spec", "g_dir", "kappa_over_L", "w_over_G"])
    sup_table: list[str] = []

    def sid(s: str) -> int:
        if s not in sup_table:
            sup_table.append(s)
        return sup_table.index(s)

    grids, max_gap = {}, 0.0
    for (spec, gdir), d in g.groupby(["spec", "g_dir"]):
        assert len(d) == len(KAPPA_GRID) * len(W_GRID)
        assert np.allclose(d["kappa_over_L"].to_numpy(), np.repeat(KAPPA_GRID, len(W_GRID)))
        assert np.allclose(d["w_over_G"].to_numpy(), np.tile(W_GRID, len(KAPPA_GRID)))
        xs = d[[f"x_{t}" for t in TRADER]].to_numpy()
        ys = d[[f"y_{o}" for o in OBSERVER]].to_numpy()
        # independent check: each embedded profile is a Nash equilibrium of the stated payoffs
        for (k, w), x, y in zip(d[["kappa_over_L", "w_over_G"]].to_numpy(), xs, ys):
            A, B = payoff_matrices(X[SPEC_X[spec]], kb, k, w, gdir)
            gap = max((A @ y).max() - x @ A @ y, (x @ B).max() - x @ B @ y)
            max_gap = max(max_gap, gap)
        grids[f"{spec}|{gdir:g}"] = {
            "x": np.round(xs, 4).tolist(), "y": np.round(ys, 4).tolist(),
            "n": d["n_extreme_equilibria"].astype(int).tolist(),
            "ts": [sid(s) for s in d["trader_supports_all_eq"]],
            "os": [sid(s) for s in d["observer_supports_all_eq"]],
        }
    assert max_gap < 1e-7, f"embedded profile is not an equilibrium (gap {max_gap})"

    data = {"sample": "Non-US test cohort", "reference_set": REF, "n_wallets": n_wallets,
            "traders": TRADER, "observers": OBSERVER, "kbar": np.round(kb, 4).tolist(),
            "X": {k: np.round(v, 4).tolist() for k, v in X.items()}, "ci": CI,
            "kappa_grid": np.round(KAPPA_GRID, 4).tolist(), "w_grid": np.round(W_GRID, 4).tolist(),
            "grids": grids, "supports": sup_table}
    OUT.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE.read_text().replace("__GAME_DATA__", json.dumps(data, separators=(",", ":")))
    out = OUT / "catch_me_if_you_can_3x4.html"
    out.write_text(html)
    print(f"wrote {out} ({out.stat().st_size / 1e3:.0f} kB); grids {list(grids)}; max best-response gap {max_gap:.2e}")


if __name__ == "__main__":
    main()
