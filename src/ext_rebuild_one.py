"""Rebuild ONE phase1b.v1 sample from the local raw cache (parallel-friendly wrapper of s30 --phase1b).

Identical logic to ``s30_rebuild_positions.py --phase1b`` restricted to one label, so samples can
be rebuilt in parallel processes. Usage (from src/):  python ext_rebuild_one.py Non-US
"""
from __future__ import annotations

import sys
import time

from common import load_config
from position_accounting import SCHEMA_VERSION, require_raw_trade_cache
from s30_rebuild_positions import build_sample, load_market_lists

if __name__ == "__main__":
    label = sys.argv[1]
    cfg = load_config()
    table = load_market_lists(cfg["paths"]["interim"])[label]
    raw_dir = cfg["paths"]["raw"] / "trades"
    require_raw_trade_cache(table, raw_dir)
    processed = cfg["paths"]["processed"]
    processed = {"Non-US": processed / "nonus", "GE": processed / "ge", "Pre": processed / "pre"}.get(label, processed)
    t0 = time.time()
    build_sample(table, raw_dir, processed, label, accounting_schema=SCHEMA_VERSION)
    print(f"{label} rebuild wall time: {time.time() - t0:.1f}s", flush=True)
