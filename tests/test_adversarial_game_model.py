"""Targeted tests for the Hide-or-Watch game model and endogenous-K extension."""

from __future__ import annotations

import numpy as np
import pytest

from src.adversarial_game_model import (
    interior_msne_comparative_statics,
    observer_best_response_set,
    solve_baseline_game,
    solve_endogenous_k_best_response,
    solve_finite_k_game,
    trader_best_response_set,
    verify_baseline_equilibrium,
    verify_finite_k_equilibrium,
)


def test_best_response_correspondences():
    # m* = c / (L * (d1 - dK)) = 0.20 / (1.0 * 0.50) = 0.40
    assert trader_best_response_set(0.20, 1.0, 0.20, 0.75, 0.25) == (0.0, 0.0)
    assert trader_best_response_set(0.60, 1.0, 0.20, 0.75, 0.25) == (1.0, 1.0)
    assert trader_best_response_set(0.40, 1.0, 0.20, 0.75, 0.25) == (0.0, 1.0)

    # h* = (d1 - w/G) / (d1 - dK) = (0.75 - 0.50) / 0.50 = 0.50
    assert observer_best_response_set(0.20, 1.0, 0.50, 0.75, 0.25) == (1.0, 1.0)
    assert observer_best_response_set(0.80, 1.0, 0.50, 0.75, 0.25) == (0.0, 0.0)
    assert observer_best_response_set(0.50, 1.0, 0.50, 0.75, 0.25) == (0.0, 1.0)


@pytest.mark.parametrize(
    "c,w,expected_regime,exp_h,exp_m",
    [
        (0.20, 0.85, "Reveal_Ignore", 0.0, 0.0),
        (0.60, 0.50, "Reveal_Watch", 0.0, 1.0),
        (0.20, 0.15, "Hide_Watch", 1.0, 1.0),
        (0.20, 0.50, "Interior_MSNE", 0.50, 0.40),
    ],
)
def test_baseline_equilibrium_regions_and_br_verification(c, w, expected_regime, exp_h, exp_m):
    eq = solve_baseline_game(E=2.0, L=1.0, G=1.0, c=c, w=w, d1=0.75, dK=0.25)
    assert eq.regime == expected_regime
    assert eq.h_star == pytest.approx(exp_h, abs=1e-12)
    assert eq.m_star == pytest.approx(exp_m, abs=1e-12)
    assert eq.br_gap_trader < 1e-12
    assert eq.br_gap_observer < 1e-12

    if expected_regime == "Interior_MSNE":
        assert eq.u_trader == pytest.approx(2.0 - c * 0.75 / 0.50, abs=1e-12)
        assert eq.u_observer == pytest.approx(0.0, abs=1e-12)


def test_boundary_cases_d1_eq_dK_and_zero_cost():
    # d1 == dK with positive c: Reveal strictly dominates Hide
    eq1 = solve_baseline_game(E=1.5, L=1.0, G=1.0, c=0.10, w=0.30, d1=0.50, dK=0.50)
    assert eq1.regime == "Reveal_Watch"
    assert eq1.h_star == 0.0
    assert eq1.m_star == 1.0
    assert eq1.br_gap_trader < 1e-12 and eq1.br_gap_observer < 1e-12

    # c == 0 in intermediate w/G: semi-mixed (h >= h*, m = 0)
    eq2 = solve_baseline_game(E=1.5, L=1.0, G=1.0, c=0.0, w=0.50, d1=0.75, dK=0.25)
    assert eq2.regime == "Boundary_c0_SemiMixed"
    assert eq2.m_star == 0.0
    assert eq2.h_star == pytest.approx(0.50, abs=1e-12)
    gap_t, gap_o = verify_baseline_equilibrium(0.80, 0.0, 1.5, 1.0, 1.0, 0.0, 0.50, 0.75, 0.25)
    assert gap_t < 1e-12 and gap_o < 1e-12


def test_comparative_statics_signs_and_finite_differences():
    L, G, c, w, d1, dK = 1.2, 1.5, 0.20, 0.60, 0.75, 0.25
    cs = interior_msne_comparative_statics(L, G, c, w, d1, dK)
    assert cs["dh_dd1"] > 0
    assert cs["dh_ddK"] > 0
    assert cs["dh_ddelta_uniform"] > 0
    assert cs["dm_dc"] > 0
    assert cs["dh_dw"] < 0
    assert cs["duT_dd1"] > 0
    assert cs["duT_ddK"] < 0

    eps = 1e-6
    eq0 = solve_baseline_game(1.0, L, G, c, w, d1, dK)
    eq_d1 = solve_baseline_game(1.0, L, G, c, w, d1 + eps, dK)
    eq_dK = solve_baseline_game(1.0, L, G, c, w, d1, dK + eps)
    assert (eq_d1.h_star - eq0.h_star) / eps == pytest.approx(cs["dh_dd1"], rel=1e-4)
    assert (eq_dK.h_star - eq0.h_star) / eps == pytest.approx(cs["dh_ddK"], rel=1e-4)


def test_endogenous_k_best_response_monotonicity_and_finite_game():
    d_sched = {1: 0.80, 2: 0.45, 4: 0.20}
    # At kappa=0.15, L=1.0:
    # m_12 = 0.15 / 0.35 = 0.4286; m_24 = 0.30 / 0.25 = 1.20 (>1, so K=4 never optimal for m<=1)
    assert solve_endogenous_k_best_response(0.20, 1.0, 1.0, 0.15, d_sched) == [1]
    assert solve_endogenous_k_best_response(0.80, 1.0, 1.0, 0.15, d_sched) == [2]

    # At kappa=0.08, L=1.0:
    # m_12 = 0.08 / 0.35 = 0.2286; m_24 = 0.16 / 0.25 = 0.64
    k_seq = [max(solve_endogenous_k_best_response(m, 1.0, 1.0, 0.08, d_sched)) for m in [0.1, 0.4, 0.9]]
    assert k_seq == [1, 2, 4]

    # Verify all computed equilibria across a grid satisfy best-response conditions
    for w_val in [0.10, 0.30, 0.60, 0.85]:
        for kappa_val in [0.05, 0.15, 0.30]:
            eqs = solve_finite_k_game(1.0, 1.0, 1.0, kappa_val, w_val, d_sched)
            assert len(eqs) >= 1
            for eq in eqs:
                gt, go = verify_finite_k_equilibrium(eq.probs, eq.m_star, 1.0, 1.0, 1.0, kappa_val, w_val, d_sched)
                assert gt < 1e-9
                assert go < 1e-9
                assert sum(eq.probs.values()) == pytest.approx(1.0, abs=1e-12)
