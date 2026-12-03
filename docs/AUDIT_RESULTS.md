# Phase 0 Empirical Pipeline Audit

**Scope:** Phase 0 only. This report independently checks every item in
[`CODE_AUDIT.md`](CODE_AUDIT.md) against the current code and local data. No
pipeline, methodology, preregistered hypothesis, or existing result was changed.
No data collector, live API pull, full rebuild, `run_all.sh`, or empirical
analysis was run. Small in-memory probes and read-only checks of existing data
were used where noted.

## Executive findings

The local rebuilt tables match the documented market, wallet, position, and
execution counts for all three samples. The main risks are not hypothetical:
position completeness is terminal-only; “building” activity is inferred from
trade sign rather than exposure change; and static resolution-date skill
splits expose a substantial share of evaluation fills to estimation outcomes
that had not yet resolved at the fill time. Raw `skill_t` remains numerically
unstable. Existing post-hoc EB/style results are useful diagnostics, but they
do not establish clean skill identification: their probability proxy differs
from s28's, their Monte Carlo p-values can be exactly zero, and their static
scores inherit the point-in-time problem.

The most important cross-pipeline defect is an order-dependent output schema:
s30 adds compatibility columns to the core position tables, while the
Non-US and GE legacy builders write to those same paths without those columns.
Running the legacy builders after s30 can therefore make the style-adjusted
s29 script fail on its required `entry_price` field.

All ten audit topics are classified below. The current evidence supports
correction and regression testing before any expanded roadmap work. It does not
support changing the preregistered conclusions or silently replacing the
historical results.

## Baseline and data inventory

| Item | Observed state |
|---|---|
| Current commit | `d289527`; `HEAD` equals `origin/main`. The feature branch is six commits ahead of its old tracking ref because it was fast-forwarded to main. |
| Git worktree | Existing local data are untracked: `data/raw/`, `data/processed/`, and `data/processed.zip`. They were not changed. A safety stash, `stash@{0}`, preserves the pre-fast-forward `.gitignore` edit; the current file matches `origin/main`, and the stash was left intact. |
| Saved market lists | US 134; Non-US 197; GE 120. IDs are unique, outcomes are present, and all have `resolution_ts > start_ts`. |
| Rebuilt US tables | 506,581 fills; 492,231 executions; 67,054 positions; 24,553 wallets; 65,206 terminal-complete and 1,848 flagged incomplete positions. |
| Rebuilt Non-US tables | 869,130 fills; 833,126 executions; 104,975 positions; 53,136 wallets; 102,404 terminal-complete and 2,571 flagged incomplete positions. |
| Rebuilt GE tables | 267,827 fills; 259,191 executions; 35,244 positions; 5,847 wallets; 34,604 terminal-complete and 640 flagged incomplete positions. |
| Raw trade files | 451 `.done` markers, 902 role JSONL files, 5,456 page-cache files; `data/raw/trades/` occupies about 4.21 GB. The marker count matches the 451 saved market-list rows, but per-ID matching and API completeness were not independently verified. |
| Price histories | `data/raw/prices.csv`, `prices_nonus.csv`, and `prices_ge.csv` are absent. Scripts that require these inputs cannot be reproduced from the current local data alone. |
| Source and outputs | 37 Python scripts under `src/`; 95 tracked files under `output/`. No tracked test files or repository test directory were found. |
| Dependencies | `requirements.txt` specifies minimum versions only (pandas >=2.2, NumPy >=1.26, matplotlib >=3.8, requests >=2.31, PyYAML >=6.0); there is no lock file. Local runtime: Python 3.13.1, pandas 3.1.2, NumPy 2.5.5, matplotlib 3.11.2, requests 2.34.2, PyYAML 6.0.4. |

`run_all.sh` is explicitly a full rebuild: it runs collectors and overwrites
processed tables and empirical outputs. It was not used. Its sequence does not
include s30 or either s29 script. The main-branch `.gitignore` does not ignore
`data/raw/` or `data/processed/`, so the local data appearing as untracked is
expected; do not use a blanket `git add .` to capture this audit.

### Preserved baseline fingerprints

These SHA-256 fingerprints were checked before adding this report. They make
the current empirical baseline identifiable; they do not prove that every
historical result can be regenerated without the absent price-history inputs.

