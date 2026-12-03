"""Deterministic synthetic regression tests for Stage 2 anticipatory and reactive skill."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from stage2_prices import (
    attach_stage2_prices,
    build_market_price_series,
    calibrate_move_threshold,
    compute_market_backward_moves,
    detect_price_movement_events,
)
from stage2_skill import (
    aggregate_to_market_level,
    assign_trading_contexts,
    classify_reactive_responses,
    enforce_evaluation_chronology,
    filter_exposure_increasing,
    fit_and_apply_momentum_benchmark,
    holm_bonferroni,
    wallet_scores_from_markets,
)
from s33_phase1e_results import resample_event_rows


def _make_exec(cid, tx, ts, wallet, role, p0, dir0, usdc=100.0, build_qty=10.0, res_ts=200000):
    return {
        "condition_id": cid,
        "tx_hash": tx,
        "timestamp": ts,
        "wallet": wallet,
        "role": role,
        "p0": p0,
        "dir0": dir0,
        "usdc": usdc,
        "build_quantity": build_qty,
        "resolution_ts": res_ts,
    }


def test_deduplication_and_own_execution_exclusion():
    """Maker+taker in same tx_hash are deduplicated; wallet's own tx_hash (both sides) is excluded."""
    execs = pd.DataFrame([
        # t=1000: other wallet trade at p0=0.40
        _make_exec("m1", "tx1", 1000, "w_other1", "taker", 0.40, 1),
        _make_exec("m1", "tx1", 1000, "w_other2", "maker", 0.40, -1),
        # t=1100: target wallet w1 is MAKER in tx2 at p0=0.45 (must be excluded for w1!)
        _make_exec("m1", "tx2", 1100, "w_other3", "taker", 0.45, 1),
        _make_exec("m1", "tx2", 1100, "w1", "maker", 0.45, -1),
        # t=1200: target wallet w1 trades as TAKER in tx3 at p0=0.52, dir0=+1
        _make_exec("m1", "tx3", 1200, "w1", "taker", 0.52, 1),
        _make_exec("m1", "tx3", 1200, "w_other4", "maker", 0.52, -1),
        # t=4800 (t=1200 + 3600): forward trade by w1 (excluded) and t=4700 by others (used!)
        _make_exec("m1", "tx4", 4700, "w_other5", "taker", 0.70, 1),
        _make_exec("m1", "tx5", 4800, "w1", "taker", 0.90, 1),
    ])
    ref_df, wallet_txs = build_market_price_series(execs)
    # 5 unique tx_hashes, not 8 rows
    assert len(ref_df) == 5
    assert "tx2" in wallet_txs[("m1", "w1")]

    target = execs[execs["tx_hash"] == "tx3"].iloc[[0]].copy()
    out = attach_stage2_prices(
        target,
        ref_df,
        wallet_txs,
        pre_tolerance_sec=900,
        forward_tolerances_sec={1: 900},
        lookback_hours=(1,),
        exclude_own_tx=True,
    )
    # p_pre must skip tx2 (t=1100, where w1 was maker) and match tx1 (t=1000, p=0.40)
    assert out["p_pre"].iloc[0] == pytest.approx(0.40)
    # p_fwd_1h must skip tx5 (t=4800, w1's own trade) and match tx4 (t=4700, p=0.70)
    assert out["p_fwd_1h"].iloc[0] == pytest.approx(0.70)
    # A_1h = dir0 * (0.70 - 0.40) = +0.30; exec_markout_1h = +1 * (0.70 - 0.52) = +0.18
    assert out["A_1h"].iloc[0] == pytest.approx(0.30)
    assert out["exec_markout_1h"].iloc[0] == pytest.approx(0.18)


def test_outcome_token_orientation_and_direction():
    """Negative dir0 (selling outcome 0 / buying outcome 1) flips sign of A and exec_markout."""
    execs = pd.DataFrame([
        _make_exec("m1", "tx1", 1000, "w_other", "taker", 0.60, 1),
        _make_exec("m1", "tx2", 1100, "w1", "taker", 0.58, -1),
        _make_exec("m1", "tx3", 4700, "w_other", "taker", 0.40, -1),
    ])
    ref_df, wallet_txs = build_market_price_series(execs)
    target = execs[execs["tx_hash"] == "tx2"].copy()
    out = attach_stage2_prices(
        target, ref_df, wallet_txs, pre_tolerance_sec=900, forward_tolerances_sec={1: 900}, lookback_hours=(1,)
    )
    # Price fell 0.60 -> 0.40, dir0 = -1 => A_1h = -1 * (0.40 - 0.60) = +0.20
    assert out["A_1h"].iloc[0] == pytest.approx(0.20)
    assert out["exec_markout_1h"].iloc[0] == pytest.approx(0.18)


