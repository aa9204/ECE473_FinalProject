"""Stage 2 observable transaction-price proxies, own-execution exclusion, and price-event detection."""
from __future__ import annotations

import numpy as np
import pandas as pd

# Phase 1D primary and alternative tolerances (seconds)
PRIMARY_PRE_TOLERANCE_SEC = 15 * 60
ALT_PRE_TOLERANCE_SEC = 30 * 60

PRIMARY_FORWARD_TOLERANCES_SEC = {
    1: 15 * 60,
    24: 2 * 3600,
}
ALT_FORWARD_TOLERANCES_SEC = {
    1: 30 * 60,
    24: 4 * 3600,
}

LOOKBACK_TOLERANCES_SEC = {
    1: 15 * 60,
    6: 60 * 60,
    24: 2 * 3600,
}


def build_market_price_series(executions: pd.DataFrame) -> tuple[pd.DataFrame, dict[tuple[str, str], set[str]]]:
    """Construct deduplicated transaction-price series per market and wallet->tx_hash exclusion map.

    Avoids double-counting maker and taker sides of the same underlying `tx_hash`.
    Prefers the taker representation when available; otherwise uses USDC-weighted `p0`.
    Returns:
      ref_df: DataFrame with columns [condition_id, t, p, tx_hash, usdc] sorted by (condition_id, t, tx_hash).
      wallet_txs: dict mapping (condition_id, wallet) -> set of tx_hash strings participated in by wallet.
    """
    req = {"condition_id", "tx_hash", "timestamp", "wallet", "role", "p0", "usdc"}
    missing = req - set(executions.columns)
    if missing:
        raise ValueError(f"executions missing required columns: {sorted(missing)}")

    df = executions[["condition_id", "tx_hash", "timestamp", "wallet", "role", "p0", "usdc"]].copy()
    df["condition_id"] = df["condition_id"].astype(str)
    df["tx_hash"] = df["tx_hash"].astype(str)
    df["wallet"] = df["wallet"].astype(str).str.lower()
    df["t"] = pd.to_numeric(df["timestamp"], errors="coerce").astype("int64")
    df["p0"] = pd.to_numeric(df["p0"], errors="coerce")
    df["usdc"] = pd.to_numeric(df["usdc"], errors="coerce").fillna(0.0)
    df = df[np.isfinite(df["p0"])].copy()

    # Map (condition_id, wallet) -> set of tx_hash (both maker and taker sides)
    wallet_txs: dict[tuple[str, str], set[str]] = {}
    for (cid, w), grp in df.groupby(["condition_id", "wallet"], sort=False):
        wallet_txs[(cid, w)] = set(grp["tx_hash"].tolist())

    # Deduplicate to one price observation per (condition_id, tx_hash)
    takers = df[df["role"] == "taker"].copy()
    if not takers.empty:
        takers["pu"] = takers["p0"] * takers["usdc"].clip(lower=1e-12)
        takers["w"] = takers["usdc"].clip(lower=1e-12)
        tk_agg = takers.groupby(["condition_id", "tx_hash"], as_index=False).agg(
            t=("t", "min"),
            pu=("pu", "sum"),
            w=("w", "sum"),
            usdc=("usdc", "sum"),
        )
        tk_agg["p"] = tk_agg["pu"] / tk_agg["w"]
        tk_agg = tk_agg[["condition_id", "t", "p", "tx_hash", "usdc"]]
    else:
        tk_agg = pd.DataFrame(columns=["condition_id", "t", "p", "tx_hash", "usdc"])

    seen_tx = set(zip(tk_agg["condition_id"], tk_agg["tx_hash"]))
    if len(seen_tx) < df.groupby(["condition_id", "tx_hash"]).ngroups:
        mask_other = [
            (c, tx) not in seen_tx for c, tx in zip(df["condition_id"], df["tx_hash"])
        ]
        other = df[mask_other].copy()
        other["pu"] = other["p0"] * other["usdc"].clip(lower=1e-12)
        other["w"] = other["usdc"].clip(lower=1e-12)
        oth_agg = other.groupby(["condition_id", "tx_hash"], as_index=False).agg(
            t=("t", "min"),
            pu=("pu", "sum"),
            w=("w", "sum"),
            usdc=("usdc", "sum"),
        )
        oth_agg["p"] = oth_agg["pu"] / oth_agg["w"]
        oth_agg = oth_agg[["condition_id", "t", "p", "tx_hash", "usdc"]]
        ref_df = pd.concat([tk_agg, oth_agg], ignore_index=True)
    else:
        ref_df = tk_agg

    ref_df = ref_df.sort_values(["condition_id", "t", "tx_hash"]).reset_index(drop=True)
    return ref_df, wallet_txs


