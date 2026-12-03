"""Rebuild fills, executions, and wallet-market positions from saved market lists.

The collector reads only data/interim/markets*.csv. Data API v2 pages are
cached independently, so an interrupted request resumes at its last saved
cursor. Run --smoke first to pull and build the first two Non-US markets in an
isolated output directory; run without arguments to rebuild all three samples.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from common import DATA, get_json, load_config
from s05_build_fills import build_market
from s06_build_positions import build_executions, position_stats
from position_accounting import (
    SCHEMA_VERSION,
    require_raw_trade_cache,
    write_phase1b_sample,
)

FILL_COLUMNS = [
    "condition_id", "tx_hash", "timestamp", "wallet", "role", "token_id", "outcome_index",
    "side", "price", "size", "usdc", "dir0", "p0", "token_won", "outcome0", "self_trade",
]
POSITION_COLUMNS = [
    "wallet", "condition_id", "direction", "peak_shares", "entry_ts", "exit_ts", "closed_out",
    "holding_hours", "pnl", "capital", "volume_usdc", "taker_share", "n_fills", "n_exec",
    "n_build_exec", "build_hhi", "max_exec_share", "median_gap_min", "build_span_hours",
    "incomplete", "start_ts", "resolution_ts", "winning_index", "outcome0", "correct",
    "entry_life", "roi", "price_paid", "entry_price", "complete", "usdc_spent", "cost",
]


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        json.dump(payload, f)
        f.flush()
        os.fsync(f.fileno())
        tmp = Path(f.name)
    os.replace(tmp, path)


def atomic_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
        f.flush()
        os.fsync(f.fileno())
        tmp = Path(f.name)
    os.replace(tmp, path)


def page_key(cursor: str | None) -> str:
    return hashlib.sha256((cursor or "__first_page__").encode()).hexdigest()[:20]


def pull_endpoint(condition_id: str, taker_only: bool, raw_dir: Path, sleep: float) -> int:
    """Fetch one role's pages, retaining each page and its cursor checkpoint."""
    role = "taker" if taker_only else "all"
    stem = raw_dir / f"{condition_id}__{role}"
    final_path = stem.with_suffix(".jsonl")
    complete_path = stem.with_suffix(".complete.json")

    if complete_path.exists():
        if not final_path.exists():
            raise RuntimeError(f"Trade cache is marked complete but its file is missing: {final_path}")
        return int(json.loads(complete_path.read_text())["rows"])
    if final_path.exists():
        raise RuntimeError(f"Refusing to overwrite uncheckpointed trade cache: {final_path}")

    cache_dir = raw_dir / ".pages" / condition_id / role
    cache_dir.mkdir(parents=True, exist_ok=True)
    cursor: str | None = None
    page_paths: list[Path] = []
    total = 0

    while True:
        key = page_key(cursor)
        page_path = cache_dir / f"{key}.jsonl"
        meta_path = cache_dir / f"{key}.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text())
            if meta.get("request_cursor") != cursor:
                raise RuntimeError(f"Cursor checkpoint mismatch for {condition_id} ({role})")
            next_cursor = meta.get("next_cursor")
            page_rows = int(meta["rows"])
            if not page_path.exists():
                raise RuntimeError(f"Missing cached page {page_path}")
        else:
            params = {
                "condition": condition_id,
                "taker_only": str(taker_only).lower(),
                "filter_amount": 0,
                "limit": 1000,
            }
            if cursor:
                params = {
                    "condition": condition_id,
                    "taker_only": str(taker_only).lower(),
                    "filter_amount": 0,
                    "cursor": cursor,
                }
            endpoint = f"{DATA}/v2/trades"
            if "/v2/" not in endpoint:
                raise RuntimeError(f"Trade collector must use a v2 endpoint, got {endpoint}")
            response = get_json(endpoint, params, sleep=sleep)
            if isinstance(response, list):
                rows, next_cursor = response, None
            else:
                rows = response.get("data", [])
                next_cursor = (response.get("pagination") or {}).get("next_cursor")
            atomic_jsonl(page_path, rows)
            page_rows = len(rows)
            atomic_json(meta_path, {
                "request_cursor": cursor,
                "next_cursor": next_cursor,
                "rows": page_rows,
            })

        page_paths.append(page_path)
        total += page_rows
        if not next_cursor or page_rows == 0:
            break
        cursor = next_cursor

    final_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=final_path.parent, delete=False) as f:
        for page_path in page_paths:
            with page_path.open("rb") as page:
                while chunk := page.read(1024 * 1024):
                    f.write(chunk)
        f.flush()
        os.fsync(f.fileno())
        tmp = Path(f.name)
    os.replace(tmp, final_path)
    atomic_json(complete_path, {"rows": total})
    return total


