from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from position_accounting import (  # noqa: E402
    SCHEMA_DEFINITIONS,
    SCHEMA_VERSION,
    build_accounting_tables,
    require_raw_trade_cache,
    write_accounting_tables,
    write_phase1b_sample,
)


def fills(rows: list[dict]) -> pd.DataFrame:
    defaults = {
        "condition_id": "m1",
        "wallet": "w1",
        "role": "taker",
        "token_id": "yes",
        "outcome_index": 0,
        "price": 0.4,
        "p0": 0.4,
        "token_won": 1,
        "outcome0": 1,
        "self_trade": 0,
        "n_fills": 1,
    }
    return pd.DataFrame([{**defaults, **row} for row in rows])


def one_market() -> pd.DataFrame:
    return pd.DataFrame([{
        "condition_id": "m1",
        "start_ts": 0,
        "resolution_ts": 10000,
        "winning_index": 0,
    }])


def test_schema_contract_is_versioned_and_describes_all_accounting_tables():
    assert SCHEMA_VERSION == "phase1b.v1"
    assert set(SCHEMA_DEFINITIONS) == {
        "fills", "executions", "positions", "position_episodes",
    }
    for fields in SCHEMA_DEFINITIONS.values():
        assert fields
        assert all({"type", "unit", "nullable", "meaning"} <= set(field) for field in fields.values())


def test_empty_trade_sample_retains_all_four_schemas():
    tables = build_accounting_tables(one_market(), pd.DataFrame())
    for name, table in tables.items():
        assert list(table.columns) == list(SCHEMA_DEFINITIONS[name])
        assert table.empty


def test_token_ids_are_serialized_as_strings():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "token_id": 123, "side": "BUY",
         "size": 2, "usdc": 1, "dir0": 1},
    ])
    tables = build_accounting_tables(one_market(), frame)
    assert str(tables["fills"].iloc[0]["token_id"]) == "123"
    assert str(tables["executions"].iloc[0]["token_id"]) == "123"


def test_offline_corrected_build_refuses_missing_raw_trade_cache(tmp_path):
    with pytest.raises(FileNotFoundError, match="offline-only"):
        require_raw_trade_cache(one_market(), tmp_path / "missing")


def test_outcome_token_inventories_are_tracked_independently():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "token_id": "yes", "outcome_index": 0,
         "side": "BUY", "size": 8, "usdc": 4, "dir0": 1},
        {"timestamp": 20, "tx_hash": "b", "token_id": "no", "outcome_index": 1,
         "side": "BUY", "size": 3, "usdc": 1, "dir0": -1},
    ])
    position = build_accounting_tables(one_market(), frame)["positions"].iloc[0]
    assert position["terminal_inventory_outcome0"] == 8
    assert position["terminal_inventory_outcome1"] == 3
    assert position["min_inventory_outcome0"] == 0
    assert position["min_inventory_outcome1"] == 0
    assert position["incomplete_path"] == 0


def test_inventory_flags_use_documented_share_tolerance():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "side": "SELL", "size": 0.0000004,
         "usdc": 0.0000002, "dir0": -1},
    ])
    position = build_accounting_tables(one_market(), frame)["positions"].iloc[0]
    assert position["incomplete_terminal"] == 0
    assert position["incomplete_path"] == 0


def test_inventory_path_is_tracked_per_token_not_net_outcome():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "token_id": "yes-a", "side": "BUY",
         "size": 5, "usdc": 2, "dir0": 1},
        {"timestamp": 20, "tx_hash": "b", "token_id": "yes-b", "side": "SELL",
         "size": 5, "usdc": 2, "dir0": -1},
    ])
    position = build_accounting_tables(one_market(), frame)["positions"].iloc[0]
    assert position["terminal_inventory_outcome0"] == 0
    assert position["min_inventory_outcome0"] == -5
    assert position["incomplete_path"] == 1
    assert position["incomplete_terminal"] == 0


def test_inventory_path_and_terminal_completeness_are_separate():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "side": "SELL", "size": 100, "usdc": 40, "dir0": -1},
        {"timestamp": 20, "tx_hash": "b", "side": "BUY", "size": 100, "usdc": 40, "dir0": 1},
    ])
    position = build_accounting_tables(one_market(), frame)["positions"].iloc[0]
    assert position["min_inventory_outcome0"] == -100
    assert position["terminal_inventory_outcome0"] == 0
    assert position["incomplete_terminal"] == 0
    assert position["incomplete_path"] == 1
    assert position["accounting_complete"] == 0
    assert position["accounting_coverage"] == "observed_trades_only"


