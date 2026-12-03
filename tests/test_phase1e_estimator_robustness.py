from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s34_phase1e_estimator_robustness import (  # noqa: E402
    add_entry_price_adjustment,
    apply_training_winsorization,
    build_training_scores,
    capital_weighted_mean,
    capital_weighted_sampling_variance,
    common_sample,
    fixed_split,
    original_roi_tstat,
    paired_event_bootstrap,
    posterior_score,
    spearman,
    training_binary_performance,
    winsor_bounds,
)


def test_original_tstat_returns_undefined_for_zero_or_near_zero_variance():
    assert np.isnan(original_roi_tstat([0.2, 0.2, 0.2]))
    assert np.isnan(original_roi_tstat([1.0, 1.0 + 1e-14]))
    assert np.isfinite(original_roi_tstat([0.1, 0.2, 0.3]))
    assert np.isnan(original_roi_tstat([0.1]))


def test_training_only_winsor_thresholds_do_not_depend_on_evaluation_extreme():
    lo, hi = winsor_bounds([0, 1, 2, 3, 4], .2, .8)
    clipped = apply_training_winsorization([0, 1, 2, 3, 4], [-100, 1, 2, 3, 100],
                                           .2, .8)
    assert (lo, hi) == (0.8, 3.2)
    assert clipped[0] == lo
    assert clipped[-1] == hi


def test_capital_weighted_roi_and_its_sampling_variance():
    values, capital = [0.1, 1.0], [99.0, 1.0]
    assert np.isclose(capital_weighted_mean(values, capital), .109)
    variance = capital_weighted_sampling_variance(values, capital)
    assert np.isfinite(variance) and variance >= 0
    assert capital_weighted_sampling_variance([.1, .2], [1, 1]) == pytest.approx(
        np.var([.1, .2], ddof=1) / 2
    )


def test_zero_prior_variance_returns_prior_mean_without_artificial_ranks():
    rows = pd.DataFrame({
        "wallet": ["a"] * 5 + ["b"] * 5,
        "condition_id": [f"m{i}" for i in range(10)],
        "gross_roi": [0.1] * 10,
        "gross_capital": [10.0] * 10,
        "gross_pnl": [1.0] * 10,
        "entry_price": [.4] * 10,
    })
    scores, prior = build_training_scores(rows)
    assert prior["prior_variance"] == 0
    assert scores["score"].nunique() == 1
    assert (scores["reliability"] == 0).all()
    assert posterior_score(.2, 1, .1, 0) == (.1, 0)
    assert np.isnan(spearman(scores["score"], [1, 2])[0])


def test_identical_common_sample_excludes_non_estimable_method_by_design():
    scores = {
        "mean": pd.DataFrame({"wallet": ["a", "b", "c"], "score": [1, 2, 3]}),
        "eb": pd.DataFrame({"wallet": ["a", "b"], "score": [2, 3]}),
    }
    targets = pd.DataFrame({"future_roi": [1, 2, 3]}, index=["a", "b", "c"])
    aligned, wallets = common_sample(scores, targets)
    assert wallets == ["a", "b"]
    assert aligned["mean"].index.tolist() == aligned["eb"].index.tolist()


def test_entry_price_adjustment_uses_training_benchmark_only():
    train = pd.DataFrame({
        "wallet": ["a", "a", "a", "a", "a"],
        "condition_id": [f"t{i}" for i in range(5)],
        "gross_roi": [0.0, .1, .2, .3, .4],
        "gross_capital": [10.0] * 5,
        "gross_pnl": [0, 1, 2, 3, 4],
        "entry_price": [.05, .06, .07, .08, .09],
    })
    evaluation = pd.DataFrame({
        "wallet": ["a"], "condition_id": ["e1"], "gross_roi": [100.0],
        "gross_capital": [10.0], "gross_pnl": [1000.0], "entry_price": [.07],
    })
    tr, ev, benchmark = add_entry_price_adjustment(train, evaluation)
    bucket = np.searchsorted(benchmark["cutpoints"], .07, side="right")
    assert ev["adjusted_roi"].iloc[0] == pytest.approx(
        100 - benchmark["bucket_means"][bucket]
    )
    assert len(tr) == len(train)


def test_fixed_split_enforces_strict_outcome_availability():
    markets = pd.DataFrame({
        "condition_id": ["m1", "m2", "m3", "m4"],
        "event_slug": ["e1", "e2", "e3", "e4"],
        "resolution_ts": [10, 20, 30, 40],
        "closed_ts": [11, 21, 31, 41],
    })
    positions = pd.DataFrame({
        "wallet": ["a"] * 4, "condition_id": ["m1", "m2", "m3", "m4"],
        "entry_ts": [5, 15, 21, 42], "gross_pnl": [1] * 4,
        "gross_capital": [10] * 4, "gross_roi": [.1] * 4, "complete": [True] * 4,
    })
    training, evaluation, _ = fixed_split(markets, positions, .5)
    assert set(training["condition_id"]) == {"m1", "m2"}
    assert set(evaluation["condition_id"]) == {"m4"}
    assert (evaluation["entry_ts"] > evaluation["latest_training_available_ts"]).all()


def test_binary_performance_aligns_contract_direction_to_outcome_and_entry_price():
    markets = pd.DataFrame({
        "condition_id": ["m1", "m2"], "outcome0": [1, 0]
    })
    executions = pd.DataFrame({
        "wallet": ["a", "a"], "condition_id": ["m1", "m2"],
        "opening_quantity": [10, 10], "exposure_after": [10, -10],
        "p0": [.6, .3],
    })
    got = training_binary_performance(executions, markets)
    assert got.loc[got["condition_id"].eq("m1"), "predictive_performance"].iloc[0] == .4
    assert got.loc[got["condition_id"].eq("m2"), "predictive_performance"].iloc[0] == .3


def test_paired_event_bootstrap_returns_shared_sample_intervals():
    rows = pd.DataFrame([
        {"wallet": w, "condition_id": f"{event}-{w}", "event_slug": event,
         "gross_pnl": roi, "gross_capital": 1.0}
        for event, vals in [("e1", [1, 0, .5]), ("e2", [2, 1, .2]),
                            ("e3", [3, 2, .8])]
        for w, roi in zip(["a", "b", "c"], vals)
    ])
    score_map = {
        "one": pd.DataFrame({"score": [1.0, 0.0, .5]}, index=["a", "b", "c"]),
        "two": pd.DataFrame({"score": [0.0, 1.0, .5]}, index=["a", "b", "c"]),
    }
    ci, paired = paired_event_bootstrap(rows, score_map, n_boot=20, seed=4)
    assert set(ci) == {"one", "two"}
    assert ("one", "two") in paired
    assert len(paired[("one", "two")]) == 2
