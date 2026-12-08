"""Unit and point-in-time leakage tests for the shared Extension B/C/A detection engine."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adversarial_detector_tradeoff import _simulate_entered_rotation, _simulate_resolved_rotation  # noqa: E402
from ext_detection import (  # noqa: E402
    calibrate_threshold, first_flags, fragment_map, policy_score, rmst, score_paths, window_paths,
)
from s34_phase1e_estimator_robustness import original_roi_tstat  # noqa: E402


def _synthetic(rng, n_wallets=30):
    econ, dirn = [], []
    for w in range(n_wallets):
        for m in range(rng.integers(2, 9)):
            econ.append({"wallet": f"w{w}", "condition_id": f"m{m}", "avail_ts": float(rng.integers(0, 100)),
                         "value": float(rng.normal())})
            for _ in range(rng.integers(1, 4)):
                dirn.append({"wallet": f"w{w}", "condition_id": f"m{m}", "avail_ts": float(rng.integers(0, 100)),
                             "value": float(rng.normal())})
    return pd.DataFrame(econ), pd.DataFrame(dirn)


def _brute(econ, dirn, wallet, t):
    e = econ[(econ.wallet == wallet) & (econ.avail_ts <= t)]["value"]
    es = original_roi_tstat(e) if len(e) >= 3 else np.nan
    d = dirn[(dirn.wallet == wallet) & (dirn.avail_ts <= t)]
    mm = d.groupby("condition_id")["value"].mean()
    ds = original_roi_tstat(mm) if len(mm) >= 3 else np.nan
    return es, ds


def test_score_paths_equal_bruteforce_point_in_time():
    rng = np.random.default_rng(1)
    econ, dirn = _synthetic(rng)
    p = score_paths(econ, dirn)
    for r in p.sample(200, random_state=0).itertuples():
        es, ds = _brute(econ, dirn, r.id, r.t)
        assert (np.isnan(es) and np.isnan(r.econ_score)) or r.econ_score == pytest.approx(es, rel=1e-8, abs=1e-8)
        assert (np.isnan(ds) and np.isnan(r.dir_score)) or r.dir_score == pytest.approx(ds, rel=1e-7, abs=1e-7)


def test_no_lookahead_future_evidence_does_not_change_past_scores():
    rng = np.random.default_rng(2)
    econ, dirn = _synthetic(rng)
    p1 = score_paths(econ, dirn)
    # Perturb only evidence that arrives after t=50; states at t<=50 must be unchanged.
    econ2, dirn2 = econ.copy(), dirn.copy()
    econ2.loc[econ2.avail_ts > 50, "value"] += 100.0
    dirn2.loc[dirn2.avail_ts > 50, "value"] -= 100.0
    p2 = score_paths(econ2, dirn2)
    a = p1[p1.t <= 50].reset_index(drop=True)
    b = p2[p2.t <= 50].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_adaptive_switches_to_econ_once_eligible():
    p = pd.DataFrame({"econ_score": [np.nan, np.nan, 1.0], "dir_score": [np.nan, 2.0, 5.0]})
    s = policy_score(p, "adaptive")
    assert np.isnan(s[0]) and s[1] == 2.0 and s[2] == 1.0
    c = policy_score(p, "combined")
    assert c[2] == pytest.approx(6.0 / np.sqrt(2))


def test_calibration_and_rmst():
    mx = pd.Series([5.0, 4.0, 3.0, np.nan, np.nan], index=list("abcde"))
    tau, rate = calibrate_threshold(mx, n_units=10, target_rate=0.2)
    assert tau == 4.0 and rate == pytest.approx(0.2)
    tau, rate = calibrate_threshold(mx, n_units=10, target_rate=0.5)  # unattainable
    assert tau == 3.0 and rate == pytest.approx(0.3)
    assert rmst(pd.Series([10.0, np.nan, 70.0]), 60) == pytest.approx((10 + 60 + 60) / 3)


def test_window_and_first_flag():
    paths = pd.DataFrame({"id": ["a#0", "a#1", "a#1"], "t": [86400.0 * 5, 86400.0 * 10, 86400.0 * 70],
                          "econ_n": 3, "econ_score": [0.5, 3.0, 9.0], "dir_n": 0, "dir_score": np.nan})
    wp = window_paths(paths, pd.Series({"a#0": "a", "a#1": "a"}), pd.Series({"a": 0.0}), 60)
    f = first_flags(wp, "econ", 2.0)
    assert len(f) == 1 and f.loc[0, "flag_days"] == pytest.approx(10.0) and f.loc[0, "flag_id"] == "a#1"


def test_fragment_counts_match_presentation_rotation_rules():
    rng = np.random.default_rng(3)
    rows = []
    for w in range(40):
        n = rng.integers(1, 25)
        et = np.sort(rng.uniform(0, 1000, n))
        av = et + rng.uniform(5, 300, n)
        av[rng.random(n) < 0.1] = np.nan
        rows.append(pd.DataFrame({"wallet": f"w{w}", "condition_id": [f"m{i}" for i in range(n)],
                                  "entry_ts": et, "outcome_available_ts": av}))
    entries = pd.concat(rows, ignore_index=True)
    for scheme, ref in [("resolved", _simulate_resolved_rotation), ("entered", _simulate_entered_rotation)]:
        fm = fragment_map(entries, scheme, k=3)
        got = fm.groupby("wallet")["identity"].nunique()
        for w, g in entries.groupby("wallet"):
            g = g.sort_values(["entry_ts", "condition_id"])
            assert got[w] == ref(g, 3), (scheme, w)
    # every market maps to exactly one identity; trading activity is preserved
    fm = fragment_map(entries, "balanced", k=3, rng=np.random.default_rng(0))
    assert len(fm) == len(entries) and fm.duplicated(["wallet", "condition_id"]).sum() == 0
    res = fragment_map(entries, "resolved", k=3).groupby("wallet")["identity"].nunique()
    bal = fm.groupby("wallet")["identity"].nunique()
    assert (bal <= res).all()
