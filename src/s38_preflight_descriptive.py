"""Stage 3 Preflight Descriptive & Diagnostic Analysis (Sections 1, 2, 3, 4, 6)."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s33_phase1e_results import spearman  # noqa: E402
from s34_phase1e_estimator_robustness import fixed_split, original_roi_tstat  # noqa: E402
from s36_stage2_v2 import _roi_t_from_training  # noqa: E402
from stage2_prices import (  # noqa: E402
    PRIMARY_FORWARD_TOLERANCES_SEC,
    PRIMARY_PRE_TOLERANCE_SEC,
    attach_stage2_prices,
    build_market_price_series,
    calibrate_move_threshold,
    compute_market_backward_moves,
    detect_price_movement_events,
)
from stage2_skill import (  # noqa: E402
    aggregate_to_market_level,
    assign_trading_contexts,
    enforce_evaluation_chronology,
    filter_exposure_increasing,
    fit_and_apply_momentum_benchmark,
    wallet_scores_from_markets,
)

OUT_DIR = ROOT / "output" / "stage3_preflight"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SAMPLES = [
    ("US", "us", "markets.csv", 0.50),
    ("Non-US", "nonus", "markets_nonus.csv", 0.40),
    ("GE", "ge", "markets_ge.csv", 0.50),
]


def _hhi_and_max(df: pd.DataFrame, group_col: str, val_col: str) -> pd.DataFrame:
    piv = df.groupby(["wallet", group_col], sort=False)[val_col].sum().unstack(fill_value=0.0)
    tot = piv.sum(axis=1).replace(0, np.nan)
    shares = piv.div(tot, axis=0)
    out = pd.DataFrame(index=piv.index)
    out[f"{group_col}_{val_col}_hhi"] = (shares ** 2).sum(axis=1)
    out[f"{group_col}_{val_col}_max_share"] = shares.max(axis=1)
    out[f"n_{group_col}"] = (piv > 0).sum(axis=1)
    return out


def analyze_specialization(
    sample: str,
    markets: pd.DataFrame,
    pos: pd.DataFrame,
    execs: pd.DataFrame,
    split_q: float,
) -> list[dict]:
    rows = []
    pos_m = pos.merge(
        markets[["condition_id", "event_slug", "topic", "resolution_ts"] + (["state"] if "state" in markets else [])],
        on="condition_id",
        how="left",
    )
    pos_m["topic"] = pos_m["topic"].fillna("unknown").astype(str)
    pos_m["event_slug"] = pos_m["event_slug"].fillna(pos_m["condition_id"]).astype(str)
    pos_m["volume_usdc"] = pd.to_numeric(pos_m["volume_usdc"], errors="coerce").fillna(0.0)

    execs_m = execs.merge(
        markets[["condition_id", "event_slug", "topic"]],
        on="condition_id",
        how="left",
    )
    execs_m["topic"] = execs_m["topic"].fillna("unknown").astype(str)
    execs_m["event_slug"] = execs_m["event_slug"].fillna(execs_m["condition_id"]).astype(str)
    execs_m["one"] = 1.0

    w_base = pos_m.groupby("wallet", sort=False).agg(
        total_volume_usdc=("volume_usdc", "sum"),
        n_markets=("condition_id", "nunique"),
        n_events=("event_slug", "nunique"),
        n_positions=("condition_id", "size"),
    )
    w_exec_cnt = execs_m.groupby("wallet", sort=False).size().rename("n_execs")
    w_base = w_base.join(w_exec_cnt, how="left").fillna({"n_execs": 0})

    t_vol = _hhi_and_max(pos_m, "topic", "volume_usdc")
    e_vol = _hhi_and_max(pos_m, "event_slug", "volume_usdc")
    t_exc = _hhi_and_max(execs_m, "topic", "one")
    w_df = w_base.join(t_vol).join(e_vol).join(t_exc.drop(columns=["n_topic"]))

    if "state" in pos_m.columns:
        pos_m["state"] = pos_m["state"].fillna("unknown").astype(str)
        s_vol = _hhi_and_max(pos_m, "state", "volume_usdc")
        w_df = w_df.join(s_vol)

    # Activity tiers
    tiers = [
        ("All wallets", w_df),
        ("1 market", w_df[w_df["n_markets"] == 1]),
        ("2-4 markets", w_df[(w_df["n_markets"] >= 2) & (w_df["n_markets"] <= 4)]),
        ("5-9 markets", w_df[(w_df["n_markets"] >= 5) & (w_df["n_markets"] <= 9)]),
        (">=10 markets", w_df[w_df["n_markets"] >= 10]),
        ("Top 10% volume", w_df[w_df["total_volume_usdc"] >= w_df["total_volume_usdc"].quantile(0.90)]),
    ]
    for tier_name, sub in tiers:
        if sub.empty:
            continue
        rows.append({
            "sample": sample,
            "analysis": "specialization_by_activity",
            "group": tier_name,
            "wallets": len(sub),
            "pct_wallets": 100.0 * len(sub) / len(w_df),
            "share_total_volume": float(sub["total_volume_usdc"].sum() / max(1e-12, w_df["total_volume_usdc"].sum())),
            "median_markets": float(sub["n_markets"].median()),
            "median_events": float(sub["n_events"].median()),
            "median_topics": float(sub["n_topic"].median()),
            "pct_multi_topic": float(100.0 * (sub["n_topic"] > 1).mean()),
            "median_topic_vol_hhi": float(sub["topic_volume_usdc_hhi"].median()),
            "mean_topic_vol_hhi": float(sub["topic_volume_usdc_hhi"].mean()),
            "median_max_topic_vol_share": float(sub["topic_volume_usdc_max_share"].median()),
            "median_topic_exec_hhi": float(sub["topic_one_hhi"].median()),
            "median_event_vol_hhi": float(sub["event_slug_volume_usdc_hhi"].median()),
            "median_max_event_vol_share": float(sub["event_slug_volume_usdc_max_share"].median()),
            "median_state_vol_hhi": float(sub["state_volume_usdc_hhi"].median()) if "state_volume_usdc_hhi" in sub else np.nan,
            "within_primary_roi": np.nan,
            "outside_primary_roi": np.nan,
            "rho_within_primary": np.nan,
            "rho_outside_primary": np.nan,
        })

    # Within-primary vs outside-primary performance (using strictly historical primary topic)
    if markets["topic"].nunique() > 1:
        train_pos, eval_pos, _ = fixed_split(markets, pos, split_q)
        train_pos = train_pos.merge(markets[["condition_id", "topic"]], on="condition_id", how="left")
        eval_pos = eval_pos.merge(markets[["condition_id", "topic"]], on="condition_id", how="left")
        train_pos["volume_usdc"] = pd.to_numeric(train_pos["volume_usdc"], errors="coerce").fillna(0.0)

        # Primary topic per wallet from training volume
        t_topic_vol = train_pos.groupby(["wallet", "topic"], sort=False)["volume_usdc"].sum().reset_index()
        primary_topic = (
            t_topic_vol.sort_values(["wallet", "volume_usdc"], ascending=[True, False])
            .drop_duplicates("wallet")
            .set_index("wallet")["topic"]
        )
        train_pos["primary_topic"] = train_pos["wallet"].map(primary_topic)
        eval_pos["primary_topic"] = eval_pos["wallet"].map(primary_topic)

        # Wallets with >= 5 training markets
        tr_cnt = train_pos.groupby("wallet")["condition_id"].nunique()
        elig_w = set(tr_cnt[tr_cnt >= 5].index)
        tr_elig = train_pos[train_pos["wallet"].isin(elig_w)].copy()
        ev_elig = eval_pos[eval_pos["wallet"].isin(elig_w)].copy()

        # In-sample within vs outside
        tr_in = tr_elig[tr_elig["topic"] == tr_elig["primary_topic"]].groupby("wallet")["gross_roi"].mean()
        tr_out = tr_elig[tr_elig["topic"] != tr_elig["primary_topic"]].groupby("wallet")["gross_roi"].mean()
        common_tr = sorted(set(tr_in.index) & set(tr_out.index))
        if common_tr:
            rows.append({
                "sample": sample,
                "analysis": "primary_vs_outside_topic_training",
                "group": "training_multi_topic_wallets",
                "wallets": len(common_tr),
                "pct_wallets": np.nan,
                "share_total_volume": np.nan,
                "median_markets": np.nan,
                "median_events": np.nan,
                "median_topics": np.nan,
                "pct_multi_topic": 100.0,
                "median_topic_vol_hhi": np.nan,
                "mean_topic_vol_hhi": np.nan,
                "median_max_topic_vol_share": np.nan,
                "median_topic_exec_hhi": np.nan,
                "median_event_vol_hhi": np.nan,
                "median_max_event_vol_share": np.nan,
                "median_state_vol_hhi": np.nan,
                "within_primary_roi": float(tr_in.loc[common_tr].median()),
                "outside_primary_roi": float(tr_out.loc[common_tr].median()),
                "rho_within_primary": np.nan,
                "rho_outside_primary": np.nan,
            })

        # Out-of-sample persistence within primary vs outside primary
        # Using historical ROI_t in primary topic -> eval gross_roi in primary vs outside
        roi_t_df = _roi_t_from_training(tr_elig, min_markets=5).dropna(subset=["S_score"]).set_index("wallet")
        ev_in = ev_elig[ev_elig["topic"] == ev_elig["primary_topic"]].groupby("wallet")["gross_roi"].mean()
        ev_out = ev_elig[ev_elig["topic"] != ev_elig["primary_topic"]].groupby("wallet")["gross_roi"].mean()
        w_in = sorted(set(roi_t_df.index) & set(ev_in.index))
        w_out = sorted(set(roi_t_df.index) & set(ev_out.index))
        rho_in, _ = spearman(roi_t_df.loc[w_in, "S_score"], ev_in.loc[w_in]) if len(w_in) >= 5 else (np.nan, 0)
        rho_out, _ = spearman(roi_t_df.loc[w_out, "S_score"], ev_out.loc[w_out]) if len(w_out) >= 5 else (np.nan, 0)
        rows.append({
            "sample": sample,
            "analysis": "oos_persistence_within_vs_outside_primary",
            "group": f"in_n={len(w_in)}_out_n={len(w_out)}",
            "wallets": len(set(w_in) | set(w_out)),
            "pct_wallets": np.nan,
            "share_total_volume": np.nan,
            "median_markets": np.nan,
            "median_events": np.nan,
            "median_topics": np.nan,
            "pct_multi_topic": np.nan,
            "median_topic_vol_hhi": np.nan,
            "mean_topic_vol_hhi": np.nan,
            "median_max_topic_vol_share": np.nan,
            "median_topic_exec_hhi": np.nan,
            "median_event_vol_hhi": np.nan,
            "median_max_event_vol_share": np.nan,
            "median_state_vol_hhi": np.nan,
            "within_primary_roi": float(ev_in.loc[w_in].median()) if w_in else np.nan,
            "outside_primary_roi": float(ev_out.loc[w_out].median()) if w_out else np.nan,
            "rho_within_primary": float(rho_in),
            "rho_outside_primary": float(rho_out),
        })
    return rows


def analyze_sample_selection(
    sample: str,
    markets: pd.DataFrame,
    pos: pd.DataFrame,
    execs: pd.DataFrame,
    split_q: float,
    ctx_df: pd.DataFrame,
) -> tuple[list[dict], dict[str, set[str]]]:
    cutoff = float(markets["resolution_ts"].quantile(split_q))
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])

    pos_m = pos.merge(markets[["condition_id", "event_slug", "topic"]], on="condition_id", how="left")
    pos_m["topic"] = pos_m["topic"].fillna("unknown").astype(str)
    pos_m["event_slug"] = pos_m["event_slug"].fillna(pos_m["condition_id"]).astype(str)
    pos_m["volume_usdc"] = pd.to_numeric(pos_m["volume_usdc"], errors="coerce").fillna(0.0)
    pos_m["gross_pnl"] = pd.to_numeric(pos_m["gross_pnl"], errors="coerce")
    pos_m["gross_capital"] = pd.to_numeric(pos_m["gross_capital"], errors="coerce")
    pos_m["gross_roi"] = np.where(pos_m["gross_capital"] > 0, pos_m["gross_pnl"] / pos_m["gross_capital"], np.nan)
    pos_m["entry_price"] = pd.to_numeric(pos_m["entry_price"], errors="coerce")

    execs_c = execs.copy()
    execs_c["usdc"] = pd.to_numeric(execs_c["usdc"], errors="coerce").fillna(0.0)
    execs_c["build_quantity"] = pd.to_numeric(execs_c["build_quantity"], errors="coerce").fillna(0.0)
    execs_c["build_usdc"] = np.where(execs_c["build_quantity"] > 0, execs_c["usdc"], 0.0)

    w_pos = pos_m.groupby("wallet", sort=False).agg(
        volume_usdc=("volume_usdc", "sum"),
        n_markets=("condition_id", "nunique"),
        n_events=("event_slug", "nunique"),
    )
    w_exec = execs_c.groupby("wallet", sort=False).agg(
        build_volume_usdc=("build_usdc", "sum"),
        n_execs=("condition_id", "size"),
    )
    w_act = w_pos.join(w_exec, how="outer").fillna(0.0)
    t_vol = _hhi_and_max(pos_m, "topic", "volume_usdc")
    e_vol = _hhi_and_max(pos_m, "event_slug", "volume_usdc")
    w_act = w_act.join(t_vol[["topic_volume_usdc_hhi", "topic_volume_usdc_max_share"]]).join(
        e_vol[["event_slug_volume_usdc_hhi"]]
    )

    p3 = pos_m[pos_m["complete"].astype(bool) & pos_m["gross_capital"].gt(0)].copy()
    w_roi = p3.groupby("wallet")["gross_roi"].agg(["median", "mean"])
    w_act["median_gross_roi"] = w_roi["median"]
    w_act["mean_gross_roi"] = w_roi["mean"]

    # Populations
    w_all = set(w_act.index)
    train_pos, eval_pos, _ = fixed_split(markets, pos, split_q)
    roi_t_df = _roi_t_from_training(train_pos, min_markets=5).dropna(subset=["S_score"])
    w_roi_hist = set(roi_t_df["wallet"].astype(str))
    eval_cnt = eval_pos.groupby("wallet")["condition_id"].nunique()
    w_roi_eval = w_roi_hist & set(eval_cnt[eval_cnt >= 3].index)

    # Stage 2 populations (24h and 1h)
    def _s2_train_wallets(dim: str, horizon: int) -> set[str]:
        if dim == "D":
            sub = ctx_df[ctx_df["condition_id"].isin(train_ids)]
        else:
            sub = ctx_df[(ctx_df["trading_context"] == dim) & (ctx_df["condition_id"].isin(train_ids))]
        mkt = aggregate_to_market_level(sub, f"A_{horizon}h", markets)
        sc = wallet_scores_from_markets(mkt, min_markets=5)
        sc = sc[sc["eligible"]] if not sc.empty else sc
        return set(sc["wallet"].astype(str)) if not sc.empty else set()

    w_D_24 = _s2_train_wallets("D", 24)
    w_Ac_24 = _s2_train_wallets("A_clean", 24)
    w_R_24 = _s2_train_wallets("R", 24)
    w_R_1 = _s2_train_wallets("R", 1)
    w_any_scored = w_roi_hist | w_D_24 | w_Ac_24 | w_R_24
    w_unscored = w_all - w_any_scored

    pops = [
        ("All observed wallets", w_all),
        ("Stage 1 ROI_t historical-eligible", w_roi_hist),
        ("Stage 1 ROI_t evaluated", w_roi_eval),
        ("Stage 2 D historical-eligible (24h)", w_D_24),
        ("Stage 2 A_clean historical-eligible (24h)", w_Ac_24),
        ("Stage 2 R historical-eligible (24h)", w_R_24),
        ("Stage 2 R historical-eligible (1h)", w_R_1),
        ("Unscored wallets (no ROI_t, D, A_clean, R_24h)", w_unscored),
    ]

    tot_vol = w_act["volume_usdc"].sum()
    tot_build = w_act["build_volume_usdc"].sum()
    tot_exec = w_act["n_execs"].sum()

    rows = []
    for pop_name, w_set in pops:
        sub = w_act.loc[w_act.index.isin(w_set)]
        pos_sub = pos_m[pos_m["wallet"].isin(w_set)]
        p3_sub = p3[p3["wallet"].isin(w_set)]
        if sub.empty:
            rows.append({"sample": sample, "population": pop_name, "wallets": 0, "pct_wallets": 0.0})
            continue
        roi_vals = sub["mean_gross_roi"].dropna()
        clipped_mean = (
            float(roi_vals.clip(roi_vals.quantile(0.01), roi_vals.quantile(0.99)).mean())
            if len(roi_vals) >= 10
            else float(roi_vals.mean()) if len(roi_vals) else np.nan
        )
        rows.append({
            "sample": sample,
            "population": pop_name,
            "wallets": len(sub),
            "pct_wallets": 100.0 * len(sub) / len(w_act),
            "share_total_volume": float(sub["volume_usdc"].sum() / tot_vol) if tot_vol > 0 else np.nan,
            "share_build_volume": float(sub["build_volume_usdc"].sum() / tot_build) if tot_build > 0 else np.nan,
            "executions": int(sub["n_execs"].sum()),
            "share_executions": float(sub["n_execs"].sum() / tot_exec) if tot_exec > 0 else np.nan,
            "distinct_markets": int(pos_sub["condition_id"].nunique()),
            "distinct_events": int(pos_sub["event_slug"].nunique()),
            "median_execs_per_wallet": float(sub["n_execs"].median()),
            "median_position_capital": float(p3_sub["gross_capital"].median()) if not p3_sub.empty else np.nan,
            "entry_price_p25": float(p3_sub["entry_price"].quantile(0.25)) if not p3_sub.empty else np.nan,
            "entry_price_p50": float(p3_sub["entry_price"].median()) if not p3_sub.empty else np.nan,
            "entry_price_p75": float(p3_sub["entry_price"].quantile(0.75)) if not p3_sub.empty else np.nan,
            "gross_roi_p25": float(sub["median_gross_roi"].quantile(0.25)),
            "gross_roi_p50": float(sub["median_gross_roi"].median()),
            "gross_roi_p75": float(sub["median_gross_roi"].quantile(0.75)),
            "gross_roi_clipped_mean": clipped_mean,
            "median_markets_per_wallet": float(sub["n_markets"].median()),
            "median_events_per_wallet": float(sub["n_events"].median()),
            "median_topic_hhi": float(sub["topic_volume_usdc_hhi"].median()),
            "median_max_topic_share": float(sub["topic_volume_usdc_max_share"].median()),
            "median_event_hhi": float(sub["event_slug_volume_usdc_hhi"].median()),
        })
    return rows, {"scored": w_any_scored, "unscored": w_unscored, "roi_hist": w_roi_hist, "D_24": w_D_24, "Ac_24": w_Ac_24}


def analyze_economic_vs_directional(
    sample: str,
    markets: pd.DataFrame,
    pos: pd.DataFrame,
    split_q: float,
    ctx_df: pd.DataFrame,
) -> list[dict]:
    cutoff = float(markets["resolution_ts"].quantile(split_q))
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])
    eval_ids = set(markets.loc[markets["resolution_ts"] > cutoff, "condition_id"])

    train_pos, eval_pos, _ = fixed_split(markets, pos, split_q)
    roi_t_df = _roi_t_from_training(train_pos, min_markets=5).dropna(subset=["S_score"]).set_index("wallet")

    # Stage 2 scores (24h)
    def _scores(dim: str, horizon: int, ids: set[str], min_n: int, resid: bool = False) -> pd.DataFrame:
        if dim == "D":
            sub = ctx_df[ctx_df["condition_id"].isin(ids)].copy()
        else:
            sub = ctx_df[(ctx_df["trading_context"] == dim) & (ctx_df["condition_id"].isin(ids))].copy()
        col = f"A_{horizon}h"
        if resid:
            tr_sub = ctx_df[ctx_df["condition_id"].isin(train_ids)]
            if dim != "D":
                tr_sub = tr_sub[tr_sub["trading_context"] == dim]
            _, sub, _ = fit_and_apply_momentum_benchmark(tr_sub, sub, markets, horizon=horizon, prior_lag=1)
            col = f"resid_{col}"
        mkt = aggregate_to_market_level(sub, col, markets)
        sc = wallet_scores_from_markets(mkt, min_markets=min_n)
        sc = sc[sc["eligible"]] if not sc.empty else sc
        return sc.set_index("wallet") if not sc.empty else pd.DataFrame()

    sc_D_tr = _scores("D", 24, train_ids, 5)
    sc_Ac_tr = _scores("A_clean", 24, train_ids, 5)
    sc_R_tr = _scores("R", 24, train_ids, 5)
    sc_Dr_tr = _scores("D", 24, train_ids, 5, resid=True)

    sc_D_ev = _scores("D", 24, eval_ids, 3)
    ev_roi_w = eval_pos.groupby("wallet")["gross_roi"].mean().rename("future_gross_roi")

    rows = []

    def add_corr(analysis: str, x_name: str, y_name: str, s_x: pd.Series, s_y: pd.Series):
        common = sorted(set(s_x.dropna().index) & set(s_y.dropna().index))
        rho, n = spearman(s_x.loc[common], s_y.loc[common]) if len(common) >= 5 else (np.nan, len(common))
        rows.append({
            "sample": sample,
            "analysis": analysis,
            "x_var": x_name,
            "y_var": y_name,
            "n_obs": int(n),
            "spearman_rho": float(rho) if np.isfinite(rho) else np.nan,
            "x_median": float(s_x.loc[common].median()) if common else np.nan,
            "y_median": float(s_y.loc[common].median()) if common else np.nan,
        })

    # 1. Historical ROI_t vs Historical directional scores
    for name, df in [("D_24h", sc_D_tr), ("A_clean_24h", sc_Ac_tr), ("R_24h", sc_R_tr), ("D_resid_24h", sc_Dr_tr)]:
        if not df.empty:
            add_corr("hist_roi_vs_hist_directional", "ROI_t", name, roi_t_df["S_score"], df["S_score"])

    # 2. Historical directional scores vs Future D_24h & Future gross_roi
    for name, df in [("D_24h", sc_D_tr), ("A_clean_24h", sc_Ac_tr), ("R_24h", sc_R_tr), ("D_resid_24h", sc_Dr_tr)]:
        if not df.empty and not sc_D_ev.empty:
            add_corr("hist_dir_vs_future_dir", name, "Future_D_24h_mean", df["mean_score"], sc_D_ev["mean_score"])
        if not df.empty:
            add_corr("hist_dir_vs_future_roi", name, "Future_gross_roi", df["mean_score"], ev_roi_w)
    if not sc_D_ev.empty:
        add_corr("hist_roi_vs_future_dir", "ROI_t", "Future_D_24h_mean", roi_t_df["S_score"], sc_D_ev["mean_score"])
    add_corr("hist_roi_vs_future_roi", "ROI_t", "Future_gross_roi", roi_t_df["S_score"], ev_roi_w)

    # 3. Position-level relationships: merge ctx_df (24h A & M_exec) aggregated to (wallet, condition_id) with positions
    pos_c = pos[pos["complete"].astype(bool) & pos["gross_capital"].gt(0)].copy()
    pos_c["gross_roi"] = pos_c["gross_pnl"] / pos_c["gross_capital"]
    pos_c["has_reduction"] = (pos_c["n_exec"] > pos_c["n_build_exec"]).astype(float)
    pos_c["closed_out_flag"] = pos_c["closed_out"].astype(float)

    mkt_ctx = ctx_df.groupby(["wallet", "condition_id"], sort=False).agg(
        A_24h=("A_24h", "mean"),
        M_exec_24h=("exec_markout_24h", "mean"),
        A_1h=("A_1h", "mean"),
        M_exec_1h=("exec_markout_1h", "mean"),
    ).reset_index()
    pm = pos_c.merge(mkt_ctx, on=["wallet", "condition_id"], how="inner")

    for y_col in ["gross_roi", "M_exec_24h", "gross_capital", "holding_hours", "entry_price", "has_reduction", "closed_out_flag"]:
        sub = pm[["A_24h", y_col]].dropna()
        rho, n = spearman(sub["A_24h"], sub[y_col]) if len(sub) >= 10 else (np.nan, len(sub))
        rows.append({
            "sample": sample,
            "analysis": "position_level_A24h_relationships",
            "x_var": "A_24h",
            "y_var": y_col,
            "n_obs": int(n),
            "spearman_rho": float(rho) if np.isfinite(rho) else np.nan,
            "x_median": float(sub["A_24h"].median()) if len(sub) else np.nan,
            "y_median": float(sub[y_col].median()) if len(sub) else np.nan,
        })

    # Divergence check: among wallets with positive Future D_24h vs negative Future D_24h
    if not sc_D_ev.empty:
        both = pd.DataFrame({"future_D_24h": sc_D_ev["mean_score"], "future_roi": ev_roi_w}).dropna()
        if not both.empty:
            pos_d = both[both["future_D_24h"] > 0]
            neg_d = both[both["future_D_24h"] <= 0]
            rows.append({
                "sample": sample,
                "analysis": "divergence_pos_D_neg_ROI",
                "x_var": "future_D_24h > 0 (share with future_roi < 0)",
                "y_var": "future_roi_median (pos_D vs neg_D)",
                "n_obs": int(len(pos_d)),
                "spearman_rho": float((pos_d["future_roi"] < 0).mean()) if len(pos_d) else np.nan,
                "x_median": float(pos_d["future_roi"].median()) if len(pos_d) else np.nan,
                "y_median": float(neg_d["future_roi"].median()) if len(neg_d) else np.nan,
            })
    return rows


def analyze_behavior_features(
    sample: str,
    markets: pd.DataFrame,
    execs: pd.DataFrame,
    ctx_df: pd.DataFrame,
    wallet_groups: dict[str, set[str]],
) -> list[dict]:
    """Compute strictly causal behavioral features on exposure-increasing executions."""
    # Sort all executions chronologically per market to compute causal market-level trailing features
    ex = execs.copy()
    ex["condition_id"] = ex["condition_id"].astype(str)
    ex["wallet"] = ex["wallet"].astype(str)
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce")
    ex["usdc"] = pd.to_numeric(ex["usdc"], errors="coerce").fillna(0.0)
    ex["dir0"] = pd.to_numeric(ex["dir0"], errors="coerce").fillna(0.0)
    ex["signed_usdc"] = ex["dir0"] * ex["usdc"]
    ex["build_quantity"] = pd.to_numeric(ex["build_quantity"], errors="coerce").fillna(0.0)
    ex["signed_build_usdc"] = np.where(ex["build_quantity"] > 0, ex["signed_usdc"], 0.0)
    ex = ex.sort_values(["condition_id", "timestamp", "tx_hash"]).reset_index(drop=True)

    # Causal wallet-in-market features on ALL executions of (wallet, condition_id)
    ex["prev_ts"] = ex.groupby(["wallet", "condition_id"], sort=False)["timestamp"].shift(1)
    ex["time_since_prev_exec_sec"] = ex["timestamp"] - ex["prev_ts"]
    ex["is_build"] = (ex["build_quantity"] > 0).astype(int)
    ex["prior_build_count"] = ex.groupby(["wallet", "condition_id"], sort=False)["is_build"].cumsum() - ex["is_build"]
    ex["is_red_or_rev"] = ex["position_action"].isin(["reducing", "closing", "reversing"]).astype(int)
    ex["prior_red_or_rev"] = (ex.groupby(["wallet", "condition_id"], sort=False)["is_red_or_rev"].cumsum() - ex["is_red_or_rev"]) > 0
    ex["first_ts_in_mkt"] = ex.groupby(["wallet", "condition_id"], sort=False)["timestamp"].transform("first")
    ex["cum_build_shares"] = ex.groupby(["wallet", "condition_id"], sort=False)["build_quantity"].cumsum()
    elapsed_hr = (ex["timestamp"] - ex["first_ts_in_mkt"]) / 3600.0
    ex["build_speed_shares_per_hr"] = np.where(
        (ex["prior_build_count"] >= 1) & (elapsed_hr > 0),
        ex["cum_build_shares"] / elapsed_hr,
        np.nan,
    )

    # Same-direction streak (causal)
    ex["dir_change"] = (ex["dir0"] != ex.groupby(["wallet", "condition_id"], sort=False)["dir0"].shift(1)).astype(int)
    ex["streak_id"] = ex.groupby(["wallet", "condition_id"], sort=False)["dir_change"].cumsum()
    ex["same_dir_streak"] = ex.groupby(["wallet", "condition_id", "streak_id"], sort=False).cumcount() + 1

    # Merge causal wallet-in-market features onto ctx_df (which already has p0, prior_move_1h, volatility_24h, recent_usdc_24h, etc.)
    keep_cols = [
        "condition_id", "wallet", "tx_hash", "timestamp",
        "time_since_prev_exec_sec", "prior_build_count", "prior_red_or_rev",
        "build_speed_shares_per_hr", "same_dir_streak", "exposure_before", "exposure_after",
    ]
    feat = ctx_df.merge(
        ex[keep_cols].drop_duplicates(["condition_id", "wallet", "tx_hash"]),
        on=["condition_id", "wallet", "tx_hash"],
        how="left",
        suffixes=("", "_ex"),
    )
    feat = feat.merge(
        markets[["condition_id", "end_ts"]].drop_duplicates("condition_id"),
        on="condition_id",
        how="left",
    )
    feat["end_ts"] = pd.to_numeric(feat["end_ts"], errors="coerce")
    feat["start_ts"] = pd.to_numeric(feat["start_ts"], errors="coerce")
    ts = pd.to_numeric(feat["timestamp"], errors="coerce")
    feat["hours_to_scheduled_end"] = (feat["end_ts"] - ts) / 3600.0
    denom = (feat["end_ts"] - feat["start_ts"]).replace(0, np.nan)
    feat["market_life_sched"] = (ts - feat["start_ts"]) / denom
    feat["rel_exec_size_vs_24h_mkt"] = np.where(
        feat["recent_usdc_24h"] > 0, feat["usdc"] / feat["recent_usdc_24h"], np.nan
    )
    feat["is_scored_wallet"] = feat["wallet"].isin(wallet_groups["scored"])
    feat["has_roi_t"] = feat["wallet"].isin(wallet_groups["roi_hist"])
    feat["has_D_24"] = feat["wallet"].isin(wallet_groups["D_24"])
    feat["has_Ac_24"] = feat["wallet"].isin(wallet_groups["Ac_24"])

    # Compute trailing 1h market-level signed volume & imbalance strictly before t
    # Using searchsorted on market-sorted execution arrays
    imb_1h = np.full(len(feat), np.nan)
    signed_vol_1h = np.full(len(feat), np.nan)
    signed_build_1h = np.full(len(feat), np.nan)
    ex_groups = {
        cid: (
            g["timestamp"].to_numpy(float),
            np.cumsum(np.insert(g["usdc"].to_numpy(float), 0, 0.0)),
            np.cumsum(np.insert(g["signed_usdc"].to_numpy(float), 0, 0.0)),
            np.cumsum(np.insert(g["signed_build_usdc"].to_numpy(float), 0, 0.0)),
        )
        for cid, g in ex.groupby("condition_id", sort=False)
    }
    feat_cids = feat["condition_id"].to_numpy()
    feat_ts = ts.to_numpy(float)
    for i in range(len(feat)):
        t_i = feat_ts[i]
        grp = ex_groups.get(feat_cids[i])
        if grp is None or not np.isfinite(t_i):
            continue
        t_arr, c_vol, c_svol, c_sbvol = grp
        hi = int(np.searchsorted(t_arr, t_i, side="left"))  # strictly before t_i
        lo = int(np.searchsorted(t_arr, t_i - 3600.0, side="left"))
        tot_v = c_vol[hi] - c_vol[lo]
        sv = c_svol[hi] - c_svol[lo]
        sbv = c_sbvol[hi] - c_sbvol[lo]
        signed_vol_1h[i] = sv
        signed_build_1h[i] = sbv
        if tot_v > 0:
            imb_1h[i] = sv / tot_v

    feat["mkt_signed_vol_1h"] = signed_vol_1h
    feat["mkt_signed_build_vol_1h"] = signed_build_1h
    feat["mkt_dir_imbalance_1h"] = imb_1h

    feature_list = [
        ("Directional activity", "mkt_signed_vol_1h"),
        ("Directional activity", "mkt_signed_build_vol_1h"),
        ("Directional activity", "mkt_dir_imbalance_1h"),
        ("Exposure accumulation", "exposure_before"),
        ("Exposure accumulation", "prior_build_count"),
        ("Exposure accumulation", "build_speed_shares_per_hr"),
        ("Exposure accumulation", "prior_red_or_rev"),
        ("Execution behavior", "usdc"),
        ("Execution behavior", "time_since_prev_exec_sec"),
        ("Execution behavior", "same_dir_streak"),
        ("Execution behavior", "rel_exec_size_vs_24h_mkt"),
        ("Market context", "p0"),
        ("Market context", "prior_move_1h"),
        ("Market context", "volatility_24h"),
        ("Market context", "recent_usdc_24h"),
        ("Market context", "hours_to_scheduled_end"),
        ("Market context", "market_life_sched"),
        ("Wallet context", "has_roi_t"),
        ("Wallet context", "has_D_24"),
        ("Wallet context", "has_Ac_24"),
    ]

    rows = []
    scored_mask = feat["is_scored_wallet"]
    unscored_mask = ~scored_mask
    for cat, col in feature_list:
        s = pd.to_numeric(feat[col], errors="coerce").astype(float)
        valid = s.dropna()
        rows.append({
            "sample": sample,
            "category": cat,
            "feature": col,
            "n_total_exp_inc": len(feat),
            "coverage_all_pct": 100.0 * s.notna().mean(),
            "coverage_scored_pct": 100.0 * s[scored_mask].notna().mean() if scored_mask.any() else np.nan,
            "coverage_unscored_pct": 100.0 * s[unscored_mask].notna().mean() if unscored_mask.any() else np.nan,
            "p10": float(valid.quantile(0.10)) if len(valid) else np.nan,
            "p25": float(valid.quantile(0.25)) if len(valid) else np.nan,
            "p50": float(valid.median()) if len(valid) else np.nan,
            "p75": float(valid.quantile(0.75)) if len(valid) else np.nan,
            "p90": float(valid.quantile(0.90)) if len(valid) else np.nan,
            "mean": float(valid.mean()) if len(valid) else np.nan,
            "sd": float(valid.std(ddof=1)) if len(valid) > 1 else np.nan,
        })
    return rows


def main() -> None:
    spec_rows, sel_rows, econ_rows, beh_rows = [], [], [], []
    for sample, dir_name, mkt_file, split_q in SAMPLES:
        print(f"\n=== Preflight Descriptive: {sample} ===")
        markets = pd.read_csv(ROOT / "data" / "interim" / mkt_file)
        markets["condition_id"] = markets["condition_id"].astype(str)
        markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
        markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")

        execs = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "executions.csv.gz", dtype={"token_id": str})
        pos = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name / "positions.csv.gz")

        ref_df, wallet_txs = build_market_price_series(execs)
        exp_inc = filter_exposure_increasing(execs)
        exp_inc = exp_inc.merge(
            markets[["condition_id", "resolution_ts", "event_slug", "start_ts"]].drop_duplicates("condition_id"),
            on="condition_id",
            how="inner",
        )
        exp_inc = exp_inc[pd.to_numeric(exp_inc["timestamp"], errors="coerce") < exp_inc["resolution_ts"]].copy()

        priced = attach_stage2_prices(
            exp_inc,
            ref_df,
            wallet_txs,
            pre_tolerance_sec=PRIMARY_PRE_TOLERANCE_SEC,
            forward_tolerances_sec=PRIMARY_FORWARD_TOLERANCES_SEC,
            lookback_hours=(1,),
            exclude_own_tx=True,
        )
        train_ids = set(markets.loc[markets["resolution_ts"] <= float(markets["resolution_ts"].quantile(split_q)), "condition_id"])
        cands_1h = compute_market_backward_moves(ref_df, markets, lookback_hours=1)
        theta_1h = calibrate_move_threshold(cands_1h, train_ids, quantile=0.90)
        events_1h = detect_price_movement_events(cands_1h, threshold=theta_1h, cooldown_seconds=3600)
        ctx_df = assign_trading_contexts(priced, events_1h, wallet_txs, response_window_sec=3600, lookback_hours=1)

        spec_rows.extend(analyze_specialization(sample, markets, pos, execs, split_q))
        s_rows, w_groups = analyze_sample_selection(sample, markets, pos, execs, split_q, ctx_df)
        sel_rows.extend(s_rows)
        econ_rows.extend(analyze_economic_vs_directional(sample, markets, pos, split_q, ctx_df))
        beh_rows.extend(analyze_behavior_features(sample, markets, execs, ctx_df, w_groups))

    pd.DataFrame(spec_rows).to_csv(OUT_DIR / "table_wallet_specialization.csv", index=False)
    pd.DataFrame(sel_rows).to_csv(OUT_DIR / "table_sample_selection.csv", index=False)
    pd.DataFrame(econ_rows).to_csv(OUT_DIR / "table_economic_directional_relationship.csv", index=False)
    pd.DataFrame(beh_rows).to_csv(OUT_DIR / "table_behavior_feature_coverage.csv", index=False)
    print("\nDone! Saved 4 descriptive preflight tables to", OUT_DIR)


if __name__ == "__main__":
    main()
