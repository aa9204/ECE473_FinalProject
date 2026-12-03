"""Targeted validation tests for adversarial preflight analysis."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adversarial_preflight import (  # noqa: E402
    compute_detection_vulnerabilities,
    reconstruct_wallet_timelines,
    select_wallet_case_studies,
)


def _synthetic_markets() -> pd.DataFrame:
    # 6 pre-cutoff markets (closed_ts < 1000) and 2 post-cutoff markets (closed_ts > 1000).
    rows = []
    for i in range(1, 7):
        rows.append({
            "condition_id": f"m{i}",
            "event_slug": f"ev{i}",
            "question": f"Market {i}",
            "closed_ts": 100.0 * i,
            "resolution_ts": 100.0 * i,
            "end_ts": 50.0,  # earlier scheduled end_ts must be ignored
        })
    # Market m7 resolves at 1000 (exact cutoff -> excluded from < 1000)
    rows.append({
        "condition_id": "m7",
        "event_slug": "ev7",
        "question": "Market 7",
        "closed_ts": 1000.0,
        "resolution_ts": 1000.0,
        "end_ts": 50.0,
    })
    # Market m8 resolves at 1500 (future)
    rows.append({
        "condition_id": "m8",
        "event_slug": "ev8",
        "question": "Market 8",
        "closed_ts": 1500.0,
        "resolution_ts": 1500.0,
        "end_ts": 50.0,
    })
    return pd.DataFrame(rows)


def _synthetic_positions() -> pd.DataFrame:
    rows = []
    # High wallet: 5 markets before cutoff with varying positive ROIs -> high ROI_t
    high_rois = [0.20, 0.22, 0.24, 0.21, 0.23]
    for i, r in enumerate(high_rois, start=1):
        rows.append({
            "wallet": "w_high",
            "condition_id": f"m{i}",
            "direction": 1,
            "entry_ts": 10.0 * i,
            "exit_ts": 90.0 * i,
            "entry_price": 0.5,
            "gross_capital": 100.0,
            "gross_pnl": 100.0 * r,
            "gross_roi": r,
            "volume_usdc": 100.0,
            "n_exec": 2,
            "complete": True,
            "outcome0": 1,
            "winning_index": 0,
            "correct": 1,
            "incomplete_terminal": 0,
            "incomplete_path": 0,
            "accounting_coverage": "observed_trade_history_only",
            "episode_count": 1,
        })
    # Future position for w_high (entry after cutoff, huge capital)
    rows.append({
        "wallet": "w_high",
        "condition_id": "m8",
        "direction": 1,
        "entry_ts": 1200.0,
        "exit_ts": 1450.0,
        "entry_price": 0.5,
        "gross_capital": 5000.0,
        "gross_pnl": -4000.0,  # future loss must NOT affect cutoff selection
        "gross_roi": -0.80,
        "volume_usdc": 5000.0,
        "n_exec": 1,
        "complete": True,
        "outcome0": 1,
        "winning_index": 0,
        "correct": 0,
        "incomplete_terminal": 0,
        "incomplete_path": 0,
        "accounting_coverage": "observed_trade_history_only",
        "episode_count": 1,
    })

    # Zero-variance wallet: 5 markets with identical ROI -> ROI_t is NaN
    for i in range(1, 6):
        rows.append({
            "wallet": "w_zerovar",
            "condition_id": f"m{i}",
            "direction": 1,
            "entry_ts": 10.0 * i,
            "exit_ts": 90.0 * i,
            "entry_price": 0.5,
            "gross_capital": 100.0,
            "gross_pnl": 10.0,
            "gross_roi": 0.10,
            "volume_usdc": 100.0,
            "n_exec": 1,
            "complete": True,
            "outcome0": 1,
            "winning_index": 0,
            "correct": 1,
            "incomplete_terminal": 0,
            "incomplete_path": 0,
            "accounting_coverage": "observed_trade_history_only",
            "episode_count": 1,
        })

    # Ordinary wallets in the middle of the distribution
    ordinary_specs = [
        ("w_ord1", [0.10, -0.10, 0.05, -0.05, 0.02]),
        ("w_ord2", [0.30, -0.25, 0.15, -0.20, 0.05]),
        ("w_ord3", [-0.15, 0.20, -0.10, 0.05, 0.01]),
        ("w_low", [-0.40, -0.35, -0.30, -0.45, -0.38]),
    ]
    for w, rois in ordinary_specs:
        for i, r in enumerate(rois, start=1):
            rows.append({
                "wallet": w,
                "condition_id": f"m{i}",
                "direction": 1,
                "entry_ts": 10.0 * i,
                "exit_ts": 90.0 * i,
                "entry_price": 0.5,
                "gross_capital": 100.0,
                "gross_pnl": 100.0 * r,
                "gross_roi": r,
                "volume_usdc": 100.0,
                "n_exec": 2,
                "complete": True,
                "outcome0": 1,
                "winning_index": 0,
                "correct": int(r > 0),
                "incomplete_terminal": 0,
                "incomplete_path": 0,
                "accounting_coverage": "observed_trade_history_only",
                "episode_count": 1,
            })
    return pd.DataFrame(rows)


def _synthetic_executions(positions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for idx, p in positions.iterrows():
        ts_list = [p["entry_ts"]] if p["condition_id"] == "m8" else [p["entry_ts"], p["entry_ts"] + 5.0]
        # Place one execution for w_high at exact resolution timestamp of m3 (300.0)
        if p["wallet"] == "w_high" and p["condition_id"] == "m4":
            ts_list = [300.0, 305.0]
        for seq, ts in enumerate(ts_list, start=1):
            rows.append({
                "condition_id": p["condition_id"],
                "wallet": p["wallet"],
                "tx_hash": f"tx_{idx}_{seq}",
                "token_id": "tok0",
                "outcome_index": 0,
                "side": "BUY",
                "role": "taker",
                "timestamp": ts,
                "size": 100.0,
                "usdc": 50.0 if p["condition_id"] != "m8" else 5000.0,
                "dir0": 1,
                "n_fills": 1,
                "price": 0.5,
                "p0": 0.5,
                "signed0": 100.0,
                "exposure_before": 0.0 if seq == 1 else 100.0,
                "exposure_after": 100.0 if seq == 1 else 200.0,
                "position_action": "opening" if seq == 1 else "increasing",
                "closing_quantity": 0.0,
                "opening_quantity": 100.0 if seq == 1 else 0.0,
                "build_quantity": 100.0,
                "position_episode_id": f"ep_{p['wallet']}_{p['condition_id']}",
                "execution_sequence": seq,
            })
    return pd.DataFrame(rows)


def test_selection_ignores_future_profitability_and_zero_variance():
    markets = _synthetic_markets()
    positions = _synthetic_positions()
    sel = select_wallet_case_studies(positions, markets, cutoff_ts=1000.0, n_high=1, min_markets=5)

    assert set(sel["group"]) == {"high_roi_t", "matched_ordinary"}
    high_w = sel.loc[sel["group"] == "high_roi_t", "wallet"].iloc[0]
    ord_w = sel.loc[sel["group"] == "matched_ordinary", "wallet"].iloc[0]
    assert high_w == "w_high"
    assert ord_w != "w_zerovar"  # zero-variance wallet must not be eligible for ROI_t

    # Flip future PnL of w_high from -4000 to +4000: selection must be identical.
    pos_mod = positions.copy()
    pos_mod.loc[pos_mod["condition_id"] == "m8", "gross_pnl"] = 4000.0
    pos_mod.loc[pos_mod["condition_id"] == "m8", "gross_roi"] = 0.80
    sel_mod = select_wallet_case_studies(pos_mod, markets, cutoff_ts=1000.0, n_high=1, min_markets=5)
    assert sel["wallet"].tolist() == sel_mod["wallet"].tolist()


def test_chronological_availability_and_detection_timing():
    markets = _synthetic_markets()
    positions = _synthetic_positions()
    executions = _synthetic_executions(positions)

    sel = select_wallet_case_studies(positions, markets, cutoff_ts=1000.0, n_high=1, min_markets=5)
    tl = reconstruct_wallet_timelines(sel, executions, positions, markets)

    wh = tl[tl["wallet"] == "w_high"].sort_values(["timestamp", "execution_sequence"])
    # At ts=300.0 (exact closed_ts of m3), only m1 and m2 (closed_ts 100, 200) are strictly < 300.0.
    row_300 = wh[wh["timestamp"] == 300.0].iloc[0]
    assert row_300["n_markets_pit"] == 2
    assert row_300["eligibility_status_n3"] == "insufficient_history"
    assert np.isnan(row_300["roi_t_pit"])

    # At ts=305.0 (> 300.0), m3 is now strictly available -> n_markets_pit == 3, scored!
    row_305 = wh[wh["timestamp"] == 305.0].iloc[0]
    assert row_305["n_markets_pit"] == 3
    assert row_305["eligibility_status_n3"] == "scored"
    assert np.isfinite(row_305["roi_t_pit"])

    det = compute_detection_vulnerabilities(tl, positions, markets, sel)
    dh = det[det["wallet"] == "w_high"].iloc[0]
    assert dh["first_eligible_n3_ts"] == pytest.approx(305.0)
    assert dh["first_detect_roi_t_p90_ts"] >= dh["first_eligible_n3_ts"] >= dh["first_trade_ts"]
    # Largest market (m8 at ts=1200) occurred AFTER detection at ts=305.
    assert bool(dh["largest_market_before_detect_p90"]) is False
