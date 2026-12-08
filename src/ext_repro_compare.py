"""Compare regenerated tracked output tables against the committed (HEAD) versions.

Used for the report-extensions baseline reproduction. For each tracked CSV under the
given output paths that the pipeline rewrote, this script:

1. Loads the committed version (``git show HEAD:<path>``) and the regenerated working copy.
2. Reports shape, column, and per-column numeric agreement (max absolute difference),
   and exact agreement for non-numeric columns.
3. Copies the regenerated file to ``output/report_extensions/repro/<path>``.
4. Restores the committed file (``git checkout HEAD -- <path>``) so that historical
   presentation outputs are never silently overwritten.

Usage:
    python src/ext_repro_compare.py output/phase1e output/stage2/v2 ...
Writes output/report_extensions/repro/repro_comparison.csv (appends per run).
"""
from __future__ import annotations

import io
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPRO = ROOT / "output" / "report_extensions" / "repro"
ATOL = 1e-9


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def changed_tracked_csvs(paths: list[str]) -> list[str]:
    out = _git("status", "--porcelain", "--", *paths)
    files = []
    for line in out.splitlines():
        code, path = line[:2], line[3:]
        if code.strip() == "M" and path.endswith(".csv"):
            files.append(path)
    return files


def unchanged_tracked_csvs(paths: list[str]) -> list[str]:
    tracked = [p for p in _git("ls-files", "--", *paths).splitlines() if p.endswith(".csv")]
    changed = set(changed_tracked_csvs(paths))
    return [p for p in tracked if p not in changed]


def compare_frames(old: pd.DataFrame, new: pd.DataFrame) -> dict:
    res = {
        "old_shape": f"{old.shape[0]}x{old.shape[1]}",
        "new_shape": f"{new.shape[0]}x{new.shape[1]}",
        "same_columns": list(old.columns) == list(new.columns),
    }
    if old.shape != new.shape or not res["same_columns"]:
        res.update(max_abs_diff=np.nan, n_cols_differ=np.nan, worst_column="shape/columns differ")
        return res
    worst, worst_col, n_differ = 0.0, "", 0
    for c in old.columns:
        a, b = old[c], new[c]
        an = pd.to_numeric(a, errors="coerce")
        bn = pd.to_numeric(b, errors="coerce")
        numeric = an.notna().sum() == a.notna().sum() and bn.notna().sum() == b.notna().sum()
        if numeric:
            both_nan = an.isna() & bn.isna()
            d = (an - bn).abs().where(~both_nan, 0.0)
            nan_mismatch = (an.isna() ^ bn.isna()).any()
            m = np.inf if nan_mismatch else float(d.max()) if len(d) else 0.0
        else:
            m = 0.0 if a.astype(str).equals(b.astype(str)) else np.inf
        if m > ATOL:
            n_differ += 1
        if m > worst:
            worst, worst_col = m, c
    res.update(max_abs_diff=worst, n_cols_differ=n_differ, worst_column=worst_col)
    return res


def main(paths: list[str]) -> None:
    REPRO.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in changed_tracked_csvs(paths):
        old = pd.read_csv(io.StringIO(_git("show", f"HEAD:{path}")))
        new = pd.read_csv(ROOT / path)
        r = {"path": path, "status": "regenerated_differs_or_matches", **compare_frames(old, new)}
        r["status"] = "exact_match" if r.get("max_abs_diff") == 0 else (
            "match_within_1e-9" if (r.get("max_abs_diff") or np.inf) <= ATOL else "DIFFERS")
        dest = REPRO / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / path, dest)
        _git("checkout", "HEAD", "--", path)
        rows.append(r)
    for path in unchanged_tracked_csvs(paths):
        rows.append({"path": path, "status": "byte_identical_after_regeneration_or_not_rewritten"})
    df = pd.DataFrame(rows)
    out = REPRO / "repro_comparison.csv"
    if out.exists():
        prev = pd.read_csv(out)
        prev = prev[~prev["path"].isin(df["path"])]
        df = pd.concat([prev, df], ignore_index=True)
    df.sort_values("path").to_csv(out, index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 70, "display.max_rows", 500):
        print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:])
