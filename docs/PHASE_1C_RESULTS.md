# Phase 1C: A03 and A04 Results

## 1. Scope and stop point

Phase 1C implemented point-in-time and robust empirical-Bayes wallet skill
specifications for the US, Non-US, General Election, and pre-period samples.
It preserved historical outputs and the original pre-period (Design 2) market
structure. No additional data was collected, no confirmatory hypothesis was
re-estimated, and no verdict is reported for Q1 or any active core test.

The corrected Phase 1B pre-period accounting tables are now part of the
versioned Phase 1C inputs:

- `data/processed/corrected/phase1b.v1/pre/fills.csv.gz`
- `data/processed/corrected/phase1b.v1/pre/executions.csv.gz`
- `data/processed/corrected/phase1b.v1/pre/positions.csv.gz`
- `data/processed/corrected/phase1b.v1/pre/position_episodes.csv.gz`

The implementation is in `src/s31_dynamic_skill.py`, with synthetic
regression coverage in `tests/test_phase1c_dynamic_skill.py`.

## 2. Outcome-availability convention

The point-in-time join uses `closed_ts` where it is present and
`resolution_ts` only as the fallback. It never uses `end_ts` as the outcome
availability timestamp.

The recovered pre-period market table has 22 markets. Their
`closed_ts` and `resolution_ts` values agree exactly for all 22 markets.
Their outcomes are available from 2026-01-13 through 2026-04-29 UTC.
The scheduled `end_ts` is not used for eligibility.

All skills are computed only from market-position observations whose outcome
availability timestamp is strictly before the corresponding decision timestamp.
Same-timestamp outcomes are excluded.

## 3. Specifications

### Fixed pre-period specification

The fixed specification estimates an empirical-Bayes posterior once from the
recovered January-April 2026 pre-period positions, using at least five
eligible pre-period markets per wallet. The original unregularized
`skill_t` statistic is not replaced in historical outputs.

The fixed table contains 184 eligible wallets. Their eligible historical
market counts range from 5 to 22:

| Statistic | Historical markets |
|---|---:|
| Mean | 8.15 |
| Median | 7 |
| 25th percentile | 5 |
| 75th percentile | 9 |
| 95th percentile | 16 |
| Maximum | 22 |

The fixed pre-period prior mean is `0.11818447092310304`. Between-wallet
variance and sampling variance are retained in the output.

### Rolling point-in-time specification

The rolling specification starts with a pre-period-only empirical-Bayes prior
and updates each wallet's mean and sample variance using positions with
verified outcome availability strictly before each fill-level decision
timestamp. It requires at least three eligible historical market observations.

The rolling prior is intentionally based only on the pre-period training
observations. The rolling wallet histories use the union of the pre-period
and the corresponding evaluation sample, but a later market outcome cannot
enter its wallet score until `closed_ts` (or fallback `resolution_ts`) is
earlier than the trading timestamp.

## 4. Wallet overlap and score coverage

| Sample | Markets | Positions | Wallets | Wallet overlap with pre-period | Fixed pre-period score overlap |
|---|---:|---:|---:|---:|---:|
| US | 134 | 67,054 | 24,553 | 1,868 | 168 |
| Non-US | 197 | 104,975 | 53,136 | 2,271 | 176 |
| GE | 120 | 35,244 | 5,847 | 619 | 117 |
| Pre | 22 | 8,529 | 5,491 | 5,491 | 184 |

The fixed overlap is the number of evaluation-sample wallets that also meet
the fixed pre-period minimum of five eligible markets. The full pre-period
position table contains 5,297 wallets after the corrected completeness and
capital eligibility filters used to estimate skill.

Rolling point-in-time coverage among unique wallet-timestamp decisions is:

| Evaluation sample | Unique decisions | Covered decisions | Coverage |
|---|---:|---:|---:|
| US | 424,656 | 215,284 | 50.70% |
| Non-US | 684,305 | 295,044 | 43.12% |
| GE | 221,047 | 41,256 | 18.66% |

The median eligible historical observation count among covered rolling
decisions is 14 for US, 13 for Non-US, and 9 for GE.

## 5. Cache and pagination verification

The pre-period cache audit checked all 22 market condition IDs for:

