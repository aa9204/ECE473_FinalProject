"""Stage 2 anticipatory/reactive skill scoring, 2x2 profiles, and event-block inference."""
from __future__ import annotations

import numpy as np
import pandas as pd

from s31_dynamic_skill import outcome_available_ts
from s33_phase1e_results import (
    finite_label_permutation_distribution,
    resample_event_rows,
    spearman,
)
from s34_phase1e_estimator_robustness import (
    high_low_roi,
    original_roi_tstat,
)


def filter_exposure_increasing(executions: pd.DataFrame) -> pd.DataFrame:
    """Return corrected exposure-increasing executions (build_quantity > 0)."""
    d = executions.copy()
    bq = pd.to_numeric(d["build_quantity"], errors="coerce").fillna(0.0)
    return d[bq > 0].copy()


def classify_reactive_responses(
    execs_priced: pd.DataFrame,
    events: pd.DataFrame,
    wallet_txs: dict[tuple[str, str], set[str]],
    response_window_sec: int = 3600,
) -> pd.DataFrame:
    """Match exposure-increasing executions in (event_ts, event_ts + W] to prior market events.

    Excludes executions where the wallet participated in the triggering event_tx_hash.
    """
    if execs_priced.empty or events.empty:
        return execs_priced.iloc[0:0].copy()

    ex = execs_priced.copy()
    ex["condition_id"] = ex["condition_id"].astype(str)
    ex["wallet"] = ex["wallet"].astype(str).str.lower()
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce").astype("int64")
    ex["_row_id"] = np.arange(len(ex))
    ex_s = ex.sort_values(["timestamp", "_row_id"])

    ev = events[["condition_id", "event_ts", "event_tx_hash", "move", "abs_move", "move_sign"]].copy()
    ev["condition_id"] = ev["condition_id"].astype(str)
    ev["event_ts"] = pd.to_numeric(ev["event_ts"], errors="coerce").astype("int64")
    ev_s = ev.sort_values("event_ts")

    merged = pd.merge_asof(
        ex_s,
        ev_s,
        left_on="timestamp",
        right_on="event_ts",
        by="condition_id",
        direction="backward",
        allow_exact_matches=False,
        tolerance=int(response_window_sec),
    )
    merged = merged.sort_values("_row_id").drop(columns=["_row_id"])
    matched = merged[merged["event_ts"].notna()].copy()
    if matched.empty:
        return matched

    # Exclude if wallet participated in the triggering event's tx_hash
    keep = []
    for cid, w, etx in zip(
        matched["condition_id"], matched["wallet"], matched["event_tx_hash"].astype(str)
    ):
        keep.append(etx not in wallet_txs.get((cid, w), set()))
    matched = matched[keep].copy()
    if matched.empty:
        return matched

    matched["response_delay_sec"] = (
        matched["timestamp"].astype(float) - matched["event_ts"].astype(float)
    )
    dir0 = pd.to_numeric(matched["dir0"], errors="coerce")
    msign = pd.to_numeric(matched["move_sign"], errors="coerce")
    matched["response_direction"] = np.where(dir0 * msign > 0, 1, -1)
    matched["response_type"] = np.where(
        matched["response_direction"] > 0, "momentum", "contrarian"
    )
    return matched.reset_index(drop=True)


