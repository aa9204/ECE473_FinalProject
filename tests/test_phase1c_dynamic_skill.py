from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s31_dynamic_skill import (  # noqa: E402
    audit_trade_caches,
    fixed_pre_skill,
    fit_entry_price_style,
    minimum_history_diagnostics,
    outcome_available_ts,
    rolling_skill_scores,
    rolling_style_skill_scores,
    style_residual,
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


def test_population_prior_does_not_use_future_outcomes():
    positions = pd.DataFrame([
        {"wallet": "w1", "condition_id": "h1", "roi": 0.2, "capital": 10,
         "complete": True, "gross_roi": 0.2, "accounting_complete": 1},
        {"wallet": "w2", "condition_id": "h2", "roi": 0.9, "capital": 10,
         "complete": True, "gross_roi": 0.9, "accounting_complete": 1},
    ])
    markets = pd.DataFrame([
        {"condition_id": "h1", "closed_ts": 100, "resolution_ts": 100},
        {"condition_id": "h2", "closed_ts": 500, "resolution_ts": 500},
    ])
    decisions = pd.DataFrame([{"wallet": "w1", "timestamp": 200},
                              {"wallet": "w2", "timestamp": 200}])
    rolling = rolling_skill_scores(decisions, positions, markets, min_markets=1)
    assert rolling.loc[0, "n_markets"] == 1
    assert rolling.loc[1, "n_markets"] == 0 if False else pd.isna(rolling.loc[1, "n_markets"])
    assert abs(rolling.loc[0, "prior_mean"] - 0.2) < 1e-12


def test_duplicate_market_observation_does_not_inflate_history_count():
    positions = pd.DataFrame([
        {"wallet": "w1", "condition_id": "h1", "roi": 0.4, "capital": 10,
         "complete": True, "gross_roi": 0.4, "accounting_complete": 1},
        {"wallet": "w1", "condition_id": "h1", "roi": 0.4, "capital": 10,
         "complete": True, "gross_roi": 0.4, "accounting_complete": 1},
    ])
    markets = pd.DataFrame([
        {"condition_id": "h1", "closed_ts": 100, "resolution_ts": 100},
    ])
    rolling = rolling_skill_scores(
        pd.DataFrame([{"wallet": "w1", "timestamp": 200}]),
        positions, markets, min_markets=1,
    )
    assert rolling.loc[0, "n_markets"] == 1


def test_unresolved_outcome_and_unmatched_timestamp_are_not_eligible():
    positions = pd.DataFrame([
        {"wallet": "w1", "condition_id": "open", "roi": 0.8, "capital": 10,
         "complete": True, "gross_roi": 0.8, "accounting_complete": 1},
    ])
    markets = pd.DataFrame([
        {"condition_id": "open", "closed_ts": pd.NA, "resolution_ts": pd.NA},
    ])
    rolling = rolling_skill_scores(
        pd.DataFrame([{"wallet": "w1", "timestamp": 500}]),
        positions, markets, min_markets=1,
    )
    assert pd.isna(rolling.loc[0, "eb_skill"])


def test_style_adjustment_is_fitted_before_live_history_and_has_zero_variance_fallback():
    prior = pd.DataFrame([
        {"wallet": "w1", "condition_id": "p1", "gross_roi": 0.2,
         "gross_capital": 10, "accounting_complete": 1, "entry_price": 0.2},
        {"wallet": "w1", "condition_id": "p2", "gross_roi": -0.1,
         "gross_capital": 10, "accounting_complete": 1, "entry_price": 0.8},
        {"wallet": "w2", "condition_id": "p3", "gross_roi": 0.2,
         "gross_capital": 10, "accounting_complete": 1, "entry_price": 0.5},
    ])
    prior_markets = pd.DataFrame([
        {"condition_id": "p1", "closed_ts": 100},
        {"condition_id": "p2", "closed_ts": 150},
        {"condition_id": "p3", "closed_ts": 175},
    ])
    style = fit_entry_price_style(prior)
    residual = style_residual(prior, style)
    assert "style_roi" in residual
    assert residual["style_roi"].notna().all()

    decisions = pd.DataFrame([{"wallet": "w1", "timestamp": 500}])
    historical = pd.concat([prior, prior], ignore_index=True)
    historical_markets = pd.concat([prior_markets, prior_markets], ignore_index=True)
    scored = rolling_style_skill_scores(
        decisions, historical, historical_markets, prior, prior_markets,
        min_markets=1,
    )
    assert not scored["style_cutpoints"].isna().all()


def test_availability_delay_moves_history_eligibility():
    positions = pd.DataFrame([
        {"wallet": "w1", "condition_id": "h1", "roi": 0.4, "capital": 10,
         "complete": True, "gross_roi": 0.4, "accounting_complete": 1},
    ])
    markets = pd.DataFrame([
        {"condition_id": "h1", "closed_ts": 100, "resolution_ts": 100},
    ])
    decision = pd.DataFrame([{"wallet": "w1", "timestamp": 200}])
    base = rolling_skill_scores(decision, positions, markets, min_markets=1)
    delayed = rolling_skill_scores(
        decision, positions, markets, min_markets=1,
        availability_delay_seconds=3601,
    )
    assert base.loc[0, "n_markets"] == 1
    assert pd.isna(delayed.loc[0, "n_markets"])


def test_minimum_history_diagnostics_cover_thresholds():
    positions = pd.DataFrame([
        {"wallet": "w1", "condition_id": f"h{i}", "roi": 0.1,
         "capital": 10, "complete": True, "gross_roi": 0.1,
         "accounting_complete": 1}
        for i in range(5)
    ])
    markets = pd.DataFrame([
        {"condition_id": f"h{i}", "closed_ts": 100 + i,
         "resolution_ts": 100 + i, "event_slug": f"e{i}"}
        for i in range(5)
    ])
    decisions = pd.DataFrame([{"wallet": "w1", "timestamp": 200}])
    diagnostics = minimum_history_diagnostics(
        decisions, positions, markets, (3, 5, 10, 20),
    )
    assert set(diagnostics["minimum_markets"]) == {3, 5, 10, 20}
    assert diagnostics.set_index("minimum_markets").loc[3, "covered_decisions"] == 1
