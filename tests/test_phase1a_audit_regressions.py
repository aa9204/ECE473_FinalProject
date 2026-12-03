from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from common import normalize_trade
from s06_build_positions import position_stats
from s07_build_measures import add_markouts, reference_prices, skill_table
from position_accounting import SCHEMA_VERSION, build_accounting_tables

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "audit_synthetic.json").read_text())


def ex_frame(name: str) -> pd.DataFrame:
    return pd.DataFrame(FIXTURE[name])


def corrected_tables(name: str) -> dict[str, pd.DataFrame]:
    ex = ex_frame(name).copy()
    if "timestamp" not in ex:
        ex["timestamp"] = np.arange(1, len(ex) + 1)
    if "outcome_index" not in ex:
        ex["outcome_index"] = 0
    if "dir0" not in ex:
        ex["dir0"] = np.sign(ex["signed0"])
    if "role" not in ex:
        ex["role"] = "taker"
    ex["condition_id"] = "m1"
    ex["wallet"] = "w1"
    ex["tx_hash"] = [f"tx{i}" for i in range(len(ex))]
    ex["token_id"] = ex["outcome_index"].astype(str)
    if "price" not in ex:
        ex["price"] = ex["usdc"] / ex["size"]
    ex["p0"] = np.where(ex["outcome_index"] == 0, ex["price"], 1 - ex["price"])
    ex["token_won"] = 1
    ex["outcome0"] = 1
    ex["self_trade"] = 0
    return build_accounting_tables(pd.DataFrame([{
        "condition_id": "m1", "start_ts": 0, "resolution_ts": 5000, "winning_index": 0,
    }]), ex)


def test_historical_a01_terminal_balance_masks_short_path():
    ex = ex_frame("a01_sell_before_buy")
    result = position_stats(ex, res_ts=3000, winner=0)
    assert result["incomplete"] == 0
    assert ex["signed0"].cumsum().iloc[0] == -100


def test_corrected_a01_tracks_minimum_inventory_and_separate_terminal_state():
    result = corrected_tables("a01_sell_before_buy")["positions"].iloc[0]
    assert result["min_inventory_outcome0"] == -100
    assert result["incomplete_terminal"] == 0
    assert result["incomplete_path"] == 1


def test_historical_a02_last_direction_sign_counts_reduction_as_building():
    ex = ex_frame("a02_reversal")
    result = position_stats(ex, res_ts=4000, winner=0)
    assert result["direction"] == 1
    assert result["n_build_exec"] == 2


def test_corrected_a02_reversal_splits_closing_and_opening_quantity():
    result = corrected_tables("a02_reversal")["positions"].iloc[0]
    assert result["n_build_exec"] == 2
    assert result["build_quantity"] == 150


def test_historical_a04_near_zero_variance_is_numerically_unstable():
    values = np.array(FIXTURE["a04_near_zero_variance"], dtype=float)
    sd = float(np.std(values, ddof=1))
    skill_t = float(values.mean() / (sd / np.sqrt(len(values))))
    assert 0 < sd < 1e-12
    assert np.isfinite(skill_t)
    assert abs(skill_t) > 1e6


@pytest.mark.xfail(reason="A04 regularization not implemented in Phase 1A", strict=True)
def test_corrected_a04_near_zero_variance_requires_regularized_or_unestimable_score():
    values = np.array(FIXTURE["a04_near_zero_variance"], dtype=float)
    pos = pd.DataFrame({
        "wallet": ["w"] * 3,
        "condition_id": ["m1", "m2", "m3"],
        "incomplete": [0, 0, 0],
        "capital": [100.0, 100.0, 100.0],
        "roi": values,
        "pnl": values * 100.0,
    })
    sk = skill_table(pos, min_n=3)
    assert len(sk) == 0 or abs(float(sk["skill_t"].iloc[0])) < 1e6


def test_historical_a05_merge_asof_accepts_stale_reference():
    ref = pd.DataFrame(FIXTURE["a05_prices"])
    tr = pd.DataFrame([{
        "condition_id": "m1", "timestamp": 9000, "resolution_ts": 20000,
        "p0": 0.30, "dir0": 1, "outcome0": 1,
    }])
    tr = tr.copy()
    tr = add_markouts(tr, ref, [1])
    assert tr.loc[0, "markout_1h"] == pytest.approx((0.50 - 0.30))