def test_missing_stale_and_no_outcome_substitution():
    """Stale prices and horizons >= resolution_ts remain NaN (never substituted with outcome0)."""
    execs = pd.DataFrame([
        _make_exec("m1", "tx1", 100, "w_other", "taker", 0.50, 1, res_ts=4000),
        _make_exec("m1", "tx2", 2000, "w1", "taker", 0.52, 1, res_ts=4000),
        _make_exec("m1", "tx3", 3900, "w_other", "taker", 0.80, 1, res_ts=4000),
    ])
    ref_df, wallet_txs = build_market_price_series(execs)
    target = execs[execs["tx_hash"] == "tx2"].copy()
    out = attach_stage2_prices(
        target, ref_df, wallet_txs, pre_tolerance_sec=900, forward_tolerances_sec={1: 900}, lookback_hours=(1,)
    )
    # 2000 - 100 = 1900 > 900 -> p_pre is NaN; 2000 + 3600 = 5600 >= 4000 -> p_fwd_1h is NaN
    assert np.isnan(out["p_pre"].iloc[0])
    assert np.isnan(out["p_fwd_1h"].iloc[0])
    assert np.isnan(out["A_1h"].iloc[0])


def test_exposure_increasing_filter():
    """Only build_quantity > 0 executions are retained."""
    df = pd.DataFrame([
        {"build_quantity": 10.0, "position_action": "opening"},
        {"build_quantity": 5.0, "position_action": "increasing"},
        {"build_quantity": 2.0, "position_action": "reversing"},
        {"build_quantity": 0.0, "position_action": "reducing"},
        {"build_quantity": 0.0, "position_action": "closing"},
    ])
    kept = filter_exposure_increasing(df)
    assert len(kept) == 3
    assert set(kept["position_action"]) == {"opening", "increasing", "reversing"}


def test_strict_backward_events_and_reactive_classification():
    """Events use only <= t observations, training-only threshold, cooldown, and momentum/contrarian."""
    execs = pd.DataFrame([
        _make_exec("m_tr", "tx0", 1000, "w0", "taker", 0.50, 1),
        _make_exec("m_tr", "tx1", 4600, "w0", "taker", 0.65, 1),  # +0.15 move
        _make_exec("m_tr", "tx2", 5000, "w0", "taker", 0.66, 1),  # within cooldown
        _make_exec("m_ev", "tx3", 10000, "w0", "taker", 0.40, 1),
        _make_exec("m_ev", "tx4", 13600, "w0", "taker", 0.56, 1),  # +0.16 move -> event
        # w1 responds at 13900 with dir0=+1 (momentum)
        _make_exec("m_ev", "tx5", 13900, "w1", "taker", 0.57, 1),
        # w2 responds at 14200 with dir0=-1 (contrarian)
        _make_exec("m_ev", "tx6", 14200, "w2", "taker", 0.55, -1),
        # w0 trades at 14000, but w0 caused tx4 -> excluded from reacting to tx4
        _make_exec("m_ev", "tx7", 14000, "w0", "taker", 0.58, 1),
    ])
    markets = pd.DataFrame([
        {"condition_id": "m_tr", "resolution_ts": 50000, "event_slug": "e1"},
        {"condition_id": "m_ev", "resolution_ts": 50000, "event_slug": "e2"},
    ])
    ref_df, wallet_txs = build_market_price_series(execs)
    cands = compute_market_backward_moves(ref_df, markets, lookback_hours=1, lookback_tolerance_sec=900)
    theta = calibrate_move_threshold(cands, {"m_tr"}, quantile=0.50)
    assert np.isfinite(theta)
    events = detect_price_movement_events(cands, threshold=0.10, cooldown_seconds=3600)
    # Cooldown suppresses tx2 in m_tr; m_ev triggers at tx4
    assert len(events) == 2
    resp = classify_reactive_responses(execs, events, wallet_txs, response_window_sec=3600)
    assert set(resp["wallet"]) == {"w1", "w2"}
    assert resp.set_index("wallet").loc["w1", "response_type"] == "momentum"
    assert resp.set_index("wallet").loc["w2", "response_type"] == "contrarian"
    assert resp.set_index("wallet").loc["w1", "response_delay_sec"] == 300.0


