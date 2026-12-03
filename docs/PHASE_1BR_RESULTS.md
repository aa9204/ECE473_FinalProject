# Phase 1B-R Results

**Status:** Complete; offline real-data reconstruction and reconciliation only.
Stop after this report pending review. No Test B, Q1, or other hypothesis
re-estimation was run.

## 1. Data sources and reconstruction commands

The read-only empirical source was the sibling worktree:

`/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival`

It remained on branch `mckaylaash-style-adjusted-skill-metrics`, with untracked
raw and processed data; the sibling worktree was not modified. Source
inventory:

- Raw trade cache: 4.2 GB; 451 `.done` markers; 3,630 role JSONL files; 5,456
  cached page files.
- Processed legacy data: 174 MB.
- Saved market lists: US 134, Non-US 197, GE 120, pre-period 22.
- Legacy US, Non-US, and GE fills, executions, and positions were preserved
  in the sibling worktree.
- No live API request or collector was run during the original Phase 1B-R
  reconstruction. The later targeted pre-period recovery was performed only
  after explicit authorization.

The implementation diff against the Phase 1B starting commit
`c65706ac7a118f5d9401c5dbaebf9695fbcdb8b8` changed 10 files and added the
shared `phase1b.v1` implementation and synthetic regressions. The historical
baseline is commit `8d37564fb4c335ab5a41118f533d97305d52f191`.

Reconstruction used the existing offline shared routes with the sibling cache
as read-only input:

```bash
cd '/Users/mckaylaashley/ECE final/ECE473_FinalProject'

# Two-market real-data smoke test
.venv/bin/python - <<'PY'
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, "src")
from s30_rebuild_positions import build_sample
from position_accounting import SCHEMA_VERSION

src = Path("/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival")
markets = pd.read_csv(src / "data/interim/markets_nonus.csv",
                      dtype={"token_0": str, "token_1": str}).head(2)
build_sample(markets, src / "data/raw/trades", Path("data/processed") / "nonus",
             "Non-US", accounting_schema=SCHEMA_VERSION)
PY

# US / Non-US / GE full corrected reconstruction
PM_DATA_ROOT=/tmp/phase1br-ece473-input \
  .venv/bin/python src/s30_rebuild_positions.py --phase1b

# Pre-period attempt
PM_DATA_ROOT=/tmp/phase1br-ece473-input \
  .venv/bin/python src/s14_design2.py --phase1b
```

The full run used symlinks under `/tmp/phase1br-ece473-input` that pointed raw
and interim inputs at the sibling worktree and processed output at
`data/processed` in this checkout. No sibling file was overwritten.

## 2. Baseline and test preservation

The README SHA-256 recorded in Phase 1B (`e0bd715bb918377970b8aaab480...`)
was inconsistent: the digest currently present in the repository and rechecked
for this report is
`e0bd715bb918377970b8bd0e7aaab480320e42e1fae094f927311c08b48f68e8`.
This matches the recorded Phase 1A README fingerprint. The apparent
Phase 1B inconsistency was a transcription ambiguity, not a README change.

The repository now contains 32 collected tests in the test modules. The
focused Phase 1B plus Phase 1A audit suite is 31 cases:
27 passed and 4 xfailed. The 32-test repository collection count differs
from the focused suite because it includes the separate data-inventory module.
The data-inventory test was not run because it rewrites its saved inventory
report and this checkout's real-data limitation is already represented by the
read-only sibling inventory.

Final focused command and result:

```text
.venv/bin/python -m pytest -q \
  tests/test_phase1b_accounting.py \
  tests/test_phase1a_audit_regressions.py

27 passed, 4 xfailed
```

The four xfails remain A04, A05, A09, and A10. Historical outputs, market lists,
configuration, and preregistration were unchanged. Key protected hashes were
rechecked, including `README.md`, `config.yaml`, the three key baseline output
tables/report, and the Phase 1B implementation.

## 3. Corrected locations and schema

Outputs are exclusively under:

```text
data/processed/corrected/phase1b.v1/{us,nonus,ge}/
    fills.csv.gz
    executions.csv.gz
    positions.csv.gz
    position_episodes.csv.gz
```

All reconstructed rows carry `schema_version = "phase1b.v1"`. Token IDs are
strings, timestamps are Unix seconds UTC, and fills/executions/positions use
the shared manifest in `src/position_accounting.py`.