- presence of `.done`,
- presence of both taker and all-trade JSONL files,
- JSONL parseability,
- nonempty taker and all-trade caches,
- retained page metadata.

Results:

- 22 markets have `.done` markers.
- 22 markets have both trade files.
- 75,473 all-trade cache rows and 31,183 taker cache rows are present.
- No missing files, empty files, or invalid JSONL lines were found.
- No `.pages`/page-checkpoint metadata is retained for these caches.

Therefore, final-cache integrity is verified, but independent pagination
completeness cannot be proved from the retained artifacts alone. The report
marks `pagination_complete = false` and does not infer completeness from
`.done` markers. No live recollection or pagination replay was performed.

## 6. Outputs

- `output/phase1c/fixed_pre_skill.csv`
- `output/phase1c/wallet_overlap_summary.csv`
- `output/phase1c/us_rolling_skill.csv`
- `output/phase1c/non_us_rolling_skill.csv`
- `output/phase1c/ge_rolling_skill.csv`
- `output/phase1c/pre_cache_audit.json`

The historical tracked rolling files above remain unchanged. The targeted
leakage correction is versioned separately as:

- `output/phase1c/us_rolling_skill_point_in_time_v2.csv`
- `output/phase1c/non_us_rolling_skill_point_in_time_v2.csv`
- `output/phase1c/ge_rolling_skill_point_in_time_v2.csv`
- `output/phase1c/*_rolling_style_skill.csv`
- `output/phase1c/*_minimum_history_diagnostics.csv`
- `output/phase1c/*_availability_sensitivity.csv`
- `output/phase1c/accounting_eligibility_diagnostics.csv`

## 7. Tests and validation

The focused Phase 1C and Phase 1B accounting regressions pass:

- `19 passed` across `tests/test_phase1c_dynamic_skill.py` and
  `tests/test_phase1b_accounting.py`.

The synthetic tests verify:

- scheduled `end_ts` is not used as outcome availability,
- fixed pre-period skill is restricted to eligible pre-period observations,
- rolling skill excludes post-outcome observations,
- cache audits reject missing files and invalid JSON,
- the Phase 1B corrected schema remains deterministic.

## 8. Methodological limitations

- The available market table may not contain external outcome-publication or
  ingestion timestamps. `closed_ts` is the strongest documented availability
  proxy, while `resolution_ts` is a fallback.
- Retained trade caches do not include page-level pagination checkpoints, so
  completeness beyond final-file existence cannot be independently established
  without recollection.
- Gross corrected position ROI is used; fee and external-activity accounting
  remain insufficient for net economic conclusions.
- Fixed pre-period coverage is sparse for most evaluation wallets, and rolling
  coverage is lowest in the GE sample.
- Historical outputs remain unchanged. This report is descriptive and
  preparatory; it does not establish persistent skill or alter preregistration.

## 9. Targeted Phase 1C completion audit

### 9.1 Prior-leakage boundary

The earliest evaluated fill-level decisions are:

| Sample | Earliest decision (UTC) | Latest pre-period outcome availability (UTC) |
|---|---|---|
| US | 2025-07-10 23:31:47 | 2026-04-29 22:16:38 |
| Non-US | 2025-05-28 19:17:22 | 2026-04-29 22:16:38 |
| GE | 2025-12-17 02:38:43 | 2026-04-29 22:16:38 |

The historical fixed pre-period table remains a fixed descriptive specification:
it uses the recovered January-April 2026 pre-period observations with at least
five eligible markets. It is not applied to an evaluation decision unless all
of the fixed prior observations are temporally available before that decision.

Rolling gross and style specifications now estimate population prior moments
separately for each decision using only prior positions whose
`closed_ts`/`resolution_ts` fallback is strictly before that decision timestamp.
Wallet histories additionally require strict backward-looking availability and
deduplicate `(wallet, condition_id)` observations. No unresolved outcome is
eligible. Same-timestamp outcomes are excluded.

This targeted correction replaces the earlier fixed pre-period moments in the
rolling score implementation with decision-time moments. The fixed
`fixed_pre_skill.csv` remains unchanged and is retained only as the Phase 1C
fixed-pre-period specification.

### 9.2 Gross and style-adjusted specifications

Gross EB skill retains the Phase 1C return definition:

