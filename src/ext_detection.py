"""Shared point-in-time detection engine for Extensions B, C and A.

Design (see docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md):

* Evidence arrives as timestamped events per *identity* (a wallet, or a synthetic fragment):
  - economic: one resolved wallet-market position, available at the market's
    ``outcome_available_ts`` (closed_ts, else resolution_ts; never end_ts), value = gross ROI;
  - directional: one exposure-increasing execution's 24h signed markout ``A_24h``, available at
    ``avail_ts = max(t + 24h, p_fwd_24h_actual_ts)``. The forward price is the last non-own trade
    at or before t+24h (Phase 1D tolerance), so it can only be confirmed at t+24h; missing
    markouts are never treated as zero.
* Scores are re-computed only when evidence arrives:
  - ROI-t  = mean/(sd/sqrt(n)) over resolved positions, n >= K_ECON (3), sd > 1e-12
    (identical to s34.original_roi_tstat / the presentation detector);
  - D-t    = the same t-statistic over *market-level* means of available markouts,
    n_markets >= K_DIR (3), sd > 1e-12 (Stage 2 wallet_scores_from_markets convention).
* Policies (absolute thresholds on t-statistics, calibrated on a validation cohort):
  - econ:      flag when ROI-t >= tau_e;
  - dir:       flag when D-t >= tau_d;
  - adaptive:  score = ROI-t if economically eligible else D-t ; flag when score >= tau_a
               (hard switch; one common threshold because both are t-statistics);
  - combined:  score = (ROI-t + D-t)/sqrt(2) when both eligible, ROI-t if only econ, D-t if only
               dir (Stouffer-style; optional secondary).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

K_ECON = 3
K_DIR = 3
NEAR_ZERO = 1e-12
DAY = 86400.0
HORIZON_SEC = 24 * 3600
POLICIES = ("econ", "dir", "adaptive", "combined")


# ----------------------------------------------------------------------------------------------
# Evidence tables
# ----------------------------------------------------------------------------------------------

def econ_evidence(pos_elig: pd.DataFrame) -> pd.DataFrame:
    """Economic evidence rows from ``adversarial_preflight.prepare_eligible_positions`` output."""
    e = pos_elig[["wallet", "condition_id", "event_slug", "entry_ts", "outcome_available_ts", "gross_roi"]].copy()
    e["wallet"] = e["wallet"].astype(str).str.lower()
    e["condition_id"] = e["condition_id"].astype(str)
    e = e.rename(columns={"outcome_available_ts": "avail_ts", "gross_roi": "value"})
    e["entry_ts"] = pd.to_numeric(e["entry_ts"], errors="coerce")
    return e.dropna(subset=["avail_ts", "value"]).reset_index(drop=True)


def dir_evidence(priced: pd.DataFrame, horizon_h: int = 24) -> pd.DataFrame:
    """Directional evidence rows from ``stage2_prices.attach_stage2_prices`` output."""
    col = f"A_{horizon_h}h"
    d = priced[["wallet", "condition_id", "timestamp", col, f"p_fwd_{horizon_h}h_actual_ts"]].copy()
    d = d.dropna(subset=[col])
    d["wallet"] = d["wallet"].astype(str).str.lower()
    d["condition_id"] = d["condition_id"].astype(str)
    t = pd.to_numeric(d["timestamp"], errors="coerce").astype(float)
    fwd = pd.to_numeric(d[f"p_fwd_{horizon_h}h_actual_ts"], errors="coerce").astype(float)
    d["avail_ts"] = np.maximum(t + horizon_h * 3600, fwd)
    d["exec_ts"] = t
    d = d.rename(columns={col: "value"})
    return d[["wallet", "condition_id", "exec_ts", "avail_ts", "value"]].reset_index(drop=True)


# ----------------------------------------------------------------------------------------------
# Score paths
# ----------------------------------------------------------------------------------------------

def _tstat(s: float, s2: float, n: int) -> float:
    if n < 2:
        return np.nan
    var = (s2 - s * s / n) / (n - 1)
    if var <= 0:
        return np.nan
    sd = np.sqrt(var)
    if sd <= NEAR_ZERO:
        return np.nan
    return (s / n) / (sd / np.sqrt(n))


def score_paths(econ: pd.DataFrame, dirn: pd.DataFrame, id_col: str = "wallet") -> pd.DataFrame:
    """Per identity, the (econ, dir) score state after each evidence-arrival time.

    Returns columns: id, t, econ_n, econ_score, dir_n, dir_score (scores NaN when ineligible).
    Evidence arriving at the same timestamp is applied jointly.
    """
    e = econ[[id_col, "avail_ts", "value"]].assign(kind=0, mkt="")
    d = dirn[[id_col, "avail_ts", "value", "condition_id"]].rename(columns={"condition_id": "mkt"}).assign(kind=1)
    ev = pd.concat([e, d], ignore_index=True).sort_values([id_col, "avail_ts", "kind"], kind="mergesort")
    ids = ev[id_col].to_numpy()
    ts = ev["avail_ts"].to_numpy(float)
    vals = ev["value"].to_numpy(float)
    kinds = ev["kind"].to_numpy(int)
    mkts = ev["mkt"].to_numpy(object)

    out_id, out_t, out_en, out_es, out_dn, out_ds = [], [], [], [], [], []
    n = len(ev)
    i = 0
    while i < n:
        cur = ids[i]
        es = es2 = 0.0
        en = 0
        mk_sum: dict = {}
        mk_cnt: dict = {}
        ds = ds2 = 0.0  # sums over market means
        while i < n and ids[i] == cur:
            t = ts[i]
            while i < n and ids[i] == cur and ts[i] == t:
                if kinds[i] == 0:
                    v = vals[i]
                    es += v
                    es2 += v * v
                    en += 1
                else:
                    m = mkts[i]
                    old_mean = mk_sum[m] / mk_cnt[m] if m in mk_cnt else None
                    mk_sum[m] = mk_sum.get(m, 0.0) + vals[i]
                    mk_cnt[m] = mk_cnt.get(m, 0) + 1
                    new_mean = mk_sum[m] / mk_cnt[m]
                    if old_mean is not None:
                        ds -= old_mean
                        ds2 -= old_mean * old_mean
                    ds += new_mean
                    ds2 += new_mean * new_mean
                i += 1
            dn = len(mk_cnt)
            out_id.append(cur)
            out_t.append(t)
            out_en.append(en)
            out_es.append(_tstat(es, es2, en) if en >= K_ECON else np.nan)
            out_dn.append(dn)
            out_ds.append(_tstat(ds, ds2, dn) if dn >= K_DIR else np.nan)
    return pd.DataFrame({"id": out_id, "t": out_t, "econ_n": out_en, "econ_score": out_es,
                         "dir_n": out_dn, "dir_score": out_ds})


def policy_score(paths: pd.DataFrame, policy: str) -> np.ndarray:
    e = paths["econ_score"].to_numpy(float)
    d = paths["dir_score"].to_numpy(float)
    if policy == "econ":
        return e
    if policy == "dir":
        return d
    if policy == "adaptive":
        return np.where(np.isfinite(e), e, d)
    if policy == "combined":
        both = np.isfinite(e) & np.isfinite(d)
        return np.where(both, (e + d) / np.sqrt(2.0), np.where(np.isfinite(e), e, d))
    raise ValueError(policy)


# ----------------------------------------------------------------------------------------------
# Flagging within a window
# ----------------------------------------------------------------------------------------------

def window_paths(paths: pd.DataFrame, id_to_source: pd.Series, source_start: pd.Series,
                 window_days: float) -> pd.DataFrame:
    """Restrict score states to [source first trade, + window] and attach source/elapsed days."""
    p = paths.copy()
    p["source"] = p["id"].map(id_to_source)
    p = p.dropna(subset=["source"])
    p["start"] = p["source"].map(source_start)
    p["elapsed_days"] = (p["t"] - p["start"]) / DAY
    return p[(p["elapsed_days"] >= 0) & (p["elapsed_days"] <= window_days)].copy()


def max_scores(wp: pd.DataFrame, policy: str, by: str = "source") -> pd.Series:
    s = pd.Series(policy_score(wp, policy), index=wp.index)
    return s.groupby(wp[by]).max()


def calibrate_threshold(max_by_unit: pd.Series, n_units: int, target_rate: float) -> tuple[float, float]:
    """Smallest-rate-preserving threshold so that share of units with max score >= tau ~ target.

    Units with no eligible score count as never flagged (denominator = n_units).
    Returns (tau, achieved_rate). If fewer than target*n_units units are ever eligible, tau is the
    minimum observed max score (flag every eligible unit) and the achieved rate is below target.
    """
    vals = np.sort(max_by_unit.dropna().to_numpy(float))[::-1]
    k = int(round(target_rate * n_units))
    if len(vals) == 0:
        return np.inf, 0.0
    if k <= 0:
        return np.inf, 0.0
    if k >= len(vals):
        tau = float(vals[-1])
    else:
        tau = float(vals[k - 1])
    return tau, float((vals >= tau).sum() / n_units)


def first_flags(wp: pd.DataFrame, policy: str, tau: float, by: str = "source") -> pd.DataFrame:
    """First flag per unit: time, elapsed days, and the flagged identity."""
    s = policy_score(wp, policy)
    hit = wp[np.isfinite(s) & (s >= tau)]
    if hit.empty:
        return pd.DataFrame(columns=[by, "flag_t", "flag_days", "flag_id"])
    f = hit.sort_values("t", kind="mergesort").groupby(by, sort=False).first()
    return pd.DataFrame({by: f.index, "flag_t": f["t"].to_numpy(), "flag_days": f["elapsed_days"].to_numpy(),
                         "flag_id": f["id"].to_numpy()}).reset_index(drop=True)


def rmst(flag_days: pd.Series, horizon: float) -> float:
    """Restricted mean time to flag over [0, horizon]; never-flagged units contribute horizon."""
    x = pd.to_numeric(flag_days, errors="coerce").astype(float).fillna(horizon).clip(upper=horizon)
    return float(x.mean())


# ----------------------------------------------------------------------------------------------
# Identity fragmentation (synthetic concealment counterfactuals)
# ----------------------------------------------------------------------------------------------

def resolved_rotation_ids(entries: pd.DataFrame, k: int = K_ECON) -> np.ndarray:
    """Identity index per market, entries sorted by (entry_ts, condition_id).

    Rotate whenever the current identity already has >= k-1 markets whose outcome became
    available strictly before the next entry (identical rule to
    adversarial_detector_tradeoff._simulate_resolved_rotation).
    """
    ident = 0
    out = np.zeros(len(entries), dtype=int)
    cur_avail: list[float] = []
    for i, (et, av) in enumerate(zip(entries["entry_ts"].to_numpy(float), entries["outcome_available_ts"].to_numpy(float))):
        if sum(1 for a in cur_avail if a < et) >= k - 1:
            ident += 1
            cur_avail = []
        out[i] = ident
        if np.isfinite(av):
            cur_avail.append(av)
    return out


def entered_rotation_ids(entries: pd.DataFrame, k: int = K_ECON) -> np.ndarray:
    """At most k-1 entered markets per identity, in entry order (identical count rule to
    _simulate_entered_rotation: ceil(n / (k-1)))."""
    return np.arange(len(entries)) // max(1, k - 1)


def balanced_random_ids(entries: pd.DataFrame, n_ids: int, rng: np.random.Generator) -> np.ndarray:
    """Random balanced partition of the wallet's markets into n_ids identities."""
    lab = np.arange(len(entries)) % max(1, n_ids)
    return rng.permutation(lab)