def aggregate_to_market_level(
    exec_rows: pd.DataFrame,
    value_col: str,
    markets: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate execution-level scores to one row per (wallet, condition_id)."""
    d = exec_rows.dropna(subset=[value_col]).copy()
    if d.empty:
        return pd.DataFrame(
            columns=["wallet", "condition_id", "event_slug", "market_mean", "n_exec", "latest_target_ts", "min_entry_ts"]
        )
    d["wallet"] = d["wallet"].astype(str).str.lower()
    d["condition_id"] = d["condition_id"].astype(str)
    h_str = value_col.split("_")[-1] if "_" in value_col else "24h"
    h_sec = int(h_str.replace("h", "")) * 3600 if h_str.endswith("h") else 0
    d["_target_ts"] = pd.to_numeric(d["timestamp"], errors="coerce") + h_sec
    d["_entry_ts"] = pd.to_numeric(d["timestamp"], errors="coerce")

    agg = d.groupby(["wallet", "condition_id"], as_index=False).agg(
        market_mean=(value_col, "mean"),
        n_exec=(value_col, "size"),
        latest_target_ts=("_target_ts", "max"),
        min_entry_ts=("_entry_ts", "min"),
    )
    mk = markets[["condition_id", "event_slug"]].copy() if "event_slug" in markets else markets[["condition_id"]].assign(event_slug=markets["condition_id"])
    mk["condition_id"] = mk["condition_id"].astype(str)
    mk["event_slug"] = mk["event_slug"].fillna(mk["condition_id"]).astype(str)
    return agg.merge(mk.drop_duplicates("condition_id"), on="condition_id", how="left")


def wallet_scores_from_markets(
    market_rows: pd.DataFrame,
    min_markets: int = 5,
    value_col: str = "market_mean",
) -> pd.DataFrame:
    """Compute wallet-level mean and standardized S(i) = mean / (sd / sqrt(n)) from market-level rows."""
    if market_rows.empty:
        return pd.DataFrame(
            columns=["wallet", "n_markets", "n_events", "mean_score", "sd_score", "S_score", "eligible", "exclusion_reason"]
        )
    g = market_rows.groupby("wallet", as_index=False).agg(
        n_markets=("condition_id", "nunique"),
        n_events=("event_slug", "nunique"),
        mean_score=(value_col, "mean"),
        sd_score=(value_col, "std"),
        latest_target_ts=("latest_target_ts", "max"),
    )
    g["sd_score"] = g["sd_score"].fillna(0.0)
    has_n = g["n_markets"] >= min_markets
    has_var = g["sd_score"] > 1e-12
    g["eligible"] = has_n & has_var
    g["S_score"] = np.where(
        g["eligible"],
        g["mean_score"] / (g["sd_score"] / np.sqrt(g["n_markets"])),
        np.nan,
    )
    g["exclusion_reason"] = np.where(
        ~has_n,
        "insufficient_markets",
        np.where(~has_var, "zero_variance", "eligible"),
    )
    return g


def enforce_evaluation_chronology(
    eval_execs: pd.DataFrame,
    train_wallet_avail_ts: pd.Series,
) -> pd.DataFrame:
    """Keep only evaluation executions strictly after wallet's latest training availability timestamp."""
    if eval_execs.empty:
        return eval_execs.copy()
    d = eval_execs.copy()
    d["wallet"] = d["wallet"].astype(str).str.lower()
    d["latest_train_avail_ts"] = d["wallet"].map(train_wallet_avail_ts)
    ts = pd.to_numeric(d["timestamp"], errors="coerce")
    return d[d["latest_train_avail_ts"].notna() & (ts > d["latest_train_avail_ts"])].copy()


def _spearman_ci_and_perm(
    eval_market_rows: pd.DataFrame,
    wallet_score_df: pd.DataFrame,
    score_col: str = "S_score",
    min_eval_markets: int = 3,
    n_boot: int = 500,
    n_sims: int = 1000,
    seed: int = 42,
    alternative: str = "greater",
) -> dict:
    """Evaluate Spearman correlation with event-block bootstrap CIs and finite permutation p-values."""
    sc = wallet_score_df.dropna(subset=[score_col]).set_index("wallet")[score_col]
    ev_agg = eval_market_rows.groupby("wallet", as_index=False).agg(
        eval_mean=("market_mean", "mean"),
        n_eval=("condition_id", "nunique"),
    )
    ev_agg = ev_agg[ev_agg["n_eval"] >= min_eval_markets].copy()
    ev_agg["score"] = ev_agg["wallet"].map(sc)
    joined = ev_agg.dropna(subset=["score", "eval_mean"]).copy()

    if len(joined) < 3:
        return {
            "wallets": len(joined),
            "eval_markets": 0,
            "eval_events": 0,
            "rho": float("nan"),
            "ci_low": float("nan"),
            "ci_high": float("nan"),
            "perm_p": float("nan"),
            "high_low_gap": float("nan"),
        }

    rho, _ = spearman(joined["score"], joined["eval_mean"])
    gap = high_low_roi(
        joined["score"].to_numpy(float), joined["eval_mean"].to_numpy(float)
    )
    perm = finite_label_permutation_distribution(
        joined["score"].to_numpy(float),
        joined["eval_mean"].to_numpy(float),
        n_sims=n_sims,
        seed=seed,
    )
    perm_p = perm["upper_p"] if alternative == "greater" else perm["two_sided_p"]

    # Event-block bootstrap
    elig_wallets = set(joined["wallet"])
    ev_sub = eval_market_rows[eval_market_rows["wallet"].isin(elig_wallets)].copy()
    events = ev_sub["event_slug"].dropna().astype(str).unique()
    rng = np.random.default_rng(seed)
    boot_rhos = []
    if len(events) > 0:
        for _ in range(n_boot):
            chosen = rng.choice(events, size=len(events), replace=True)
            draw = resample_event_rows(ev_sub, chosen)
            w_draw = draw.groupby("wallet", as_index=False)["market_mean"].mean()
            w_draw["score"] = w_draw["wallet"].map(sc)
            w_draw = w_draw.dropna(subset=["score", "market_mean"])
            r, _ = spearman(w_draw["score"], w_draw["market_mean"])
            if np.isfinite(r):
                boot_rhos.append(r)

    ci_low = float(np.quantile(boot_rhos, 0.025)) if boot_rhos else float("nan")
    ci_high = float(np.quantile(boot_rhos, 0.975)) if boot_rhos else float("nan")
    return {
        "wallets": int(len(joined)),
        "eval_markets": int(ev_sub["condition_id"].nunique()),
        "eval_events": int(ev_sub["event_slug"].nunique()),
        "rho": float(rho),
        "ci_low": ci_low,
        "ci_high": ci_high,
        "perm_p": float(perm_p),
        "high_low_gap": float(gap),
    }


def paired_cross_skill_comparison(
    eval_mkt_target: pd.DataFrame,
    scores_a: pd.DataFrame,
    scores_b: pd.DataFrame,
    score_col_a: str = "S_score",
    score_col_b: str = "S_score",
    min_eval_markets: int = 3,
    n_boot: int = 500,
    seed: int = 42,
) -> dict:
    """Paired event-block bootstrap comparing two predictors on the identical eligible wallet sample."""
    sa = scores_a.dropna(subset=[score_col_a]).set_index("wallet")[score_col_a]
    sb = scores_b.dropna(subset=[score_col_b]).set_index("wallet")[score_col_b]
    ev_agg = eval_mkt_target.groupby("wallet", as_index=False).agg(
        eval_mean=("market_mean", "mean"),
        n_eval=("condition_id", "nunique"),
    )
    ev_agg = ev_agg[ev_agg["n_eval"] >= min_eval_markets].copy()
    ev_agg["sa"] = ev_agg["wallet"].map(sa)
    ev_agg["sb"] = ev_agg["wallet"].map(sb)
    common = ev_agg.dropna(subset=["sa", "sb", "eval_mean"]).copy()
    if len(common) < 3:
        return {"wallets": len(common), "rho_a": np.nan, "rho_b": np.nan, "diff": np.nan, "ci_low": np.nan, "ci_high": np.nan}

    ra, _ = spearman(common["sa"], common["eval_mean"])
    rb, _ = spearman(common["sb"], common["eval_mean"])
    elig = set(common["wallet"])
    ev_sub = eval_mkt_target[eval_mkt_target["wallet"].isin(elig)].copy()
    events = ev_sub["event_slug"].dropna().astype(str).unique()
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        chosen = rng.choice(events, size=len(events), replace=True)
        draw = resample_event_rows(ev_sub, chosen)
        w_draw = draw.groupby("wallet", as_index=False)["market_mean"].mean()
        w_draw["sa"] = w_draw["wallet"].map(sa)
        w_draw["sb"] = w_draw["wallet"].map(sb)
        w_draw = w_draw.dropna(subset=["sa", "sb", "market_mean"])
        r1, _ = spearman(w_draw["sa"], w_draw["market_mean"])
        r2, _ = spearman(w_draw["sb"], w_draw["market_mean"])
        if np.isfinite(r1) and np.isfinite(r2):
            diffs.append(r1 - r2)
    return {
        "wallets": int(len(common)),
        "rho_a": float(ra),
        "rho_b": float(rb),
        "diff": float(ra - rb),
        "ci_low": float(np.quantile(diffs, 0.025)) if diffs else np.nan,
        "ci_high": float(np.quantile(diffs, 0.975)) if diffs else np.nan,
    }


def anticipatory_trend_regression(
    execs_priced: pd.DataFrame,
    markets: pd.DataFrame,
    horizon: int = 24,
    prior_lag: int = 1,
) -> dict:
    """Market-FE OLS of A_{h}h on aligned prior_move_{L}h and controls with event-clustered SEs."""
    y_col = f"A_{horizon}h"
    m_col = f"prior_move_{prior_lag}h"
    d = execs_priced.copy()
    d["condition_id"] = d["condition_id"].astype(str)
    mk = markets[["condition_id", "start_ts", "resolution_ts"]].copy()
    if "event_slug" in markets:
        mk["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
    else:
        mk["event_slug"] = mk["condition_id"].astype(str)
    mk["condition_id"] = mk["condition_id"].astype(str)
    d = d.merge(mk.drop_duplicates("condition_id"), on="condition_id", how="left", suffixes=("", "_m"))

    res_ts = pd.to_numeric(d["resolution_ts"], errors="coerce")
    start_ts = pd.to_numeric(d["start_ts"], errors="coerce")
    ts = pd.to_numeric(d["timestamp"], errors="coerce")
    d["life"] = ((ts - start_ts) / (res_ts - start_ts).replace(0, np.nan)).clip(0, 1)
    d["log_hours_to_res"] = np.log1p(((res_ts - ts) / 3600.0).clip(lower=0))
    d["log_recent_usdc"] = np.log1p(pd.to_numeric(d["recent_usdc_24h"], errors="coerce").clip(lower=0))
    d["aligned_prior_move"] = pd.to_numeric(d["dir0"], errors="coerce") * pd.to_numeric(d[m_col], errors="coerce")
    d["vol"] = pd.to_numeric(d["volatility_24h"], errors="coerce").fillna(0.0)
    d["p0_num"] = pd.to_numeric(d["p0"], errors="coerce")
    d["y"] = pd.to_numeric(d[y_col], errors="coerce")

    cols = ["y", "aligned_prior_move", "p0_num", "life", "log_hours_to_res", "log_recent_usdc", "vol", "condition_id", "event_slug"]
    d = d[cols].dropna().copy()
    if len(d) < 20 or d["condition_id"].nunique() < 2:
        return {"n_obs": len(d), "n_markets": int(d["condition_id"].nunique()), "n_events": int(d["event_slug"].nunique()), "mean_A": float("nan"), "intercept_resid": float("nan"), "prior_move_coef": float("nan"), "prior_move_se": float("nan")}

    # Within-market demeaning for market fixed effects
    x_cols = ["aligned_prior_move", "p0_num", "life", "log_hours_to_res", "log_recent_usdc", "vol"]
    raw_mean_A = float(d["y"].mean())
    for c in ["y"] + x_cols:
        d[c] = d[c] - d.groupby("condition_id")[c].transform("mean")

    X = d[x_cols].to_numpy(dtype=float)
    y = d["y"].to_numpy(dtype=float)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    u = y - X @ beta
    XtX_inv = np.linalg.pinv(X.T @ X)
    groups = d["event_slug"].to_numpy()
    unique_g = np.unique(groups)
    G = len(unique_g)
    k = X.shape[1]
    meat = np.zeros((k, k))
    for g in unique_g:
        idx = groups == g
        s = X[idx].T @ u[idx]
        meat += np.outer(s, s)
    if G > 1 and len(d) > k:
        V = (G / (G - 1)) * ((len(d) - 1) / (len(d) - k)) * (XtX_inv @ meat @ XtX_inv)
        se = np.sqrt(np.maximum(np.diag(V), 0.0))
    else:
        se = np.full(k, np.nan)

    return {
        "n_obs": int(len(d)),
        "n_markets": int(d["condition_id"].nunique()),
        "n_events": int(G),
        "mean_A": raw_mean_A,
        "prior_move_coef": float(beta[0]),
        "prior_move_se": float(se[0]),
        "prior_move_t": float(beta[0] / se[0]) if se[0] > 0 else float("nan"),
    }


def build_wallet_profiles(
    train_A: pd.DataFrame,
    train_R: pd.DataFrame,
    eval_mkt_A: pd.DataFrame,
    eval_mkt_R: pd.DataFrame,
    train_pos: pd.DataFrame,
    eval_pos: pd.DataFrame,
) -> pd.DataFrame:
    """Classify jointly eligible wallets into 2x2 Anticipatory x Reactive median-split profiles."""
    sa = train_A[train_A["eligible"]][["wallet", "S_score", "mean_score", "n_markets"]].rename(
        columns={"S_score": "S_A_train", "mean_score": "mean_A_train", "n_markets": "n_A_train"}
    )
    sr = train_R[train_R["eligible"]][["wallet", "S_score", "mean_score", "n_markets"]].rename(
        columns={"S_score": "S_R_train", "mean_score": "mean_R_train", "n_markets": "n_R_train"}
    )
    both = sa.merge(sr, on="wallet", how="inner")
    if both.empty:
        return pd.DataFrame()

    med_A = float(both["S_A_train"].median())
    med_R = float(both["S_R_train"].median())
    both["A_group"] = np.where(both["S_A_train"] >= med_A, "High-A", "Low-A")
    both["R_group"] = np.where(both["S_R_train"] >= med_R, "High-R", "Low-R")
    both["profile"] = both["A_group"] + " / " + both["R_group"]

    ev_a = eval_mkt_A.groupby("wallet", as_index=False).agg(
        future_A=("market_mean", "mean"), n_A_eval=("condition_id", "nunique")
    )
    ev_r = eval_mkt_R.groupby("wallet", as_index=False).agg(
        future_R=("market_mean", "mean"), n_R_eval=("condition_id", "nunique")
    )
    tr_roi = train_pos.groupby("wallet", as_index=False).agg(
        train_pnl=("gross_pnl", "sum"), train_cap=("gross_capital", "sum")
    )
    tr_roi["train_roi"] = tr_roi["train_pnl"] / tr_roi["train_cap"].replace(0, np.nan)
    ev_roi = eval_pos.groupby("wallet", as_index=False).agg(
        eval_pnl=("gross_pnl", "sum"), eval_cap=("gross_capital", "sum"),
        eval_markets=("condition_id", "nunique"), eval_events=("event_slug", "nunique"),
    )
    ev_roi["eval_roi"] = ev_roi["eval_pnl"] / ev_roi["eval_cap"].replace(0, np.nan)

    w = (
        both.merge(ev_a, on="wallet", how="left")
        .merge(ev_r, on="wallet", how="left")
        .merge(tr_roi[["wallet", "train_roi"]], on="wallet", how="left")
        .merge(ev_roi[["wallet", "eval_roi", "eval_markets", "eval_events"]], on="wallet", how="left")
    )
    total = len(w)
    prof = w.groupby("profile", as_index=False).agg(
        wallets=("wallet", "size"),
        mean_S_A_train=("S_A_train", "mean"),
        mean_S_R_train=("S_R_train", "mean"),
        mean_train_roi=("train_roi", "mean"),
        mean_eval_roi=("eval_roi", "mean"),
        mean_future_A=("future_A", "mean"),
        mean_future_R=("future_R", "mean"),
        mean_eval_markets=("eval_markets", "mean"),
        mean_eval_events=("eval_events", "mean"),
    )
    prof["share_of_eligible"] = prof["wallets"] / total
    return prof.sort_values("profile").reset_index(drop=True)


def assign_trading_contexts(
    execs_priced: pd.DataFrame,
    events: pd.DataFrame,
    wallet_txs: dict[tuple[str, str], set[str]],
    response_window_sec: int = 3600,
    lookback_hours: int = 1,
) -> pd.DataFrame:
    """Assign mutually exclusive trading contexts: 'R', 'A_clean', or 'unclassified_*'.

    Uses only information observable at or before execution time t:
    - 'R': prior market event in (t - W, t) AND wallet did not participate in event_tx_hash.
    - 'unclassified_event_participant': prior event in (t - W, t) where wallet participated in
      event_tx_hash, OR execution itself is an event-triggering tx_hash.
    - 'A_clean': no event in [t - W, t] AND finite backward price coverage (p_pre & p_lb_{L}h).
    - 'unclassified_missing_backward': no event in [t - W, t] AND missing p_pre or p_lb_{L}h.
    """
    d = execs_priced.copy().reset_index(drop=True)
    if d.empty:
        d["trading_context"] = pd.Series(dtype=str)
        return d

    d["condition_id"] = d["condition_id"].astype(str)
    d["wallet"] = d["wallet"].astype(str).str.lower()
    d["tx_hash"] = d["tx_hash"].astype(str)
    d["timestamp"] = pd.to_numeric(d["timestamp"], errors="coerce").astype("int64")
    d["_row_id"] = np.arange(len(d))

    lb_col = f"p_lb_{lookback_hours}h"
    has_backward = np.isfinite(pd.to_numeric(d["p_pre"], errors="coerce")) & np.isfinite(
        pd.to_numeric(d[lb_col], errors="coerce")
    )

    if events.empty:
        d["trading_context"] = np.where(
            has_backward, "A_clean", "unclassified_missing_backward"
        )
        d["event_ts"] = np.nan
        d["response_delay_sec"] = np.nan
        d["response_direction"] = np.nan
        d["response_type"] = np.nan
        return d.drop(columns=["_row_id"])

    ev = events[
        ["condition_id", "event_ts", "event_tx_hash", "move", "abs_move", "move_sign"]
    ].copy()
    ev["condition_id"] = ev["condition_id"].astype(str)
    ev["event_ts"] = pd.to_numeric(ev["event_ts"], errors="coerce").astype("int64")
    ev["event_tx_hash"] = ev["event_tx_hash"].astype(str)
    ev_s = ev.sort_values("event_ts")
    event_tx_set = set(ev["event_tx_hash"])

    d_s = d.sort_values(["timestamp", "_row_id"])
    # Check strictly prior events in (t - W, t)
    merged = pd.merge_asof(
        d_s,
        ev_s,
        left_on="timestamp",
        right_on="event_ts",
        by="condition_id",
        direction="backward",
        allow_exact_matches=False,
        tolerance=int(response_window_sec),
    ).sort_values("_row_id")

    # Also check if wallet participated in an event at exact timestamp t (or tx_hash is an event trigger)
    is_trigger_tx = merged["tx_hash"].isin(event_tx_set).to_numpy()
    has_prior_event = merged["event_ts"].notna().to_numpy()

    contexts = np.empty(len(merged), dtype=object)
    resp_delay = np.full(len(merged), np.nan, dtype=float)
    resp_dir = np.full(len(merged), np.nan, dtype=float)
    resp_type = np.full(len(merged), np.nan, dtype=object)

    cids = merged["condition_id"].to_numpy()
    wallets = merged["wallet"].to_numpy()
    etxs = merged["event_tx_hash"].astype(str).to_numpy()
    ts_arr = merged["timestamp"].to_numpy(dtype=float)
    ev_ts_arr = merged["event_ts"].to_numpy(dtype=float)
    dir0_arr = pd.to_numeric(merged["dir0"], errors="coerce").to_numpy(dtype=float)
    msign_arr = pd.to_numeric(merged["move_sign"], errors="coerce").to_numpy(dtype=float)

    for i in range(len(merged)):
        if has_prior_event[i]:
            if etxs[i] in wallet_txs.get((cids[i], wallets[i]), set()):
                contexts[i] = "unclassified_event_participant"
            else:
                contexts[i] = "R"
                resp_delay[i] = ts_arr[i] - ev_ts_arr[i]
                rd = 1.0 if (dir0_arr[i] * msign_arr[i] > 0) else -1.0
                resp_dir[i] = rd
                resp_type[i] = "momentum" if rd > 0 else "contrarian"
        elif is_trigger_tx[i]:
            contexts[i] = "unclassified_event_participant"
        else:
            contexts[i] = "A_clean" if has_backward.iloc[i] else "unclassified_missing_backward"

    merged["trading_context"] = contexts
    merged["response_delay_sec"] = resp_delay
    merged["response_direction"] = resp_dir
    merged["response_type"] = resp_type
    return merged.drop(columns=["_row_id"]).reset_index(drop=True)


def holm_bonferroni(p_values: np.ndarray | list[float]) -> np.ndarray:
    """Compute monotonic Holm-Bonferroni adjusted p-values, preserving ties and NaNs."""
    p = np.asarray(p_values, dtype=float)
    adj = np.full(len(p), np.nan, dtype=float)
    valid_idx = np.where(np.isfinite(p))[0]
    m = len(valid_idx)
    if m == 0:
        return adj

    p_valid = p[valid_idx]
    order = np.argsort(p_valid, kind="mergesort")
    p_sorted = p_valid[order]

    raw_adj = np.minimum(1.0, (m - np.arange(m)) * p_sorted)
    mono_adj = np.maximum.accumulate(raw_adj)

    # Ensure exact ties in nominal p-values receive identical adjusted p-values
    # (cummax already assigns the largest tied value to later ties when sorted).
    out_valid = np.empty(m, dtype=float)
    out_valid[order] = mono_adj
    adj[valid_idx] = out_valid
    return adj


def fit_and_apply_momentum_benchmark(
    train_execs: pd.DataFrame,
    eval_execs: pd.DataFrame,
    markets: pd.DataFrame,
    horizon: int = 24,
    prior_lag: int = 1,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Fit expected A_{h}h on training executions only; freeze beta to score train & eval residuals."""
    y_col = f"A_{horizon}h"
    m_col = f"prior_move_{prior_lag}h"
    mk = markets[["condition_id", "start_ts", "resolution_ts"]].drop_duplicates("condition_id").copy()
    mk["condition_id"] = mk["condition_id"].astype(str)

    def _prep(df: pd.DataFrame) -> pd.DataFrame:
        x = df.copy()
        x["condition_id"] = x["condition_id"].astype(str)
        x = x.merge(mk, on="condition_id", how="left", suffixes=("", "_m"))
        res_ts = pd.to_numeric(x["resolution_ts"], errors="coerce")
        start_ts = pd.to_numeric(x["start_ts"], errors="coerce")
        ts = pd.to_numeric(x["timestamp"], errors="coerce")
        x["_life"] = ((ts - start_ts) / (res_ts - start_ts).replace(0, np.nan)).clip(0, 1)
        x["_log_hrs"] = np.log1p(((res_ts - ts) / 3600.0).clip(lower=0))
        x["_log_usdc"] = np.log1p(pd.to_numeric(x["recent_usdc_24h"], errors="coerce").clip(lower=0))
        x["_prior"] = pd.to_numeric(x["dir0"], errors="coerce") * pd.to_numeric(x[m_col], errors="coerce")
        x["_vol"] = pd.to_numeric(x["volatility_24h"], errors="coerce")
        x["_p0"] = pd.to_numeric(x["p0"], errors="coerce")
        x["_y"] = pd.to_numeric(x[y_col], errors="coerce")
        return x

    tr = _prep(train_execs)
    ev = _prep(eval_execs)
    vol_med = float(tr["_vol"].median()) if tr["_vol"].notna().any() else 0.0
    tr["_vol"] = tr["_vol"].fillna(vol_med)
    ev["_vol"] = ev["_vol"].fillna(vol_med)

    feats = ["_prior", "_p0", "_life", "_log_hrs", "_log_usdc", "_vol"]
    tr_fit = tr.dropna(subset=["_y"] + feats)
    resid_col = f"resid_{y_col}"
    if len(tr_fit) < 20:
        tr[resid_col] = np.nan
        ev[resid_col] = np.nan
        return tr, ev, {"n_train": len(tr_fit), "beta": []}

    X_tr = np.column_stack([np.ones(len(tr_fit)), tr_fit[feats].to_numpy(dtype=float)])
    y_tr = tr_fit["_y"].to_numpy(dtype=float)
    beta = np.linalg.lstsq(X_tr, y_tr, rcond=None)[0]

    for df in (tr, ev):
        valid = df[feats + ["_y"]].notna().all(axis=1)
        pred = np.full(len(df), np.nan, dtype=float)
        if valid.any():
            Xv = np.column_stack([np.ones(int(valid.sum())), df.loc[valid, feats].to_numpy(dtype=float)])
            pred[valid.to_numpy()] = Xv @ beta
        df[resid_col] = df["_y"] - pred

    drop_tmp = ["_life", "_log_hrs", "_log_usdc", "_prior", "_vol", "_p0", "_y"]
    return tr.drop(columns=drop_tmp), ev.drop(columns=drop_tmp), {
        "n_train": int(len(tr_fit)),
        "beta": [float(b) for b in beta],
        "prior_coef": float(beta[1]),
    }