def ensure_market_cache(market, raw_dir: Path, sleep: float) -> None:
    cid = str(market.condition_id)
    done = raw_dir / f"{cid}.done"
    taker_path = raw_dir / f"{cid}__taker.jsonl"
    all_path = raw_dir / f"{cid}__all.jsonl"
    if done.exists():
        if not taker_path.exists() or not all_path.exists():
            raise RuntimeError(f"Market {cid} is marked complete but its raw trade files are missing")
        return

    nt = pull_endpoint(cid, True, raw_dir, sleep)
    na = pull_endpoint(cid, False, raw_dir, sleep)
    done.touch()
    print(f"  {cid[:12]} taker={nt:,} all={na:,}", flush=True)


def entry_prices(executions: pd.DataFrame, positions: pd.DataFrame) -> pd.DataFrame:
    """Return the size-weighted price paid for the side built by each position."""
    if executions.empty or positions.empty:
        return pd.DataFrame(columns=["wallet", "condition_id", "price_paid"])
    buys = executions.merge(positions[["wallet", "condition_id", "direction"]],
                            on=["wallet", "condition_id"], how="inner")
    buys = buys[np.sign(buys["signed0"]) == buys["direction"]].copy()
    buys["cost"] = np.where(buys["direction"] == 1, buys["p0"], 1 - buys["p0"]) * buys["size"]
    grouped = buys.groupby(["wallet", "condition_id"])[["cost", "size"]].sum()
    return (grouped["cost"] / grouped["size"]).rename("price_paid").reset_index()


def add_position_compatibility_columns(positions: pd.DataFrame, executions: pd.DataFrame) -> pd.DataFrame:
    positions = positions.copy()
    if positions.empty:
        for col in ["price_paid", "entry_price"]:
            positions[col] = pd.Series(dtype=float)
        positions["complete"] = pd.Series(dtype=bool)
        positions["usdc_spent"] = pd.Series(dtype=float)
        positions["cost"] = pd.Series(dtype=float)
        return positions
    positions = positions.merge(entry_prices(executions, positions), on=["wallet", "condition_id"], how="left")
    positions["entry_price"] = positions["price_paid"]
    positions["complete"] = positions["incomplete"].eq(0)
    positions["usdc_spent"] = positions["capital"]
    positions["cost"] = positions["capital"]
    return positions


