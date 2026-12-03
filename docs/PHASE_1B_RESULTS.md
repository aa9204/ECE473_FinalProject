# Phase 1B — Accounting and Position Reconstruction

**Status:** Implemented and synthetically tested; stopped before empirical
re-estimation for review.

**Phase 1B starting commit:** `c65706ac7a118f5d9401c5dbaebf9695fbcdb8b8`.
**Historical-results baseline:** `8d37564fb4c335ab5a41118f533d97305d52f191`,
as recorded in `docs/PHASE_1A_RESULTS.md`. No commit was created for Phase 1B.

## 1. Files created and modified

| File | Change |
|---|---|
| `src/position_accounting.py` | New authoritative `phase1b.v1` schemas, execution/episode/accounting construction, validation, and separate corrected-output writer. |
| `src/s06_build_positions.py` | Added an opt-in US `--phase1b` route; the existing no-argument historical builder and output paths are unchanged. |
| `src/s17_nonus.py` | Added an opt-in corrected builder route and `--phase1b` data-only mode. The normal historical/analysis path remains the default. |
| `src/s26_wp6_general.py` | Wired its GE builder wrapper to the shared versioned route when explicitly requested; default remains historical. |
| `src/s14_design2.py` | Added an opt-in corrected pre-period builder route and data-only `--phase1b` mode. |
| `src/s30_rebuild_positions.py` | Added corrected-sample support and an offline-only `--phase1b` mode. It refuses to fetch missing cache files and writes outside legacy paths. |
| `tests/test_phase1b_accounting.py` | Added deterministic synthetic accounting, schema, output-order, and sample-builder integration tests. |
| `tests/test_phase1a_audit_regressions.py` | Converted A01, A02, A07, and A08 corrected-behavior specifications into passing regressions; retained historical reproduction checks and unrelated expected failures. |
| `DATA_DICTIONARY.md` | Documented the versioned schema and corrected output paths. |
| `docs/PHASE_1B_RESULTS.md` | This implementation and validation record. |

No preregistered hypothesis, empirical result, historical output table, or
collector behavior was changed or run.

## 2. Shared schema and economic definitions

The source of truth is `SCHEMA_VERSION = "phase1b.v1"` and
`SCHEMA_DEFINITIONS` in `src/position_accounting.py`. For every field in the
four tables—`fills`, `executions`, `positions`, and `position_episodes`—the
manifest declares a logical type, unit, nullability, and economic meaning.
Each output row has a `schema_version` field. The versioned files are written
under:

```text
data/processed/corrected/phase1b.v1/{us,nonus,ge,pre}/
    fills.csv.gz
    executions.csv.gz
    positions.csv.gz
    position_episodes.csv.gz
```

The legacy paths and default behavior remain intact. Explicit Phase 1B
builders write only to the corrected path.

| Table | Contract fields and meaning |
|---|---|
| `fills` | Existing normalized fill fields and units; `fee_usdc` is nullable and only populated from explicit source fee data; `order_id` is nullable and only populated when provided by source data. Token IDs remain strings. |
| `executions` | Grouping key remains wallet × market × transaction × token × side × role. Includes fill count, weighted price, signed outcome-0 shares, explicit observed fee sum/count, ordered exposure before/after, action, closing/opening/build quantities, and episode ID. |
| `positions` | Preserves legacy `pnl`, `capital`, `roi`, `incomplete`, `complete`, entry-price aliases, and legacy build metrics. Adds token-level minimum/terminal balances, separate terminal/path flags, gross aliases, fee coverage and conditional net measures, within-market peak cash debit, corrected build measures, external-activity coverage, and episode count. |
| `position_episodes` | One row per continuous directional exposure episode, with opening/closing sequence, direction, terminal exposure, build quantity, execution count, build HHI, largest build share, and build timing summaries. |