def _index_ref_by_market(ref_df: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    out = {}
    for cid, grp in ref_df.groupby("condition_id", sort=False):
        out[str(cid)] = (
            grp["t"].to_numpy(dtype=np.int64),
            grp["p"].to_numpy(dtype=np.float64),
            grp["tx_hash"].to_numpy(dtype=object),
            grp["usdc"].to_numpy(dtype=np.float64),
        )
    return out


def _match_backward_excluding(
    ref_t: np.ndarray,
    ref_p: np.ndarray,
    ref_tx: np.ndarray,
    target_t: int,
    min_t: int | None,
    max_dist: int,
    strictly_before_target: bool,
    excluded_txs: set[str],
) -> tuple[float, float, float]:
    """Find latest ref_t <= target_t (or < target_t) not in excluded_txs within max_dist."""
    if len(ref_t) == 0:
        return np.nan, np.nan, np.nan
    side = "left" if strictly_before_target else "right"
    idx = int(np.searchsorted(ref_t, target_t, side=side)) - 1
    while idx >= 0:
        rt = int(ref_t[idx])
        dist = target_t - rt
        if dist > max_dist:
            return np.nan, np.nan, np.nan
        if min_t is not None and rt <= min_t:
            return np.nan, np.nan, np.nan
        if ref_tx[idx] not in excluded_txs:
            return float(ref_p[idx]), float(rt), float(dist)
        idx -= 1
    return np.nan, np.nan, np.nan


def attach_stage2_prices(
    trades: pd.DataFrame,
    ref_df: pd.DataFrame,
    wallet_txs: dict[tuple[str, str], set[str]],
    pre_tolerance_sec: int = PRIMARY_PRE_TOLERANCE_SEC,
    forward_tolerances_sec: dict[int, int] | None = None,
    lookback_hours: tuple[int, ...] = (1, 6, 24),
    lookback_tolerances_sec: dict[int, int] | None = None,
    exclude_own_tx: bool = True,
) -> pd.DataFrame:
    """Attach pre-trade p(m,t-), forward p(m,t+h) (no outcome substitution), and prior M(m,t,L).

    Expects `trades` to have condition_id, wallet, timestamp, p0, dir0, resolution_ts.
    """
    fwd_tol = dict(PRIMARY_FORWARD_TOLERANCES_SEC)
    if forward_tolerances_sec:
        fwd_tol.update(forward_tolerances_sec)
    lb_tol = dict(LOOKBACK_TOLERANCES_SEC)
    if lookback_tolerances_sec:
        lb_tol.update(lookback_tolerances_sec)

    d = trades.copy().reset_index(drop=True)
    n = len(d)
    ref_map = _index_ref_by_market(ref_df)

    p_pre = np.full(n, np.nan, dtype=float)
    t_pre = np.full(n, np.nan, dtype=float)
    age_pre = np.full(n, np.nan, dtype=float)
    own_excluded_any = np.zeros(n, dtype=bool)

    fwd_p = {h: np.full(n, np.nan, dtype=float) for h in fwd_tol}
    fwd_t = {h: np.full(n, np.nan, dtype=float) for h in fwd_tol}
    fwd_age = {h: np.full(n, np.nan, dtype=float) for h in fwd_tol}

    lb_p = {L: np.full(n, np.nan, dtype=float) for L in lookback_hours}
    prior_move = {L: np.full(n, np.nan, dtype=float) for L in lookback_hours}

    recent_usdc_1h = np.full(n, np.nan, dtype=float)
    recent_usdc_24h = np.full(n, np.nan, dtype=float)
    vol_24h = np.full(n, np.nan, dtype=float)

    cids = d["condition_id"].astype(str).to_numpy()
    wallets = d["wallet"].astype(str).str.lower().to_numpy()
    ts_arr = pd.to_numeric(d["timestamp"], errors="coerce").to_numpy(dtype=np.int64)
    res_arr = pd.to_numeric(d["resolution_ts"], errors="coerce").to_numpy(dtype=float)

    empty_set: set[str] = set()
    for i in range(n):
        cid = cids[i]
        if cid not in ref_map:
            continue
        ref_t, ref_p, ref_tx, ref_usdc = ref_map[cid]
        w = wallets[i]
        excl = wallet_txs.get((cid, w), empty_set) if exclude_own_tx else empty_set
        if excl:
            own_excluded_any[i] = True
        t = int(ts_arr[i])
        res_t = res_arr[i]

        # 1. Pre-trade reference price p(m, t-) strictly before t
        pp, tp, ap = _match_backward_excluding(
            ref_t, ref_p, ref_tx, t, None, pre_tolerance_sec, True, excl
        )
        p_pre[i], t_pre[i], age_pre[i] = pp, tp, ap

        # 2. Forward reference price p(m, t+h), strictly before resolution_ts (no outcome substitution)
        for h, tol in fwd_tol.items():
            target = t + int(h) * 3600
            if np.isfinite(res_t) and target >= res_t:
                continue
            fp, ft, fa = _match_backward_excluding(
                ref_t, ref_p, ref_tx, target, t, int(tol), False, excl
            )
            fwd_p[h][i], fwd_t[h][i], fwd_age[h][i] = fp, ft, fa

        # 3. Backward lookbacks p(m, t-L) and M(m, t, L) = p(m, t-) - p(m, t-L)
        for L in lookback_hours:
            target_l = t - int(L) * 3600
            tol_l = int(lb_tol.get(L, 2 * 3600))
            lp, _, _ = _match_backward_excluding(
                ref_t, ref_p, ref_tx, target_l, None, tol_l, False, excl
            )
            lb_p[L][i] = lp
            if np.isfinite(pp) and np.isfinite(lp):
                prior_move[L][i] = pp - lp

        # 4. Trailing activity & volatility in [t - 24h, t), excluding wallet's own tx_hash
        lo_24 = int(np.searchsorted(ref_t, t - 86400, side="left"))
        lo_1 = int(np.searchsorted(ref_t, t - 3600, side="left"))
        hi_t = int(np.searchsorted(ref_t, t, side="left"))
        if hi_t > lo_1:
            sl_tx = ref_tx[lo_1:hi_t]
            sl_u = ref_usdc[lo_1:hi_t]
            keep_1 = np.array([tx not in excl for tx in sl_tx], dtype=bool)
            recent_usdc_1h[i] = float(sl_u[keep_1].sum()) if keep_1.any() else 0.0
        else:
            recent_usdc_1h[i] = 0.0

        if hi_t > lo_24:
            sl_tx = ref_tx[lo_24:hi_t]
            sl_u = ref_usdc[lo_24:hi_t]
            sl_p = ref_p[lo_24:hi_t]
            keep_24 = np.array([tx not in excl for tx in sl_tx], dtype=bool)
            recent_usdc_24h[i] = float(sl_u[keep_24].sum()) if keep_24.any() else 0.0
            pts = sl_p[keep_24]
            if len(pts) >= 3:
                vol_24h[i] = float(np.std(np.diff(pts), ddof=1))
        else:
            recent_usdc_24h[i] = 0.0

    d["p_pre"] = p_pre
    d["p_pre_actual_ts"] = t_pre
    d["p_pre_age_sec"] = age_pre
    d["own_tx_excluded"] = own_excluded_any
    d["recent_usdc_1h"] = recent_usdc_1h
    d["recent_usdc_24h"] = recent_usdc_24h
    d["volatility_24h"] = vol_24h

    dir0 = pd.to_numeric(d["dir0"], errors="coerce").to_numpy(dtype=float)
    p0 = pd.to_numeric(d["p0"], errors="coerce").to_numpy(dtype=float)

    for h in fwd_tol:
        d[f"p_fwd_{h}h"] = fwd_p[h]
        d[f"p_fwd_{h}h_actual_ts"] = fwd_t[h]
        d[f"p_fwd_{h}h_age_sec"] = fwd_age[h]
        # Stage 2 anticipatory markout: d * [p(m, t+h) - p(m, t-)]
        d[f"A_{h}h"] = dir0 * (fwd_p[h] - p_pre)
        # Execution-price-based markout: d * [p(m, t+h) - p0]
        d[f"exec_markout_{h}h"] = dir0 * (fwd_p[h] - p0)

    for L in lookback_hours:
        d[f"p_lb_{L}h"] = lb_p[L]
        d[f"prior_move_{L}h"] = prior_move[L]

    return d


def compute_market_backward_moves(
    ref_df: pd.DataFrame,
    markets: pd.DataFrame,
    lookback_hours: int = 1,
    lookback_tolerance_sec: int | None = None,
) -> pd.DataFrame:
    """Compute backward-looking price movement M(m, t, L) = p(m, t) - p(m, t-L) on market ref series.

    Strictly uses observations <= t and before resolution_ts, independent of any individual wallet.
    """
    tol = int(lookback_tolerance_sec or LOOKBACK_TOLERANCES_SEC.get(lookback_hours, 2 * 3600))
    lag_sec = int(lookback_hours) * 3600
    res_map = dict(zip(markets["condition_id"].astype(str), pd.to_numeric(markets["resolution_ts"], errors="coerce")))
    ref_map = _index_ref_by_market(ref_df)

    rows = []
    empty_set: set[str] = set()
    for cid, (ref_t, ref_p, ref_tx, _) in ref_map.items():
        res_t = res_map.get(cid, np.nan)
        for idx in range(len(ref_t)):
            t = int(ref_t[idx])
            if np.isfinite(res_t) and t >= res_t:
                continue
            lp, lt, la = _match_backward_excluding(
                ref_t, ref_p, ref_tx, t - lag_sec, None, tol, False, empty_set
            )
            if np.isfinite(lp):
                rows.append({
                    "condition_id": cid,
                    "event_ts": t,
                    "event_tx_hash": str(ref_tx[idx]),
                    "p_event": float(ref_p[idx]),
                    "p_lag": lp,
                    "move": float(ref_p[idx] - lp),
                    "abs_move": abs(float(ref_p[idx] - lp)),
                    "lag_age_sec": la,
                })
    return pd.DataFrame(rows)


def calibrate_move_threshold(
    candidate_moves: pd.DataFrame,
    training_market_ids: set[str],
    quantile: float = 0.90,
) -> float:
    """Calibrate |M(m, t, L)| threshold strictly on training markets."""
    tr = candidate_moves[candidate_moves["condition_id"].astype(str).isin(training_market_ids)]
    vals = tr["abs_move"].dropna().to_numpy(dtype=float)
    if len(vals) == 0:
        return float("nan")
    return float(np.quantile(vals, quantile))


def detect_price_movement_events(
    candidate_moves: pd.DataFrame,
    threshold: float,
    cooldown_seconds: int = 3600,
) -> pd.DataFrame:
    """Select non-overlapping price-movement events where |M| >= threshold with per-market cooldown."""
    if candidate_moves.empty or not np.isfinite(threshold):
        return candidate_moves.iloc[0:0].copy()
    cands = candidate_moves[candidate_moves["abs_move"] >= threshold].sort_values(
        ["condition_id", "event_ts", "event_tx_hash"]
    )
    selected = []
    for cid, grp in cands.groupby("condition_id", sort=False):
        last_t = -10**18
        for row in grp.itertuples(index=False):
            if row.event_ts >= last_t + cooldown_seconds:
                selected.append(row)
                last_t = int(row.event_ts)
    if not selected:
        return candidate_moves.iloc[0:0].copy()
    ev = pd.DataFrame(selected)
    ev["move_sign"] = np.sign(ev["move"]).astype(int)
    return ev.reset_index(drop=True)