def build_sample(
    markets: pd.DataFrame,
    raw_dir: Path,
    processed_dir: Path,
    label: str,
    accounting_schema: str = "legacy",
) -> None:
    if accounting_schema == SCHEMA_VERSION:
        require_raw_trade_cache(markets, raw_dir)
    elif accounting_schema != "legacy":
        raise ValueError(f"unsupported accounting schema: {accounting_schema}")
    log = {key: 0 for key in [
        "taker_rows", "all_rows", "maker_rows", "rows_unknown_token",
        "rows_bad_price_or_size", "markets_without_trades",
    ]}
    built = [build_market(m, raw_dir, log) for m in markets.itertuples()]
    frames = [fills for fills in built if fills is not None]
    fills = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=FILL_COLUMNS)
    if not fills.empty:
        fills = fills.sort_values(["condition_id", "timestamp", "tx_hash", "role"]).reset_index(drop=True)
        fills = fills[FILL_COLUMNS]
    if accounting_schema == SCHEMA_VERSION:
        sample = {"US": "us", "Non-US": "nonus", "GE": "ge", "Pre": "pre"}.get(label)
        if sample is None:
            raise ValueError(f"unsupported Phase 1B sample label: {label}")
        processed_root = processed_dir if label == "US" else processed_dir.parent
        tables, corrected_dir = write_phase1b_sample(
            markets, fills, processed_root, sample
        )
        print(
            f"{SCHEMA_VERSION} {label}: {len(markets)} markets; "
            f"{len(fills):,} fills; {len(tables['executions']):,} executions; "
            f"{len(tables['positions']):,} positions; output={corrected_dir}",
            flush=True,
        )
        return
    clean = fills[fills["self_trade"] == 0].copy()
    executions = build_executions(clean) if not clean.empty else pd.DataFrame(columns=[
        "condition_id", "wallet", "tx_hash", "token_id", "outcome_index", "side", "role",
        "timestamp", "size", "usdc", "dir0", "n_fills", "price", "p0", "signed0",
    ])

    market_index = markets.set_index("condition_id")
    rows = []
    for (cid, wallet), group in executions.groupby(["condition_id", "wallet"], sort=False):
        market = market_index.loc[cid]
        result = position_stats(group, market["resolution_ts"], int(market["winning_index"]))
        result.update(condition_id=cid, wallet=wallet)
        rows.append(result)
    positions = pd.DataFrame(rows, columns=[
        "wallet", "condition_id", "direction", "peak_shares", "entry_ts", "exit_ts", "closed_out",
        "holding_hours", "pnl", "capital", "volume_usdc", "taker_share", "n_fills", "n_exec",
        "n_build_exec", "build_hhi", "max_exec_share", "median_gap_min", "build_span_hours", "incomplete",
    ])
    if not positions.empty:
        positions = positions.merge(
            markets[["condition_id", "start_ts", "resolution_ts", "winning_index"]],
            on="condition_id",
        )
        positions["outcome0"] = positions["winning_index"].eq(0).astype(int)
        positions["correct"] = ((positions["direction"] == 1) == (positions["outcome0"] == 1)).astype(int)
        positions["entry_life"] = (
            (positions["entry_ts"] - positions["start_ts"])
            / (positions["resolution_ts"] - positions["start_ts"])
        )
        positions["roi"] = positions["pnl"] / positions["capital"].where(positions["capital"] > 0)
    positions = add_position_compatibility_columns(positions, executions)
    for column in POSITION_COLUMNS:
        if column not in positions:
            positions[column] = pd.Series(dtype=float)
    positions = positions[POSITION_COLUMNS]

    processed_dir.mkdir(parents=True, exist_ok=True)
    for name, table in [
        ("fills.csv.gz", fills),
        ("executions.csv.gz", executions),
        ("positions.csv.gz", positions),
    ]:
        target = processed_dir / name
        with tempfile.NamedTemporaryFile(
            "wb", suffix=".csv.gz", dir=processed_dir, delete=False
        ) as f:
            tmp = Path(f.name)
        try:
            table.to_csv(tmp, index=False, compression="gzip")
            os.replace(tmp, target)
        finally:
            if tmp.exists():
                tmp.unlink()

    print(
        f"{label}: {len(markets)} markets; {len(fills):,} fills; "
        f"{len(executions):,} executions; {len(positions):,} positions; "
        f"{log['markets_without_trades']} markets without trades",
        flush=True,
    )


def load_market_lists(interim: Path) -> dict[str, pd.DataFrame]:
    result = {}
    for label, filename in [
        ("US", "markets.csv"),
        ("Non-US", "markets_nonus.csv"),
        ("GE", "markets_ge.csv"),
        ("Pre", "markets_pre.csv"),
    ]:
        markets = pd.read_csv(interim / filename, dtype={"token_0": str, "token_1": str})
        required = {"condition_id", "token_0", "token_1", "winning_index", "start_ts", "resolution_ts"}
        missing = required.difference(markets.columns)
        if missing:
            raise ValueError(f"{filename} lacks required columns: {sorted(missing)}")
        if markets["condition_id"].isna().any() or markets["condition_id"].duplicated().any():
            raise ValueError(f"{filename} has missing or duplicate condition_id values")
        if markets[["token_0", "token_1"]].isna().any().any():
            raise ValueError(f"{filename} has missing token ids")
        result[label] = markets
    return result