**Inventory.** For each wallet-market-outcome token, observed BUY quantities
add inventory and SELL quantities subtract it. Components for the same
timestamp/transaction/token are netted before updating the path. Observed
changes are ordered by timestamp, transaction hash, token ID, side, and role.
The minimum includes the zero baseline of the *observed-trade path*; it does
not assert that the wallet's actual opening balance was zero. A negative
terminal balance sets `incomplete_terminal`; a negative balance anywhere on
the ordered observed path sets `incomplete_path`. The old `incomplete` field
continues to mean terminal incompleteness. The tolerance is `1e-6` shares.
`accounting_complete` remains false and `accounting_coverage` explicitly says
`observed_trades_only` because transfers, splits, merges, redemptions, and
opening inventory are not present in the supported source tables.

**Directional episodes.** Exposure is the cumulative `signed0` quantity.
Opening and same-direction increases contribute their newly opened/increased
quantity to `build_quantity`; reductions and closures contribute zero.
Reversals are split into the amount closing the old episode and the amount
opening the new episode. A reversal's opening component belongs to the new
episode. An episode ends at zero exposure or a reversal; subsequent reopening
starts a new episode. HHI and maximum share use corrected build quantities.
The historical peak-direction sign-count metrics are retained under
`legacy_*` names, while existing compatibility columns remain available.

Executions remain transaction-grouped, not order-grouped. The current source
does not establish an order ID, so execution fragmentation is only a proxy
for order splitting. At equal timestamps, lexicographic transaction-hash and
component ordering is deterministic but not a verified chain execution order;
intermediate balances/capital within such ties are convention-dependent.

**Gross, fee, and capital measures.** Historical definitions are preserved:

- `pnl` / `gross_pnl` = observed trade cash flow plus payout on terminal
  observed token balances at resolution.
- `capital` / `gross_capital` / `usdc_spent` / `cost` = gross USDC spent on
  BUY fills; `roi` / `gross_roi` = gross PnL divided by that capital.
- `fee_usdc` is an explicit observed cost only. A complete fee observation
  permits `net_pnl_after_observed_fees` and `net_roi_after_observed_fees`;
  partial or absent fee data yield null net measures, never zero-fee claims.
- Wallet-level rewards are not allocated to markets. `unattributed_rewards_excluded`
  is explicit.
- `peak_market_cash_debit` is the maximum cumulative net BUY/SELL cash debit
  inside one market, with all cash movements sharing a timestamp batched.
  It permits reuse of observed sale proceeds, is null for an incomplete
  observed token path, excludes fees, and is not wallet-wide peak capital.
  Simultaneous positions across markets must not be summed or interpreted as
  a portfolio peak without a separate wallet-level portfolio calculation.

## 3. Implementation details: A01, A02, A07, A08

**A01 — Token inventory paths.** Added deterministic per-token cumulative
inventory and separate minimum/terminal balances and flags. No opening
inventory, external transfer, or acquisition cost is inferred. Binary
outcome indices are validated; malformed/non-binary input is rejected rather
than silently omitted.

**A02 — Episodes and exposure changes.** Each ordered execution records
`exposure_before`, `exposure_after`, `position_action`, `closing_quantity`,
`opening_quantity`, `build_quantity`, and `position_episode_id`. Reversals
allocate closing and opening portions separately. Episode and wallet-market
concentration measures are recomputed from actual build quantities. The old
metrics remain side-by-side for historical comparison.

**A07 — Economic accounting.** Existing gross fields are preserved exactly
as the historical definitions. Fee fields are optional and have explicit
observation counts/coverage. Net fields require complete fee coverage.
Peak cash debit is defined within a wallet-market and deliberately does not
claim wallet-wide capital requirements. No rewards or unobserved on-chain
flows are allocated.

**A08 — Shared construction.** The shared implementation is imported by the
US, Non-US, GE, pre-period, and s30 builders. US has an explicit `--phase1b`
route; s17 and s14 have explicit data-only routes; s30's `--phase1b` mode is
offline-only and requires existing raw cache files. s26 forwards the schema
choice to the shared s17 builder for GE. All historical defaults and paths
remain in place. Corrected tables from each route share the same manifest and
versioned output structure.

