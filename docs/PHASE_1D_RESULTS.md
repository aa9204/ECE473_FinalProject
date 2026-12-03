# Phase 1D: A05 Markouts and A06 Statistical Inference

## 1. Scope and stop point

Phase 1D audited markout matching and Monte Carlo permutation p-values.
It preserved historical output builders and Phase 1B/Phase 1C versioned
outputs. It did not re-estimate any confirmatory hypothesis, collect data,
modify the preregistration, or begin Phase 1E.

## 2. A05 — Original defects

`src/s07_build_measures.py::add_markouts` used `pd.merge_asof(...,
direction="backward")` with no maximum reference-age limit. It therefore
accepted arbitrarily stale prices. It also replaced every horizon beyond
resolution with `outcome0`, while not explicitly recording target versus
matched timestamps or markout source. The existing reference fallback could
mix public price history and execution prices, making "midpoint" descriptions
potentially misleading.

The available repository data are sufficient to identify executed
transaction prices, but do not contain a retained public price-history or
order-book midpoint cache in the active checkout. Correct forward diagnostics
must therefore be labeled as **transaction-price markouts**, not midpoint or
executable-quote markouts.

## 3. A05 — Corrected methodology

Added `src/markout_inference.py::add_markouts_versioned` and
`match_forward_price`.

- Match only observations at or before each horizon target timestamp.
- Record `markout_target_ts`, `markout_actual_ts`, and timestamp distance.
- Preserve missing matches and stale matches as missing.
- 1-hour primary tolerance: 15 minutes.
- 24-hour primary tolerance: 2 hours.
- Alternative tolerances: 30 minutes and 4 hours.
- Resolution markouts continue to use the realized `outcome0` and are kept
  distinct from forward matched-price markouts.
- Purchases and sales use `dir0`; outcome-1 prices remain outcome-0
  complementary exposure through existing `p0` construction.
- Forward markouts are evaluation outcomes and are not eligible inputs to
  contemporaneous Phase 1C skill construction.

The historical `add_markouts` remains unchanged for historical reproducibility.
The versioned implementation is additive and explicitly records source and
matching assumptions.

## 4. A06 — Original defects and corrected inference

Monte Carlo permutation scripts used empirical p estimates of
`count(stat >= observed) / B`, which can be exactly zero. The corrected finite
estimate is `(b + 1) / (B + 1)`.

Linked-market dependence is handled at the `event_slug` level for the shared
event draws already implemented by s28, s29 empirical-Bayes persistence, and
s29 shrinkage diagnostics. Independent-leg draws remain available only for
their explicitly labeled robustness interpretation. Wallet repetition is not
collapsed when constructing holdings or test-period outcomes; a wallet is
evaluated after aggregation across its repeated observations as appropriate to
the existing statistic.

Event-block bootstrap support was added in `markout_inference.py`. It resamples
entire event clusters with replacement, keeping linked legs and repeated
observations within a selected event together. It is not a substitute for
wallet-cluster inference where the wallet is the actual observational unit.

The following relevant scripts were corrected to use finite p-values:

- `src/s28_permutation.py`
- `src/s29_empirical_bayes_persistence.py`
- `src/s29_shrinkage_skill.py`
- `src/s27_wp6_robustness.py`

The existing event-cluster bootstrap in s22 already resamples whole events
with replacement and remains separated as a post hoc diagnostic.

## 5. Files changed

| File | Change |
|---|---|
| `src/markout_inference.py` | New versioned matching and finite-p-value helpers |
| `src/s32_phase1d_diagnostics.py` | Real-data transaction-price diagnostic runner |
| `src/s28_permutation.py` | Finite Monte Carlo p-value |
| `src/s29_empirical_bayes_persistence.py` | Finite Monte Carlo p-value |
| `src/s29_shrinkage_skill.py` | Finite Monte Carlo p-value |
| `src/s27_wp6_robustness.py` | Finite common-shock permutation p-value |
| `tests/test_phase1d_markouts_inference.py` | Synthetic Phase 1D regressions |
| `tests/test_phase1a_audit_regressions.py` | Converted A05 stale-reference test to the corrected implementation |
| `docs/PHASE_1D_RESULTS.md` | This report |

## 6. Regression tests

The focused suite was run with:

