"""Versioned shared accounting contract for Phase 1B position reconstruction."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

SCHEMA_VERSION = "phase1b.v1"
INVENTORY_TOLERANCE = 1e-6
EXPOSURE_TOLERANCE = 1e-9


def _field(kind: str, unit: str, nullable: bool, meaning: str) -> dict:
    return {"type": kind, "unit": unit, "nullable": nullable, "meaning": meaning}


SCHEMA_DEFINITIONS = {
    "fills": {
        "condition_id": _field("string", "identifier", False, "Market condition identifier."),
        "tx_hash": _field("string", "identifier", False, "On-chain transaction hash."),
        "timestamp": _field("integer", "Unix seconds UTC", False, "Observed fill timestamp."),
        "wallet": _field("string", "address", False, "Proxy wallet address."),
        "role": _field("string", "category", False, "Maker or taker role."),
        "token_id": _field("string", "identifier", False, "Outcome token identifier; preserved as text."),
        "outcome_index": _field("integer", "index", False, "Outcome index for token_id."),
        "side": _field("string", "category", False, "BUY or SELL of token_id."),
        "price": _field("number", "USDC per share", False, "Observed fill price."),
        "size": _field("number", "shares", False, "Fill quantity."),
        "usdc": _field("number", "USDC", False, "Observed gross cash amount."),
        "dir0": _field("integer", "signed outcome-0 shares", False, "Change in outcome-0 directional exposure per share."),
        "p0": _field("number", "probability", False, "Outcome-0 price implied by the traded token."),
        "token_won": _field("integer", "indicator", False, "Whether this token won."),
        "outcome0": _field("integer", "indicator", False, "Whether outcome 0 won."),
        "self_trade": _field("integer", "indicator", False, "Existing fill-level self-trade flag."),
        "fee_usdc": _field("number", "USDC", True, "Explicitly observed fee paid for this fill; missing is not zero."),
        "order_id": _field("string", "identifier", True, "Source order identifier when explicitly available."),
        "schema_version": _field("string", "version", False, "Accounting schema version."),
    },
    "executions": {
        "condition_id": _field("string", "identifier", False, "Market condition identifier."),
        "wallet": _field("string", "address", False, "Proxy wallet address."),
        "tx_hash": _field("string", "identifier", False, "On-chain transaction hash."),
        "token_id": _field("string", "identifier", False, "Outcome token identifier."),
        "outcome_index": _field("integer", "index", False, "Outcome index for token_id."),
        "side": _field("string", "category", False, "BUY or SELL of token_id."),
        "role": _field("string", "category", False, "Maker or taker role."),
        "timestamp": _field("integer", "Unix seconds UTC", False, "Execution timestamp."),
        "size": _field("number", "shares", False, "Shares in this grouped execution."),
        "usdc": _field("number", "USDC", False, "Gross cash amount in this execution."),
        "dir0": _field("integer", "direction", False, "Signed outcome-0 direction."),
        "n_fills": _field("integer", "fills", False, "Number of fills grouped into this execution."),
        "price": _field("number", "USDC per share", False, "USDC-weighted execution price."),
        "p0": _field("number", "probability", False, "Outcome-0 price."),
        "signed0": _field("number", "signed outcome-0 shares", False, "Signed exposure change."),
        "observed_fee_usdc": _field("number", "USDC", True, "Sum of explicitly observed fill fees."),
        "fee_observation_count": _field("integer", "fills", False, "Number of fill rows with an explicitly observed fee."),
        "order_id": _field("string", "identifier", True, "Order identifier only when unambiguous in the execution."),
        "exposure_before": _field("number", "signed outcome-0 shares", False, "Directional exposure immediately before this ordered execution."),
        "exposure_after": _field("number", "signed outcome-0 shares", False, "Directional exposure immediately after this ordered execution."),
        "position_action": _field("string", "category", False, "Opening, increasing, reducing, closing, reversing, or neutral."),
        "closing_quantity": _field("number", "shares", False, "Exposure quantity that closes an existing directional position."),
        "opening_quantity": _field("number", "shares", False, "Exposure quantity that opens a directional position."),
        "build_quantity": _field("number", "shares", False, "Newly opened or increased directional exposure; excludes reductions."),
        "position_episode_id": _field("string", "identifier", True, "Episode associated with the execution; reversal rows identify the newly opened episode."),
        "execution_sequence": _field("integer", "within wallet-market", False, "Deterministic sequence used for tied timestamps."),
        "schema_version": _field("string", "version", False, "Accounting schema version."),
    },
    "positions": {
        "wallet": _field("string", "address", False, "Proxy wallet address."),
        "condition_id": _field("string", "identifier", False, "Market condition identifier."),
        "direction": _field("integer", "sign", False, "Sign of outcome-0 exposure at maximum absolute exposure."),
        "peak_shares": _field("number", "shares", False, "Maximum absolute outcome-0 exposure."),
        "entry_ts": _field("number", "Unix seconds UTC", False, "First observed execution timestamp."),
        "exit_ts": _field("number", "Unix seconds UTC", False, "Last execution if closed; otherwise market resolution timestamp."),
        "closed_out": _field("integer", "indicator", False, "Legacy-compatible near-zero terminal directional exposure flag."),
        "holding_hours": _field("number", "hours", False, "Entry-to-exit duration."),
        "pnl": _field("number", "USDC", False, "Preserved historical gross cash flow plus terminal token payoff."),
        "capital": _field("number", "USDC", False, "Preserved historical gross USDC spent on BUY fills."),
        "volume_usdc": _field("number", "USDC", False, "Gross traded USDC volume."),
        "taker_share": _field("number", "share", True, "Taker volume divided by total volume."),
        "n_fills": _field("integer", "fills", False, "Number of included non-self-trade fills."),
        "n_exec": _field("integer", "executions", False, "Number of included executions."),
        "n_build_exec": _field("integer", "executions", False, "Executions with positive corrected build_quantity."),
        "build_hhi": _field("number", "index", True, "Concentration of corrected build quantities across the wallet-market history."),
        "max_exec_share": _field("number", "share", True, "Largest corrected build quantity divided by total build quantity."),
        "median_gap_min": _field("number", "minutes", True, "Median gap between corrected building executions."),
        "build_span_hours": _field("number", "hours", True, "Time span of corrected building executions."),
        "incomplete": _field("integer", "indicator", False, "Historical alias for negative terminal token inventory."),
        "min_inventory_outcome0": _field("number", "shares", False, "Minimum observed cumulative outcome-0 token inventory."),
        "min_inventory_outcome1": _field("number", "shares", False, "Minimum observed cumulative outcome-1 token inventory."),
        "terminal_inventory_outcome0": _field("number", "shares", False, "Final observed outcome-0 token balance."),
        "terminal_inventory_outcome1": _field("number", "shares", False, "Final observed outcome-1 token balance."),
        "incomplete_terminal": _field("integer", "indicator", False, "Any terminal token balance is negative beyond tolerance."),
        "incomplete_path": _field("integer", "indicator", False, "Any observed token-inventory path is negative beyond tolerance."),
        "accounting_complete": _field("integer", "indicator", False, "Whether complete economic accounting is verified; zero without external activity coverage."),
        "accounting_coverage": _field("string", "category", False, "Observed trade history only; external inventory activity is not verified."),
        "gross_pnl": _field("number", "USDC", False, "Alias for historical gross pnl."),
        "gross_capital": _field("number", "USDC", False, "Alias for historical gross capital."),
        "gross_roi": _field("number", "ratio", True, "Historical gross pnl divided by gross capital."),
        "observed_fee_usdc": _field("number", "USDC", True, "Sum of source-reported fees; unavailable or partial data remain explicit."),
        "fee_coverage": _field("string", "category", False, "Whether observed fill fees are unavailable, partial, or complete."),
        "net_pnl_after_observed_fees": _field("number", "USDC", True, "Gross PnL less fees only when fee coverage is complete; excludes unallocated rewards."),
        "net_roi_after_observed_fees": _field("number", "ratio", True, "Net PnL after fully observed fees divided by historical gross capital."),
        "peak_market_cash_debit": _field("number", "USDC", True, "Maximum cumulative net cash debit within this market, after same-timestamp cash flows are batched; missing for path-incomplete inventory."),
        "peak_cash_coverage": _field("string", "category", False, "Within-market observed-trade cash path only; not portfolio-wide simultaneous capital."),
        "unattributed_rewards_excluded": _field("integer", "indicator", False, "Wallet-level rewards are not allocated to this market."),
        "start_ts": _field("number", "Unix seconds UTC", False, "Market start timestamp."),
        "resolution_ts": _field("number", "Unix seconds UTC", False, "Scheduled/recorded market resolution timestamp from the sample table."),
        "winning_index": _field("integer", "index", False, "Winning outcome index."),
        "outcome0": _field("integer", "indicator", False, "Whether outcome 0 won."),
        "correct": _field("integer", "indicator", False, "Whether peak exposure direction matched the winning outcome."),
        "entry_life": _field("number", "fraction of market life", True, "Entry time relative to start and resolution."),
        "roi": _field("number", "ratio", True, "Preserved historical gross pnl divided by gross capital."),
        "price_paid": _field("number", "USDC per share", True, "Legacy-compatible weighted price for executions in the selected position direction."),
        "entry_price": _field("number", "USDC per share", True, "Compatibility alias for price_paid."),
        "complete": _field("boolean", "indicator", False, "Legacy-compatible alias for nonnegative terminal inventory; not proof of full accounting."),
        "usdc_spent": _field("number", "USDC", False, "Legacy-compatible alias for gross capital."),
        "cost": _field("number", "USDC", False, "Legacy-compatible alias for gross capital."),
        "legacy_n_build_exec": _field("integer", "executions", False, "Historical peak-direction sign-count build metric."),
        "legacy_build_hhi": _field("number", "index", True, "Historical peak-direction concentration metric."),
        "legacy_max_exec_share": _field("number", "share", True, "Historical peak-direction maximum execution share."),
        "legacy_median_gap_min": _field("number", "minutes", True, "Historical peak-direction median build gap."),
        "legacy_build_span_hours": _field("number", "hours", True, "Historical peak-direction build span."),
        "build_quantity": _field("number", "shares", False, "Total corrected opening and increasing exposure quantity."),
        "episode_count": _field("integer", "episodes", False, "Number of nonzero directional exposure episodes."),
        "schema_version": _field("string", "version", False, "Accounting schema version."),
    },
    "position_episodes": {
        "wallet": _field("string", "address", False, "Proxy wallet address."),
        "condition_id": _field("string", "identifier", False, "Market condition identifier."),
        "position_episode_id": _field("string", "identifier", False, "Deterministic wallet-market episode identifier."),
        "direction": _field("integer", "sign", False, "Outcome-0 exposure sign during this episode."),
        "start_ts": _field("number", "Unix seconds UTC", False, "First execution timestamp in the episode."),
        "end_ts": _field("number", "Unix seconds UTC", True, "Execution timestamp that closed or reversed this episode; null if still open."),
        "start_execution_sequence": _field("integer", "within wallet-market", False, "Sequence of opening execution."),
        "end_execution_sequence": _field("integer", "within wallet-market", True, "Sequence that closed or reversed the episode."),
        "terminal_exposure": _field("number", "signed outcome-0 shares", False, "Exposure remaining at observed end of episode."),
        "build_quantity": _field("number", "shares", False, "Total opening/increasing quantity in episode."),
        "n_build_exec": _field("integer", "executions", False, "Number of executions contributing positive build quantity."),
        "build_hhi": _field("number", "index", True, "Herfindahl concentration of build quantities in episode."),
        "max_exec_share": _field("number", "share", True, "Largest build quantity divided by episode build quantity."),
        "median_gap_min": _field("number", "minutes", True, "Median timestamp gap between building executions."),
        "build_span_hours": _field("number", "hours", True, "Time span between first and last building execution."),
        "schema_version": _field("string", "version", False, "Accounting schema version."),
    },
}


_FILL_KEYS = [
    "condition_id", "tx_hash", "timestamp", "wallet", "role", "token_id", "outcome_index",
    "side", "price", "size", "usdc", "dir0", "p0", "token_won", "outcome0", "self_trade",
]
_EXECUTION_KEYS = [
    "condition_id", "wallet", "tx_hash", "token_id", "outcome_index", "side", "role",
]
_MARKET_REQUIRED = {"condition_id", "start_ts", "resolution_ts", "winning_index"}


def _apply_schema(table: pd.DataFrame, name: str) -> pd.DataFrame:
    schema = SCHEMA_DEFINITIONS[name]
    out = table.copy()
    for column in schema:
        if column not in out:
            out[column] = np.nan
    out["schema_version"] = SCHEMA_VERSION
    out = out[list(schema)]
    for column, field in schema.items():
        kind = field["type"]
        if kind == "string":
            out[column] = out[column].astype("string")
        elif kind == "integer":
            values = pd.to_numeric(out[column], errors="raise")
            observed = values.dropna().to_numpy(dtype=float)
            if not np.equal(observed, np.floor(observed)).all():
                raise ValueError(f"{name}.{column} contains non-integer values")
            out[column] = values.astype("Int64" if field["nullable"] else "int64")
        elif kind == "number":
            out[column] = pd.to_numeric(out[column], errors="raise").astype("float64")
        elif kind == "boolean":
            out[column] = out[column].astype("boolean")
        if not field["nullable"] and out[column].isna().any():
            raise ValueError(f"{name}.{column} contains null values but is non-nullable")
    return out


def _group_executions(fills: pd.DataFrame) -> pd.DataFrame:
    """Group non-self-trade fills before directional position classification."""
    missing = set(_FILL_KEYS).difference(fills.columns)
    if missing and not fills.empty:
        raise ValueError(f"fills missing required columns: {sorted(missing)}")
    f = fills.copy()
    for optional in ("fee_usdc", "order_id"):
        if optional not in f:
            f[optional] = np.nan
    if f.empty:
        return pd.DataFrame(columns=[
            *_EXECUTION_KEYS, "timestamp", "size", "usdc", "dir0", "n_fills", "price", "p0",
            "signed0", "observed_fee_usdc", "fee_observation_count", "order_id",
        ])
    if not f["side"].isin(["BUY", "SELL"]).all():
        raise ValueError("fill side must contain only BUY or SELL")
    if not f["outcome_index"].isin([0, 1]).all():
        raise ValueError("Phase 1B accounting accepts only binary outcome indices 0 and 1")
    if not f["dir0"].isin([-1, 1]).all():
        raise ValueError("dir0 must be -1 or +1 for each fill")
    for column in ("timestamp", "size", "usdc", "price"):
        values = pd.to_numeric(f[column], errors="raise")
        if not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError(f"{column} contains non-finite values")
    if (f["size"] <= 0).any() or (f["usdc"] < 0).any() or (f["price"] < 0).any():
        raise ValueError("fill size must be positive; USDC and price must be nonnegative")
    f = f[f["self_trade"].eq(0)].copy()
    if (f["fee_usdc"].dropna() < 0).any():
        raise ValueError("fee_usdc must be a nonnegative observed fee amount")
    f["observed_fee_usdc"] = f["fee_usdc"]
    grouped = f.groupby(_EXECUTION_KEYS, sort=True, dropna=False)
    ex = grouped.agg(
        timestamp=("timestamp", "min"),
        size=("size", "sum"),
        usdc=("usdc", "sum"),
        dir0=("dir0", "first"),
        n_fills=("size", "size"),
        observed_fee_usdc=("observed_fee_usdc", lambda s: s.sum(min_count=1)),
        fee_observation_count=("fee_usdc", "count"),
        order_id=("order_id", lambda s: s.iloc[0] if s.notna().nunique() == 1 else np.nan),
    ).reset_index()
    ex["price"] = ex["usdc"] / ex["size"]
    ex["p0"] = np.where(ex["outcome_index"].eq(0), ex["price"], 1 - ex["price"])
    ex["signed0"] = ex["dir0"] * ex["size"]
    ex = ex.sort_values(
        ["condition_id", "wallet", "timestamp", "tx_hash", "token_id", "side", "role"],
        kind="mergesort",
    ).reset_index(drop=True)
    return ex


def _token_inventory(ex: pd.DataFrame) -> dict[str, float]:
    token_changes = ex.assign(
        inventory_change=np.where(ex["side"].eq("BUY"), ex["size"], -ex["size"])
    ).groupby(
        ["timestamp", "tx_hash", "token_id", "outcome_index"], sort=True, dropna=False
    )["inventory_change"].sum().reset_index()
    token_changes["cumulative_inventory"] = token_changes.groupby(
        "token_id", sort=False
    )["inventory_change"].cumsum()
    result: dict[str, float] = {}
    for outcome in (0, 1):
        rows = token_changes[token_changes["outcome_index"].eq(outcome)]
        if rows.empty:
            result[f"min_inventory_outcome{outcome}"] = 0.0
            result[f"terminal_inventory_outcome{outcome}"] = 0.0
            continue
        token_minima = rows.groupby("token_id", sort=False)["cumulative_inventory"].min()
        token_terminals = rows.groupby("token_id", sort=False)["inventory_change"].sum()
        result[f"min_inventory_outcome{outcome}"] = float(min(0.0, token_minima.min()))
        result[f"terminal_inventory_outcome{outcome}"] = float(token_terminals.sum())
    return result


def _legacy_build_metrics(ex: pd.DataFrame, direction: int) -> dict:
    old = ex[np.sign(ex["signed0"]) == direction]
    sizes = old["size"].to_numpy(dtype=float)
    total = sizes.sum()
    gaps = np.diff(old["timestamp"].to_numpy(dtype=float)) / 60.0
    return {
        "legacy_n_build_exec": len(old),
        "legacy_build_hhi": float(((sizes / total) ** 2).sum()) if total > 0 else np.nan,
        "legacy_max_exec_share": float(sizes.max() / total) if total > 0 else np.nan,
        "legacy_median_gap_min": float(np.median(gaps)) if len(gaps) else np.nan,
        "legacy_build_span_hours": (
            float((old["timestamp"].max() - old["timestamp"].min()) / 3600.0) if len(old) else np.nan
        ),
    }


def _episode_rows(ex: pd.DataFrame, wallet: str, condition_id: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    ordered = ex.sort_values(
        ["timestamp", "tx_hash", "token_id", "side", "role"], kind="mergesort"
    ).copy().reset_index(drop=True)
    ordered["execution_sequence"] = np.arange(1, len(ordered) + 1, dtype=int)
    exposure = 0.0
    current: dict | None = None
    episodes: list[dict] = []
    classified: list[dict] = []

    def finish(ep: dict, timestamp: float, sequence: int) -> None:
        ep["end_ts"] = timestamp
        ep["end_execution_sequence"] = sequence
        ep["terminal_exposure"] = 0.0
        episodes.append(ep)

    for row in ordered.itertuples(index=False):
        delta = float(row.signed0)
        before = exposure
        after = before + delta
        if abs(before) <= EXPOSURE_TOLERANCE:
            before = 0.0
        if abs(after) <= EXPOSURE_TOLERANCE:
            after = 0.0
        closing = 0.0
        opening = 0.0
        action = "neutral"
        episode_id = None
        if abs(delta) > EXPOSURE_TOLERANCE:
            if before == 0:
                action, opening = "opening", abs(after)
            elif after == 0:
                action, closing = "closing", abs(before)
            elif np.sign(before) == np.sign(after):
                if abs(after) > abs(before):
                    action, opening = "increasing", abs(after) - abs(before)
                else:
                    closing = abs(before) - abs(after)
                    action = "closing" if after == 0 else "reducing"
            else:
                action, closing, opening = "reversing", abs(before), abs(after)

            if action == "reversing":
                assert current is not None
                finish(current, float(row.timestamp), int(row.execution_sequence))
                current = None
            if action == "opening" or action == "reversing":
                current = {
                    "wallet": wallet,
                    "condition_id": condition_id,
                    "position_episode_id": f"{wallet}:{condition_id}:{len(episodes) + 1}",
                    "direction": int(np.sign(after)),
                    "start_ts": float(row.timestamp),
                    "end_ts": np.nan,
                    "start_execution_sequence": int(row.execution_sequence),
                    "end_execution_sequence": np.nan,
                    "terminal_exposure": after,
                    "_builds": [],
                }
            if current is None:
                raise RuntimeError("directional execution has no active position episode")
            episode_id = current["position_episode_id"]
            if opening > EXPOSURE_TOLERANCE:
                current["_builds"].append((float(row.timestamp), opening))
            if action == "closing":
                finish(current, float(row.timestamp), int(row.execution_sequence))
                current = None

        classified.append({
            **row._asdict(),
            "exposure_before": before,
            "exposure_after": after,
            "position_action": action,
            "closing_quantity": closing,
            "opening_quantity": opening,
            "build_quantity": opening,
            "position_episode_id": episode_id,
        })
        exposure = after
        if current is not None:
            current["terminal_exposure"] = exposure

    if current is not None:
        episodes.append(current)

    result = []
    for ep in episodes:
        builds = ep.pop("_builds")
        quantities = np.asarray([quantity for _, quantity in builds], dtype=float)
        total = float(quantities.sum())
        times = np.asarray([timestamp for timestamp, _ in builds], dtype=float)
        gaps = np.diff(times) / 60.0
        result.append({
            **ep,
            "build_quantity": total,
            "n_build_exec": int(len(quantities)),
            "build_hhi": float(((quantities / total) ** 2).sum()) if total > 0 else np.nan,
            "max_exec_share": float(quantities.max() / total) if total > 0 else np.nan,
            "median_gap_min": float(np.median(gaps)) if len(gaps) else np.nan,
            "build_span_hours": float((times.max() - times.min()) / 3600.0) if len(times) else np.nan,
        })
    return _apply_schema(pd.DataFrame(classified), "executions"), _apply_schema(
        pd.DataFrame(result), "position_episodes"
    )


def _position_row(ex: pd.DataFrame, episodes: pd.DataFrame, market: pd.Series) -> dict:
    ex = ex.sort_values(
        ["timestamp", "tx_hash", "token_id", "side", "role"], kind="mergesort"
    ).reset_index(drop=True)
    net = ex["signed0"].cumsum().to_numpy(dtype=float)
    peak_i = int(np.argmax(np.abs(net)))
    direction = int(np.sign(net[peak_i])) or int(np.sign(ex["signed0"].iloc[0]))
    peak = float(abs(net[peak_i]))
    inventory = _token_inventory(ex)
    terminal_negative = any(
        inventory[f"terminal_inventory_outcome{i}"] < -INVENTORY_TOLERANCE for i in (0, 1)
    )
    path_negative = any(
        inventory[f"min_inventory_outcome{i}"] < -INVENTORY_TOLERANCE for i in (0, 1)
    )
    cash = np.where(ex["side"].eq("BUY"), -ex["usdc"], ex["usdc"])
    cash_by_time = pd.Series(cash, index=ex["timestamp"]).groupby(level=0, sort=True).sum()
    cash_path = cash_by_time.cumsum()
    peak_cash = (
        float(max(0.0, -cash_path.min()))
        if not path_negative and not terminal_negative
        else np.nan
    )
    gross_pnl = float(cash.sum() + inventory[f"terminal_inventory_outcome{int(market.winning_index)}"])
    gross_capital = float(ex.loc[ex["side"].eq("BUY"), "usdc"].sum())
    fees = ex["observed_fee_usdc"]
    observed_fees = float(fees.sum(min_count=1)) if fees.notna().any() else np.nan
    if int(ex["fee_observation_count"].sum()) == int(ex["n_fills"].sum()):
        fee_coverage = "complete"
        net_pnl = gross_pnl - observed_fees
    elif fees.notna().any():
        fee_coverage = "partial"
        net_pnl = np.nan
    else:
        fee_coverage = "unavailable"
        net_pnl = np.nan

    entry = float(ex["timestamp"].iloc[0])
    closed_out = abs(net[-1]) <= 0.02 * max(peak, 1e-9)
    exit_ts = float(ex["timestamp"].iloc[-1]) if closed_out else float(market.resolution_ts)
    builds = ex.loc[ex["build_quantity"] > EXPOSURE_TOLERANCE]
    quantities = builds["build_quantity"].to_numpy(dtype=float)
    total_build = float(quantities.sum())
    build_times = builds["timestamp"].to_numpy(dtype=float)
    gaps = np.diff(build_times) / 60.0
    direction_execs = ex[np.sign(ex["signed0"]) == direction]
    if direction_execs.empty:
        price_paid = np.nan
    else:
        price_paid = float(
            (
                np.where(direction == 1, direction_execs["p0"], 1 - direction_execs["p0"])
                * direction_execs["size"]
            ).sum()
            / direction_execs["size"].sum()
        )
    outcome0 = int(int(market.winning_index) == 0)
    return {
        "wallet": str(ex["wallet"].iloc[0]),
        "condition_id": str(ex["condition_id"].iloc[0]),
        "direction": direction,
        "peak_shares": peak,
        "entry_ts": entry,
        "exit_ts": exit_ts,
        "closed_out": int(closed_out),
        "holding_hours": (exit_ts - entry) / 3600.0,
        "pnl": gross_pnl,
        "capital": gross_capital,
        "volume_usdc": float(ex["usdc"].sum()),
        "taker_share": (
            float(ex.loc[ex["role"].eq("taker"), "usdc"].sum() / ex["usdc"].sum())
            if ex["usdc"].sum() > 0 else np.nan
        ),
        "n_fills": int(ex["n_fills"].sum()),
        "n_exec": int(len(ex)),
        "n_build_exec": int(len(quantities)),
        "build_hhi": float(((quantities / total_build) ** 2).sum()) if total_build > 0 else np.nan,
        "max_exec_share": float(quantities.max() / total_build) if total_build > 0 else np.nan,
        "median_gap_min": float(np.median(gaps)) if len(gaps) else np.nan,
        "build_span_hours": float((build_times.max() - build_times.min()) / 3600.0) if len(build_times) else np.nan,
        "incomplete": int(terminal_negative),
        **inventory,
        "incomplete_terminal": int(terminal_negative),
        "incomplete_path": int(path_negative),
        "accounting_complete": 0,
        "accounting_coverage": "observed_trades_only",
        "gross_pnl": gross_pnl,
        "gross_capital": gross_capital,
        "gross_roi": gross_pnl / gross_capital if gross_capital > 0 else np.nan,
        "observed_fee_usdc": observed_fees,
        "fee_coverage": fee_coverage,
        "net_pnl_after_observed_fees": net_pnl,
        "net_roi_after_observed_fees": (
            net_pnl / gross_capital if pd.notna(net_pnl) and gross_capital > 0 else np.nan
        ),
        "peak_market_cash_debit": peak_cash,
        "peak_cash_coverage": "within_market_observed_trades_only",
        "unattributed_rewards_excluded": 1,
        "start_ts": float(market.start_ts),
        "resolution_ts": float(market.resolution_ts),
        "winning_index": int(market.winning_index),
        "outcome0": outcome0,
        "correct": int((direction == 1) == (outcome0 == 1)),
        "entry_life": (
            (entry - float(market.start_ts)) / (float(market.resolution_ts) - float(market.start_ts))
            if float(market.resolution_ts) > float(market.start_ts) else np.nan
        ),
        "roi": gross_pnl / gross_capital if gross_capital > 0 else np.nan,
        "price_paid": price_paid,
        "entry_price": price_paid,
        "complete": not terminal_negative,
        "usdc_spent": gross_capital,
        "cost": gross_capital,
        **_legacy_build_metrics(ex, direction),
        "build_quantity": total_build,
        "episode_count": int(len(episodes)),
        "schema_version": SCHEMA_VERSION,
    }


def _build_execution_tables(fills: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    normalized = fills.copy()
    for optional in ("fee_usdc", "order_id"):
        if optional not in normalized:
            normalized[optional] = np.nan
    normalized = _apply_schema(normalized, "fills")
    grouped = _group_executions(normalized)
    if grouped.empty:
        return _apply_schema(grouped, "executions"), _apply_schema(
            pd.DataFrame(), "position_episodes"
        )
    classified_tables: list[pd.DataFrame] = []
    episode_tables: list[pd.DataFrame] = []
    for (condition_id, wallet), group in grouped.groupby(["condition_id", "wallet"], sort=True):
        classified, episodes = _episode_rows(group, str(wallet), str(condition_id))
        classified_tables.append(classified)
        episode_tables.append(episodes)
    return (
        pd.concat(classified_tables, ignore_index=True),
        pd.concat(episode_tables, ignore_index=True),
    )


def build_executions(fills: pd.DataFrame) -> pd.DataFrame:
    """Group fills and return executions with ordered exposure/episode fields."""
    return _build_execution_tables(fills)[0]


def build_accounting_tables(markets: pd.DataFrame, fills: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Build the four Phase 1B tables without reading or writing repository data."""
    missing = _MARKET_REQUIRED.difference(markets.columns)
    if missing:
        raise ValueError(f"markets missing required columns: {sorted(missing)}")
    f = fills.copy()
    for optional in ("fee_usdc", "order_id"):
        if optional not in f:
            f[optional] = np.nan
    if not f.empty:
        if "self_trade" not in f:
            raise ValueError("fills missing required self_trade column")
        f = f.sort_values(
            ["condition_id", "timestamp", "tx_hash", "wallet", "token_id", "side", "role"],
            kind="mergesort",
        ).reset_index(drop=True)
    f = _apply_schema(f, "fills")
    ex, episodes = _build_execution_tables(f)
    if markets["condition_id"].duplicated().any():
        raise ValueError("markets contain duplicate condition_id values")
    mk = markets.set_index("condition_id")
    position_rows: list[dict] = []
    for (condition_id, wallet), group in ex.groupby(["condition_id", "wallet"], sort=True):
        episode_rows = episodes[
            episodes["condition_id"].eq(condition_id) & episodes["wallet"].eq(wallet)
        ]
        position_rows.append(_position_row(group, episode_rows, mk.loc[condition_id]))
    positions = _apply_schema(pd.DataFrame(position_rows), "positions")
    return {
        "fills": f,
        "executions": ex,
        "positions": positions,
        "position_episodes": episodes,
    }