The pre-period sample was initially unavailable. The offline attempt failed
because all 22 cached market trade pairs (`__taker.jsonl` and `__all.jsonl`)
were absent. They were subsequently recovered with a targeted collection of
the 22 condition IDs in `markets_pre.csv`; no existing 451-market cache was
collected or rewritten.

The targeted pull created 22 `.done` markers and reconstructed
75,473 fills, 73,090 executions, 8,529 wallet-market positions, and 12,208
position episodes under `data/processed/corrected/phase1b.v1/pre/`.

Machine-readable reconciliation is saved in:

- `output/audit/phase1br/reconciliation.json`
- `output/audit/phase1br/reconciliation_summary.csv`

## 4. Dataset coverage

| Sample | Markets | Wallets | Fills | Executions | Wallet-market positions | Episodes | Legacy positions |
|---|---:|---:|---:|---:|---:|---:|---:|
| US | 134 | 24,553 | 506,581 | 492,231 | 67,054 | 96,696 | 67,054 |
| Non-US | 197 | 53,136 | 869,130 | 833,126 | 104,975 | 141,269 | 104,975 |
| GE | 120 | 5,847 | 267,827 | 259,191 | 35,244 | 68,146 | 35,244 |
| Pre-period | 22 | 5,491 | 75,473 | 73,090 | 8,529 | 12,208 | Not preserved as legacy |

The real-data smoke reconstructed 2 Non-US markets, 2,850 fills, 2,713
executions, and 485 wallet-market positions.

Every saved legacy position key matched a corrected position key in all three
reconstructable samples. Fills and execution counts also match the legacy
processed tables exactly. There were no unmatched fill/execution record-count
discrepancies at the sample level.

## 5. A01 inventory diagnostics

| Sample | Terminal-incomplete | Path-incomplete | Only new path criterion | Affected wallets | Affected markets | Traded volume |
|---|---:|---:|---:|---:|---:|---:|
| US | 1,848 | 1,890 | 42 | 390 | 133 | $775,519.88 |
| Non-US | 2,571 | 2,612 | 41 | 483 | 190 | $3,748,915.71 |
| GE | 640 | 683 | 43 | 144 | 115 | $259,162.82 |
| Pre-period | 505 | 524 | 19 | 287 | 22 | $370,899.97 |

The path criterion flags 42 US, 41 Non-US, and 43 GE positions that the
terminal-only check missed. These are observed-path incompleteness findings,
not proof of missing economic activity. The implementation assumes observed
trades for the path only and does not infer transfers, splits, merges,
redemptions, or opening inventory.

Minimum observed inventory was zero or positive for most positions. Negative
1st-percentile / minimum tails were dominated by a small number of short
token balances, including a US minimum below -42,983 shares, a Non-US minimum
below -99,682 shares, and a GE minimum below -15,048 shares.

Same-timestamp ambiguity remains material. It affected 29,814 US groups
(79,287 executions), 51,696 Non-US groups (129,595 executions), and 19,515 GE
groups (46,496 executions). Reversing transaction-hash tie order changed
11,969 US, 26,451 Non-US, and 16,186 GE execution classifications. These
figures quantify sensitivity; they do not establish a canonical ordering.
Affected positions must be reviewed before exclusion.

## 6. A02 position episodes

| Sample | Opening | Increasing | Reducing | Closing | Reversing | Episodes |
|---|---:|---:|---:|---:|---:|---:|
| US | 79,409 | 236,286 | 130,281 | 28,968 | 17,287 | 96,696 |
| Non-US | 120,929 | 449,237 | 196,125 | 46,495 | 20,340 | 141,269 |
| GE | 51,728 | 94,558 | 68,370 | 28,117 | 16,418 | 68,146 |

Execution classification changed materially from the historical peak-direction
sign proxy:

| Sample | Fraction of executions reclassified | Wallets with HHI change | Markets with HHI change |
|---|---:|---:|---:|
| US | 10.38% | 1,509 | 129 |
| Non-US | 6.78% | 2,257 | 182 |
| GE | 19.42% | 482 | 120 |
| Pre-period | 8.91% | 556 | 21 |

The largest build quantity share and HHI distributions remain concentrated:
corrected median HHI was 1.0 for US and Non-US and 0.902 for GE. Median
episode count was 1 in all three samples, while the 99th-percentile episode
count ranged from 7 in Non-US to 16 in GE.

