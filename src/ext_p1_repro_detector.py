"""Phase 1 reproduction of the presentation detector tables (Task 1-3) into a separate directory.

Runs adversarial_detector_tradeoff.run_tradeoff_analysis(out_dir=output/report_extensions/repro/detector_tradeoff)
on the rebuilt phase1b.v1 tables and compares every numeric cell with the committed tables.
Committed outputs are never touched. Writes table_repro_detector_comparison.csv.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from adversarial_detector_tradeoff import run_tradeoff_analysis  # noqa: E402

NEW = ROOT / "output" / "report_extensions" / "repro" / "detector_tradeoff"
OLD = ROOT / "output" / "adversarial" / "detector_tradeoff"

if __name__ == "__main__":
    run_tradeoff_analysis(out_dir=NEW)
    rows = []
    for f in ("table_task1_latency_summary.csv", "table_task2_policy_tradeoff.csv", "table_task3_rotation_summary.csv",
              "table_task1_wallet_latency.csv", "table_task3_rotation_detail.csv"):
        a, b = pd.read_csv(OLD / f), pd.read_csv(NEW / f)
        r = {"table": f, "committed_shape": str(a.shape), "reproduced_shape": str(b.shape)}
        if a.shape == b.shape and list(a.columns) == list(b.columns):
            num = a.select_dtypes("number").columns
            d = (a[num] - b[num]).abs().to_numpy()
            r["max_abs_diff_numeric"] = float(np.nanmax(d)) if d.size else 0.0
            r["nan_pattern_equal"] = bool((a[num].isna() == b[num].isna()).all().all())
            nonnum = [c for c in a.columns if c not in num]
            r["nonnumeric_equal"] = bool(all((a[c].astype(str) == b[c].astype(str)).all() for c in nonnum))
        rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(NEW.parent / "table_repro_detector_comparison.csv", index=False)
    print(out.to_string(index=False))
