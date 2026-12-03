from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

MARKET_SCHEMAS = {
    "markets.csv": ["condition_id", "start_ts", "end_ts", "closed_ts", "resolution_ts", "winning_index"],
    "markets_nonus.csv": ["condition_id", "start_ts", "end_ts", "closed_ts", "resolution_ts", "winning_index"],
    "markets_ge.csv": ["condition_id", "start_ts", "end_ts", "closed_ts", "resolution_ts", "winning_index"],
    "markets_pre.csv": ["condition_id", "start_ts", "end_ts", "closed_ts", "resolution_ts", "winning_index"],
}


def timestamp_units(values: pd.Series) -> str:
    x = pd.to_numeric(values, errors="coerce").dropna()
    if x.empty:
        return "missing"
    median = float(x.median())
    if median > 10**12:
        return "milliseconds"
    if median > 10**9:
        return "seconds"
    return "other"


def inspect_markets(path: Path) -> dict:
    if not path.exists():
        return {"exists": False, "rows": 0}
    df = pd.read_csv(path)
    cids = df["condition_id"].astype(str) if "condition_id" in df else pd.Series(dtype=str)
    result = {
        "exists": True,
        "rows": int(len(df)),
        "columns": list(df.columns),
        "unique_condition_ids": int(cids.nunique()),
        "duplicate_condition_ids": int(cids.duplicated().sum()),
    }
    for col in ("start_ts", "end_ts", "closed_ts", "resolution_ts"):
        if col in df:
            result[f"{col}_unit"] = timestamp_units(df[col])
            result[f"{col}_missing"] = int(df[col].isna().sum())
    if "winning_index" in df:
        result["winning_index_values"] = sorted(str(x) for x in df["winning_index"].dropna().unique())
        result["winning_index_missing"] = int(df["winning_index"].isna().sum())
    return result


def main() -> None:
    interim = ROOT / "data" / "interim"
    raw = ROOT / "data" / "raw"
    processed = ROOT / "data" / "processed"
    report = {
        "baseline_commit": "8d37564",
        "raw_exists": raw.exists(),
        "raw_file_count": sum(1 for p in raw.rglob("*") if p.is_file()) if raw.exists() else 0,
        "processed_exists": processed.exists(),
        "processed_file_count": sum(1 for p in processed.rglob("*") if p.is_file()) if processed.exists() else 0,
        "markets": {},
        "schema_requirements": MARKET_SCHEMAS,
    }
    for name in MARKET_SCHEMAS:
        report["markets"][name] = inspect_markets(interim / name)

    audit_dir = ROOT / "output" / "audit" / "phase1a"
    audit_dir.mkdir(parents=True, exist_ok=True)
    (audit_dir / "data_integrity.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")

    lines = [
        "# Phase 1A data-integrity inventory",
        "",
        f"- Baseline commit: `{report['baseline_commit']}`",
        f"- Raw directory present: `{report['raw_exists']}` ({report['raw_file_count']} files)",
        f"- Processed directory present: `{report['processed_exists']}` ({report['processed_file_count']} files)",
        "",
        "No live collection or rebuild was run. This report is read-only with respect to empirical data.",
        "",
        "| Table | Rows | Unique IDs | Duplicate IDs | Timestamp units |",
        "|---|---:|---:|---:|---|",
    ]
    for name, info in report["markets"].items():
        if not info["exists"]:
            units = "file absent"
        else:
            units = ", ".join(
                f"{col}: {info.get(col + '_unit', 'n/a')}"
                for col in ("start_ts", "end_ts", "closed_ts", "resolution_ts")
                if col + "_unit" in info
            )
            lines.append(f"| `{name}` | {info['rows']} | {info['unique_condition_ids']} | {info['duplicate_condition_ids']} | {units} |")
            continue
        lines.append(f"| `{name}` | 0 | 0 | 0 | {units} |")
    (audit_dir / "data_integrity.md").write_text("\n".join(lines) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