Legacy and corrected build-execution counts were similar for typical positions,
but episode-aware classification separates reversals and reductions. The
differences are intended methodological changes; the historical
`legacy_n_build_exec`, `legacy_build_hhi`, and `legacy_max_exec_share` fields
remain side by side for comparison.

No Test B re-estimation was performed.

## 7. A07 economic accounting

Historical gross PnL and gross capital reconcile exactly within corrected
tables in all three samples. Gross PnL, capital, and ROI preserve the historical
definitions.

Fee observations are unavailable for every wallet-market position in the
reconstruction:

- US: 67,054 unavailable; 0 complete
- Non-US: 104,975 unavailable; 0 complete
- GE: 35,244 unavailable; 0 complete

No missing fee was treated as zero. Conditional net PnL and net ROI are null.
No claim of net economic profitability is supported by these tables.

Peak within-market cash debit was available for 65,164 US, 102,363 Non-US,
and 34,561 GE positions. Peak cash quantiles included US up to $253,306,
Non-US up to $405,204, and GE up to $51,479. The median difference between
gross purchase capital and peak within-market cash debit was approximately
zero for reconstructable positions. Positive differences above the median
partly reflect sale proceeds reused inside the market.

The corrected implementation does not reconstruct external transfers,
complete-set splits/merges, redemptions, opening inventory, or wallet-level
reward attribution. It also does not establish order IDs. Peak cash debit is
not a wallet-wide or portfolio-wide capital requirement.

## 8. A08 pipeline consistency

US, Non-US, and GE reconstructed outputs use the same `phase1b.v1` manifest,
four-table structure, and corrected path convention. Historical fills,
executions, positions, and empirical outputs remain unchanged.

Downstream readers requiring explicit integration include `s07_build_measures`,
`s10_skill_and_informativeness`, `s14_design2`, `s17_nonus`,
`s26_wp6_general`, `s29_*`, and `s30_rebuild_positions`. These currently retain
historical default paths and should consume corrected tables only through a
separately approved corrected-analysis route.

## 9. Identified discrepancies and limitations

- Exact legacy/corrected fill, execution, and position counts are preserved;
  disagreement is not caused by dropped records.
- US, Non-US, and GE position-key coverage is complete: no legacy or corrected
  wallet-market key is unmatched.
- Incomplete-path findings arise from negative intermediate observed token
  inventory, with terminal inventory as a separate legacy criterion.
- Episode differences arise from exposure-before/exposure-after classification,
  reversal splitting, and corrected build quantities rather than fill-count loss.
- Same-timestamp hashes are not proven chain execution order. The
  reverse-hash sensitivity is bounded and should not be interpreted as a
  definitive alternative history.
- Pre-period reconstruction required a targeted collection because its
  cache was absent. The original 451-market caches were not touched.
- Fee, transfer, split, merge, redemption, and reward coverage is insufficient
  for net economic conclusions.

Representative real-data examples are encoded in
`output/audit/phase1br/reconciliation.json`; no position or wallet identifiers
are needed to infer the corrected result from the aggregate diagnostics.

## 10. Readiness recommendation

The accounting foundation is ready for Phase 1C **for US, Non-US, GE, and
pre-period accounting reconciliation and point-in-time investigation**, not
for net-return estimation or Test B re-estimation. Fee, transfer, split,
merge, redemption, and reward coverage remains insufficient. Path-incomplete
positions should be quantified as uncertainty and sensitivity cases rather
than automatically excluded.

Before Phase 1C statistical corrections, add a decision rule for same-timestamp
ties and document missing external activity. Then proceed with A03 and A04
only after that foundation is approved.

## 11. Proposed Phase 1C plan

1. **A03 — Point-in-time skill:** construct a decision-time score for every
   trade using only outcomes observable before that timestamp; preserve static
   historical skill as a comparator.
2. **A04 — Robust skill estimation:** replace or supplement unregularized
   `skill_t` with empirical-Bayes shrinkage, style-adjusted returns, category
   effects, and regularized priors fitted only on training observations.
3. Use chronological or event-block validation and finite-simulation
   permutation inference.
4. Quantify sensitivity to path-incomplete positions and same-timestamp
   tie conventions without silently excluding records.
5. Compare US, Non-US, GE, and pre-period results separately.
6. Do not re-estimate Q1 or active hypotheses until corrected position and
   timestamp coverage pass Phase 1C review.
