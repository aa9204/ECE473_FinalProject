# Phase 1E — Supplementary Estimator Robustness

## Scope and preservation

This is a supplementary, exploratory Phase 1E analysis. It does not replace
the validated results in `docs/PHASE_1E_RESULTS.md`, alter the preregistration,
or begin Stage 2. Historical output paths remain unchanged. The runner is
`src/s34_phase1e_estimator_robustness.py`; its outputs are isolated in
`output/phase1e/robustness/`.

The original repository state was `c57fbcbfe4aa4e1cfc61b7129b6d81c51805c4c4`
on `main`. Analyses use cached, corrected Phase 1B `phase1b.v1` position and
execution data; no data were recollected.

## Design and estimators

For each fixed sample, markets are chronologically split by resolution time
(US and GE: 50%; Non-US: 40%, matching the established non-US split). The
training data require corrected `complete` positions with positive gross
capital and at least five distinct historical markets per wallet. Evaluation
positions require at least three eligible markets per wallet and an entry
strictly after that wallet's latest training outcome-availability timestamp
(`closed_ts`, with `resolution_ts` as fallback). This retains the existing
point-in-time rule and avoids using a future close as an outcome timestamp.
Rolling results use the previously generated Phase 1C point-in-time gross-EB
scores, matched to position entry timestamps; the rolling minimum history is
three markets. Every fixed comparison uses the same held-out wallet target
and chronological evaluation positions. Collapsed/constant estimators are
reported as non-estimable and do not determine the comparison sample.

The fixed estimators are historical mean market ROI; the original mean-ROI
t-statistic; equal-weight gross-ROI empirical Bayes; 1/99 and 0.5/99.5
training-only winsorized EB; capital-weighted ROI EB; entry-price-adjusted
EB; and entry-price-adjusted EB with the two winsorization rules. The t-stat
is undefined for fewer than two observations or sample SD at or below
`1e-12`; it is never replaced with an arbitrary finite score. The capital
weighted estimator uses capital shares as weights. Its sampling variance is
the weighted sample variance, with denominator `1 - sum(w^2)`, multiplied
by `sum(w^2)`; under equal weights this reduces to `s^2/n`.

Entry-price benchmarks use training-only decile cutpoints and bucket means.
Winsorization thresholds are computed from training returns only. A
separate event-aware diagnostic aggregates wallet returns within `event_slug`
and estimates sampling variance across events (minimum three events), rather
than treating linked contracts as independent.

The bounded predictive-performance observation is
`direction * (outcome0 - p0)` for corrected opening exposure. Opening
quantities are aggregated within wallet-market using quantity weights; each
wallet-market is then one historical observation. This is a signal relative
to entry price, not realized trading profit. Its empirical-Bayes score is
compared with subsequent predictive performance and gross economic ROI.

Inference uses 1,000 wallet-label permutations with finite-simulation
correction, positive-tail direction, and 500 event-block bootstrap draws.
The same fixed-sample assignments/draws are reused across estimators where
their wallet sample matches. Event draws preserve repeated selections.
Paired intervals report the event-bootstrap difference in Spearman rho.
These procedures do not eliminate crossed wallet/event dependence or
permutation-exchangeability limitations.

## Extreme-return audit

The Phase 1E adjusted-return maximum is reproduced in the pre-period data:
gross ROI is 499.0 and entry-price-adjusted ROI is 498.3490. Inspection of
the corrected position and execution rows shows this is a complete-set
position, not simply a single winning low-price contract:

- The wallet bought 14 outcome-0 shares and 14 outcome-1 shares, each at
  `$0.001` per share (two executions; `$0.014` per outcome; `$0.028` total
  gross capital).
- Both terminal inventories are 14 shares. Outcome 1 won, so the complete
  sets paid `$14`; gross PnL is `$13.972`, exactly `14 - 0.028`, and gross
  ROI is `13.972 / 0.028 = 499`.
- The market is the scheduled, negative-risk, v1 April Fed dissent market
  (`Will four or more people dissent the April Fed decision?`), with
  `$787,054.72` reported Gamma volume and zero reported Gamma liquidity.
- Corrected terminal/path inventory flags do not indicate missing observed
  inventory. However, the position's `accounting_complete` flag is false and
  coverage is `observed_trades_only`; fee data and transfers/splits/merges
  are not fully observed. Thus the arithmetic is consistent with the
  observed fills, but complete external-account economics are not verified.