def smoke(cfg, markets: dict[str, pd.DataFrame]) -> None:
    """Live-pull and build exactly the first two saved Non-US markets."""
    target = markets["Non-US"].head(2).copy()
    raw_dir = cfg["paths"]["raw"] / "rebuild_smoke" / "trades"
    out_dir = cfg["paths"]["processed"] / "rebuild_smoke" / "nonus"
    for market in target.itertuples():
        ensure_market_cache(market, raw_dir, cfg["collection"]["sleep"])
    build_sample(target, raw_dir, out_dir, "Non-US smoke")

    fills = pd.read_csv(out_dir / "fills.csv.gz", dtype={"token_id": str})
    executions = pd.read_csv(out_dir / "executions.csv.gz", dtype={"token_id": str})
    positions = pd.read_csv(out_dir / "positions.csv.gz")
    expected_position_columns = {
        "wallet", "condition_id", "incomplete", "complete", "pnl", "roi", "capital",
        "usdc_spent", "cost", "taker_share", "entry_ts", "exit_ts", "entry_price",
        "resolution_ts", "entry_life", "correct",
    }
    missing = expected_position_columns.difference(positions.columns)
    if missing:
        raise RuntimeError(f"Smoke positions lack consumer columns: {sorted(missing)}")
    if len(positions) and not positions["complete"].eq(positions["incomplete"].eq(0)).all():
        raise RuntimeError("Smoke complete flag does not match incomplete == 0")
    if len(fills) and not fills["condition_id"].isin(target["condition_id"]).all():
        raise RuntimeError("Smoke fills include markets outside the two-market sample")
    if len(executions) and not executions["condition_id"].isin(target["condition_id"]).all():
        raise RuntimeError("Smoke executions include markets outside the two-market sample")

    print(
        "Smoke consumer columns verified for s07 skill_table, s17_nonus.build_fills_positions, "
        "and s28_permutation (incomplete/capital/pnl/roi plus fills/executions).",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--phase1b",
        action="store_true",
        help="rebuild corrected outputs from existing raw cache only; never collect or overwrite legacy tables",
    )
    modes.add_argument(
        "--smoke", action="store_true",
        help="live-pull and build the first two saved Non-US markets only",
    )
    args = parser.parse_args()
    cfg = load_config()
    markets = load_market_lists(cfg["paths"]["interim"])

    if args.smoke:
        smoke(cfg, markets)
        return

    raw_dir = cfg["paths"]["raw"] / "trades"
    if args.phase1b:
        for table in markets.values():
            require_raw_trade_cache(table, raw_dir)
        for label, table in markets.items():
            processed = cfg["paths"]["processed"]
            if label == "Non-US":
                processed = processed / "nonus"
            elif label == "GE":
                processed = processed / "ge"
            elif label == "Pre":
                processed = processed / "pre"
            build_sample(
                table, raw_dir, processed, label, accounting_schema=SCHEMA_VERSION
            )
        return

    total = sum(len(table) for table in markets.values())
    print(
        f"Rebuilding {total} saved markets only "
        f"(US={len(markets['US'])}, Non-US={len(markets['Non-US'])}, GE={len(markets['GE'])}); "
        "no market-discovery scan.",
        flush=True,
    )
    for label, table in markets.items():
        for market in table.itertuples():
            ensure_market_cache(market, raw_dir, cfg["collection"]["sleep"])

    for label, table in markets.items():
        processed = cfg["paths"]["processed"]
        if label == "Non-US":
            processed = processed / "nonus"
        elif label == "GE":
            processed = processed / "ge"
        elif label == "Pre":
            processed = processed / "pre"
        build_sample(table, raw_dir, processed, label)


if __name__ == "__main__":
    main()
