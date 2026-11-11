"""Simulated NON-US markets for testing Extension A (s17) offline.

Same mechanics and wallet addresses as simulate.py / simulate_pre.py, spread
over ~7 months so s17 can estimate skill on the earliest 40% and test on the
rest. Writes data/interim/markets_nonus.csv, data/interim/funnel_nonus.csv,
data/raw/prices_nonus.csv and trades under $PM_DATA_ROOT (default ./sim).
NOTHING produced from this data is a finding.

Usage:  PM_DATA_ROOT=sim python src/simulate_nonus.py
"""
from __future__ import annotations

import pandas as pd

import simulate_pre
from common import load_config

if __name__ == "__main__":
    simulate_pre.rng = simulate_pre.np.random.default_rng(23)
    simulate_pre.main(out_name="markets_nonus.csv", n_mkt=100, t0=pd.Timestamp("2026-01-10", tz="UTC").timestamp(),
                      span_days=200, cid_offset=2 * 10**6, token_base=3 * 10**20, prices_name="prices_nonus.csv",
                      check_pre=False, slug_prefix="sim-nonus")
    P = load_config()["paths"]
    pd.DataFrame({"outcome": ["KEPT (simulated)"], "markets": [100]}).to_csv(P["interim"] / "funnel_nonus.csv", index=False)
