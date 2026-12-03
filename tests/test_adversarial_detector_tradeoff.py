"""Targeted chronological validation tests for adversarial detector trade-off."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adversarial_detector_tradeoff import (  # noqa: E402
    _simulate_entered_rotation,
    _simulate_resolved_rotation,
    _simulate_score_triggered_rotation,
    evaluate_full_cohort_pit,
)


def _make_universe():
    markets = pd.DataFrame([
        {"condition_id": f"m{i}", "event_slug": f"e{i}", "question": f"Q{i}",
         "closed_ts": 100.0 * i, "resolution_ts": 100.0 * i, "end_ts": 50.0}
        for i in range(1, 6)
    ])
    # 4 wallets with varying ROIs in m1..m4, plus m5 resolving at 500
    specs = {
        "w_star": [0.30, 0.35, 0.32, 0.34, 0.40],
        "w_mid1": [0.05, -0.04, 0.02, -0.01, 0.03],
        "w_mid2": [-0.05, 0.04, -0.02, 0.01, -0.02],
        "w_zero": [0.10, 0.10, 0.10, 0.10, 0.10],
    }
    pos_rows = []
    ex_rows = []
    for w, rois in specs.items():
        for i, r in enumerate(rois, start=1):
            entry = 100.0 * i - 50.0  # 50, 150, 250, 350, 450
            # Put one execution for w_star at exact resolution ts=300.0 (m3)
            ts_exec = 300.0 if (w == "w_star" and i == 4) else entry
            pos_rows.append({
                "wallet": w, "condition_id": f"m{i}", "direction": 1,
                "entry_ts": ts_exec, "exit_ts": 100.0 * i - 10.0,
                "entry_price": 0.5, "gross_capital": 100.0, "gross_pnl": 100.0 * r,
                "gross_roi": r, "volume_usdc": 100.0, "n_exec": 1, "complete": True,
                "outcome0": 1, "winning_index": 0, "correct": int(r > 0),
            })
            ex_rows.append({
                "wallet": w, "condition_id": f"m{i}", "timestamp": ts_exec,
                "side": "BUY", "usdc": 100.0, "role": "taker", "p0": 0.5,
            })
    return markets, pd.DataFrame(pos_rows), pd.DataFrame(ex_rows)


def test_pit_strict_availability_and_no_future_leakage():
    markets, positions, executions = _make_universe()
    res1 = evaluate_full_cohort_pit(
        executions, positions, markets,
        prior_positions=positions, prior_markets=markets, min_ks=(2, 3),
    )
    ex1 = res1["executions"]

    # At ts=300.0 (exact closed_ts of m3), w_star only has m1, m2 -> n_markets_pit == 2.
    r300 = ex1[(ex1["wallet"] == "w_star") & (ex1["timestamp"] == 300.0)].iloc[0]
    assert r300["n_markets_pit"] == 2

    # At ts=150.0 (only m1 resolved), n_markets_pit == 1 -> roi_t_pit must be NaN.
    r150 = ex1[(ex1["wallet"] == "w_star") & (ex1["timestamp"] == 150.0)].iloc[0]
    assert r150["n_markets_pit"] == 1
    assert np.isnan(r150["roi_t_pit"])

    # Zero-variance wallet must have NaN roi_t_pit even when n_markets_pit >= 3.
    rz = ex1[(ex1["wallet"] == "w_zero") & (ex1["n_markets_pit"] >= 3)]
    assert rz["roi_t_pit"].isna().all()

    # Perturb future m5 outcomes (closed_ts=500): all scores and p90 flags at ts < 500 must be unchanged.
    pos_mod = positions.copy()
    pos_mod.loc[pos_mod["condition_id"] == "m5", "gross_pnl"] = -99.0
    pos_mod.loc[pos_mod["condition_id"] == "m5", "gross_roi"] = -0.99
    res2 = evaluate_full_cohort_pit(
        executions, pos_mod, markets,
        prior_positions=pos_mod, prior_markets=markets, min_ks=(2, 3),
    )
    ex2 = res2["executions"]
    mask_pre = ex1["timestamp"] < 500.0
    np.testing.assert_allclose(
        ex1.loc[mask_pre, "roi_t_pit"], ex2.loc[mask_pre, "roi_t_pit"], equal_nan=True
    )
    assert np.array_equal(
        res1["p90_flags"][("roi_t", 3)][mask_pre.to_numpy()],
        res2["p90_flags"][("roi_t", 3)][mask_pre.to_numpy()],
    )


def test_mechanical_rotation_policies():
    # 6 markets entered sequentially; each resolves 150s after entry.
    df = pd.DataFrame({
        "condition_id": [f"m{i}" for i in range(6)],
        "entry_ts": [100.0 * i for i in range(6)],
        "outcome_available_ts": [100.0 * i + 150.0 for i in range(6)],
        "gross_roi": [0.20, 0.22, 0.25, 0.21, 0.24, 0.23],
    })
    # For k=3: entered rotation allows at most 2 markets/identity -> ceil(6/2) = 3 identities.
    assert _simulate_entered_rotation(df, k=3) == 3
    # Resolved rotation allows <2 resolved markets before entry -> <= entered rotation.
    res_ids = _simulate_resolved_rotation(df, k=3)
    assert 1 <= res_ids <= 3

    # Score-triggered rotation with low threshold (0.0) rotates once n>=3 resolved and ROI_t >= 0.0
    distinct_avail = np.sort(df["outcome_available_ts"].unique())
    thresh = np.zeros(len(distinct_avail) + 1)
    scr_ids = _simulate_score_triggered_rotation(df, k=3, p90_thresh_by_state=thresh, distinct_avail=distinct_avail)
    assert 1 <= scr_ids <= res_ids
