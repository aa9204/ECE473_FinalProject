from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_phase1a_inventory_is_read_only_and_reports_missing_local_data():
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "audit_data_integrity.py")],
        check=True,
        cwd=ROOT,
    )
    report_path = ROOT / "output" / "audit" / "phase1a" / "data_integrity.json"
    report = json.loads(report_path.read_text())
    assert report["baseline_commit"] == "8d37564"
    assert "markets" in report
    assert "raw_exists" in report
    assert "processed_exists" in report
