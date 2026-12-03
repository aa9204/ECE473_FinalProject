"""Stage 3 Preflight — Additional Priority: Stage 1 Sample Attrition & Evaluation Design Coverage."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s34_phase1e_estimator_robustness import original_roi_tstat  # noqa: E402

OUT_DIR = ROOT / "output" / "stage3_preflight"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SAMPLES = [
    ("US", "us", "markets.csv", 0.50, "us_rolling_skill_point_in_time_v2.csv"),
    ("Non-US", "nonus", "markets_nonus.csv", 0.40, "non_us_rolling_skill_point_in_time_v2.csv"),
    ("GE", "ge", "markets_ge.csv", 0.50, "ge_rolling_skill_point_in_time_v2.csv"),
]


def load_sample_data(data_dir_name: str, market_file: str):
    markets = pd.read_csv(ROOT / "data" / "interim" / market_file)
    markets["condition_id"] = markets["condition_id"].astype(str)
    markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
    markets["start_ts"] = pd.to_numeric(markets["start_ts"], errors="coerce")
    closed = pd.to_numeric(markets.get("closed_ts", pd.Series(np.nan, index=markets.index)), errors="coerce")
    markets["outcome_available_ts"] = closed.fillna(markets["resolution_ts"])
    markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
    markets["topic"] = markets.get("topic", pd.Series("unknown", index=markets.index)).fillna("unknown").astype(str)

    pos = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / data_dir_name / "positions.csv.gz")
    pos["condition_id"] = pos["condition_id"].astype(str)
    pos["wallet"] = pos["wallet"].astype(str)
    pos["gross_pnl"] = pd.to_numeric(pos["gross_pnl"], errors="coerce")
    pos["gross_capital"] = pd.to_numeric(pos["gross_capital"], errors="coerce")
    pos["gross_roi"] = np.where(pos["gross_capital"] > 0, pos["gross_pnl"] / pos["gross_capital"], np.nan)
    pos["entry_ts"] = pd.to_numeric(pos["entry_ts"], errors="coerce")
    pos["volume_usdc"] = pd.to_numeric(pos["volume_usdc"], errors="coerce").fillna(0.0)
    pos["entry_price"] = pd.to_numeric(pos["entry_price"], errors="coerce")
    pos = pos.merge(
        markets[["condition_id", "event_slug", "topic", "resolution_ts", "outcome_available_ts", "start_ts"]],
        on="condition_id",
        how="left",
    )

    execs = pd.read_csv(
        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / data_dir_name / "executions.csv.gz",
        usecols=["condition_id", "wallet", "timestamp", "usdc", "build_quantity", "price", "p0"],
    )
    execs["condition_id"] = execs["condition_id"].astype(str)
    execs["wallet"] = execs["wallet"].astype(str)
    execs["usdc"] = pd.to_numeric(execs["usdc"], errors="coerce").fillna(0.0)
    execs["build_quantity"] = pd.to_numeric(execs["build_quantity"], errors="coerce").fillna(0.0)
    execs["build_usdc"] = np.where(execs["build_quantity"] > 0, execs["usdc"], 0.0)
    return markets, pos, execs


def wallet_activity_summary(pos: pd.DataFrame, execs: pd.DataFrame) -> pd.DataFrame:
    w_pos = pos.groupby("wallet", sort=False).agg(
        pos_volume_usdc=("volume_usdc", "sum"),
        n_positions=("condition_id", "size"),
        n_markets=("condition_id", "nunique"),
        n_events=("event_slug", "nunique"),
    )
    w_exec = execs.groupby("wallet", sort=False).agg(
        exec_volume_usdc=("usdc", "sum"),
        build_volume_usdc=("build_usdc", "sum"),
        n_execs=("condition_id", "size"),
    )
    return w_pos.join(w_exec, how="outer").fillna(0.0)


def compute_waterfall(sample: str, markets: pd.DataFrame, pos: pd.DataFrame, execs: pd.DataFrame, split: float):
    w_act = wallet_activity_summary(pos, execs)
    total_wallets = len(w_act)
    total_vol = w_act["pos_volume_usdc"].sum()
    total_build_vol = w_act["build_volume_usdc"].sum()
    total_execs = w_act["n_execs"].sum()

    cutoff = float(markets["resolution_ts"].dropna().quantile(split))
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])
    eval_ids = set(markets.loc[markets["resolution_ts"] > cutoff, "condition_id"])

    # Masks on positions
    is_complete = pos["complete"].astype(bool)
    is_pos_cap = pos["gross_capital"].gt(0)
    is_train_mkt = pos["condition_id"].isin(train_ids)
    is_eval_mkt = pos["condition_id"].isin(eval_ids)

    # Sequential position-level & wallet-level filtering
    p1 = pos.copy()
    w1 = set(p1["wallet"].unique())

    p2 = p1[is_complete].copy()
    w2 = set(p2["wallet"].unique())

    p3 = p2[p2["gross_capital"].gt(0)].copy()
    w3 = set(p3["wallet"].unique())

    p3_train = p3[p3["condition_id"].isin(train_ids)].copy()
    w4 = set(p3_train["wallet"].unique())

    # Step 5: >= 5 distinct training markets (dedup wallet, condition_id like s34)
    p3_train_dedup = p3_train.drop_duplicates(["wallet", "condition_id"], keep="last")
    train_counts = p3_train_dedup.groupby("wallet")["condition_id"].nunique()
    w5 = set(train_counts[train_counts >= 5].index)

    # Step 6: nonzero historical return variance (original_roi_tstat finite)
    tstat_map = {}
    for w, grp in p3_train_dedup[p3_train_dedup["wallet"].isin(w5)].groupby("wallet"):
        tstat_map[w] = original_roi_tstat(grp["gross_roi"])
    w6 = {w for w, v in tstat_map.items() if np.isfinite(v)}

    # Step 7: participation in evaluation markets
    p3_eval_w6 = p3[(p3["wallet"].isin(w6)) & (p3["condition_id"].isin(eval_ids))].copy()
    w7 = set(p3_eval_w6["wallet"].unique())

    # Step 8: strict historical outcome availability before evaluation entry
    latest_train_avail = p3_train[p3_train["wallet"].isin(w6)].groupby("wallet")["outcome_available_ts"].max()
    p3_eval_w6["latest_train_avail"] = p3_eval_w6["wallet"].map(latest_train_avail)
    p3_eval_pit = p3_eval_w6[p3_eval_w6["entry_ts"] > p3_eval_w6["latest_train_avail"]].copy()
    w8 = set(p3_eval_pit["wallet"].unique())

    # Step 9: minimum evaluation market count (>= 3 distinct condition_ids)
    eval_counts = p3_eval_pit.groupby("wallet")["condition_id"].nunique()
    w9 = set(eval_counts[eval_counts >= 3].index)

    # Step 10: final statistical sample (finite future_roi & finite score)
    p3_eval_final = p3_eval_pit[p3_eval_pit["wallet"].isin(w9)].copy()
    w_future = p3_eval_final.groupby("wallet")["gross_roi"].mean()
    w10 = {w for w in w9 if np.isfinite(w_future.get(w, np.nan)) and np.isfinite(tstat_map.get(w, np.nan))}

    # Standalone exclusions (out of all reconstructed wallets w1)
    # 1: none
    # 2: wallets with 0 complete positions
    s_excl_2 = len(w1 - set(pos.loc[is_complete, "wallet"].unique()))
    # 3: wallets with 0 positive capital positions
    s_excl_3 = len(w1 - set(pos.loc[is_pos_cap, "wallet"].unique()))
    # 4: wallets with 0 positions in training-split markets
    s_excl_4 = len(w1 - set(pos.loc[is_train_mkt, "wallet"].unique()))
    # 5: wallets with < 5 distinct eligible training markets
    s_excl_5 = len(w1 - w5)
    # 6: wallets with >=5 eligible training markets but zero/undefined variance
    s_excl_6_among_5 = len(w5 - w6)
    # 7: wallets with 0 positions in eval-split markets
    s_excl_7 = len(w1 - set(pos.loc[is_eval_mkt, "wallet"].unique()))
    # 8: wallets in w7 excluded by PIT chronology (w7 - w8)
    s_excl_8_among_7 = len(w7 - w8)
    # 9: wallets in w8 excluded by <3 eval markets (w8 - w9)
    s_excl_9_among_8 = len(w8 - w9)
    # 10: wallets in w9 excluded by non-finite target (w9 - w10)
    s_excl_10_among_9 = len(w9 - w10)

    steps = [
        (1, "All reconstructed wallets", w1, p1, 0),
        (2, "Eligible position accounting (complete)", w2, p2, s_excl_2),
        (3, "Positive observed gross capital", w3, p3, s_excl_3),
        (4, "Participation in training-split markets", w4, p3[p3["wallet"].isin(w4)], s_excl_4),
        (5, "Minimum historical market count (>=5)", w5, p3[p3["wallet"].isin(w5)], s_excl_5),
        (6, "Nonzero historical ROI variance (ROI_t estimable)", w6, p3[p3["wallet"].isin(w6)], s_excl_6_among_5),
        (7, "Participation in evaluation-split markets", w7, p3[p3["wallet"].isin(w7)], s_excl_7),
        (8, "Strict PIT outcome availability before eval entry", w8, p3[p3["wallet"].isin(w8)], s_excl_8_among_7),
        (9, "Minimum evaluation market count (>=3)", w9, p3[p3["wallet"].isin(w9)], s_excl_9_among_8),
        (10, "Final statistical sample (ROI_t)", w10, p3[p3["wallet"].isin(w10)], s_excl_10_among_9),
    ]

    rows = []
    prev_n = total_wallets
    for step_num, label, w_set, pos_sub, standalone_excl in steps:
        n_w = len(w_set)
        sub_act = w_act.loc[w_act.index.isin(w_set)]
        rows.append({
            "sample": sample,
            "step": step_num,
            "requirement": label,
            "wallets_remaining": n_w,
            "pct_of_all_wallets": 100.0 * n_w / total_wallets,
            "sequential_excluded": prev_n - n_w if step_num > 1 else 0,
            "standalone_or_conditional_excluded": standalone_excl,
            "retained_volume_usdc": float(sub_act["pos_volume_usdc"].sum()),
            "retained_volume_share": float(sub_act["pos_volume_usdc"].sum() / total_vol) if total_vol > 0 else np.nan,
            "retained_build_volume_usdc": float(sub_act["build_volume_usdc"].sum()),
            "retained_build_volume_share": float(sub_act["build_volume_usdc"].sum() / total_build_vol) if total_build_vol > 0 else np.nan,
            "retained_executions": int(sub_act["n_execs"].sum()),
            "retained_executions_share": float(sub_act["n_execs"].sum() / total_execs) if total_execs > 0 else np.nan,
            "retained_markets": int(pos_sub["condition_id"].nunique()),
            "retained_events": int(pos_sub["event_slug"].nunique()),
        })
        prev_n = n_w
    return rows, w10, tstat_map, p3_train_dedup, p3_eval_w6, p3_eval_pit, cutoff


def compute_chronology_diagnostics(
    sample: str,
    markets: pd.DataFrame,
    pos: pd.DataFrame,
    cutoff: float,
    p3_train_dedup: pd.DataFrame,
    p3_eval_w6: pd.DataFrame,
    p3_eval_pit: pd.DataFrame,
) -> dict:
    train_mkts = markets[markets["resolution_ts"] <= cutoff]
    eval_mkts = markets[markets["resolution_ts"] > cutoff]

    overlap_eval_mkts = int((eval_mkts["start_ts"] <= cutoff).sum())
    overlap_eval_before_max_train_avail = int(
        (eval_mkts["start_ts"] <= train_mkts["outcome_available_ts"].max()).sum()
    )

    # Wallets meeting >=5 train & nonzero var & >=3 eval BEFORE chronology vs AFTER chronology
    w_before_pit = set(
        p3_eval_w6.groupby("wallet")["condition_id"].nunique().loc[lambda s: s >= 3].index
    )
    w_after_pit = set(
        p3_eval_pit.groupby("wallet")["condition_id"].nunique().loc[lambda s: s >= 3].index
    )
    wallets_excluded_solely_by_chronology = len(w_before_pit - w_after_pit)

    # Distribution of previously resolved markets & events available at each wallet decision (entry_ts)
    p3 = pos[pos["complete"].astype(bool) & pos["gross_capital"].gt(0)].copy()
    p3_sorted = p3.sort_values(["wallet", "entry_ts"]).copy()
    # For each wallet, count prior positions whose outcome_available_ts < current entry_ts
    # Vectorized per-wallet loop (fast for ~50k wallets? Let's optimize with numpy searchsorted per wallet)
    avail_mkt_counts = []
    avail_evt_counts = []
    for _, grp in p3_sorted.groupby("wallet", sort=False):
        if len(grp) == 1:
            avail_mkt_counts.append(0)
            avail_evt_counts.append(0)
            continue
        entries = grp["entry_ts"].to_numpy(float)
        avails = grp["outcome_available_ts"].to_numpy(float)
        cids = grp["condition_id"].to_numpy()
        evts = grp["event_slug"].to_numpy()
        for i in range(len(entries)):
            t = entries[i]
            mask = avails < t
            if not np.any(mask):
                avail_mkt_counts.append(0)
                avail_evt_counts.append(0)
            else:
                avail_mkt_counts.append(len(set(cids[mask])))
                avail_evt_counts.append(len(set(evts[mask])))

    mkt_arr = np.asarray(avail_mkt_counts, dtype=float)
    evt_arr = np.asarray(avail_evt_counts, dtype=float)

    return {
        "sample": sample,
        "train_markets": len(train_mkts),
        "eval_markets": len(eval_mkts),
        "cutoff_ts": cutoff,
        "train_min_start_ts": float(train_mkts["start_ts"].min()),
        "train_max_res_ts": float(train_mkts["resolution_ts"].max()),
        "eval_min_start_ts": float(eval_mkts["start_ts"].min()),
        "eval_max_res_ts": float(eval_mkts["resolution_ts"].max()),
        "eval_markets_started_before_cutoff": overlap_eval_mkts,
        "eval_markets_started_before_cutoff_pct": 100.0 * overlap_eval_mkts / max(1, len(eval_mkts)),
        "eval_markets_started_before_max_train_avail": overlap_eval_before_max_train_avail,
        "eval_positions_pre_pit_for_hist_eligible": len(p3_eval_w6),
        "eval_positions_post_pit_for_hist_eligible": len(p3_eval_pit),
        "eval_positions_excluded_by_pit": len(p3_eval_w6) - len(p3_eval_pit),
        "eval_positions_excluded_by_pit_pct": 100.0 * (len(p3_eval_w6) - len(p3_eval_pit)) / max(1, len(p3_eval_w6)),
        "wallets_ge3_eval_before_pit": len(w_before_pit),
        "wallets_ge3_eval_after_pit": len(w_after_pit),
        "wallets_excluded_solely_by_chronology": wallets_excluded_solely_by_chronology,
        "decision_prior_resolved_mkts_p50": float(np.median(mkt_arr)),
        "decision_prior_resolved_mkts_p75": float(np.quantile(mkt_arr, 0.75)),
        "decision_prior_resolved_mkts_p90": float(np.quantile(mkt_arr, 0.90)),
        "decision_prior_resolved_mkts_mean": float(np.mean(mkt_arr)),
        "decision_pct_with_ge3_prior_mkts": float(100.0 * np.mean(mkt_arr >= 3)),
        "decision_pct_with_ge5_prior_mkts": float(100.0 * np.mean(mkt_arr >= 5)),
        "decision_prior_resolved_evts_p50": float(np.median(evt_arr)),
        "decision_prior_resolved_evts_p90": float(np.quantile(evt_arr, 0.90)),
        "decision_pct_with_ge3_prior_evts": float(100.0 * np.mean(evt_arr >= 3)),
        "decision_pct_with_ge5_prior_evts": float(100.0 * np.mean(evt_arr >= 5)),
    }


def compute_alternative_designs(
    sample: str,
    markets: pd.DataFrame,
    pos: pd.DataFrame,
    execs: pd.DataFrame,
    split: float,
    rolling_file: str,
) -> list[dict]:
    w_act = wallet_activity_summary(pos, execs)
    total_wallets = len(w_act)
    total_vol = w_act["pos_volume_usdc"].sum()
    total_build_vol = w_act["build_volume_usdc"].sum()
    total_execs = w_act["n_execs"].sum()

    p3 = pos[pos["complete"].astype(bool) & pos["gross_capital"].gt(0)].copy()
    cutoff = float(markets["resolution_ts"].dropna().quantile(split))
    train_ids = set(markets.loc[markets["resolution_ts"] <= cutoff, "condition_id"])
    eval_ids = set(markets.loc[markets["resolution_ts"] > cutoff, "condition_id"])

    p3_train = p3[p3["condition_id"].isin(train_ids)].drop_duplicates(["wallet", "condition_id"], keep="last")
    p3_eval = p3[p3["condition_id"].isin(eval_ids)].copy()
    latest_avail = p3_train.groupby("wallet")["outcome_available_ts"].max()
    p3_eval["latest_avail"] = p3_eval["wallet"].map(latest_avail)
    p3_eval_pit = p3_eval[p3_eval["entry_ts"] > p3_eval["latest_avail"]].copy()

    rows = []

    def add_row(design_family: str, spec: str, w_set: set[str], eval_obs: pd.DataFrame):
        n_w = len(w_set)
        sub_act = w_act.loc[w_act.index.isin(w_set)]
        rows.append({
            "sample": sample,
            "design_family": design_family,
            "specification": spec,
            "wallets": n_w,
            "pct_of_all_wallets": 100.0 * n_w / total_wallets,
            "retained_volume_share": float(sub_act["pos_volume_usdc"].sum() / total_vol) if total_vol > 0 else np.nan,
            "retained_build_volume_share": float(sub_act["build_volume_usdc"].sum() / total_build_vol) if total_build_vol > 0 else np.nan,
            "retained_executions_share": float(sub_act["n_execs"].sum() / total_execs) if total_execs > 0 else np.nan,
            "eval_observations": int(len(eval_obs)),
            "eval_markets": int(eval_obs["condition_id"].nunique()) if not eval_obs.empty else 0,
            "eval_events": int(eval_obs["event_slug"].nunique()) if not eval_obs.empty else 0,
        })

    # 1. Fixed chronological split: min_hist in {3, 5, 10} x min_eval in {1, 2, 3}
    train_mkt_cnt = p3_train.groupby("wallet")["condition_id"].nunique()
    eval_mkt_cnt = p3_eval_pit.groupby("wallet")["condition_id"].nunique()
    for mh in [3, 5, 10]:
        w_hist_eb = set(train_mkt_cnt[train_mkt_cnt >= mh].index)
        # ROI_t also requires nonzero variance
        w_hist_t = set()
        for w, grp in p3_train[p3_train["wallet"].isin(w_hist_eb)].groupby("wallet"):
            if np.isfinite(original_roi_tstat(grp["gross_roi"])):
                w_hist_t.add(w)
        for me in [1, 2, 3]:
            w_eval = set(eval_mkt_cnt[eval_mkt_cnt >= me].index)
            w_eb = w_hist_eb & w_eval
            w_t = w_hist_t & w_eval
            add_row(
                "Fixed split (EB / mean)",
                f"min_hist={mh}, min_eval={me}",
                w_eb,
                p3_eval_pit[p3_eval_pit["wallet"].isin(w_eb)],
            )
            add_row(
                "Fixed split (ROI_t)",
                f"min_hist={mh}, min_eval={me}",
                w_t,
                p3_eval_pit[p3_eval_pit["wallet"].isin(w_t)],
            )

    # 2. Independent-event-based historical eligibility: min_hist_events in {3, 5} x min_eval in {1, 2, 3}
    train_evt_cnt = p3_train.groupby("wallet")["event_slug"].nunique()
    for mhe in [3, 5]:
        w_hist_evt = set(train_evt_cnt[train_evt_cnt >= mhe].index)
        for me in [1, 2, 3]:
            w_eval = set(eval_mkt_cnt[eval_mkt_cnt >= me].index)
            w_set = w_hist_evt & w_eval
            add_row(
                "Fixed split (event-based hist)",
                f"min_hist_events={mhe}, min_eval={me}",
                w_set,
                p3_eval_pit[p3_eval_pit["wallet"].isin(w_set)],
            )

    # 3. Rolling PIT historical scores (from output/phase1c/*_rolling_skill_point_in_time_v2.csv)
    roll = pd.read_csv(ROOT / "output" / "phase1c" / rolling_file)
    roll["wallet"] = roll["wallet"].astype(str)
    roll["timestamp"] = pd.to_numeric(roll["timestamp"], errors="coerce")
    roll["score_available_ts"] = pd.to_numeric(roll["score_available_ts"], errors="coerce")
    roll = roll[roll["eb_skill"].notna() & (roll["score_available_ts"] <= roll["timestamp"])].copy()
    # Match rolling scores to p3 positions by (wallet, entry_ts == timestamp) or latest score_available_ts < entry_ts
    # Using exact (wallet, timestamp) join as in s33/s34, plus checking min_eval in {1, 2, 3}
    p3_roll = p3.merge(
        roll[["wallet", "timestamp", "n_markets", "eb_skill"]].drop_duplicates(["wallet", "timestamp"]),
        left_on=["wallet", "entry_ts"],
        right_on=["wallet", "timestamp"],
        how="inner",
    )
    roll_eval_cnt = p3_roll.groupby("wallet")["condition_id"].nunique()
    for me in [1, 2, 3]:
        w_roll = set(roll_eval_cnt[roll_eval_cnt >= me].index)
        add_row(
            "Rolling PIT (min_hist=3)",
            f"min_hist=3, min_eval={me}",
            w_roll,
            p3_roll[p3_roll["wallet"].isin(w_roll)],
        )
    # Pooled subsequent market-return prediction (min_eval=1 is already pooled!)
    add_row(
        "Pooled subsequent ROI (Rolling PIT)",
        "min_hist=3, pooled_obs>=1",
        set(p3_roll["wallet"].unique()),
        p3_roll,
    )
    return rows


def compute_retained_excluded_comparison(
    sample: str,
    pos: pd.DataFrame,
    execs: pd.DataFrame,
    retained_wallets: set[str],
) -> list[dict]:
    w_act = wallet_activity_summary(pos, execs)
    # Topic HHI per wallet
    topic_vol = pos.groupby(["wallet", "topic"], sort=False)["volume_usdc"].sum().unstack(fill_value=0.0)
    topic_tot = topic_vol.sum(axis=1).replace(0, np.nan)
    topic_shares = topic_vol.div(topic_tot, axis=0)
    w_act["topic_hhi"] = (topic_shares ** 2).sum(axis=1)
    w_act["max_topic_share"] = topic_shares.max(axis=1)

    p3 = pos[pos["complete"].astype(bool) & pos["gross_capital"].gt(0)].copy()
    w_pos_stats = p3.groupby("wallet", sort=False).agg(
        median_entry_price=("entry_price", "median"),
        median_gross_capital=("gross_capital", "median"),
        mean_gross_roi=("gross_roi", "mean"),
        median_gross_roi=("gross_roi", "median"),
    )
    w_act = w_act.join(w_pos_stats, how="left")
    w_act["group"] = np.where(w_act.index.isin(retained_wallets), "Retained (ROI_t Stage 1)", "Excluded")

    total_vol = w_act["pos_volume_usdc"].sum()
    total_build = w_act["build_volume_usdc"].sum()
    total_execs = w_act["n_execs"].sum()

    rows = []
    for grp_name, sub in w_act.groupby("group"):
        pos_sub = pos[pos["wallet"].isin(sub.index)]
        p3_sub = p3[p3["wallet"].isin(sub.index)]
        rows.append({
            "sample": sample,
            "group": grp_name,
            "wallets": len(sub),
            "pct_wallets": 100.0 * len(sub) / len(w_act),
            "total_volume_usdc": float(sub["pos_volume_usdc"].sum()),
            "share_total_volume": float(sub["pos_volume_usdc"].sum() / total_vol) if total_vol > 0 else np.nan,
            "total_build_volume_usdc": float(sub["build_volume_usdc"].sum()),
            "share_build_volume": float(sub["build_volume_usdc"].sum() / total_build) if total_build > 0 else np.nan,
            "total_executions": int(sub["n_execs"].sum()),
            "share_executions": float(sub["n_execs"].sum() / total_execs) if total_execs > 0 else np.nan,
            "distinct_markets_touched": int(pos_sub["condition_id"].nunique()),
            "distinct_events_touched": int(pos_sub["event_slug"].nunique()),
            "median_wallet_volume_usdc": float(sub["pos_volume_usdc"].median()),
            "p90_wallet_volume_usdc": float(sub["pos_volume_usdc"].quantile(0.90)),
            "median_wallet_execs": float(sub["n_execs"].median()),
            "median_wallet_markets": float(sub["n_markets"].median()),
            "median_wallet_events": float(sub["n_events"].median()),
            "median_topic_hhi": float(sub["topic_hhi"].median()),
            "median_max_topic_share": float(sub["max_topic_share"].median()),
            "median_entry_price": float(p3_sub["entry_price"].median()) if not p3_sub.empty else np.nan,
            "iqr_entry_price": float(p3_sub["entry_price"].quantile(0.75) - p3_sub["entry_price"].quantile(0.25)) if not p3_sub.empty else np.nan,
            "median_position_capital": float(p3_sub["gross_capital"].median()) if not p3_sub.empty else np.nan,
            "p90_position_capital": float(p3_sub["gross_capital"].quantile(0.90)) if not p3_sub.empty else np.nan,
            "median_wallet_gross_roi": float(sub["median_gross_roi"].median()),
            "p25_wallet_gross_roi": float(sub["median_gross_roi"].quantile(0.25)),
            "p75_wallet_gross_roi": float(sub["median_gross_roi"].quantile(0.75)),
            "mean_wallet_gross_roi_clipped_1_99": float(
                sub["mean_gross_roi"].clip(
                    sub["mean_gross_roi"].quantile(0.01),
                    sub["mean_gross_roi"].quantile(0.99),
                ).mean()
            ),
        })
    return rows


def main() -> None:
    waterfall_rows = []
    chronology_rows = []
    alt_design_rows = []
    comp_rows = []

    for sample, dir_name, mkt_file, split, roll_file in SAMPLES:
        print(f"Processing {sample}...")
        markets, pos, execs = load_sample_data(dir_name, mkt_file)
        wf, w_final, _, p3_train_dedup, p3_eval_w6, p3_eval_pit, cutoff = compute_waterfall(
            sample, markets, pos, execs, split
        )
        waterfall_rows.extend(wf)
        chronology_rows.append(
            compute_chronology_diagnostics(
                sample, markets, pos, cutoff, p3_train_dedup, p3_eval_w6, p3_eval_pit
            )
        )
        alt_design_rows.extend(
            compute_alternative_designs(sample, markets, pos, execs, split, roll_file)
        )
        comp_rows.extend(
            compute_retained_excluded_comparison(sample, pos, execs, w_final)
        )

    pd.DataFrame(waterfall_rows).to_csv(OUT_DIR / "table_stage1_eligibility_waterfall.csv", index=False)
    pd.DataFrame(chronology_rows).to_csv(OUT_DIR / "table_stage1_chronology_exclusions.csv", index=False)
    pd.DataFrame(alt_design_rows).to_csv(OUT_DIR / "table_alternative_design_coverage.csv", index=False)
    pd.DataFrame(comp_rows).to_csv(OUT_DIR / "table_retained_excluded_wallet_comparison.csv", index=False)
    print("Done! Saved 4 Stage 1 attrition tables to", OUT_DIR)


if __name__ == "__main__":
    main()