def test_market_aggregation_insufficient_and_zero_variance():
    """Market-level aggregation equal-weights markets; insufficient n and zero variance are explicit."""
    markets = pd.DataFrame([
        {"condition_id": f"m{i}", "event_slug": f"e{i}"} for i in range(6)
    ])
    rows = []
    # w1: 10 trades in m0 with A=0.50, and 1 trade each in m1..m4 with A=0.10
    for k in range(10):
        rows.append({"wallet": "w1", "condition_id": "m0", "timestamp": 100 + k, "A_1h": 0.50})
    for m_idx in range(1, 5):
        rows.append({"wallet": "w1", "condition_id": f"m{m_idx}", "timestamp": 100, "A_1h": 0.10})
    # w2: 5 markets all with exact same A=0.20 -> zero variance
    for m_idx in range(5):
        rows.append({"wallet": "w2", "condition_id": f"m{m_idx}", "timestamp": 100, "A_1h": 0.20})
    # w3: only 2 markets -> insufficient
    for m_idx in range(2):
        rows.append({"wallet": "w3", "condition_id": f"m{m_idx}", "timestamp": 100, "A_1h": 0.30})

    mkt_agg = aggregate_to_market_level(pd.DataFrame(rows), "A_1h", markets)
    sc = wallet_scores_from_markets(mkt_agg, min_markets=5).set_index("wallet")
    # w1 market mean = (0.50 + 4*0.10) / 5 = 0.18 (not trade-weighted 0.386)
    assert sc.loc["w1", "mean_score"] == pytest.approx(0.18)
    assert bool(sc.loc["w1", "eligible"]) is True
    assert np.isfinite(sc.loc["w1", "S_score"])

    assert bool(sc.loc["w2", "eligible"]) is False
    assert sc.loc["w2", "exclusion_reason"] == "zero_variance"
    assert np.isnan(sc.loc["w2", "S_score"])

    assert bool(sc.loc["w3", "eligible"]) is False
    assert sc.loc["w3", "exclusion_reason"] == "insufficient_markets"


def test_chronological_separation_and_event_resampling():
    """Evaluation trades must be strictly after wallet's latest training availability."""
    eval_execs = pd.DataFrame([
        {"wallet": "w1", "timestamp": 5000},
        {"wallet": "w1", "timestamp": 6000},
        {"wallet": "w2", "timestamp": 7000},
    ])
    avail = pd.Series({"w1": 5000.0})
    kept = enforce_evaluation_chronology(eval_execs, avail)
    assert len(kept) == 1
    assert kept["timestamp"].iloc[0] == 6000

    # Event-block resampling keeps linked legs together and preserves multiplicity
    mkt_rows = pd.DataFrame([
        {"wallet": "w1", "condition_id": "m1", "event_slug": "evA", "market_mean": 0.1},
        {"wallet": "w1", "condition_id": "m2", "event_slug": "evA", "market_mean": 0.2},
        {"wallet": "w1", "condition_id": "m3", "event_slug": "evB", "market_mean": 0.3},
    ])
    drawn = resample_event_rows(mkt_rows, np.array(["evA", "evA"]))
    assert len(drawn) == 4
    assert set(drawn["event_slug"]) == {"evA"}


