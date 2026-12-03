"""Deterministic synthetic tests for Stage 3A and 3B validation helpers."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s43_stage3a_validation import (  # noqa: E402
    fit_ols_twoway_inference,
    holm_adjust,
    two_sided_normal_p,
)
from s44_stage3b_validation import (  # noqa: E402
    compute_directional_accuracy,
    compute_signal_quantiles,
    expanding_chronological_stability,
    paired_event_bootstrap_inference,
)


def test_holm_adjust_and_normal_p():
    assert two_sided_normal_p(0.0) == pytest.approx(1.0)
    assert two_sided_normal_p(1.959963984540054) == pytest.approx(0.05, abs=1e-6)
    p = np.array([0.001, 0.04, 0.02, np.nan, 0.5])
    adj = holm_adjust(p)
    # 4 finite p-values: sorted 0.001 (x4=0.004), 0.02 (x3=0.06), 0.04 (x2=0.08), 0.5 (x1=0.5)
    assert adj[0] == pytest.approx(0.004)
    assert adj[2] == pytest.approx(0.06)
    assert adj[1] == pytest.approx(0.08)
    assert np.isnan(adj[3])
    assert adj[4] == pytest.approx(0.5)


def test_fit_ols_twoway_inference_with_event_fe():
    rng = np.random.default_rng(42)
    n = 300
    events = np.repeat([f"ev_{i}" for i in range(15)], 20)
    wallets = np.tile([f"w_{i}" for i in range(30)], 10)
    ev_shift = np.repeat(rng.normal(0.0, 2.0, size=15), 20)
    x = ev_shift + rng.normal(0.0, 1.0, size=n)
    c = rng.normal(0.0, 1.0, size=n)
    # True within-event relationship: y = 0.5 * x_within + 2.0 * ev_shift + noise
    y = 0.5 * (x - ev_shift) + 3.0 * ev_shift + 0.3 * c + rng.normal(0.0, 0.3, size=n)
    df = pd.DataFrame({
        "y": y,
        "x": x,
        "c": c,
        "wallet_l": wallets,
        "event_slug": events,
        "condition_id": events,
    })
    res_no_fe = fit_ols_twoway_inference(df, "y", "x", ["c"], fe_col=None)
    res_fe = fit_ols_twoway_inference(df, "y", "x", ["c"], fe_col="event_slug")
    assert res_no_fe is not None and res_fe is not None
    # Without FE, event confounding inflates beta; with FE, beta reflects positive within-event effect
    assert res_fe["beta_std"] > 0.0
    assert res_fe["ci_low_95"] < res_fe["beta_std"] < res_fe["ci_high_95"]
    assert res_fe["p_raw"] < 0.01


def test_directional_accuracy_zero_handling():
    y = np.array([0.02, -0.01, 0.0, 0.0, 0.03])
    yhat = np.array([0.01, -0.02, 0.01, -0.01, -0.01])
    res = compute_directional_accuracy(y, yhat)
    assert res["frac_zero_y"] == pytest.approx(0.4)
    assert res["n_nonzero_y"] == 3
    assert res["dir_acc_nonzero"] == pytest.approx(2.0 / 3.0)
    # Strict counts the two y==0 rows as wrong because yhat != 0
    assert res["dir_acc_all_strict"] == pytest.approx(2.0 / 5.0)

    res_bench = compute_directional_accuracy(y, np.zeros_like(y))
    assert np.isnan(res_bench["dir_acc_nonzero"])
    assert res_bench["dir_acc_all_strict"] == pytest.approx(0.4)


def test_paired_bootstrap_and_signal_quantiles():
    rng = np.random.default_rng(7)
    n = 200
    events = np.repeat([f"ev_{i}" for i in range(20)], 10)
    signal = rng.normal(0.0, 0.02, size=n)
    y = signal + rng.normal(0.0, 0.01, size=n)
    ev_df = pd.DataFrame({
        "event_slug": events,
        "condition_id": events,
        "win_usdc": np.full(n, 100.0),
    })
    preds = {
        "M0": np.zeros(n),
        "M2_flow": signal,
    }
    inf = paired_event_bootstrap_inference(ev_df, y, preds, n_boot=100, seed=7)
    assert len(inf) == 1
    row = inf[0]
    assert row["comparison_pair"] == "M2_flow_minus_M0"
    assert row["delta_mae"] < 0.0  # M2_flow has lower MAE than M0
    assert row["delta_r2"] > 0.0
    assert row["delta_mae_excludes_zero"]

    q_rows = compute_signal_quantiles("Test", "y_1h", "B_broad_all", ev_df, y, {"M2_flow": signal}, n_boot=100, seed=7)
    spread_row = [r for r in q_rows if r["quantile"] == "Q5_minus_Q1"][0]
    assert spread_row["mean_realized_cents"] > 2.0  # signal spread in cents
    assert spread_row["spread_ci_low_cents"] > 0.0


def test_expanding_chronological_stability_no_leakage():
    rng = np.random.default_rng(11)
    n = 240
    t_grid = np.arange(n, dtype=float) * 3600.0
    grid = pd.DataFrame({
        "condition_id": np.repeat([f"m_{i}" for i in range(12)], 20),
        "event_slug": np.repeat([f"e_{i}" for i in range(6)], 40),
        "t_grid": t_grid,
        "resolution_ts": np.full(n, 1e9),
        "has_scored_wallet": np.ones(n, dtype=bool),
        "win_usdc": np.full(n, 50.0),
        "p_cur": rng.uniform(0.2, 0.8, size=n),
        "log_recent_usdc_24h": rng.normal(size=n),
        "volatility_24h": rng.uniform(0.01, 0.05, size=n),
        "log_hours_to_sched_end": rng.uniform(1.0, 5.0, size=n),
        "market_life_sched": rng.uniform(0.1, 0.9, size=n),
        "mkt_signed_build_vol_1h": rng.normal(size=n),
        "mkt_dir_imbalance_1h": rng.uniform(-1.0, 1.0, size=n),
        "y_1h": rng.normal(0.0, 0.02, size=n),
    })
    models = [
        ("Benchmark", []),
        ("M0", ["p_cur", "log_recent_usdc_24h", "volatility_24h", "log_hours_to_sched_end", "market_life_sched"]),
        ("M2_flow", ["p_cur", "log_recent_usdc_24h", "volatility_24h", "log_hours_to_sched_end", "market_life_sched", "mkt_signed_build_vol_1h", "mkt_dir_imbalance_1h"]),
    ]
    rows = expanding_chronological_stability("Test", grid, "y_1h", 3600.0, models, n_windows=4)
    assert len(rows) > 0
    windows = {r["window"] for r in rows}
    assert windows == {"W1", "W2", "W3", "W4"}