| Baseline file | SHA-256 |
|---|---|
| `config.yaml` | `bb8744eccf4f985babbf2ee402cc0aa9eba421d3ab0dbbd0a1da01d460d69e6f` |
| `output/skill_and_informativeness.md` | `5ddb4203cfa7ce6884b2aba03e875ba50aec15b3396073dd4157d944ddc11272` |
| `output/extension_nonus.md` | `0df01a4c137afe98d6a3083babaa845dbbd2c3b4fc9ec727c54670372fa92e1b` |
| `output/wp6_general.md` | `f9bcc01eb77c618c22949f0cb78b250a997201070669a57a88dd7c8f07de9e06` |
| `output/s29_shrinkage_skill.md` | `e6e38a51b67e644142d1e0e69f7ca481c77f1e4dfde541dd4bdc907b10d43032` |
| `output/diagnostics_empirical_bayes.md` | `4f72558ba4976db63a9562cfed7e2a8a4f4833927997721ef1dc963d3da0f764` |
| `output/diagnostics_influence.md` | `848d4a0f324542abea390a13e16cd45ff44f670b8a554510f611f6cf68acc982` |
| `output/table_6_skill_persistence.csv` | `1eb42dd89a187550adb49e37c31c06b85fc9f0b2115c58bf3f4ff4487af22ccc` |
| `output/table_17a_nonus_q1.csv` | `67daed6a41b11d149a7cfe5bbef4e38b9245f678d2a7de6e5ce671a9fb54f929` |
| `output/table_25a_wp6_summary.csv` | `eb15c6484440e6aa13910ed718a7082e55842de983af1ee3237d62f855e8cc1e` |
| `output/table_28_s29_shrinkage.csv` | `01e3d69ba1afcfbda6d4b8c4de96d83f2315a30533aa3b1e3aa6450eb3896e7e` |

## Data lineage and rebuilt-table consumers

The main data path is:

1. `src/s01_collect_markets.py` selects and saves market lists under
   `data/interim/`; `src/s02_collect_trades.py` and `src/s03_collect_prices.py`
   collect raw trades and price histories.
2. `src/s05_build_fills.py` maps API rows to token outcomes and maker/taker
   roles, writing `fills.csv.gz`.
3. `src/s06_build_positions.py` groups fills into executions, then into
   wallet-market positions and writes `executions.csv.gz` and
   `positions.csv.gz`.
4. `src/s07_build_measures.py` splits by market resolution date, estimates
   `skill_t`, writes skill and evaluation-trade tables, and computes markouts
   from price history.
5. Sample-specific paths duplicate orchestration: `src/s17_nonus.py` rebuilds
   Non-US tables and measures; `src/s26_wp6_general.py` rebuilds GE tables and
   takes skill labels from US positions. `src/s30_rebuild_positions.py` uses
   the shared s05/s06 construction functions for all saved market lists, adds
   compatibility columns, and writes the same core table paths.

Direct readers of the rebuilt US core tables include s07, s08, s09, s10, s11,
s12, s14, s15, s16, s26, s27, s28, both s29 scripts, and `wp_common.py`.
Sample-aware loaders also read the Non-US and GE table paths. s17 and s26 are
not consumers of s30's outputs: they independently rebuild and overwrite
Non-US and GE tables, respectively. s30 writes only fills, executions, and
positions; it does not regenerate price histories, `wallet_skill.csv`,
`trades_eval.csv.gz`, or `wallet_measures.csv`.

The existing s29 shrinkage report shows that conclusions differ by measure
and sample: the US EB Q1 rank correlation is -0.028, while Non-US style
adjusted correlations are 0.550 (unshrunk) and 0.621 (EB). These are existing
post-hoc results, not fresh audit estimates. The report itself says its
style-only probability proxy is entry-price-based rather than s28's
24-hour-price-history null. Some reported permutation p-values are `0.000`;
the implemented fraction-of-draws calculation does not apply the finite
simulation correction. Interpret these results as diagnostic evidence only
until the data and inference issues below are addressed.

## Independent issue assessment

### A01 — Token inventory and position completeness

**Status: Confirmed.** `src/s06_build_positions.py:51-56` computes token
balances only at the end and flags a position only if a terminal balance is
negative. It does not calculate the minimum path inventory. A synthetic
sell-100 / buy-100 position returns `incomplete = 0`, despite the observed
history starting with a short token balance. A terminal-zero balance therefore
does not establish complete economic history.