The extreme is therefore not discarded as an error or as an implausible
single-contract payoff. It is a rare complete-set return under the observed
fills, while also exposing a benchmark limitation: the entry-price
adjustment uses the built-direction entry price and does not model complete
set acquisition costs as a separate strategy. The audit table retains both
token entry-price evidence and position/accounting flags.

For context, the fixed-sample adjusted ROI 95th/99th/99.5th percentiles and
maxima are US `0.816/2.631/4.667` (max `997.067`), Non-US
`0.784/2.295/3.626` (max `99.451`), and GE `0.896/2.238/2.818` (max
`31.919`). Gross ROI quantiles are US `0.923/2.703/4.882` (max `999`),
Non-US `0.557/1.924/3.248`, and GE `0.852/2.226/2.777`. The maximum in
the requested pre-period replication is the audited `498.3490` adjusted
return; the larger fixed-sample maxima are separately retained in the audit
table and are not substituted for it.

The pre-period adjusted EB collapse reproduces the validated result:
8,024 adjusted position observations, 516 eligible wallets, observed
between-wallet variance `55.0239`, mean estimated sampling variance
`55.8094`, prior mean `0.2849`, and prior variance zero. Sensitivity rows
compare the full data with removal of the highest 0.5% and 0.1% adjusted
observations solely as influence diagnostics; no extreme observation is
removed from the primary estimator.

## Results

The final estimator, coverage, variance, extreme-return, and paired-difference
tables are the reproducible numeric record. The compact comparison table uses
the required columns and also identifies the target and non-estimability.

| Sample | Fixed/rolling | Estimator | Wallets | Coverage | OOS rho | 95% CI | Upper-tail p | High-low ROI gap |
|---|---|---|---:|---:|---:|---|---:|---:|
| US | Fixed | Gross ROI EB | 472 | 45.9% | -0.119 | [-0.192, 0.131] | 0.996 | +0.074 |
| US | Rolling | Gross ROI EB | 1,241 | 94.4% | -0.107 | [-0.124, 0.035] | 1.000 | -0.409 |
| Non-US | Fixed | Gross ROI EB | 236 | 27.3% | +0.221 | [0.083, 0.333] | 0.001 | +0.131 |
| Non-US | Rolling | Gross ROI EB | 994 | 94.0% | +0.018 | [-0.032, 0.078] | 0.286 | -0.009 |
| GE | Fixed | Gross ROI EB | 15 | 55.6% | +0.457 | [0.209, 0.727] | 0.036 | +0.489 |
| GE | Rolling | Gross ROI EB | 51 | 29.1% | +0.192 | [0.013, 0.278] | 0.097 | -0.207 |

These are event-block percentile intervals and finite wallet-label
permutation p-values; the gap is the future gross-ROI high-minus-low spread.
GE's fixed common sample has only 15 wallets. The complete comparison table
also contains historical-mean, original t-statistic, capital-weighted,
winsorized, entry-price-adjusted, and bounded predictive rows. For example,
fixed Non-US historical-mean and t-statistic rhos are `0.205` and `0.239`,
versus `0.221` for gross EB. Rolling Non-US historical-mean and t-statistic
rhos are `0.204` and `0.249`, versus `0.018` for gross EB. Thus the fixed
Non-US EB estimate is similar to the original measures, while its rolling
result is materially weaker.

### Full estimator-specific original t-statistic results

The target-specific `future_economic_gross_roi` rows in
`table_estimator_comparison.csv` report the original mean-ROI t-statistic on
its full eligible wallet sample; no analysis was rerun for this extraction.
The fixed-split estimator comparison itself is supplementary and exploratory,
not a new preregistered test. The original t-statistic is retained from the
historical Q1 specification as a benchmark.

| Sample | Eligible wallets | Evaluation markets / events | Spearman rho (95% event-block CI) | Upper-tail permutation p | High-minus-low future gross ROI (95% event-block CI) |
|---|---:|---:|---:|---:|---:|
| US primaries / CPI | 472 | 64 / 40 | -0.318 [-0.395, 0.249] | 1.000 | -0.127 [-0.513, 0.218] |
| Non-US | 236 | 118 / 61 | 0.239 [0.101, 0.324] | 0.001 | +0.146 [+0.007, +0.280] |
| US general election | 15 | 41 / 27 | 0.300 [0.070, 0.659] | 0.126 | +0.486 [+0.239, +0.821] |