def test_position_episodes_split_reversals_and_ignore_reductions_as_builds():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "side": "BUY", "size": 100, "usdc": 40, "dir0": 1},
        {"timestamp": 20, "tx_hash": "b", "side": "BUY", "size": 50, "usdc": 20, "dir0": 1},
        {"timestamp": 30, "tx_hash": "c", "side": "SELL", "size": 30, "usdc": 12, "dir0": -1},
        {"timestamp": 40, "tx_hash": "d", "side": "SELL", "size": 140, "usdc": 56, "dir0": -1},
        {"timestamp": 50, "tx_hash": "e", "side": "SELL", "size": 20, "usdc": 8, "dir0": -1},
        {"timestamp": 60, "tx_hash": "f", "side": "BUY", "size": 40, "usdc": 16, "dir0": 1},
        {"timestamp": 70, "tx_hash": "g", "side": "BUY", "size": 10, "usdc": 4, "dir0": 1},
    ])
    tables = build_accounting_tables(one_market(), frame)
    reversal = tables["executions"].loc[lambda d: d["tx_hash"].eq("d")].iloc[0]
    assert reversal["position_action"] == "reversing"
    assert reversal["closing_quantity"] == 120
    assert reversal["opening_quantity"] == 20
    assert reversal["build_quantity"] == 20
    assert len(tables["position_episodes"]) == 3
    assert tables["positions"].iloc[0]["build_quantity"] == 200
    assert tables["positions"].iloc[0]["n_build_exec"] == 5


def test_gross_identity_fee_coverage_and_peak_market_cash_debit():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "side": "BUY", "size": 10, "usdc": 4, "dir0": 1, "fee_usdc": 0.1},
        {"timestamp": 20, "tx_hash": "b", "side": "SELL", "size": 4, "usdc": 2, "dir0": -1, "fee_usdc": 0.05},
        {"timestamp": 30, "tx_hash": "c", "side": "BUY", "size": 2, "usdc": 1, "dir0": 1, "fee_usdc": 0.02},
    ])
    position = build_accounting_tables(one_market(), frame)["positions"].iloc[0]
    assert position["pnl"] == position["gross_pnl"] == 5
    assert position["capital"] == position["gross_capital"] == 5
    assert position["roi"] == position["gross_roi"] == 1
    assert position["observed_fee_usdc"] == 0.17
    assert position["fee_coverage"] == "complete"
    assert position["net_pnl_after_observed_fees"] == 4.83
    assert position["peak_market_cash_debit"] == 4
    assert position["accounting_complete"] == 0


def test_missing_fee_information_is_not_zero_and_shared_tables_are_order_independent(tmp_path):
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "side": "BUY", "size": 2, "usdc": 1, "dir0": 1},
    ])
    first = build_accounting_tables(one_market(), frame)
    assert first["positions"].iloc[0]["fee_coverage"] == "unavailable"
    assert pd.isna(first["positions"].iloc[0]["observed_fee_usdc"])
    assert pd.isna(first["positions"].iloc[0]["net_pnl_after_observed_fees"])

    path_a, path_b = tmp_path / "run_a", tmp_path / "run_b"
    write_accounting_tables(first, path_a)
    write_accounting_tables(build_accounting_tables(one_market(), frame), path_b)
    for table in SCHEMA_DEFINITIONS:
        left = pd.read_csv(path_a / f"{table}.csv.gz")
        right = pd.read_csv(path_b / f"{table}.csv.gz")
        assert list(left.columns) == list(right.columns)
        assert left["schema_version"].eq(SCHEMA_VERSION).all()
        pd.testing.assert_frame_equal(left, right, check_dtype=False)


def test_partial_fee_coverage_does_not_produce_a_net_pnl():
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "side": "BUY", "size": 2, "usdc": 1, "dir0": 1,
         "fee_usdc": 0.02},
        {"timestamp": 20, "tx_hash": "b", "side": "BUY", "size": 2, "usdc": 1, "dir0": 1},
    ])
    position = build_accounting_tables(one_market(), frame)["positions"].iloc[0]
    assert position["fee_coverage"] == "partial"
    assert position["observed_fee_usdc"] == 0.02
    assert pd.isna(position["net_pnl_after_observed_fees"])


