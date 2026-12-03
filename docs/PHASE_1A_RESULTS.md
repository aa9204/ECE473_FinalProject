# Phase 1A Results

**Status:** Complete. Stop after Phase 1A pending review.

**Baseline commit:** `8d37564` (`Add empirical pipeline audit results`)

## Scope

Phase 1A established reproducibility and regression-test foundations only. It did
not run collectors, `run_all.sh`, full rebuilds, or empirical re-estimation. It did
not modify accounting, skill, timestamp, or statistical behavior.

## Files created or modified

| File | Purpose |
|---|---|
| `.gitignore` | Extended repository safety for raw/processed data, caches, and audit/corrected outputs while preserving the existing simulated-data exclusions |
| `requirements.txt` | Added `pytest` for deterministic regression tests |
| `requirements-lock.txt` | Exact Python environment freeze created by the reproducible `.venv` |
| `tests/fixtures/audit_synthetic.json` | Deterministic synthetic fixtures for A01, A02, A04, A05, A07, A09, and A10 |
| `tests/test_phase1a_audit_regressions.py` | Historical-behavior reproductions and separate corrected-behavior specifications |
| `tests/test_phase1a_data_inventory.py` | Read-only inventory integration test |
| `scripts/audit_data_integrity.py` | Read-only market/raw/processed inventory and timestamp/schema report |
| `output/audit/phase1a/data_integrity.json` | Machine-readable inventory report |
| `output/audit/phase1a/data_integrity.md` | Human-readable inventory report |
| `output/corrected/README.md` | Rules and versioning convention for future corrected outputs |
| `output/corrected/VERSION.txt` | Placeholder corrected-output data/methodology version |

No empirical dataset or existing output table was overwritten.

## Reproducible environment

The project now has a local `.venv` and an exact `requirements-lock.txt`. The
Phase 1A suite was run with Python 3.13.1 and the locked environment.

The dependency lock is not presented as evidence of historical reproduction; it
establishes a fixed dependency environment for subsequent audit work.

## Tests implemented and results

Command:

```bash
.venv/bin/python -m pytest -q \
  tests/test_phase1a_audit_regressions.py \
  tests/test_phase1a_data_inventory.py
```

Result:

- **9 passed**
- **8 xfailed**
- **0 unexpected failures**

The passing tests reproduce legacy behavior and establish:

- A01: terminal inventory masks a short intermediate token balance.
- A02: current peak-direction logic counts a reversal reduction as building.
- A04: a near-zero within-wallet variance can generate an extremely large raw
  `skill_t`.
- A05: backward `merge_asof` can accept the available reference price without
  an age tolerance.
- A07: the existing PnL fixture excludes fees and reward fields.
- A08: s30 compatibility uses `entry_price`, while the Non-US builder text does
  not define a shared schema contract.
- A09: common normalization converts both Unix seconds and milliseconds to
  seconds.
- A10: exact duplicate normalization rows remain visible as duplicate data and
  require an explicit legitimacy classification.

The xfailed tests are intentionally corrected-behavior specifications. They
document required outcomes for later implementation and are not evidence that
corrections are complete.

## Confirmed defects reproduced

The synthetic suite independently reproduces the defects already confirmed in
`docs/AUDIT_RESULTS.md`:

- **A01:** sell-before-buy leaves terminal balance zero while minimum path
  inventory is negative.
- **A02:** a `+100, -150, +25` exposure sequence causes the final +25 reduction
  to be classified as a positive-direction build.
- **A04:** near-zero variance is numerically unstable in raw `skill_t`.
- **A05:** markout construction has no documented reference-price age field or
  maximum matching tolerance.
- **A07:** gross PnL/capital omit fees and use a gross purchase convention.
- **A08:** sample builders have run-order-dependent compatibility fields.
- **A09:** market lists use Unix seconds, but the data do not distinguish
  scheduled, actual, and outcome-publication times.
- **A10:** exact duplicate legitimacy and raw reconstruction completeness
  cannot be established from normalized tables alone.

No A03, A06, or statistical correction was implemented in this phase.

## Read-only data coverage

The inventory script found:

| Table | Rows | Unique IDs | Duplicate IDs | Timestamp unit |
|---|---:|---:|---:|---|
| `markets.csv` | 134 | 134 | 0 | seconds |
| `markets_nonus.csv` | 197 | 197 | 0 | seconds |
| `markets_ge.csv` | 120 | 120 | 0 | seconds |
| `markets_pre.csv` | 22 | 22 | 0 | seconds |