These are 1,000 finite-corrected wallet-label permutations and 500
event-block percentile bootstrap draws. The chronological market split is
by resolution time: 50% training for US and GE, 40% for Non-US. Training
wallets need at least five distinct corrected, complete positions with
positive gross capital; the t-statistic is undefined with fewer than two
observations or sample SD at or below `1e-12`. Evaluation positions are in
the later-resolution markets, require entry strictly after that wallet's
latest training outcome-availability time (`closed_ts`, falling back to
`resolution_ts`), and the wallet future-ROI target requires at least three
eligible evaluation markets. Future gross ROI is summed gross PnL divided by
summed gross capital. Market/event counts are the filtered evaluation
universe counts recorded by the runner, not counts restricted to positions
contributed by the t-statistic wallets.

For comparison, Non-US gross-ROI EB has rho `0.4269` on its full
estimator-specific target sample (266 wallets), but rho `0.2208` on the
236-wallet common comparison sample. The matched sample excludes 30 wallets
that are eligible for EB but do not have an estimable original t-statistic;
this is a sample-composition change, not a change in the EB estimator or
future-ROI target. The original t-statistic itself has 236 eligible wallets,
so its estimator-specific result is already represented by the common-sample
row as well.

The rolling comparison also preserves the same per-wallet historical
position observations at each entry timestamp: the Phase 1C mean/EB scores
and the robustness runner's t-statistic use corrected complete positions,
deduplicated by wallet-market, whose outcomes became available strictly
before the decision timestamp. The rolling EB prior is additionally fitted
using only wallets/history available by that timestamp. Estimator scores and
coverage can still differ (for example, the t-statistic is undefined at
zero/near-zero variance), so the final set of scored wallets is not identical
across estimators.

This does not reproduce historical H1 exactly. Historical Q1 correlated
training-period `skill_t` with evaluation-period `skill_t` and used a
clipped `[-1, 5]` evaluation ROI gap in its high-versus-low decision rule.
These supplementary rows instead correlate the training t-statistic with
unclipped future gross ROI, use corrected complete-position eligibility and
wallet-specific outcome-availability restrictions, and use label permutation
and event-block bootstrap inference. They are therefore exploratory
estimator/target comparisons, not replacement preregistered H1 results.

The paired event-bootstrap rho differences (gross EB minus benchmark) include
US fixed versus t-statistic `+0.199` [−0.143, 0.240] and versus mean
`+0.007` [−0.002, 0.014]; Non-US fixed versus t-statistic `−0.019`
[−0.039, 0.026] and versus mean `+0.016` [−0.008, 0.045]. Neither fixed
contrast supports general EB superiority. In rolling comparisons, gross EB
minus historical mean is `−0.185` [−0.224, −0.046] for US and `−0.185`
[−0.274, −0.081] for Non-US; gross EB minus the t-statistic is `−0.231`
[−0.300, −0.131] in Non-US. GE fixed contrasts favor EB in this small
sample, but do not override the broader sample- and split-dependence.

Mean ROI and gross EB rankings are nearly identical in the fixed US sample
(Spearman `0.997`); shrinkage therefore does not materially reorder that
sample. The original t-statistic can reorder wallets substantially and is
undefined for 13 otherwise-eligible US training wallets with zero or
near-zero sample variance. EB scores remain stable by construction when
historical samples are sparse, but the rolling out-of-sample results do not
show that this regularization improves discrimination: the original
t-statistic and historical mean outperform gross EB in rolling Non-US, and
the mean does so in rolling US. No estimator has a consistent, broad
out-of-sample advantage.

Entry-price-adjusted fixed-split EB has rank variation in all three samples:
US rho `−0.149` [−0.226, 0.126], Non-US `+0.111` [−0.008, 0.233], and GE
`+0.575` [−0.048, 0.704]. The Non-US high-low gap is `+0.160`
[0.029, 0.266]; its rank interval still includes zero. This differs from
the exact pre-period collapse and shows that collapse depends on the extreme
returns and estimator/training sample, not that every adjusted specification
is mathematically constant. It is not robust evidence across samples.

