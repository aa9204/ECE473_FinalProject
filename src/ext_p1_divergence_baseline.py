"""Phase 1 verification: is the 54.9% directional/economic divergence unusual vs. baseline?

The presentation figure (output/stage3_preflight/table_economic_directional_relationship.csv,
row ``divergence_pos_D_neg_ROI``) is produced by s38. It is the share of wallets whose
*evaluation-period* mean 24h directional markout (D, >= 3 evaluation markets) is > 0 and whose
*evaluation-period* mean unclipped gross ROI is < 0. Both quantities are measured in the same
(evaluation) period, so it is a contemporaneous divergence, not a prediction.

This script rebuilds exactly the same wallet-level quantities with the s38 pipeline and adds
the missing baselines:

  * negative-ROI share among ALL comparable wallets (same eligibility: D score with >= 3 eval
    markets AND >= 1 eval position);
  * negative-ROI share among wallets WITHOUT positive directional performance (D <= 0);
  * difference (positive-D minus non-positive-D) and ratio;
  * robustness: clipped [-1, 5] mean ROI and capital-weighted (pooled) ROI.

Uncertainty: wallet bootstrap and event-block bootstrap (events resampled with replacement;
wallet D and ROI means recomputed from resampled market rows), 1,000 draws each, seed 20261208.

Writes output/report_extensions/phase1/table_divergence_baseline.csv.
Exploratory/descriptive; no hypothesis test is preregistered for this verification.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s34_phase1e_estimator_robustness import fixed_split  # noqa: E402
from s38_preflight_descriptive import SAMPLES  # noqa: E402
from stage2_prices import (  # noqa: E402
    PRIMARY_FORWARD_TOLERANCES_SEC,
    PRIMARY_PRE_TOLERANCE_SEC,
    attach_stage2_prices,
    build_market_price_series,
)
from stage2_skill import aggregate_to_market_level, filter_exposure_increasing  # noqa: E402

OUT = ROOT / "output" / "report_extensions" / "phase1"
SEED = 20261208
N_BOOT = 1000
MIN_EVAL_D_MARKETS = 3  # identical to s38 (_scores(..., eval_ids, 3))


def build_inputs(dir_name: str, mkt_file: str, split_q: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return market-level eval D rows and eval position rows, exactly as s38 defines them.

    D in s38 uses every exposure-increasing execution ("D" = all contexts), so trading-context
    assignment is not needed to reproduce it.
    """
    markets = pd.read_csv(ROOT / "data" / "interim" / mkt_file)
    markets["condition_id"] = markets["condition_id"].astype(str)
    markets["event_slug"] = markets["event_slug"].fillna(markets["condition_id"]).astype(str)
    markets["resolution_ts"] = pd.to_numeric(markets["resolution_ts"], errors="coerce")
    corrected = ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name
    execs = pd.read_csv(corrected / "executions.csv.gz", dtype={"token_id": str})
    pos = pd.read_csv(corrected / "positions.csv.gz")

    label = {"us": "US", "nonus": "Non-US", "ge": "GE"}[dir_name]
    cache = ROOT / "output" / "report_extensions" / "cache" / f"{label}_priced.csv.gz"
    if cache.exists():  # identical computation, cached by ext_evidence.py
        priced = pd.read_csv(cache, dtype={"wallet": str, "condition_id": str})
    else:
        ref_df, wallet_txs = build_market_price_series(execs)
        exp_inc = filter_exposure_increasing(execs)
        exp_inc = exp_inc.merge(
            markets[["condition_id", "resolution_ts", "event_slug", "start_ts"]].drop_duplicates("condition_id"),
            on="condition_id", how="inner",
        )
        exp_inc = exp_inc[pd.to_numeric(exp_inc["timestamp"], errors="coerce") < exp_inc["resolution_ts"]].copy()
        priced = attach_stage2_prices(
            exp_inc, ref_df, wallet_txs,
            pre_tolerance_sec=PRIMARY_PRE_TOLERANCE_SEC,
            forward_tolerances_sec=PRIMARY_FORWARD_TOLERANCES_SEC,
            lookback_hours=(1,), exclude_own_tx=True,
        )
    cutoff = float(markets["resolution_ts"].quantile(split_q))
    eval_ids = set(markets.loc[markets["resolution_ts"] > cutoff, "condition_id"])
    d_mkt = aggregate_to_market_level(priced[priced["condition_id"].isin(eval_ids)], "A_24h", markets)
    _, eval_pos, _ = fixed_split(markets, pos, split_q)
    eval_pos = eval_pos[["wallet", "condition_id", "event_slug", "gross_roi", "gross_pnl", "gross_capital"]].copy()
    eval_pos["wallet"] = eval_pos["wallet"].astype(str).str.lower()
    return d_mkt, eval_pos


