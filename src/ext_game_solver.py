"""General bimatrix Nash-equilibrium solver (vertex enumeration) for small games.

Used by Extension C (3x4 Hide-or-Watch). Exact for small games:

* Payoffs are shifted to be strictly positive (equilibria are invariant to this).
* Best-response polytopes  P = {x >= 0 : B^T x <= 1},  Q = {y >= 0 : A y <= 1}.
* All vertices are found by brute force (choose dim-many tight constraints, solve, check
  feasibility), which also handles degenerate games (vertices with extra tight constraints).
* A vertex pair (x, y) != (0, 0) is an equilibrium iff it is completely labeled.
  Normalising gives the *extreme* equilibria. In degenerate games, equilibrium components are
  convex hulls of compatible extreme equilibria; we report all extreme equilibria, so
  ``n_extreme > 1`` flags non-uniqueness explicitly rather than silently selecting one.

Every returned equilibrium is re-verified by ``verify_equilibrium`` (best-response gaps,
support consistency, normalisation, unilateral pure deviations).
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np

TOL = 1e-9


@dataclass(frozen=True)
class Equilibrium:
    x: np.ndarray  # row player mixed strategy
    y: np.ndarray  # column player mixed strategy
    u_row: float
    u_col: float
    gap_row: float
    gap_col: float


def _vertices(M: np.ndarray) -> list[tuple[np.ndarray, frozenset]]:
    """Vertices of {z >= 0 : M z <= 1}; returns (z, labels) with labels = tight constraints.

    Labels: variable i tight (z_i = 0) -> label i; constraint j tight -> label dim + j.
    """
    k, dim = M.shape
    G = np.vstack([-np.eye(dim), M])  # G z <= h
    h = np.concatenate([np.zeros(dim), np.ones(k)])
    out: list[tuple[np.ndarray, frozenset]] = []
    for rows in itertools.combinations(range(dim + k), dim):
        sub = G[list(rows)]
        if abs(np.linalg.det(sub)) < 1e-12:
            continue
        z = np.linalg.solve(sub, h[list(rows)])
        if np.all(G @ z <= h + 1e-9):
            z = np.where(np.abs(z) < 1e-12, 0.0, z)
            if any(np.allclose(z, v, atol=1e-10) for v, _ in out):
                continue
            tight = np.isclose(G @ z, h, atol=1e-9)
            out.append((z, frozenset(np.flatnonzero(tight).tolist())))
    return out


def verify_equilibrium(A: np.ndarray, B: np.ndarray, x: np.ndarray, y: np.ndarray, tol: float = 1e-7) -> tuple[bool, float, float]:
    """Check normalisation, non-negativity, and that no pure deviation is profitable."""
    if np.any(x < -tol) or np.any(y < -tol) or abs(x.sum() - 1) > tol or abs(y.sum() - 1) > tol:
        return False, np.inf, np.inf
    row_payoffs = A @ y
    col_payoffs = B.T @ x
    gap_r = float(row_payoffs.max() - x @ row_payoffs)
    gap_c = float(col_payoffs.max() - col_payoffs @ y)
    # support consistency: every played action is a best response
    sup_ok = np.all(row_payoffs[x > tol] >= row_payoffs.max() - tol) and np.all(col_payoffs[y > tol] >= col_payoffs.max() - tol)
    return bool(gap_r <= tol and gap_c <= tol and sup_ok), gap_r, gap_c


def solve(A: np.ndarray, B: np.ndarray) -> list[Equilibrium]:
    """All extreme Nash equilibria of the bimatrix game (A: row payoffs, B: column payoffs)."""
    A = np.asarray(A, float)
    B = np.asarray(B, float)
    m, n = A.shape
    shift = 1.0 - min(A.min(), B.min())
    A1, B1 = A + shift, B + shift
    # P over x in R^m: constraints B1^T x <= 1 (labels m..m+n-1 = column actions)
    # Q over y in R^n: constraints A1 y <= 1 (labels: row actions)
    P = _vertices(B1.T)
    Q = _vertices(A1)
    eqs: list[Equilibrium] = []
    all_labels = set(range(m + n))
    for x, lx in P:
        if x.sum() <= TOL:
            continue
        for y, ly in Q:
            if y.sum() <= TOL:
                continue
            # map Q labels into the common label space: y_j = 0 -> label m + j; (A1 y)_i = 1 -> label i
            ly_common = {(m + j) if j < n else (j - n) for j in ly}
            if set(lx) | ly_common != all_labels:
                continue
            xs, ys = x / x.sum(), y / y.sum()
            ok, gr, gc = verify_equilibrium(A, B, xs, ys)
            if not ok:
                continue
            if any(np.allclose(xs, e.x, atol=1e-8) and np.allclose(ys, e.y, atol=1e-8) for e in eqs):
                continue
            eqs.append(Equilibrium(xs, ys, float(xs @ A @ ys), float(xs @ B @ ys), gr, gc))
    return eqs


def pure_equilibria(A: np.ndarray, B: np.ndarray, tol: float = 1e-12) -> list[tuple[int, int]]:
    """All pure-strategy equilibria by direct best-response check (independent cross-check)."""
    out = []
    for i in range(A.shape[0]):
        for j in range(A.shape[1]):
            if A[i, j] >= A[:, j].max() - tol and B[i, j] >= B[i, :].max() - tol:
                out.append((i, j))
    return out
