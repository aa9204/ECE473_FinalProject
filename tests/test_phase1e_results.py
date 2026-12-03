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
    high_low_gap,
    normal_one_sided_p,
    spearman,
    fixed_pre_q1,
    resample_event_rows,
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


def test_high_low_roi_gap_uses_historical_clipping_bounds():
    d = pd.DataFrame({
        "score": [0.1, 0.2, 0.3],
        "gross_roi": [-20.0, 0.0, 20.0],
    })
    # Terciles have one wallet each; ROI is clipped to [-1, 5].
    assert high_low_gap(d) == 6.0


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


def test_event_bootstrap_preserves_repeated_cluster_draws():
    rows = pd.DataFrame([
        {"event_slug": "e1", "condition_id": "m1", "wallet": "w1"},
        {"event_slug": "e2", "condition_id": "m2", "wallet": "w2"},
    ])
    draw = resample_event_rows(rows, np.array(["e1", "e1"]))
    assert len(draw) == 2
    assert draw["event_slug"].tolist() == ["e1", "e1"]
    assert draw["condition_id"].nunique() == 2


def test_finite_label_permutation_never_zero_and_is_reproducible():
    scores = np.array([0.9, 0.1, -0.2, -0.8])
    outcomes = np.array([0.7, 0.2, -0.1, -0.6])
    p1 = finite_label_permutation_pvalue(scores, outcomes, n_sims=99, seed=314)
    p2 = finite_label_permutation_pvalue(scores, outcomes, n_sims=99, seed=314)
    assert np.isclose(p1, p2)
    assert p1 > 0


def test_positive_alternative_pvalue_respects_correlation_direction():
    n = 30
    increasing = np.arange(n, dtype=float)
    decreasing = increasing[::-1]
    zero_rho, _ = spearman(np.arange(4), np.array([2, 4, 1, 3]))
    assert spearman(increasing, increasing)[0] > 0.99
    assert spearman(increasing, decreasing)[0] < -0.99
    assert normal_one_sided_p(0.9, n) < 0.001
    assert normal_one_sided_p(-0.9, n) > 0.999
    assert abs(zero_rho) < 1e-12
    assert normal_one_sided_p(zero_rho, 4) == 0.5
    assert finite_label_permutation_pvalue(
        increasing, increasing, n_sims=999, seed=3
    ) < 0.01
    assert finite_label_permutation_pvalue(
        increasing, decreasing, n_sims=999, seed=3
    ) > 0.95


def test_fixed_pre_scores_exclude_evaluation_decisions_before_outcome_availability():
    pre_markets = pd.DataFrame([
        {"condition_id": f"p{i}", "closed_ts": 100 + i, "resolution_ts": 100 + i,
         "event_slug": f"pe{i}"}
        for i in range(5)
    ])
    pre_positions = pd.DataFrame([
        {"wallet": wallet, "condition_id": f"p{i}", "gross_roi": roi,
         "gross_pnl": roi * 10, "gross_capital": 10.0, "capital": 10.0,
         "roi": roi, "complete": True}
        for wallet, offset in (("w1", 0.0), ("w2", 0.1), ("w3", -0.1))
        for i, roi in enumerate([0.1 + offset, 0.2 + offset, -0.1 + offset,
                                 0.05 + offset, 0.15 + offset])
    ])
    test_markets = pd.DataFrame([
        {"condition_id": f"t{i}", "resolution_ts": 500 + i, "event_slug": f"te{i}"}
        for i in range(4)
    ])
    test_positions = pd.DataFrame([
        {"wallet": wallet, "condition_id": f"t{i}", "entry_ts": entry,
         "gross_roi": roi, "gross_pnl": roi * 10, "gross_capital": 10.0,
         "capital": 10.0, "complete": True}
        for wallet, offset in (("w1", 0.0), ("w2", 0.1), ("w3", -0.1))
        for i, (entry, roi) in enumerate(
            [(90, 0.9), (300, 0.2 + offset), (301, 0.1 + offset),
             (302, 0.15 + offset)]
        )
    ])
    result = fixed_pre_q1(
        pre_markets, pre_positions, test_markets, test_positions,
    )
    assert result["eval_positions_before_or_at_training_availability"] == 3
    assert result["eval_positions_after_training_availability"] == 9
    assert result["rho_n"] == 3