Downstream readers of the legacy fills/executions/positions tables identified
for future integration are `src/s07_build_measures.py`, `src/s08_validate.py`,
`src/s09_descriptives.py`, `src/s10_skill_and_informativeness.py`,
`src/s11_milestone2.py`, `src/s12_exploratory_skill_measure.py`,
`src/s14_design2.py`, `src/s15_onchain_verify.py`, `src/s16_power.py`,
`src/s17_nonus.py`, `src/s26_wp6_general.py`, `src/s27_wp6_robustness.py`,
`src/s28_permutation.py`, `src/s29_empirical_bayes_persistence.py`,
`src/s29_shrinkage_skill.py`, `src/s30_rebuild_positions.py`, and
`src/wp_common.py`. They continue to consume the historical paths by default;
no analysis was switched to the corrected tables in this phase.

## 4. Tests before and after implementation

Before implementation, the existing A01/A02/A07/A08 corrected-behavior tests
were expected failures. The Phase 1A regression baseline was **8 passed,
8 xfailed**. The new Phase 1B test module was first run before its module
existed and failed collection with `ModuleNotFoundError`, confirming the new
contract was not present yet.

After implementation, the focused synthetic suite is:

```text
.venv/bin/python -m pytest -q \
  tests/test_phase1b_accounting.py \
  tests/test_phase1a_audit_regressions.py
```

Result: **27 passed, 4 xfailed**. The four remaining expected failures are
A04, A05, A09, and A10; there were no unexpected failures. The data inventory
integration test was not run because it rewrites its saved
Phase 1A inventory report; no collector, `run_all.sh`, full rebuild, or
empirical analysis was run.

The new tests cover schema metadata/versioning; independent binary token
inventories, including distinct tokens assigned to one outcome; sell-before-buy
path incompleteness with a terminal zero; floating-point tolerance; token-ID
string preservation; rejection of missing offline cache inputs; reversal
decomposition and multi-episode builds; gross PnL/capital/ROI identities; full,
partial, and absent fee coverage; capital reuse; deterministic simultaneous
ordering; temporary corrected outputs in different sample build orders; empty
sample schema behavior; and shared output schemas exercised through US,
Non-US, GE, pre-period, and s30 builder functions.

The modified Python modules and tests also passed `py_compile`; `git diff --check`
reported no whitespace errors.

## 5. Expected failures resolved and remaining

The corrected-behavior tests for A01, A02, A07, and A08 are now permanent
passing regressions. The remaining Phase 1A expected failures are A04
(skill-score regularization), A05 (stale markout references), A09 (timestamp
availability metadata), and A10 (duplicate-integrity classification). These
are outside Phase 1B and remain unchanged.

## 6. Synthetic examples

- **A01:** `SELL 100`, then `BUY 100` of outcome 0 gives minimum observed
  inventory `-100`, terminal balance `0`, `incomplete_path = 1`, and
  `incomplete_terminal = 0`. The terminal balance no longer masks an
  intermediate short path.
- **A02:** `+100, -150, +25` outcome-0 exposure opens `+100`, then closes
  `100` and opens `50` of the opposite direction, then reduces that short by
  `25`. The final trade is not counted as building. Corrected total build
  quantity is `150` (100 initial + 50 reversal opening); historical
  peak-direction logic counts the first and last positive executions,
  totaling `125`. The opening side of the reversal is intentionally included
  as a new episode build.
- **A07:** buying 10 shares for 4 USDC, selling 4 for 2 USDC, and buying 2
  for 1 USDC leaves 8 winning shares. Gross PnL is `-4 + 2 - 1 + 8 = 5`,
  gross capital is `5`, and gross ROI is `1`. With fully observed fees of
  `0.10 + 0.05 + 0.02`, net PnL after observed fees is `4.83`; peak
  within-market cash debit is `4` after allowing sale proceeds to be reused.
  Without all three fee observations, the net measure is null.
- **A08/run order:** the tests build synthetic US, Non-US, GE, and pre-period
  samples in forward and reverse order under separate temporary directories;
  table schemas and row outputs match. No production data paths are touched.

These are deterministic synthetic results only. They are not empirical
estimates or real-data validation.

## 7. Data availability and accounting coverage

The active checkout is `/Users/mckaylaashley/ECE final/ECE473_FinalProject`,
on `main` at the Phase 1B starting commit, and has no `data/raw/` or
`data/processed/` directory. This is a different worktree from the Phase 0/
Phase 1A audit checkout. The known sibling worktree
`/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival`
is on `mckaylaash-style-adjusted-skill-metrics` at `8d37564`; read-only
filesystem checks showed approximately **4.2 GB** in `data/raw/` and
**174 MB** in `data/processed/`. Those data were not copied, moved, rebuilt,
or used for empirical validation. The separate prewarm worktree has neither
directory.