def test_corrected_output_contract_is_independent_of_sample_build_order(tmp_path):
    frame = fills([
        {"timestamp": 10, "tx_hash": "a", "side": "BUY", "size": 2, "usdc": 1, "dir0": 1},
    ])
    paths = {}
    for root, samples in (
        (tmp_path / "forward", ("us", "nonus", "ge", "pre")),
        (tmp_path / "reverse", ("pre", "ge", "nonus", "us")),
    ):
        for sample in samples:
            tables, path = write_phase1b_sample(one_market(), frame, root, sample)
            assert path == root / "corrected" / SCHEMA_VERSION / sample
            paths[(root, sample)] = path
            assert all(value["schema_version"].eq(SCHEMA_VERSION).all() for value in tables.values())
    for sample in ("us", "nonus", "ge", "pre"):
        left, right = paths[(tmp_path / "forward", sample)], paths[(tmp_path / "reverse", sample)]
        for table in SCHEMA_DEFINITIONS:
            pd.testing.assert_frame_equal(
                pd.read_csv(left / f"{table}.csv.gz"),
                pd.read_csv(right / f"{table}.csv.gz"),
                check_dtype=False,
            )


def test_us_nonus_ge_and_preperiod_builders_write_the_shared_contract(tmp_path, monkeypatch):
    import s06_build_positions
    import s14_design2
    import s17_nonus
    import s30_rebuild_positions

    market = {
        "condition_id": "m1",
        "token_0": "yes",
        "token_1": "no",
        "start_ts": 0,
        "resolution_ts": 10000,
        "winning_index": 0,
    }
    market_frame = pd.DataFrame([market])
    source_fills = fills([
        {"timestamp": 10, "tx_hash": "tx1", "side": "BUY", "size": 2, "usdc": 0.8, "dir0": 1},
    ])
    data_raw = tmp_path / "raw"
    raw_dir = data_raw / "trades"
    raw_dir.mkdir(parents=True)
    (raw_dir / "m1__taker.jsonl").touch()
    (raw_dir / "m1__all.jsonl").touch()
    s06_build_positions.write_phase1b_us_tables(market_frame, source_fills, tmp_path / "processed")

    monkeypatch.setattr(s17_nonus, "build_market", lambda *args: source_fills.copy())
    s17_nonus.build_fills_positions(
        market_frame, raw_dir, tmp_path / "processed" / "nonus",
        accounting_schema=SCHEMA_VERSION, corrected_sample="nonus",
    )
    s17_nonus.build_fills_positions(
        market_frame, raw_dir, tmp_path / "processed" / "ge",
        accounting_schema=SCHEMA_VERSION, corrected_sample="ge",
    )

    monkeypatch.setattr(s30_rebuild_positions, "build_market", lambda *args: source_fills.copy())
    s30_rebuild_positions.build_sample(
        market_frame, raw_dir, tmp_path / "processed", "US",
        accounting_schema=SCHEMA_VERSION,
    )
    for label in ("Non-US", "GE"):
        s30_rebuild_positions.build_sample(
            market_frame, raw_dir, tmp_path / "processed" / label.lower(), label,
            accounting_schema=SCHEMA_VERSION,
        )

    interim = tmp_path / "interim"
    interim.mkdir()
    market_frame.to_csv(interim / "markets_pre.csv", index=False)
    monkeypatch.setattr(s14_design2, "build_market", lambda *args: source_fills.copy())
    s14_design2.build_pre({
        "interim": interim,
        "raw": data_raw,
        "processed": tmp_path / "processed",
    }, accounting_schema=SCHEMA_VERSION)

    root = tmp_path / "processed" / "corrected" / SCHEMA_VERSION
    for sample in ("us", "nonus", "ge", "pre"):
        sample_path = root / sample
        assert {f"{table}.csv.gz" for table in SCHEMA_DEFINITIONS} == {
            path.name for path in sample_path.iterdir()
        }
        for table in SCHEMA_DEFINITIONS:
            written = pd.read_csv(sample_path / f"{table}.csv.gz")
            assert list(written.columns) == list(SCHEMA_DEFINITIONS[table])
            assert written["schema_version"].eq(SCHEMA_VERSION).all()


def test_same_timestamp_components_have_deterministic_transaction_order():
    frame = fills([
        {"timestamp": 10, "tx_hash": "z", "side": "SELL", "size": 5, "usdc": 2, "dir0": -1},
        {"timestamp": 10, "tx_hash": "a", "side": "BUY", "size": 5, "usdc": 2, "dir0": 1},
    ])
    result1 = build_accounting_tables(one_market(), frame)["positions"].iloc[0]
    result2 = build_accounting_tables(one_market(), frame.iloc[::-1])["positions"].iloc[0]
    assert result1["min_inventory_outcome0"] == result2["min_inventory_outcome0"] == 0
    assert result1["terminal_inventory_outcome0"] == result2["terminal_inventory_outcome0"] == 0
    assert np.isclose(result1["gross_pnl"], result2["gross_pnl"])