Historical economic scores also predict subsequent bounded
entry-price-relative performance in the fixed Non-US sample: rhos are
`0.113` for historical mean ROI, `0.193` for the original t-statistic, and
`0.141` for gross EB. US estimates are negative; GE estimates are positive
but based on only 15–18 common wallets. The opening-exposure predictive EB
itself is non-estimable in Non-US because its prior variance is zero; US is
negative and GE is imprecise. These are exploratory associations, not proof
of private information.

In the exact pre-period adjusted-return decomposition, removing the highest
0.5% (41 rows) changes between-wallet variance from `55.024` to `0.340`,
mean sampling variance from `55.809` to `0.089`, and prior variance from zero
to `0.251`. Removing the highest 0.1% (9 rows) yields `0.751`, `0.390`, and
`0.361`, respectively. These are influence diagnostics only; the full-sample
estimator retains all observations. The upper tail is concentrated: in the
fixed US sample the top 10% of wallets account for about 99.8% of estimated
gross-ROI sampling variance, and the top 1% of markets account for about
80.4% of within-wallet market residual sum of squares. Full diagnostics,
quantiles, retained-tail maxima, and sample-specific concentration are in
the CSV tables.

`table_matched_estimator_differences.csv` reports paired event-bootstrap
differences for EB versus the original t-statistic and historical mean, and
robust variants versus gross EB. `table_variance_diagnostics.csv` reports
sampling and between-wallet variance, priors, reliability, score ties,
concentration, and event-aware coverage. `table_score_coverage.csv` reports
estimator-specific coverage. `table_extreme_return_audit.csv` contains the
largest gross and adjusted return positions, including capital, PnL, entry
prices, market context, inventory completeness, and two-token buy detail.

## Interpretation and recommendation

The exact pre-period score collapse is sensitive to the extreme upper tail:
it is produced by the estimated prior variance being zero, not by an
implementation fallback. Winsorized and fixed-split estimates are separately
reported and do not overwrite that result. In fixed splits, adjusted-ROI EB
prior variance remains positive under both training-only winsor rules (1/99:
US `0.228`, Non-US `0.073`, GE `0.058`; 0.5/99.5: `0.216`, `0.081`,
`0.058`). Gross-ROI prior variance in US falls from `1.552` unmodified to
`0.025` under 1/99 winsorization, showing material tail sensitivity. The
out-of-sample comparison is sample- and specification-dependent; EB is not
presumed superior. Fixed Non-US, US, and GE results are not pooled into a
universal skill claim, and the smaller GE common sample is especially
uncertain.

Historical economic returns, positive historical t-statistics, predictive
performance relative to entry prices, and informational advantage are
different quantities. In particular, a positive future-ROI association does
not establish private information, and the bounded predictive measure is
neither realized profitability nor proof of informational advantage.

Carry gross-ROI EB forward as a regularized economic-performance measure,
but retain the original t-statistic and historical mean as explicit
benchmarks. Do not use the entry-price-adjusted score as a universal primary
skill label: it is non-estimable when its prior variance collapses and is
sensitive to complete-set accounting/benchmark construction. Keep the
opening-exposure predictive score separate from economic skill. Stage 2
should test incremental information using multiple historical scores and
market/public-information controls rather than treating any one ranking as
validated informational skill.

Limitations remain: observed-trade-only accounting does not verify all
transfers, splits, merges, fees, or redemptions; event-block bootstrap and
label permutation do not fully address crossed wallet/event dependence;
overlapping contracts can remain correlated; complete-set edge estimates are
conditional on observed fills; and wallet-level sample selection/survivorship
is not removed by these comparisons.

## Validation

Regression tests cover zero/near-zero t-stat variance, common-sample
alignment, training-only winsorization and entry-price benchmarks,
capital-weighted ROI and its sampling variance, strict outcome-availability
filtering, binary outcome/direction alignment, zero prior variance,
paired bootstrap behavior, and constant-score non-estimability. The new
robustness tests passed (`9 passed`); the combined Phase 1E and robustness
suite passed (`16 passed`). The complete robustness data runner finished
successfully and generated all five requested CSVs under
`output/phase1e/robustness/`. `git diff --check` passed; the preregistration,
validated Phase 1E reports, and historical `output/phase1e/` files are
unchanged. No datasets were recollected.