The source fill schema does not currently include verified fee observations
or order IDs. Full token-level transfers, splits, merges, redemption,
complete-set activity, actual outcome-availability times, and wallet-level
reward attribution are not verified by these trade tables. Consequently,
`accounting_complete` is false, exact net economic returns are unavailable
unless fee coverage is complete, and execution fragmentation cannot be
interpreted as confirmed order splitting.

## 8. Baseline preservation checks

The starting tree was clean at `c65706ac7a118f5d9401c5dbaebf9695fbcdb8b8`.
Historical reproduction remains available through the existing default
builders. Phase 1B tests write only below pytest temporary directories; no
historical output, market list, raw cache, or processed empirical table was
written by the Phase 1B workflow.

The historical output baseline is the existing Phase 0 / Phase 1A baseline
commit `8d37564fb4c335ab5a41118f533d97305d52f191`. SHA-256 fingerprints were
recorded before Phase 1B and rechecked after implementation:

| Protected baseline file | SHA-256 after Phase 1B |
|---|---|
| `config.yaml` | `bb8744eccf4f985babbf2ee402cc0aa9eba421d3ab0dbbd0a1da01d460d69e6f` |
| `README.md` | `e0bd715bb918377970b8bd0e7aaab480320e42e1fae094f927311c08b48f68e8` |
| `PREREGISTRATION.md` | `b03f8eab6be3faa8b66a495190b1109b958b45944290c12ced6f41f84626bd7e` |
| `output/table_2_positions.csv` | `bc0170beda0c40d4b1c6b10f3cce95d31a7ad2074df1efc4f3c257f0093fa780` |
| `output/table_6_skill_persistence.csv` | `1eb42dd89a187550adb49e37c31c06b85fc9f0b2115c58bf3f4ff4487af22ccc` |
| `output/skill_and_informativeness.md` | `5ddb4203cfa7ce6884b2aba03e875ba50aec15b3396073dd4157d944ddc11272` |

`git diff --name-only -- output data/interim config.yaml PREREGISTRATION.md`
returned no paths. The one intentional data-dictionary update is
`DATA_DICTIONARY.md`; preregistration, configuration, and historical outputs
are unchanged.

## 9. Remaining downstream integration requirements

1. Reconcile all corrected sample outputs against the historical tables using
   the preserved raw/processed data, without replacing either set. Quantify
   row counts, affected wallets/markets, volume, accounting flags, and changes
   in historical versus corrected build metrics.
2. Verify transaction-component ordering against chain indices where
   available; document same-timestamp cases that remain ambiguous.
3. Identify supported sources and coverage for fees, transfers, splits,
   merges, redemptions, and rewards before asserting complete net accounting.
4. Update downstream analysis loaders only under a separately reviewed
   corrected-analysis path. Phase 1B did not re-estimate Test B, Q1, or any
   other empirical result.
5. Decide how corrected episode fields should aggregate across multiple
   episodes for Test B, then pre-specify and review that analysis before
   running it.

## 10. Proposed Phase 1C plan

1. Review and approve the `phase1b.v1` schema and accounting conventions.
2. Run offline-only corrected reconstruction into the versioned corrected
   directory using the preserved raw data, after confirming the intended
   worktree and inputs; keep historical data and outputs read-only.
3. Reconcile counts and accounting flags sample-by-sample, inspect
   simultaneous transaction ties, and report inventory coverage and fee
   availability without treating missing data as zero.
4. Compare legacy and corrected A01/A02/A07 measures, including concentration
   fields and capital definitions, while leaving existing empirical result
   files untouched.
5. After review of the reconciliation, propose a separately approved
   Test B re-estimation plan. Keep A03, A04, A05, and A06 statistical
   corrections out of scope unless explicitly authorized.

**Stop point:** Phase 1B implementation and synthetic regression testing are
complete. No real-data validation or empirical re-estimation is claimed.
