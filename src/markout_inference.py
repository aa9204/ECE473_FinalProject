"""Versioned markout matching and finite-simulation inference helpers for Phase 1D."""
from __future__ import annotations

import numpy as np
import pandas as _pd


MARKOUT_MAX_DISTANCE_SECONDS = {
    1: 15 * 60,
    24: 2 * 3600,
}


def match_forward_price(
    trades: _pd.DataFrame,
    reference: _pd.DataFrame,
    horizon_seconds: int,
    max_distance_seconds: int,
) -> _pd.DataFrame:
    """Match outcome-0 price observations without stale-price imputation.

    `reference` must contain condition_id, t, and p. `p` may be a price-history
    midpoint/price or an explicitly labeled transaction-price source. The source
    label is carried outside this function and must not be inferred by callers.
    """
    tr = trades.copy().reset_index(drop=True)
    tr["_markout_row"] = np.arange(len(tr))
    tr["markout_target_ts"] = tr["timestamp"].astype("int64") + horizon_seconds

    r = reference.copy()
    r = r.rename(columns={c: c for c in r.columns})
    r["t"] = r["t"].astype("int64")
    r["matched_ref_t"] = r["t"]
    r = r.sort_values(["t", "condition_id"])

    if r.empty:
        out = tr.copy()
        out["markout_actual_ts"] = np.nan
        out["markout_matched_price"] = np.nan
        out["markout_timestamp_distance_seconds"] = np.nan
        out["reference_price_age_seconds"] = np.nan
        return out

    q = tr[["condition_id", "markout_target_ts", "_markout_row"]].copy()
    q = q.rename(columns={"markout_target_ts": "t"})
    q = q.sort_values(["t", "_markout_row"])
    m = _pd.merge_asof(
        q,
        r,
        on="t",
        by="condition_id",
        direction="backward",
        allow_exact_matches=True,
    )
    m = m.sort_values("_markout_row")

    distance = m["t"] - m["t"].where(m["p"].notna())
    # merge_asof supplies no separate reference timestamp; add it explicitly.
    if "matched_t" in r.columns:
        raise ValueError("reference unexpectedly contains matched_t")
    matched_t = m["matched_ref_t"].to_numpy(float)
    matched_p = m["p"].to_numpy(float)
    target_t = m["t"].to_numpy(float)
    distance = target_t - matched_t
    stale = ~np.isfinite(distance) | (distance > max_distance_seconds) | (distance < 0)
    matched_t = np.where(stale, np.nan, matched_t)
    matched_p = np.where(stale, np.nan, matched_p)

    out = tr.copy()
    out["markout_actual_ts"] = matched_t
    out["markout_matched_price"] = matched_p
    out["markout_timestamp_distance_seconds"] = (
        out["markout_target_ts"].astype(float) - out["markout_actual_ts"]
    )
    out["reference_price_age_seconds"] = out["markout_timestamp_distance_seconds"]
    out["_markout_row"] = tr["_markout_row"]
    out = out.drop(columns=["_markout_row"])
    return out


def add_markouts_versioned(
    trades: _pd.DataFrame,
    reference: _pd.DataFrame,
    hours: list[int],
    max_distance_seconds: dict[int, int] | None = None,
    transaction_price_source: bool = False,
) -> _pd.DataFrame:
    """Add outcome-0 markouts with horizon-specific maximum staleness."""
    tolerances = dict(MARKOUT_MAX_DISTANCE_SECONDS)
    if max_distance_seconds:
        tolerances.update(max_distance_seconds)
    out = trades.copy()
    for h in hours:
        m = match_forward_price(
            out,
            reference,
            h * 3600,
            int(tolerances[h]),
        )
        actual = m["markout_matched_price"].to_numpy(float)
        target = m["markout_target_ts"].to_numpy(float)
        resolution = m["resolution_ts"].to_numpy(float)
        outcome = m["outcome0"].to_numpy(float)
        dir0 = m["dir0"].to_numpy(float)
        p0 = m["p0"].to_numpy(float)

        past_resolution = target >= resolution
        future_price = np.where(past_resolution, outcome, actual)
        markout = dir0 * (future_price - p0)
        markout[(past_resolution & ~np.isfinite(resolution))] = np.nan
        markout[~past_resolution & ~np.isfinite(actual)] = np.nan

        out[f"markout_{h}h"] = markout
        out[f"markout_{h}h_target_ts"] = target
        out[f"markout_{h}h_actual_ts"] = m["markout_actual_ts"]
        out[f"markout_{h}h_timestamp_distance_seconds"] = m[
            "markout_timestamp_distance_seconds"
        ]
        out["reference_price_age_seconds"] = m[
            "markout_timestamp_distance_seconds"
        ]
        out[f"markout_{h}h_source"] = (
            "transaction_price" if transaction_price_source else "price_history"
        )
        out[f"markout_{h}h_max_distance_seconds"] = int(tolerances[h])
    if "resolution_ts" in out and "outcome0" in out:
        out["markout_res"] = out["dir0"] * (out["outcome0"] - out["p0"])
    return out


def finite_permutation_pvalue(
    simulated: np.ndarray,
    observed: float,
    alternative: str = "greater",
) -> float:
    """Return a finite Monte Carlo p-value: (b + 1) / (B + 1)."""
    s = np.asarray(simulated, dtype=float)
    s = s[np.isfinite(s)]
    if not np.isfinite(observed):
        return float("nan")
    if alternative == "greater":
        b = int(np.sum(s >= observed))
    elif alternative == "less":
        b = int(np.sum(s <= observed))
    elif alternative == "two-sided":
        b = int(np.sum(np.abs(s) >= abs(observed)))
    else:
        raise ValueError("alternative must be greater, less, or two-sided")
    if len(s) == 0:
        return float("nan")
    return float((b + 1) / (len(s) + 1))


def event_block_bootstrap(
    frame: _pd.DataFrame,
    statistic_column: str,
    event_column: str,
    statistic,
    draws: int,
    seed: int,
) -> np.ndarray:
    """Resample whole events with replacement; repeated rows stay with their event."""
    rng = np.random.default_rng(seed)
    d = frame.dropna(subset=[statistic_column, event_column]).copy()
    events = d[event_column].dropna().drop_duplicates().to_numpy()
    values = np.full(draws, np.nan)
    for i in range(draws):
        if len(events) == 0:
            break
        chosen = rng.choice(events, size=len(events), replace=True)
        selected = d[d[event_column].isin(chosen)].copy()
        if len(selected):
            values[i] = statistic(selected[statistic_column].to_numpy(float))
    return values