def test_v2_mutually_exclusive_contexts_and_missing_backward():
    """A_clean and R are disjoint; missing backward coverage and event participants stay unclassified."""
    events = pd.DataFrame([
        {"condition_id": "m1", "event_ts": 5000, "event_tx_hash": "tx_ev", "move": 0.15, "abs_move": 0.15, "move_sign": 1}
    ])
    wallet_txs = {("m1", "w_ev"): {"tx_ev"}, ("m1", "w_other"): {"tx2"}}
    execs = pd.DataFrame([
        # 1. t=2000 (before event 5000, no future leakage!), full backward coverage -> A_clean
        {"condition_id": "m1", "tx_hash": "tx1", "timestamp": 2000, "wallet": "w_other", "dir0": 1, "p_pre": 0.40, "p_lb_1h": 0.39},
        # 2. t=2500, missing p_lb_1h -> unclassified_missing_backward (NOT A_clean!)
        {"condition_id": "m1", "tx_hash": "tx2", "timestamp": 2500, "wallet": "w_other", "dir0": 1, "p_pre": 0.41, "p_lb_1h": np.nan},
        # 3. t=5500 (after event 5000), w_other did NOT participate in tx_ev -> R
        {"condition_id": "m1", "tx_hash": "tx3", "timestamp": 5500, "wallet": "w_other", "dir0": 1, "p_pre": 0.55, "p_lb_1h": 0.40},
        # 4. t=5600 (after event 5000), w_ev DID participate in tx_ev -> unclassified_event_participant (NOT R, NOT A_clean!)
        {"condition_id": "m1", "tx_hash": "tx_ev_follow", "timestamp": 5600, "wallet": "w_ev", "dir0": 1, "p_pre": 0.56, "p_lb_1h": 0.40},
        # 5. t=5000, tx_ev itself -> unclassified_event_participant
        {"condition_id": "m1", "tx_hash": "tx_ev", "timestamp": 5000, "wallet": "w_ev", "dir0": 1, "p_pre": 0.40, "p_lb_1h": 0.40},
    ])
    out = assign_trading_contexts(execs, events, wallet_txs, response_window_sec=3600, lookback_hours=1)
    assert list(out["trading_context"]) == [
        "A_clean",
        "unclassified_missing_backward",
        "R",
        "unclassified_event_participant",
        "unclassified_event_participant",
    ]
    assert set(out.index[out["trading_context"] == "A_clean"]).isdisjoint(
        set(out.index[out["trading_context"] == "R"])
    )


def test_v2_holm_bonferroni_monotonic_and_ties():
    """Holm-Bonferroni must be monotonic in sorted nominal p and identical for exact ties."""
    p = np.array([0.02, 0.001, np.nan, 0.001, 0.04, 0.015])
    adj = holm_bonferroni(p)
    assert np.isnan(adj[2])
    # 5 valid tests: sorted p = [0.001, 0.001, 0.015, 0.02, 0.04]
    # raw = [5*0.001=0.005, 4*0.001=0.004, 3*0.015=0.045, 2*0.02=0.04, 1*0.04=0.04]
    # cummax = [0.005, 0.005, 0.045, 0.045, 0.045]
    assert adj[1] == pytest.approx(0.005)
    assert adj[3] == pytest.approx(0.005)  # tie gets identical value
    assert adj[5] == pytest.approx(0.045)
    assert adj[0] == pytest.approx(0.045)  # monotonic!
    assert adj[4] == pytest.approx(0.045)


def test_v2_momentum_benchmark_training_only():
    """Momentum benchmark freezes training OLS coefficients without touching evaluation targets."""
    rng = np.random.default_rng(7)
    n_tr, n_ev = 40, 20
    markets = pd.DataFrame([
        {"condition_id": "m_tr", "start_ts": 0, "resolution_ts": 100000},
        {"condition_id": "m_ev", "start_ts": 100000, "resolution_ts": 200000},
    ])
    tr = pd.DataFrame({
        "condition_id": "m_tr",
        "timestamp": np.linspace(1000, 80000, n_tr),
        "dir0": np.ones(n_tr),
        "prior_move_1h": rng.normal(0, 0.05, n_tr),
        "p0": rng.uniform(0.3, 0.7, n_tr),
        "recent_usdc_24h": rng.uniform(100, 1000, n_tr),
        "volatility_24h": rng.uniform(0.01, 0.05, n_tr),
    })
    tr["A_24h"] = 0.02 + 0.5 * tr["prior_move_1h"] + rng.normal(0, 0.001, n_tr)
    ev = pd.DataFrame({
        "condition_id": "m_ev",
        "timestamp": np.linspace(101000, 180000, n_ev),
        "dir0": np.ones(n_ev),
        "prior_move_1h": rng.normal(0, 0.05, n_ev),
        "p0": rng.uniform(0.3, 0.7, n_ev),
        "recent_usdc_24h": rng.uniform(100, 1000, n_ev),
        "volatility_24h": rng.uniform(0.01, 0.05, n_ev),
        "A_24h": np.zeros(n_ev),
    })
    tr_out, ev_out, info = fit_and_apply_momentum_benchmark(tr, ev, markets, horizon=24, prior_lag=1)
    assert abs(info["prior_coef"] - 0.5) < 0.05
    assert "resid_A_24h" in tr_out.columns and "resid_A_24h" in ev_out.columns
    # Changing eval A_24h must not change frozen beta
    ev2 = ev.copy()
    ev2["A_24h"] = 999.0
    _, _, info2 = fit_and_apply_momentum_benchmark(tr, ev2, markets, horizon=24, prior_lag=1)
    assert info["beta"] == pytest.approx(info2["beta"])
