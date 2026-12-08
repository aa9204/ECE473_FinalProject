"""Build and cache point-in-time evidence tables for the report extensions.

For each sample (US, Non-US), from the corrected phase1b.v1 tables:

* ``priced``  : exposure-increasing executions before resolution with Stage 2 24h markouts
                (stage2_prices.attach_stage2_prices with Phase 1D primary tolerances, own trades
                excluded) — computed in parallel by market (each market's prices are independent).
* ``econ``    : eligible positions (adversarial_preflight.prepare_eligible_positions).
* ``execs``   : all executions (wallet, condition_id, timestamp, side, usdc, role, p0) for
                first-trade dates, BUY capital, and linkage features.

Caches to output/report_extensions/cache/<sample>_{priced,econ,execs}.csv.gz (gitignored).
Usage: python src/ext_evidence.py [US|Non-US ...]
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adversarial_preflight import prepare_eligible_positions  # noqa: E402
from stage2_prices import (  # noqa: E402
    PRIMARY_FORWARD_TOLERANCES_SEC, PRIMARY_PRE_TOLERANCE_SEC, attach_stage2_prices, build_market_price_series,
)
from stage2_skill import filter_exposure_increasing  # noqa: E402

CACHE = ROOT / "output" / "report_extensions" / "cache"
SAMPLES = {"US": ("us", "markets.csv"), "Non-US": ("nonus", "markets_nonus.csv"), "Pre": ("pre", "markets_pre.csv")}
PRICED_COLS = ["wallet", "condition_id", "timestamp", "dir0", "p0", "usdc", "role", "p_pre",
               "p_fwd_24h", "p_fwd_24h_actual_ts", "A_24h", "exec_markout_24h", "resolution_ts", "start_ts", "event_slug"]


def load_markets(mkt_file: str) -> pd.DataFrame:
    m = pd.read_csv(ROOT / "data" / "interim" / mkt_file, dtype={"condition_id": str, "token_0": str, "token_1": str})
    m["event_slug"] = m["event_slug"].fillna(m["condition_id"]).astype(str)
    m["resolution_ts"] = pd.to_numeric(m["resolution_ts"], errors="coerce")
    return m


def _price_chunk(args):
    exp_inc, ref_df, wallet_txs = args
    return attach_stage2_prices(exp_inc, ref_df, wallet_txs, pre_tolerance_sec=PRIMARY_PRE_TOLERANCE_SEC,
                                forward_tolerances_sec=PRIMARY_FORWARD_TOLERANCES_SEC, lookback_hours=(1,),
                                exclude_own_tx=True)


def build(sample: str, workers: int = 8) -> None:
    dir_name, mkt_file = SAMPLES[sample]
    CACHE.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    markets = load_markets(mkt_file)
    corrected = ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / dir_name
    execs = pd.read_csv(corrected / "executions.csv.gz", dtype={"token_id": str, "condition_id": str, "wallet": str})
    pos = pd.read_csv(corrected / "positions.csv.gz", dtype={"condition_id": str, "wallet": str})
    execs["wallet"] = execs["wallet"].str.lower()
    pos["wallet"] = pos["wallet"].str.lower()

    econ = prepare_eligible_positions(pos, markets)
    econ.to_csv(CACHE / f"{sample}_econ.csv.gz", index=False)
    keep = [c for c in ["wallet", "condition_id", "timestamp", "side", "usdc", "role", "p0", "dir0", "build_quantity"] if c in execs]
    execs[keep].to_csv(CACHE / f"{sample}_execs.csv.gz", index=False)

    ref_df, wallet_txs = build_market_price_series(execs)
    exp_inc = filter_exposure_increasing(execs)
    exp_inc = exp_inc.merge(markets[["condition_id", "resolution_ts", "event_slug", "start_ts"]].drop_duplicates("condition_id"),
                            on="condition_id", how="inner")
    exp_inc = exp_inc[pd.to_numeric(exp_inc["timestamp"], errors="coerce") < exp_inc["resolution_ts"]].copy()

    cids = exp_inc["condition_id"].astype(str).unique()
    chunks = np.array_split(cids, workers * 4)
    jobs = []
    for ch in chunks:
        s = set(ch)
        jobs.append((exp_inc[exp_inc["condition_id"].astype(str).isin(s)],
                     ref_df[ref_df["condition_id"].astype(str).isin(s)],
                     {k: v for k, v in wallet_txs.items() if k[0] in s}))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        parts = list(ex.map(_price_chunk, jobs))
    priced = pd.concat(parts, ignore_index=True)
    priced["wallet"] = priced["wallet"].astype(str).str.lower()
    priced[[c for c in PRICED_COLS if c in priced]].to_csv(CACHE / f"{sample}_priced.csv.gz", index=False)
    print(f"{sample}: execs={len(execs):,} econ={len(econ):,} exp_inc={len(exp_inc):,} "
          f"A_24h available={priced['A_24h'].notna().sum():,} ({priced['A_24h'].notna().mean():.3f}) "
          f"wall={time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    for s in (sys.argv[1:] or ["Non-US", "US"]):
        build(s)
