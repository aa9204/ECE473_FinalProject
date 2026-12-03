from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s33_phase1e_results import (  # noqa: E402
    average_by_wallet,
    event_block_persistence,
    finite_label_permutation_pvalue,
)


def test_average_by_wallet_requires_observations():
    d = pd.DataFrame([
        {"wallet": "w1", "condition_id": "m1", "gross_pnl": 2.0,
         "gross_capital": 10.0, "event_slug": "e1", "score": 0.4},
        {"wallet": "w1", "condition_id": "m2", "gross_pnl": -1.0,
         "gross_capital": 10.0, "event_slug": "e1", "score": 0.6},
        {"wallet": "w2", "condition_id": "m3", "gross_pnl": 3.0,
         "gross_capital": 10.0, "event_slug": "e2", "score": -0.2},
    ])
    got = average_by_wallet(d, "gross_pnl", "gross_capital", "score", min_markets=2)
    assert got.loc["w1", "n_markets"] == 2
    assert got.loc["w1", "gross_roi"] == 0.05
    assert "w2" not in got.index


def test_event_block_persistence_returns_finite_summary():
    d = pd.DataFrame([
        {"wallet": "w1", "condition_id": "m1", "gross_pnl": 4.0,
         "gross_capital": 10.0, "event_slug": "e1", "score": 0.8},
        {"wallet": "w1", "condition_id": "m2", "gross_pnl": 2.0,
         "gross_capital": 10.0, "event_slug": "e2", "score": 0.7},
        {"wallet": "w2", "condition_id": "m3", "gross_pnl": -2.0,
         "gross_capital": 10.0, "event_slug": "e3", "score": -0.3},
        {"wallet": "w2", "condition_id": "m4", "gross_pnl": -1.0,
         "gross_capital": 10.0, "event_slug": "e4", "score": -0.2},
        {"wallet": "w3", "condition_id": "m5", "gross_pnl": 1.0,
         "gross_capital": 10.0, "event_slug": "e5", "score": 0.2},
        {"wallet": "w3", "condition_id": "m6", "gross_pnl": 1.0,
         "gross_capital": 10.0, "event_slug": "e6", "score": 0.2},
    ])
    summary = event_block_persistence(
        d, "score", "gross_pnl", "gross_capital",
        min_markets=2, n_boot=100, seed=123,
    )
    assert np.isfinite(summary["rho"])
    assert np.isfinite(summary["gap"])
    assert np.isfinite(summary["rho_ci_low"])
    assert np.isfinite(summary["rho_ci_high"])
    assert np.isfinite(summary["gap_ci_low"])
    assert np.isfinite(summary["gap_ci_high"])


def test_finite_label_permutation_never_zero_and_is_reproducible():
    scores = np.array([0.9, 0.1, -0.2, -0.8])
    outcomes = np.array([0.7, 0.2, -0.1, -0.6])
    p1 = finite_label_permutation_pvalue(scores, outcomes, n_sims=99, seed=314)
    p2 = finite_label_permutation_pvalue(scores, outcomes, n_sims=99, seed=314)
    assert np.isclose(p1, p2)
    assert p1 > 0
