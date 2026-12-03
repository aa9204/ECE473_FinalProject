"""Phase 1D real-data diagnostics: no confirmatory hypothesis is estimated."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from markout_inference import add_markouts_versioned


SAMPLES = {
    "US": ("data/interim/markets.csv", "data/processed/corrected/phase1b.v1/us"),
    "Non-US": ("data/interim/markets_nonus.csv", "data/processed/corrected/phase1b.v1/nonus"),
    "GE": ("data/interim/markets_ge.csv", "data/processed/corrected/phase1b.v1/ge"),
}
PRIMARY_TOLERANCE = {1: 15 * 60, 24: 2 * 3600}
ALTERNATIVE_TOLERANCE = {1: 30 * 60, 24: 4 * 3600}


def summarize_distances(d: pd.DataFrame, horizon: int) -> dict:
    age = d[f"markout_{horizon}h_timestamp_distance_seconds"].dropna()
    return {
        "matched": int(d[f"markout_{horizon}h"].notna().sum()),
        "missing": int(d[f"markout_{horizon}h"].isna().sum()),
        "coverage": float(d[f"markout_{horizon}h"].notna().mean()),
        "age_p50_seconds": float(age.quantile(.50)) if len(age) else np.nan,
        "age_p95_seconds": float(age.quantile(.95)) if len(age) else np.nan,
        "age_max_seconds": float(age.max()) if len(age) else np.nan,
    }


def main() -> None:
    outdir = ROOT / "output" / "phase1d"
    outdir.mkdir(parents=True, exist_ok=True)
    rows = []
    sample_rows = []

    for sample, (market_path, data_path) in SAMPLES.items():
        markets = pd.read_csv(ROOT / market_path)
        ex = pd.read_csv(ROOT / data_path / "executions.csv.gz")
        ex = ex[ex["role"].eq("taker")].copy()
        keep = ["condition_id", "closed_ts", "resolution_ts", "winning_index"]
        if "event_slug" in markets:
            keep.append("event_slug")
        mk = markets[[c for c in keep if c in markets]].copy()
        ex = ex.merge(mk, on="condition_id", how="inner")
        ex["outcome0"] = (ex["winning_index"] == 0).astype(int)

        # Transaction prices are the only available price source in these tables.
        # They are not midpoint quotes or executable offer observations.
        ref = ex.rename(columns={"timestamp": "t", "p0": "p"})[
            ["condition_id", "t", "p"]
        ].copy()
        for tolerance_name, tolerance in (
            ("primary", PRIMARY_TOLERANCE),
            ("alternative", ALTERNATIVE_TOLERANCE),
        ):
            tr = add_markouts_versioned(
                ex,
                ref,
                [1, 24],
                tolerance,
                transaction_price_source=True,
            )
            for horizon in (1, 24):
                s = summarize_distances(tr, horizon)
                events = tr[["condition_id", "event_slug"]].drop_duplicates() if "event_slug" in tr else tr[["condition_id"]]
                event_count = int(events["event_slug"].nunique()) if "event_slug" in events else int(events["condition_id"].nunique())
                wallet_count = int(tr["wallet"].nunique())
                repeated = int((tr.groupby("wallet").size() > 1).sum())
                rows.append({
                    "sample": sample,
                    "tolerance": tolerance_name,
                    "horizon_h": horizon,
                    "trade_rows": len(tr),
                    "markets": int(tr["condition_id"].nunique()),
                    "independent_event_clusters": event_count,
                    "wallets": wallet_count,
                    "wallets_with_repeated_observations": repeated,
                    **s,
                })
            sample_rows.append({
                "sample": sample,
                "tolerance": tolerance_name,
                "rows": len(tr),
            })

    table = pd.DataFrame(rows)
    table.to_csv(outdir / "phase1d_markout_diagnostics.csv", index=False)

    lines = [
        "# Phase 1D real-data markout diagnostics",
        "",
        "**Diagnostic only.** No confirmatory hypothesis was re-estimated.",
        "",
        "The available execution tables contain transaction `p0` prices, not retained",
        "public price-history midpoints or order-book quotes. Forward markouts here",
        "therefore use the latest transaction in each market no earlier than the target",
        "timestamp and are explicitly labeled transaction-price markouts.",
        "",
        "| sample | tolerance | horizon | trade rows | markets | events | matched | missing | coverage |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['sample']} | {r['tolerance']} | {r['horizon_h']}h | "
            f"{r['trade_rows']:,} | {r['markets']:,} | "
            f"{r['independent_event_clusters']:,} | {r['matched']:,} | "
            f"{r['missing']:,} | {r['coverage']:.3f} |"
        )
    (outdir / "phase1d_markout_diagnostics.md").write_text("\n".join(lines) + "\n")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