def fragment_map(entries: pd.DataFrame, scheme: str, k: int = K_ECON, rng: np.random.Generator | None = None) -> pd.DataFrame:
    """Map (wallet, condition_id) -> synthetic identity id for one scheme.

    ``entries``: one row per wallet-market with wallet, condition_id, entry_ts, outcome_available_ts
    (NaN allowed for unresolved/ineligible markets). Identity id = f"{wallet}#{scheme}{idx}".
    """
    rows = []
    e = entries.sort_values(["wallet", "entry_ts", "condition_id"], kind="mergesort")
    for w, g in e.groupby("wallet", sort=False):
        if scheme == "none":
            ids = np.zeros(len(g), dtype=int)
        elif scheme == "resolved":
            ids = resolved_rotation_ids(g, k)
        elif scheme == "entered":
            ids = entered_rotation_ids(g, k)
        elif scheme == "balanced":
            n_ids = int(resolved_rotation_ids(g, k).max() + 1)
            ids = balanced_random_ids(g, n_ids, rng or np.random.default_rng(0))
        else:
            raise ValueError(scheme)
        rows.append(pd.DataFrame({"wallet": w, "condition_id": g["condition_id"].to_numpy(),
                                  "identity": [f"{w}#{scheme}{i}" for i in ids]}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["wallet", "condition_id", "identity"])


@dataclass
class ActionableCapital:
    remaining_detected_identity: pd.Series  # primary (conservative)
    remaining_all_identities: pd.Series  # optimistic sensitivity


def remaining_capital_share(flags: pd.DataFrame, buys: pd.DataFrame, total_buy: pd.Series) -> ActionableCapital:
    """Share of the source's observed gross BUY capital executed strictly after the flag.

    ``buys``: rows with source, identity, timestamp, buy_usdc. ``flags``: source, flag_t, flag_id.
    Undetected sources get 0. Detected-identity version counts only BUYs by the flagged identity.
    """
    f = flags.set_index("source")
    b = buys[buys["source"].isin(f.index)].copy()
    b["flag_t"] = b["source"].map(f["flag_t"])
    b["flag_id"] = b["source"].map(f["flag_id"])
    after = b[b["timestamp"] > b["flag_t"]]
    all_ids = after.groupby("source")["buy_usdc"].sum()
    det_id = after[after["identity"] == after["flag_id"]].groupby("source")["buy_usdc"].sum()
    denom = total_buy
    r_all = (all_ids / denom).reindex(denom.index).fillna(0.0)
    r_det = (det_id / denom).reindex(denom.index).fillna(0.0)
    return ActionableCapital(r_det, r_all)