All four timestamp tables have nonmissing `start_ts`, `end_ts`, `closed_ts`,
and `resolution_ts`; winners are present and only 0/1 values were observed.

The checkout contains no `data/raw/` or `data/processed/` directory. Therefore,
live trades, fills, executions, positions, and price histories could not be
validated in this phase. `data/interim/event_times.csv` exists and can support
future A09 timestamp audits, but outcome-publication and ingestion timestamps
remain unavailable.

## Remaining data limitations

- Raw and processed empirical data are absent from this checkout.
- Price-history coverage cannot be audited or reproduced.
- Full on-chain transfer, split, merge, redemption, fee, and reward activity is
  unavailable.
- Order identifiers are not established; transaction/execution grouping cannot
  prove order-level splitting.
- Duplicate-transport legitimacy, API pagination completeness, and full
  cross-sample chain reconciliation remain unverified.
- `closed_ts` may differ from actual public outcome availability.
- Existing empirical outputs should not be treated as corrected outputs.

## Baseline preservation checks

Baseline commit: `8d37564`.

Before and after Phase 1A, the existing tracked files under `output/`,
`data/interim/`, and source scripts remained unchanged except for no
empirical-content changes in this phase. The worktree check recorded no
modifications to tracked historical output tables or market lists.

Key baseline hashes recorded during the audit:

| File | SHA-256 |
|---|---|
| `README.md` | `e0bd715bb918377970b8aaab480320e42e1fae094f927311c08b48f68e8` |
| `PREREGISTRATION.md` | `b03f8eab6be3faa8b66a495190b1109b958b45944290c12ced6f41f84626bd7e` |
| `DATA_DICTIONARY.md` | `dbb1d75c6291eeb53826ac8b2966d0a01bd0fff201adbf341a3c14d50408719d` |
| `docs/CODE_AUDIT.md` | `15057e24daf89b7ca358e80272df68456992dfaed443857dac0d9729da125e1e` |
| `docs/AUDIT_RESULTS.md` | `c93b7375921e702b032eab6d62cb991ed42234c5c983e19327cdefe3a76c76d2` |
| `src/s06_build_positions.py` | `341a1a5e6f931fc013f8e4e2d86c2b6b863305c0d600427d43c91cdd95c3d8fa` |
| `src/s07_build_measures.py` | `cee005737ecc7b3abfc2ad032e8a7485c12cf900e78a859c506789c0cca0fd70` |
| `src/s30_rebuild_positions.py` | `789e4fda1a8791549b25263dae1c9213ee199bb9b625c8c3e9da16806e29d0ea` |

The audit report and corrected placeholders are kept outside the historical
`output/` baseline. Raw and processed directories are ignored by git.

## Proposed next implementation steps

### A01 — Token inventory

1. Add a shared token-level inventory-path function.
2. Record terminal and minimum balances separately.
3. Use a deterministic timestamp and transaction-component order.
4. Add position flags and exclusion reasons without inferring missing transfers.
5. Rebuild in temporary versioned outputs and compare only the affected
   samples.

### A07 — PnL, fees, and capital

1. Preserve `pnl`, `capital`, and `roi` as gross historical definitions.
2. Add observed-fee, net-PnL, peak-capital, and accounting-coverage fields only
   where source activity supports them.
3. Define cash/inventory conventions before implementing peak capital.
4. Test fee-paying trades, capital reuse, complete sets, and unattributed
   rewards before changing downstream skill rankings.

### A02 — Position episodes

1. Derive exposure before and after every execution.
2. Split reversals into closing and reopening quantities.
3. Construct episode-level build quantities and concentration measures.
4. Preserve original `n_build_exec`, `build_hhi`, and related fields for
   historical comparison.
5. Re-estimate only Test B after the corrected episode fields pass synthetic
   and real-data reconciliation.

### A08 — Cross-pipeline consistency

1. Establish one authoritative versioned position schema and accounting
   implementation.
2. Make US, Non-US, GE, and pre-period consumers import the same contract.
3. Preserve legacy reproduction behind explicit historical output paths.
4. Test all three sample schemas and run order in temporary directories.
5. Verify economic definitions, not only column names, for ROI, capital,
   entry price, and completion fields.