@pytest.mark.xfail(reason="A05 max-age correction not implemented in Phase 1A", strict=True)
def test_corrected_a05_stale_reference_is_marked_missing():
    ref = pd.DataFrame(FIXTURE["a05_prices"])
    tr = pd.DataFrame([{
        "condition_id": "m1", "timestamp": 9000, "resolution_ts": 20000,
        "p0": 0.30, "dir0": 1, "outcome0": 1,
    }])
    tr = add_markouts(tr, ref, [1])
    assert pd.isna(tr.loc[0, "reference_price_age_seconds"])
    assert pd.isna(tr.loc[0, "markout_1h"])


def test_historical_a07_fees_and_rewards_are_not_in_gross_pnl():
    ex = pd.DataFrame(FIXTURE["a07_fee"])
    cash = float((ex["side"].eq("BUY").mul(-ex["usdc"]).add(ex["side"].eq("SELL").mul(ex["usdc"]))).sum())
    assert cash == 10.0
    assert "fee" not in ex.columns


def test_corrected_a07_net_fields_are_explicit_and_gross_fields_preserved():
    result = corrected_tables("a07_fee")["positions"].iloc[0]
    assert result["gross_pnl"] == result["pnl"]
    assert result["gross_capital"] == result["capital"]
    assert result["fee_coverage"] == "unavailable"
    assert pd.isna(result["net_pnl_after_observed_fees"])
    assert result["accounting_coverage"] == "observed_trades_only"


def test_historical_a08_s30_schema_defines_entry_price_but_nonscript_contract_is_not_unified():
    s30_text = (ROOT / "src" / "s30_rebuild_positions.py").read_text()
    s17_text = (ROOT / "src" / "s17_nonus.py").read_text()
    assert '"entry_price"' not in s17_text
    assert "entry_price" in s30_text


def test_corrected_a08_position_builders_share_an_authoritative_schema():
    consumers = [
        "s06_build_positions.py", "s14_design2.py", "s17_nonus.py",
        "s26_wp6_general.py", "s30_rebuild_positions.py",
    ]
    assert SCHEMA_VERSION == "phase1b.v1"
    for filename in consumers:
        source = (ROOT / "src" / filename).read_text()
        assert (
            SCHEMA_VERSION in source
            or "SCHEMA_VERSION" in source
            or "write_phase1b_sample" in source
        )


def test_historical_a09_normalize_trade_accepts_seconds_and_milliseconds():
    sec = normalize_trade({"timestamp": str(FIXTURE["a09_timestamp_seconds"]), "size": "1", "price": "0.5", "proxy_wallet": "0xABC", "side": "buy", "asset": "123"})
    ms = normalize_trade({"timestamp": str(FIXTURE["a09_timestamp_milliseconds"]), "size": "1", "price": "0.5", "proxy_wallet": "0xABC", "side": "buy", "asset": "123"})
    assert sec["timestamp"] == FIXTURE["a09_timestamp_seconds"]
    assert ms["timestamp"] == FIXTURE["a09_timestamp_seconds"]
    assert sec["token_id"] == "123"


@pytest.mark.xfail(reason="A09 timestamp availability metadata not implemented in Phase 1A", strict=True)
def test_corrected_a09_market_rows_carry_scheduled_actual_and_availability_times_separately():
    markets = pd.read_csv(ROOT / "data" / "interim" / "markets.csv")
    assert {"scheduled_resolution_ts", "actual_resolution_ts", "outcome_available_ts"} <= set(markets.columns)


def test_historical_a10_duplicate_rows_remain_distinct_until_normalization():
    rows = pd.DataFrame(FIXTURE["a10_duplicate"])
    assert len(rows) == 2
    assert rows["tx_hash"].nunique() == 1


@pytest.mark.xfail(reason="A10 duplicate legitimacy audit not implemented in Phase 1A", strict=True)
def test_corrected_a10_duplicate_classification_is_explicit():
    rows = pd.DataFrame(FIXTURE["a10_duplicate"])
    assert "duplicate_class" in rows.columns