**Correction and tests:** retain terminal completeness as a separate field;
track each outcome token's cumulative balance and minimum, with deterministic
ordering for same-timestamp components. Distinguish path from terminal
incompleteness and do not infer missing transfers or acquisition cost. Test
buy/sell, sell-before-buy, multiple outcomes, simultaneous components,
transfer/split/merge activity when available, and floating-point tolerance.
Measure affected positions, wallets, volume, and downstream results before
excluding anything.

### A02 — Position-building and order-splitting classification

**Status: Confirmed.** `src/s06_build_positions.py:46-48,62-65` chooses the
sign of peak net outcome-0 exposure, then counts every execution with that
sign as “building.” A synthetic +100, -150, +25 sequence records two
positive-direction build executions, although the last +25 reduces the
existing short exposure. `build_executions` groups by transaction, token,
side, and role (`:33-41`), not by economic order.

**Correction and tests:** classify quantity from exposure immediately before
and after each execution; split reversals into closing and opening portions,
and construct episodes. Keep current wallet-market metrics as historical
comparators. Test partial/full closure, reopening, reversals, ties, and
simultaneous events. Treat order splitting as a proxy unless actual order IDs
are validated.

### A03 — Point-in-time skill and look-ahead

**Status: Confirmed and quantified.** `src/s07_build_measures.py:87-90,93-110`
estimates skill from markets resolved in the first split and attaches it to
all later-resolution market trades, without requiring the estimation outcomes
to have resolved before each trade. Using the existing positions and fills,
the configured minimum of five markets, and `resolution_ts` as the outcome
availability proxy:

| Sample | Scored wallets | Non-self evaluation fills for scored wallets | Fills where at least one estimation outcome resolved later | Affected wallets | Evaluation markets affected |
|---|---:|---:|---:|---:|---:|
| US | 1,130 | 140,630 | 38,631 (27.47%) | 634 | 61 of 67 |
| Non-US | 745 | 150,123 | 73,397 (48.89%) | 422 | 75 of 118 |

This is a direct overlap check, not an estimate of bias magnitude. Actual
outcome-publication and ingestion times may differ from `resolution_ts`.

**Correction and tests:** compute score snapshots as of each decision time,
using only outcomes observable by then, and fit priors without future
observations. Test overlapping markets, delayed availability, unseen wallets,
and equal timestamps. Report changes to wallet rank/tercile and downstream
coefficients.

### A04 — Numerically unstable skill scores

**Status: Confirmed; partly diagnosed, not fixed in the legacy measure.**
`src/s07_build_measures.py:64-75` divides mean ROI by its standard error and
drops exactly-zero-SD wallets while retaining arbitrarily small positive SD.
The existing diagnostics report 13 US and 73 Non-US estimation wallets with
`|skill_t| > 1e6`; `diagnostics_influence.md` also documents floating-point
noise at the extremes. The alternative EB code in
`src/s29_empirical_bayes_persistence.py:32-58` floors between-wallet variance
at zero. Its Q1 labels still use `rank(method="first")`
(`:81-96`), which breaks ties arbitrarily for terciles. When the prior
variance is zero, all EB scores tie; that case must remain “not estimable,”
not be force-ranked.

**Correction and tests:** preserve raw `skill_t` for historical comparison;
use validated shrinkage or held-out style-adjusted returns for new measures.
Report score degeneracy and avoid arbitrary terciles on tied values. Test
identical and near-identical ROI, one wallet, outliers, zero prior variance,
and correlated event exposure. Compare rankings and test-period gaps.

### A05 — Stale prices and markouts

**Status: Confirmed; current data prevent a fresh magnitude check.**
`src/s07_build_measures.py:45-60` performs backward `merge_asof` without a
maximum age and substitutes terminal payoff when the requested horizon crosses
resolution. `src/wp_common.py:63-71` also has no age tolerance. The local
price-history files expected by s07, s17, and `wp_common.py` are absent, so the
saved markouts cannot be reproduced from this checkout without obtaining the
appropriate source data. A small synthetic probe confirmed an old reference
price is accepted for the one-hour target.