def write_accounting_tables(tables: dict[str, pd.DataFrame], output_dir: Path) -> None:
    """Atomically write a complete versioned table set to the caller's chosen directory."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if set(tables) != set(SCHEMA_DEFINITIONS):
        raise ValueError("tables must include exactly the four Phase 1B schema tables")
    for name, table in tables.items():
        validated = _apply_schema(table, name)
        target = output_dir / f"{name}.csv.gz"
        with tempfile.NamedTemporaryFile("wb", suffix=".csv.gz", dir=output_dir, delete=False) as handle:
            temporary = Path(handle.name)
        try:
            validated.to_csv(temporary, index=False, compression="gzip")
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()


def write_phase1b_sample(
    markets: pd.DataFrame,
    fills: pd.DataFrame,
    processed_root: Path,
    sample: str,
) -> tuple[dict[str, pd.DataFrame], Path]:
    """Write one corrected sample below a versioned path, never a legacy table path."""
    if sample not in {"us", "nonus", "ge", "pre"}:
        raise ValueError(f"unknown Phase 1B sample name: {sample}")
    output_dir = Path(processed_root) / "corrected" / SCHEMA_VERSION / sample
    tables = build_accounting_tables(markets, fills)
    write_accounting_tables(tables, output_dir)
    return tables, output_dir


def require_raw_trade_cache(markets: pd.DataFrame, raw_dir: Path) -> None:
    """Fail closed when an offline corrected build lacks either role's raw file."""
    raw_dir = Path(raw_dir)
    missing = [
        str(condition_id)
        for condition_id in markets["condition_id"].astype(str)
        if not (raw_dir / f"{condition_id}__taker.jsonl").is_file()
        or not (raw_dir / f"{condition_id}__all.jsonl").is_file()
    ]
    if missing:
        raise FileNotFoundError(
            f"Phase 1B is offline-only; cached taker/all trade files are missing for "
            f"{len(missing)} markets (first: {missing[:5]})"
        )
