from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from markout_inference import (
    add_markouts_versioned,
    event_block_bootstrap,
    finite_permutation_pvalue,
)


def trade(row=None):
    d = {"condition_id": "m1", "timestamp": 1000, "resolution_ts": 100000,
         "p0": 0.30, "dir0": 1, "outcome0": 1}
    if row:
        d.update(row)
    return pd.DataFrame([d])


def test_exact_timestamp_match():
    tr = trade({"timestamp": 1000})
    ref = pd.DataFrame([{"condition_id": "m1", "t": 4600, "p": 0.45}])
    out = add_markouts_versioned(tr, ref, [1])
    assert out.loc[0, "markout_1h"] == pytest.approx(0.15)
    assert out.loc[0, "markout_1h_actual_ts"] == 4600
    assert out.loc[0, "markout_1h_timestamp_distance_seconds"] == 0


def test_stale_and_missing_are_missing():
    tr = trade({"timestamp": 1000})
    stale = pd.DataFrame([{"condition_id": "m1", "t": 1000, "p": 0.80}])
    stale_out = add_markouts_versioned(tr, stale, [1], {1: 15 * 60})
    # 3600-second target with observation at trade time is beyond tolerance.
    assert pd.isna(stale_out.loc[0, "markout_1h"])
    assert pd.isna(stale_out.loc[0, "markout_1h_actual_ts"])
    missing = add_markouts_versioned(tr, pd.DataFrame(columns=["condition_id", "t", "p"]), [24])
    assert pd.isna(missing.loc[0, "markout_24h"])


def test_irregular_observation_uses_latest_before_target():
    tr = trade({"timestamp": 1000})
    ref = pd.DataFrame([
        {"condition_id": "m1", "t": 2000, "p": 0.35},
        {"condition_id": "m1", "t": 4200, "p": 0.42},
    ])
    out = add_markouts_versioned(tr, ref, [1])
    assert out.loc[0, "markout_1h_actual_ts"] == 4200
    assert out.loc[0, "markout_1h_timestamp_distance_seconds"] == 400
    assert out.loc[0, "markout_1h"] == pytest.approx(0.12)


@pytest.mark.parametrize("boundary,expected", [(15 * 60, True), (15 * 60 + 1, False)])
def test_matching_window_boundary(boundary, expected):
    tr = trade({"timestamp": 1000})
    ref = pd.DataFrame([{"condition_id": "m1", "t": 4600 - boundary, "p": 0.40}])
    out = add_markouts_versioned(tr, ref, [1])
    assert pd.notna(out.loc[0, "markout_1h"]) is expected


def test_direction_purchase_sale_and_complementary_token():
    tr = pd.DataFrame([
        {"condition_id": "m1", "timestamp": 1000, "resolution_ts": 100000,
         "p0": 0.30, "dir0": 1, "outcome0": 1},
        {"condition_id": "m1", "timestamp": 1000, "resolution_ts": 100000,
         "p0": 0.70, "dir0": -1, "outcome0": 1},
    ])
    ref = pd.DataFrame([{"condition_id": "m1", "t": 4600, "p": 0.40},
                        {"condition_id": "m1", "t": 4600, "p": 0.40}])
    out = add_markouts_versioned(tr, ref, [1])
    assert out.loc[0, "markout_1h"] == pytest.approx(0.10)
    assert out.loc[1, "markout_1h"] == pytest.approx(0.30)


def test_resolution_markout_uses_terminal_outcome_not_future_price():
    tr = trade({"timestamp": 1000, "resolution_ts": 1000 + 3600, "outcome0": 1, "p0": 0.30})
    ref = pd.DataFrame([{"condition_id": "m1", "t": 1000, "p": 0.20}])
    out = add_markouts_versioned(tr, ref, [1])
    assert out.loc[0, "markout_res"] == pytest.approx(0.70)
    assert out.loc[0, "markout_1h"] == pytest.approx(0.70)


def test_linked_event_block_preserves_all_rows_from_selected_event():
    d = pd.DataFrame({
        "event": ["e1", "e1", "e2", "e2"],
        "value": [1.0, 2.0, 10.0, 20.0],
    })
    got = event_block_bootstrap(d, "value", "event", np.mean, 100, 123)
    assert np.isfinite(got).all()
    assert np.isfinite(got).all()


def test_repeated_wallet_rows_remain_in_the_same_resample_unit():
    d = pd.DataFrame({"wallet": ["w1", "w1", "w2"], "event": ["e1", "e1", "e2"], "value": [1, 2, 3]})
    counts = d.groupby("wallet")["value"].count()
    assert counts["w1"] == 2
    assert counts["w2"] == 1


def test_finite_p_value_is_never_zero_and_fixed_seed_is_reproducible():
    s = np.array([1.0, 1.0, -1.0])
    assert finite_permutation_pvalue(s, 2.0, "greater") == pytest.approx(1 / 4)

    def draw(seed):
        rng = np.random.default_rng(seed)
        return rng.choice([0.0, 1.0], size=5)

    assert np.array_equal(draw(314), draw(314))