**Correction and tests:** keep matched timestamp/age and resolution
substitution as explicit fields; add a documented tolerance and separate
strict pre-resolution markouts from resolution-substituted outcomes. Test
stale, missing, pre-trade, exact-target, and post-resolution references.
Re-estimate C24h and maker adverse-selection results only after price-history
coverage is restored and audited.

### A06 — Correlated outcomes and style-only permutations

**Status: Confirmed.** `src/s28_permutation.py:64-90` uses the last available
price at least 24 hours before resolution, substitutes 0.5 when absent, and
draws one shared uniform per event against each market's individual
probability. This can produce incoherent outcomes for mutually exclusive or
complementary contracts. The p-value is the raw exceedance fraction
(`:81-88`), so zero is possible. s29 uses a different, capital-weighted
entry-price proxy (`src/s29_empirical_bayes_persistence.py:223-247,282-287`); the
existing s29 report explicitly says it is not an exact reproduction of s28.
The existing reports contain zero permutation p-values.

**Correction and tests:** define event-level outcomes and derive linked
contract legs coherently where data permit; preserve an independent-market
comparator and label null assumptions. Use `(1 + exceedances) / (B + 1)` and
report B/exceedances. Test complementary/mutually exclusive contracts,
missing/degenerate probabilities, and observed-outcome reconstruction. Do not
interpret a style-only null as proof of private information or as eliminating
every style explanation.

### A07 — PnL, fees, capital, and executability

**Status: Confirmed omissions; full net-return impact requires more data.**
`src/s06_build_positions.py:51-56,73-76` calculates `pnl = cash + payoff` and
capital as USDC spent on buys. It does not subtract fees or include rewards,
transfers, or a peak-capital convention. The existing on-chain check verified
1,246 US fill rows from 500 sampled transactions (99.8% matched and direction
agreement was 100%), but recorded 308.04 USDC-equivalent fee units that are not
deducted from PnL. It is a stratified US sample, not a full-cohort or
Non-US/GE reconciliation; the exact v1 fee formula was not verified.

**Correction and tests:** preserve current gross measures and add clearly
named net/accounting-coverage fields only for observed, attributable
components. Define cash/inventory/capital semantics before calculating peak
capital or net ROI. Test fee-paying trades, capital reuse, complete sets,
multiple simultaneous positions, and unattributed rewards. Do not allocate
wallet-level rewards to markets without evidence.

### A08 — Cross-pipeline consistency

**Status: Confirmed.** s30 writes compatibility columns including
`entry_price` and `complete` (`src/s30_rebuild_positions.py:180-187,231-250`).
The Non-US builder writes to the same `data/processed/nonus/` paths using
`src/s17_nonus.py:134-155`; the GE builder calls that builder from
`src/s26_wp6_general.py:57-70`. These legacy position schemas do not add
s30's compatibility columns. The shrinkage script requires and reads `entry_price`
(`src/s29_shrinkage_skill.py:56-75,155-175`), so running s17 or s26 after s30
can leave a schema that prevents the style analysis from loading. Which
schema is on disk is therefore run-order dependent.

**Correction and tests:** establish one authoritative versioned builder and
validate every consumer schema before replacing outputs. Keep historical
reproduction available without silently overwriting the canonical rebuilt
tables. Test all three sample schemas, run-order independence, and downstream
loading in a temporary directory. Also compare economic meaning—not just
column names—of ROI, capital, entry price, and completion fields.

### A09 — Sample selection and timestamp validity

**Status: Confirmed retrospective selection; prospective interpretation is
not valid without redesign.** `src/s01_collect_markets.py:58-73,154-188` uses
`closed_ts` (falling back to `end_ts`) as `resolution_ts`, selects cleanly
resolved binary markets, and applies lifetime, scheduled-market, topic, and
volume-related criteria. This is coherent for the stated retrospective
resolved-market sample, but uses eventual outcomes and final market history;
it is not a point-in-time eligible universe for forecasting or deployment.
The current saved market lists have unique IDs, nonmissing winners, and
positive start-to-resolution intervals. That does not validate when outcomes
became publicly knowable or when timestamps were ingested.

**Correction and tests:** document actual, scheduled, and outcome-availability
times separately; retain exclusion reasons and sample-flow counts. Future
forecasting samples must use eligibility and features observable at inclusion
time. Test seconds/milliseconds, time zones, early/late closure, canceled
markets, and post-resolution trades.