- Return is gross position ROI, `gross_roi` when present and otherwise `roi`.
- Gross capital is `gross_capital` when present and otherwise `capital`.
- Eligibility requires accounting completeness and positive gross capital.
- The wallet mean is the unweighted mean across eligible distinct markets.
- Sampling variance is within-market-return variance divided by market count.
- Prior mean is the unweighted mean of eligible wallet means.
- Between-wallet variance is observed wallet-mean variance minus average
  sampling variance, floored at zero.
- Posterior mean is
  `prior_mean + (tau2 / (tau2 + sampling_variance)) * (wallet_mean - prior_mean)`.

The style-adjusted specification is a separate, versioned
`rolling_entry_price_decile_style_adjusted_v1` specification. It uses
pre-period-only entry-price decile benchmarks:

1. Fit decile cutpoints and bucket mean gross ROI only from eligible
   pre-period positions.
2. Apply the trained cutpoints unchanged to live decision-time histories.
3. Compute `style_roi = realized gross ROI - expected bucket mean ROI`.
4. Fit the rolling EB prior and wallet style residual moments using only
   temporally eligible historical observations.

This implements the existing repository's entry-price/style benchmark, rather
than introducing category or market-liquidity controls that are not already
supported by the position-level design. Entry price and historical outcome
returns are never fitted from future observations. The style result is
preserved separately from gross EB skill and is not used to overwrite the
historical output tables or preregistered results.

### 9.3 Minimum-history and event dependence

The output
`output/phase1c/*_minimum_history_diagnostics.csv` reports coverage for
minimum histories of 3, 5, 10, and 20 distinct markets, plus covered wallets,
median history size, median and mean distinct underlying events, and a
descriptive market-level variance diagnostic.

The existing 3-market rolling threshold is the low-history eligibility floor
for point-in-time wallet score coverage. The fixed pre-period threshold remains
5 markets because that specification was preregistered for the fixed prior.
The 10- and 20-market rows are sensitivity thresholds, not stronger research
findings or a change to the established Phase 1C split.

Related markets in a single event are counted separately as markets but also
reported by distinct event. They must not be treated as independent effective
observations unless a separate cluster/event model justifies that assumption.
The empirical-Bayes sampling variance in this implementation remains
market-based and therefore is an upper-confidence specification when outcomes
within an event are correlated.

### 9.4 Availability sensitivity

`closed_ts` and `resolution_ts` are the only observed availability proxies.
No external outcome-publication timestamp is available. All four market tables
have 100% `closed_ts` coverage in the recovered data; no fallback or missing
availability is present in the primary/pre-period samples.

Additional 1-hour, 24-hour, and 48-hour delays are sensitivity assumptions
only. They are applied after the availability proxy and excluded when the
delay makes an outcome unavailable at the fill timestamp. Reports are written
to `output/phase1c/*_availability_sensitivity.csv`.

### 9.5 Accounting, eligibility, and coverage

Eligibility is positive gross capital plus the Phase 1B accounting-complete
flag; the gross corrected tables are used. The legacy `incomplete` flag is not
the authority for new eligibility. Fee/net fields are not used because observed
fee coverage is incomplete. Path-incomplete positions remain available for gross
performance sensitivity but are separated in the accounting diagnostics.

The output
`output/phase1c/accounting_eligibility_diagnostics.csv` reports position,
wallet, accounting-incomplete, and capital exclusion counts. Insufficient
history remains coverage status, not a skill conclusion. Covered wallets and
covered decision rows are also distinguished in the existing and new outputs.

### 9.6 Regression and preservation status

The targeted suite now contains 25 passing tests across
`tests/test_phase1c_dynamic_skill.py` and
`tests/test_phase1b_accounting.py`. Added regressions cover:

- fixed and fallback outcome availability;
- per-decision population-prior temporal eligibility;
- unresolved and same-timestamp outcomes;
- duplicate `(wallet, condition_id)` observations;
- future wallet observations;
- outcome-delay sensitivity;
- entry-price style fitting and the finite/zero-variance fallback;
- minimum-history threshold coverage;
- cache and accounting determinism.

No preregistration, historical output table, confirmatory Q1/Test B result, or
active core-test verdict was changed.
