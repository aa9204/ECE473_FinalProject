"""Validation of the general vertex-enumeration solver used in Extension C."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adversarial_game_model import solve_baseline_game  # noqa: E402
from ext_game_solver import pure_equilibria, solve, verify_equilibrium  # noqa: E402


def baseline_matrices(E, L, G, c, w, d1, dK):
    # rows: Reveal, Hide ; cols: Watch, Ignore
    A = np.array([[E - L * d1, E], [E - c - L * dK, E - c]])
    B = np.array([[G * d1 - w, 0.0], [G * dK - w, 0.0]])
    return A, B


def test_matching_pennies_unique_mixed():
    A = np.array([[1, -1], [-1, 1]])
    eqs = solve(A, -A)
    assert len(eqs) == 1
    assert np.allclose(eqs[0].x, [0.5, 0.5]) and np.allclose(eqs[0].y, [0.5, 0.5])


def test_coordination_game_three_equilibria():
    A = np.array([[2, 0], [0, 1]])
    eqs = solve(A, A)
    assert len(eqs) == 3
    xs = sorted(round(e.x[0], 6) for e in eqs)
    assert xs == [0.0, round(1 / 3, 6), 1.0]


@pytest.mark.parametrize("c,w", [(0.1, 0.5), (0.3, 0.5), (0.1, 0.1), (0.1, 0.9), (0.6, 0.5)])
def test_reproduces_closed_form_2x2(c, w):
    E, L, G, d1, dK = 1.0, 1.0, 1.0, 0.75, 0.25
    ref = solve_baseline_game(E, L, G, c, w, d1, dK)
    A, B = baseline_matrices(E, L, G, c, w, d1, dK)
    eqs = solve(A, B)
    assert len(eqs) == 1  # generic interior of each region: unique
    e = eqs[0]
    assert e.x[1] == pytest.approx(ref.h_star, abs=1e-9)
    assert e.y[0] == pytest.approx(ref.m_star, abs=1e-9)
    assert e.u_row == pytest.approx(ref.u_trader, abs=1e-9)


def test_reproduces_committed_detector_design_sweep():
    """Every non-boundary point of the presentation sweep table is reproduced exactly."""
    t = pd.read_csv(ROOT / "output" / "adversarial" / "game" / "table_detector_design_sweeps.csv")
    t = t[~t["regime"].str.startswith("Boundary")]
    # sweep defaults documented in FINAL_RESULTS_REFERENCE: c/L = 0.20, w/G = 0.50, E = L = G = 1
    for r in t.itertuples():
        A, B = baseline_matrices(1.0, 1.0, 1.0, 0.20, 0.50, r.d1, r.dK)
        eqs = solve(A, B)
        assert len(eqs) == 1, r
        assert eqs[0].x[1] == pytest.approx(r.h_star, abs=1e-8)
        assert eqs[0].y[0] == pytest.approx(r.m_star, abs=1e-8)


def test_boundary_reports_multiple_extreme_equilibria():
    # c/L == d1 - dK, dK < w/G < d1 : continuum {(h, Watch): h in [0, h*]} -> 2 extreme points
    A, B = baseline_matrices(1.0, 1.0, 1.0, 0.5, 0.5, 0.75, 0.25)
    eqs = solve(A, B)
    assert len(eqs) >= 2
    hs = sorted(e.x[1] for e in eqs)
    assert hs[0] == pytest.approx(0.0, abs=1e-9)
    assert hs[-1] == pytest.approx((0.75 - 0.5) / 0.5, abs=1e-9)


def test_random_games_all_outputs_verified_and_pure_agree():
    rng = np.random.default_rng(0)
    for _ in range(200):
        A = rng.normal(size=(3, 4))
        B = rng.normal(size=(3, 4))
        eqs = solve(A, B)
        assert len(eqs) >= 1  # Nash existence
        assert len(eqs) % 2 == 1  # generic games: odd number of equilibria
        for e in eqs:
            ok, _, _ = verify_equilibrium(A, B, e.x, e.y)
            assert ok
        pure = {(int(np.argmax(e.x)), int(np.argmax(e.y))) for e in eqs if e.x.max() > 1 - 1e-9 and e.y.max() > 1 - 1e-9}
        assert pure == set(pure_equilibria(A, B))


@pytest.mark.parametrize("kappa,w", [(0.05, 0.3), (0.2, 0.3), (0.05, 0.05), (0.05, 0.9)])
def test_extended_game_restricted_to_2x2_reproduces_original(kappa, w):
    from ext_c_extended_game import payoff_matrices
    X = np.array([[0.0, 0.70, 0.80, 0.75], [0.0, 0.20, 0.60, 0.40], [0.0, 0.05, 0.10, 0.08]])
    Kbar = np.array([1.0, 3.0, 6.0])
    A, B = payoff_matrices(X, Kbar, kappa, w)
    sub = np.ix_([0, 1], [1, 0])  # rows Reveal, Hide-res ; cols Econ(=Watch), Ignore
    eqs = solve(A[sub], B[sub])
    ref = solve_baseline_game(1.0, 1.0, 1.0, kappa * 2.0, w, 0.70, 0.20)
    assert len(eqs) == 1
    assert eqs[0].x[1] == pytest.approx(ref.h_star, abs=1e-9)
    assert eqs[0].y[0] == pytest.approx(ref.m_star, abs=1e-9)