### A10 — Data collection and execution integrity

**Status: Partial verification; full integrity requires additional
reconciliation.** The raw directory has 451 `.done` markers, matching the
total saved-list row count; their per-market correspondence was not verified.
US `build_log.json` records zero unknown tokens, bad price/size rows, and
markets without trades. `src/s02_collect_trades.py:26-50` paginates with a
cursor but deletes a market's partial role file before a retry; it is
restartable by re-pulling, not page-resumable. s30 has page-cache/rebuild
logic (`src/s30_rebuild_positions.py:62-142`) but its smoke check validates
only a two-market sample and selected schema/flags (`:286-313`); it does not
prove full-sample equivalence or on-chain completeness.

`src/s05_build_fills.py:41-52` drops exact normalized duplicates from taker
rows before matching maker rows. The available US on-chain sample is strong
but does not establish that every dropped duplicate is a transport duplicate,
nor does it cover all Non-US/GE rows. Therefore duplicate legitimacy,
pagination completeness across the full API history, and cross-sample chain
reconciliation remain data-dependent rather than confirmed defects.

**Correction and tests:** retain page/cursor checkpoints; report raw versus
normalized/deduplicated counts and duplicate keys; validate token mapping,
units, ordering, and maker/taker direction across all cohorts. Expand
reconciliation with stratified transaction samples and explain all residual
mismatches. Do not change duplicate handling until legitimate repeated fills
can be distinguished from API duplication.

## Additional findings beyond the listed issues

1. **Report-instruction drift:** the current
   `.github/copilot-instructions.md:34` says a root `copilot-instructions.md`
   contains restrictions, but that root file is absent on current HEAD. The
   historical version was read before the requested fast-forward. Clarify or
   remove the stale reference so later audits do not mistake a missing file
   for current policy.
2. **Market-list collection is not failure-atomic:** s01 truncates its raw
   market response file before fetching (`src/s01_collect_markets.py:74`).
   An interrupted collection can destroy the prior raw response; write to a
   temporary file and replace only after a successful complete fetch.
3. **Reproduction environment is not pinned:** dependencies are lower bounds,
   with no lock or test suite. Record a tested environment and add small
   deterministic regression tests before changing accounting or score
   construction.
4. **Existing diagnostic status is not a corrected result:** the EB/style
   reports are post hoc and use static splits. They can support prioritization
   but should not replace preregistered results or be presented as a
   point-in-time validation.

## Prioritized implementation plan for review

This is a proposed sequence, not authorization to implement it in this audit.
It preserves the preregistered hypotheses and original output tables.

1. **Freeze reproducibility and data integrity:** preserve this baseline,
   validate raw/API coverage and timestamps (A09/A10), and establish
   deterministic tests/fixtures without live collection.
2. **Correct accounting foundations:** track token inventory paths (A01) and
   define gross/net PnL, fees, and capital measures (A07). Report exclusions
   and impacts before applying them.
3. **Repair position episodes:** derive opening/reducing/closing/reversal
   quantities and recompute build concentration metrics (A02).
4. **Unify builders and output schemas:** make US, Non-US, and GE builds
   consume the same accounting implementation; version outputs and test
   consumer compatibility (A08).
5. **Make skill point-in-time:** estimate wallet scores and priors only from
   resolved/available outcomes at each evaluation timestamp (A03).
6. **Stabilize skill identification:** retain raw `skill_t` only for
   comparability; validate EB and price/style residual measures, tie behavior,
   and event dependence on held-out data (A04).
7. **Repair markouts:** restore and validate source price histories, enforce
   price-age rules, separate strict horizons from resolution substitution,
   then re-estimate affected outputs (A05).
8. **Rebuild permutation inference:** use coherent linked-event outcomes,
   harmonized probability references, and finite-simulation p-values (A06).
9. **Run only affected empirical analyses:** report original and corrected
   estimates, uncertainty, sample sizes, wallet/tercile changes, and whether
   each conclusion changes. Keep original results and preregistration intact.

The recommendation is to review this prioritization before any corrections or
re-estimation. No expanded roadmap stage should begin until the foundational
accounting, point-in-time, and reproducibility issues are either corrected or
explicitly accepted as limitations.
