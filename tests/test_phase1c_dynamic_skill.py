from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s31_dynamic_skill import (  # noqa: E402
    audit_trade_caches,
    fixed_pre_skill,
    outcome_available_ts,
    rolling_skill_scores,
)


def test_outcome_availability_uses_closed_not_scheduled_end():
    markets = pd.DataFrame([
        {"condition_id": "m1", "closed_ts": 100, "resolution_ts": 100, "end_ts": 500},
        {"condition_id": "m2", "closed_ts": pd.NA, "resolution_ts": 200, "end_ts": 900},
    ])
    got = outcome_available_ts(markets)
    assert got["m1"] == 100
    assert got["m2"] == 200


def test_fixed_pre_skill_uses_only_available_pre_positions():
    pre_positions = pd.DataFrame([
        {"wallet": "w1", "condition_id": "pre1", "roi": 0.2, "capital": 10,
         "complete": True, "gross_roi": 0.2, "accounting_complete": 1},
        {"wallet": "w1", "condition_id": "pre2", "roi": -0.1, "capital": 10,
         "complete": True, "gross_roi": -0.1, "accounting_complete": 1},
        {"wallet": "w2", "condition_id": "pre1", "roi": 0.5, "capital": 10,
         "complete": True, "gross_roi": 0.5, "accounting_complete": 1},
    ])
    markets = pd.DataFrame([
        {"condition_id": "pre1", "closed_ts": 100, "resolution_ts": 100, "end_ts": 300},
        {"condition_id": "pre2", "closed_ts": 200, "resolution_ts": 200, "end_ts": 400},
    ])
    fixed = fixed_pre_skill(pre_positions, markets, min_markets=2)
    assert list(fixed.columns)
    assert set(fixed.index) == {"w1"}
    assert fixed.loc["w1", "n_markets"] == 2
    assert abs(fixed.loc["w1", "raw_mean_roi"] - 0.05) < 1e-12


def test_rolling_skill_excludes_post_outcome_positions():
    positions = pd.DataFrame([
        {"wallet": "w1", "condition_id": "h1", "roi": 0.4, "capital": 10,
         "complete": True, "gross_roi": 0.4, "accounting_complete": 1},
        {"wallet": "w1", "condition_id": "h2", "roi": -0.2, "capital": 10,
         "complete": True, "gross_roi": -0.2, "accounting_complete": 1},
    ])
    markets = pd.DataFrame([
        {"condition_id": "h1", "closed_ts": 100, "resolution_ts": 100, "end_ts": 500},
        {"condition_id": "h2", "closed_ts": 300, "resolution_ts": 300, "end_ts": 500},
    ])
    decisions = pd.DataFrame([
        {"wallet": "w1", "timestamp": 200},
        {"wallet": "w1", "timestamp": 400},
        {"wallet": "new", "timestamp": 400},
    ])
    rolling = rolling_skill_scores(decisions, positions, markets, min_markets=1)
    assert rolling.loc[0, "n_markets"] == 1
    assert rolling.loc[1, "n_markets"] == 2
    assert pd.isna(rolling.loc[2, "eb_skill"])


def test_trade_cache_audit_flags_missing_files_and_bad_json(tmp_path):
    market_ids = pd.DataFrame({"condition_id": ["m1", "m2"]})
    cache = tmp_path / "trades"
    cache.mkdir()
    (cache / "m1.done").touch()
    (cache / "m1__all.jsonl").write_text('{"tx_hash":"a"}\n')
    (cache / "m1__taker.jsonl").write_text('{"tx_hash":"a"}\n')
    (cache / "m2.done").touch()
    (cache / "m2__all.jsonl").write_text("not-json\n")
    (cache / "m2__taker.jsonl").write_text("")

    audit = audit_trade_caches(market_ids, cache)
    assert audit["markets"] == 2
    assert audit["missing_done"] == 0
    assert audit["missing_files"] == 0
    assert audit["bad_json_lines"] == 1
    assert audit["empty_taker"] == 1