```text
.venv/bin/python -m pytest -q \
  tests/test_phase1d_markouts_inference.py \
  tests/test_phase1a_audit_regressions.py \
  tests/test_phase1b_accounting.py \
  tests/test_phase1c_dynamic_skill.py
```

Result: **48 passed, 3 xfailed**.

Synthetic coverage includes exact timestamp matches, stale/missing observations,
irregular spacing, matching-window boundaries, purchase/sale and
complementary-outcome directions, resolution markouts, linked-event cluster
resampling, repeated-wallet accounting, nonzero finite p-values, fixed-seed
reproducibility, and compatibility with Phase 1B/1C suites.

The three xfailed tests remain pre-existing unrelated expected failures:
A04 Phase 1A regularization, A09, and A10. A05 is no longer an expected
failure.

## 7. Real-data diagnostics

The full cached execution tables were used for the diagnostic pass. Forward
markouts use the latest execution `p0` at or before the target timestamp, but
the output never represents these observations as order-book midpoints or
executable quotes.

| sample | tolerance | horizon | trade rows | markets | event clusters | matched | missing | coverage |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| US | primary | 1h | 198,566 | 134 | 74 | 84,115 | 114,451 | 42.36% |
| US | primary | 24h | 198,566 | 134 | 74 | 134,753 | 63,813 | 67.86% |
| US | alternative | 1h | 198,566 | 134 | 74 | 112,350 | 86,216 | 56.58% |
| US | alternative | 24h | 198,566 | 134 | 74 | 155,025 | 43,541 | 78.07% |
| Non-US | primary | 1h | 334,369 | 197 | 99 | 171,703 | 162,666 | 51.35% |
| Non-US | primary | 24h | 334,369 | 197 | 99 | 258,396 | 75,973 | 77.28% |
| Non-US | alternative | 1h | 334,369 | 197 | 99 | 213,087 | 121,282 | 63.73% |
| Non-US | alternative | 24h | 334,369 | 197 | 99 | 288,091 | 46,278 | 86.16% |
| GE | primary | 1h | 101,227 | 120 | 85 | 27,860 | 73,367 | 27.52% |
| GE | primary | 24h | 101,227 | 120 | 85 | 41,176 | 60,051 | 40.68% |
| GE | alternative | 1h | 101,227 | 120 | 85 | 39,004 | 62,223 | 38.53% |
| GE | alternative | 24h | 101,227 | 120 | 85 | 53,752 | 47,475 | 53.10% |

Primary matched timestamp ages range as follows:

| sample | horizon | p50 age | p95 age | max age |
|---|---:|---:|---:|---:|
| US | 1h | 208s | 800s | 900s |
| US | 24h | 1,492s | 6,182s | 7,200s |
| Non-US | 1h | 144s | 772s | 900s |
| Non-US | 24h | 861s | 5,876s | 7,200s |
| GE | 1h | 177s | 792s | 900s |
| GE | 24h | 2,406s | 6,654s | 7,200s |

The detailed CSV is
`output/phase1d/phase1d_markout_diagnostics.csv`.

## 8. Statistical feasibility and limitations

- The event-block bootstrap is computationally practical for these sample
  sizes because it only resamples market/event membership.
- Monte Carlo event-shared outcome draws are practical at the existing
  1,000-simulation scale.
- The GE sample has 85 distinct event labels for 120 markets; inference should
  be interpreted as cluster-limited rather than market-wide independent
  evidence.
- US and Non-US have 74 and 99 event clusters respectively.
- Wallet repeated observations are common and must remain within the wallet
  aggregation unit used by the test statistic. They must not be independently
  permuted unless the stated null permits it.
- Linked contract legs share underlying event outcomes and must not be
  resampled independently in primary event-block or shared-outcome procedures.
- The retained data do not establish midpoint availability or order-book
  liquidity at decision time. No collected order book can validate an
  executable fill or spread.
- Missing forward markouts remain missing; they are not backward- or
  zero-imputed.
- No confirmatory result or verdict changed in this phase.

## 9. Readiness for Phase 1E

Phase 1D is complete. The versioned markout matcher, finite Monte Carlo
p-value, event-cluster resampling support, synthetic tests, and real-data
diagnostics are ready for review. Phase 1E was not started.