def wallet_table(d_mkt: pd.DataFrame, eval_pos: pd.DataFrame,
                 w_d: np.ndarray | None = None, w_p: np.ndarray | None = None) -> pd.DataFrame:
    """Wallet-level eval D mean (>= 3 markets, sd > 0 as in s38) and eval ROI measures.

    Optional integer weights implement bootstrap multiplicities (a duplicated event counts its
    markets again, matching s33.resample_event_rows, where duplicates become distinct markets).
    """
    d = d_mkt[["wallet", "market_mean"]].copy()
    d["w"] = 1.0 if w_d is None else w_d
    d = d[d["w"] > 0]
    d["wx"] = d["w"] * d["market_mean"]
    d["wx2"] = d["w"] * d["market_mean"] ** 2
    g = d.groupby("wallet").agg(n=("w", "sum"), sx=("wx", "sum"), sx2=("wx2", "sum"))
    g["mean_D"] = g["sx"] / g["n"]
    var = (g["sx2"] - g["n"] * g["mean_D"] ** 2) / (g["n"] - 1).where(g["n"] > 1)
    g = g[(g["n"] >= MIN_EVAL_D_MARKETS) & (var.fillna(0) > 1e-24)]

    p = eval_pos.copy()
    p["w"] = 1.0 if w_p is None else w_p
    p = p[p["w"] > 0]
    p["roi_clip"] = p["gross_roi"].clip(-1, 5)
    p["w_roi"] = p["w"] * p["gross_roi"]
    p["w_roi_clip"] = p["w"] * p["roi_clip"]
    p["w_pnl"] = p["w"] * p["gross_pnl"]
    p["w_cap"] = p["w"] * p["gross_capital"]
    r = p.groupby("wallet").agg(nw=("w", "sum"), s_roi=("w_roi", "sum"), s_clip=("w_roi_clip", "sum"),
                                pnl=("w_pnl", "sum"), cap=("w_cap", "sum"))
    r["mean_roi"] = r["s_roi"] / r["nw"]
    r["mean_roi_clip"] = r["s_clip"] / r["nw"]
    r["pooled_roi"] = r["pnl"] / r["cap"].where(r["cap"] > 0)
    both = g[["mean_D"]].join(r[["mean_roi", "mean_roi_clip", "pooled_roi"]], how="inner").dropna(subset=["mean_roi"])
    return both


def shares(both: pd.DataFrame) -> dict:
    pos_d = both["mean_D"] > 0
    out = {"n_all": int(len(both)), "n_pos_D": int(pos_d.sum()), "n_nonpos_D": int((~pos_d).sum())}
    for name, col in [("mean_roi", "mean_roi"), ("mean_roi_clip", "mean_roi_clip"), ("pooled_roi", "pooled_roi")]:
        neg = both[col] < 0
        a, p, q = neg.mean(), neg[pos_d].mean(), neg[~pos_d].mean()
        out[f"neg_share_all__{name}"] = a
        out[f"neg_share_pos_D__{name}"] = p
        out[f"neg_share_nonpos_D__{name}"] = q
        out[f"diff_pos_minus_nonpos__{name}"] = p - q
        out[f"diff_pos_minus_all__{name}"] = p - a
    return out


def bootstrap(d_mkt: pd.DataFrame, eval_pos: pd.DataFrame, kind: str, rng: np.random.Generator) -> pd.DataFrame:
    draws = []
    if kind == "wallet":
        base = wallet_table(d_mkt, eval_pos)
        idx = base.index.to_numpy()
        for _ in range(N_BOOT):
            pick = rng.choice(idx, size=len(idx), replace=True)
            draws.append(shares(base.loc[pick]))
    else:
        events = np.union1d(d_mkt["event_slug"].astype(str).unique(), eval_pos["event_slug"].astype(str).unique())
        ev_d = d_mkt["event_slug"].astype(str).to_numpy()
        ev_p = eval_pos["event_slug"].astype(str).to_numpy()
        pos_d = pd.Index(events)
        for _ in range(N_BOOT):
            counts = pd.Series(rng.multinomial(len(events), np.full(len(events), 1 / len(events))), index=pos_d)
            draws.append(shares(wallet_table(d_mkt, eval_pos, counts.reindex(ev_d).to_numpy(float),
                                             counts.reindex(ev_p).to_numpy(float))))
    return pd.DataFrame(draws)


def main(only: list[str] | None = None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    rows = []
    for sample, dir_name, mkt_file, split_q in SAMPLES:
        if only and sample not in only:
            continue
        if sample == "GE":  # GE corrected tables not rebuilt in this session (not needed; see progress log)
            continue
        print(f"=== {sample}", flush=True)
        d_mkt, eval_pos = build_inputs(dir_name, mkt_file, split_q)
        point = shares(wallet_table(d_mkt, eval_pos))
        boots = {k: bootstrap(d_mkt, eval_pos, k, rng) for k in ("wallet", "event_block")}
        for stat, val in point.items():
            row = {"sample": sample, "statistic": stat, "estimate": val,
                   "n_events": int(pd.concat([d_mkt["event_slug"], eval_pos["event_slug"]]).nunique())}
            for k, b in boots.items():
                if stat in b and not stat.startswith("n_"):
                    row[f"{k}_ci_low"] = float(b[stat].quantile(0.025))
                    row[f"{k}_ci_high"] = float(b[stat].quantile(0.975))
                    row[f"{k}_boot_mean"] = float(b[stat].mean())
            rows.append(row)
        print(pd.DataFrame(rows[-len(point):]).to_string(index=False), flush=True)
    out = OUT / "table_divergence_baseline.csv"
    new = pd.DataFrame(rows)
    if out.exists():
        old = pd.read_csv(out)
        new = pd.concat([old[~old["sample"].isin(new["sample"])], new], ignore_index=True)
    new.to_csv(out, index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
