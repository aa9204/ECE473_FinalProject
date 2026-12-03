# Phase 1E — Corrected Empirical Analysis: Identify Trading Skill

## 1. Scope

Phase 1E re-estimates the Stage 1 wallet-skill questions using the
versioned Phase 1B corrected position tables, the Phase 1C point-in-time
skill specifications, and the Phase 1D markout and finite-p-value
conventions. It does not modify the preregistration, recollect data, begin
Stage 2, or overwrite historical outputs.

Implementation: `src/s33_phase1e_results.py`.

Historical baseline results remain in the existing `output/` tables.
Corrected outputs are additive under `output/phase1e/`.

## 2. Preflight checks

### 2.1 Point-in-time eligibility

Phase 1C's outcome-availability function uses `closed_ts` first and
`resolution_ts` only as fallback. `end_ts` is not used as an outcome
availability timestamp. Rolling histories deduplicate wallet-market
observations and require the available outcome timestamp to be strictly
before the fill-level decision timestamp.

The fixed pre-period specification uses 22 pre-period markets and only
positions meeting corrected completeness and positive gross-capital
eligibility. It produces 184 eligible fixed-pre wallets.

### 2.2 Accounting eligibility

Corrected accounting uses the Phase 1B `complete` position flag and positive
gross capital. This differs from interpreting `accounting_complete=0` as
the active eligibility rule.

| Sample | Total positions | Eligible positions | Eligible wallets |
|---|---:|---:|---:|
| US | 67,054 | 65,206 | 24,385 |
| Non-US | 104,975 | 102,404 | 52,950 |
| GE | 35,244 | 34,604 | 5,814 |
| Pre | 8,529 | 8,024 | 5,297 |

Fixed-pre overlap is 168 US, 176 Non-US, and 117 GE wallets.

### 2.3 Null, p-values, and dependence

The reported `rho_analytical_positive_p` is the nominal one-sided normal
approximation used by the legacy Q1 helper, calculated from the signed
Spearman statistic. It assumes independent wallet observations and is
reported as a reference, not the primary inference.

The positive-alternative permutation test is separate. It holds the eligible
wallet-level outcomes fixed, permutes the wallet skill labels, and recomputes
Spearman rho for 1,000 draws. Its p-value is the upper-tail finite estimate
`(1 + # draws >= observed)/(1,001)`. Ties count as exceedances; non-finite
draws are excluded and their valid count is reported. Lower-tail and
two-sided finite p-values are also saved. This is a label-exchangeability
test of positive association, not a linked-outcome simulation or proof of
private information.

The 500 event-block bootstrap draws provide percentile uncertainty intervals,
not null-hypothesis p-values. Each draw samples `event_slug` clusters with
replacement and duplicates a selected cluster once for every draw occurrence.
Wallet-level ROI, skill-score aggregation, and Spearman rho are recomputed
from those rows; the original minimum-history eligibility set is held fixed.
Linked contracts therefore remain together, while repeated draws are not
silently collapsed. The saved inference table reports valid draw counts,
means, standard deviations, extrema, quantiles, and the 95% percentile
interval. Ordinary bootstrap tail mass is not interpreted as a p-value.
This event-cluster bootstrap does not fully model crossed dependence from
the same wallet appearing in multiple events. The wallet-label permutation
and nominal analytical p-values likewise rely on wallet-label exchangeability
or independent-wallet approximations; interpret them alongside the event
bootstrap, not as dependence-robust definitive tests.

### 2.4 Markouts

Phase 1D transaction-price markouts are the only available forward markout
source. They are not midpoint or executable-quote markouts. The primary
tolerance is 15 minutes at 1 hour and 2 hours at 24 hours.

The 24-hour markout counts are larger than Phase 1B-R execution counts
because markouts operate on execution-level diagnostic rows and each row
can receive a matched forward observation. Their matching coverage and
missing rows are reported separately; missing markouts are never
backward-imputed.

The remaining A04, A09, and A10 regressions are unrelated expected failures
left by earlier phases. They do not invalidate the corrected complete-position
filters or the versioned markout runner, but A09/A10 mean source-cache and
collection integrity remain limitations.

## 3. Stage 1 persistence results

### 3.1 Fixed specifications

| Sample/specification | rho | 95% event-bootstrap CI | Positive-label permutation p | Clipped high-low ROI gap (95% event-bootstrap CI) | Wallets | Events |
|---|---:|---:|---:|---:|---:|---:|
| US Design 1 fixed resolution split | -0.119 | [-0.197, 0.135] | 0.993 | +0.032 [-0.173, 0.165] | 472 | 40 |
| Non-US fixed resolution split | 0.427 | [0.330, 0.504] | 0.001 | +0.416 [0.298, 0.520] | 266 | 61 |
| US Design 2 fixed pre-period | 0.050 | [-0.097, 0.213] | 0.336 | -0.227 [-0.378, 0.191] | 94 | 74 |
| GE fixed pre-period EB (exploratory) | 0.306 | [0.077, 0.486] | 0.012 | +0.224 [0.007, 0.439] | 58 | 85 |

The positive Non-US fixed-split result remains supported. The corrected US
Design 1 and Design 2 fixed specifications do not support positive
persistence. The GE fixed-pre-period result is positive after the chronology
restriction, but is an additional exploratory specification, not the
preregistered GE Q1 label construction; it should not be substituted for that
hypothesis.

### 3.2 Rolling point-in-time specifications

| Sample/specification | rho | Nominal analytical positive-tail p | Positive-label permutation p | 95% event-bootstrap CI | Clipped high-low gap (95% event-bootstrap CI) | Wallets | Events |
|---|---:|---:|---:|---:|---:|---:|---:|
| US rolling gross EB | -0.082 | 0.999 | 0.996 | [-0.106, 0.055] | -0.078 [-0.135, -0.001] | 1,315 | 74 |
| Non-US rolling gross EB | 0.020 | 0.258 | 0.261 | [-0.031, 0.089] | +0.003 [-0.045, 0.075] | 1,057 | 71 |
| GE rolling gross EB | 0.123 | 0.052 | 0.056 | [-0.011, 0.149] | -0.082 [-0.196, 0.006] | 175 | 85 |

The earlier US rolling p-value of `0.001` was incorrect for the prespecified
positive alternative. `normal_one_sided_p` applied `abs(rho)` before
calculating the upper-tail normal probability; the observed negative rho was
therefore treated as positive. The corrected signed analytical p-value is
`0.999`. The independent finite label-permutation p-value is `0.996`.
Neither supports positive persistence. The event-bootstrap interval is
uncertainty around the estimate, not the source of the original p-value.

The earlier bootstrap also selected rows using event membership, which
collapsed repeated draws of the same event. The corrected bootstrap retains
each sampled event occurrence separately; this changes the interval to
`[-0.106, 0.055]`.

The Non-US rolling gross estimate is near zero despite the positive fixed
resolution result. GE rolling evidence is positive but uncertain and the
high-low gap is negative.

Entry-price-style-adjusted rolling scores were not estimable in all three
samples: the point-in-time residual specification produced no rank
variation in the available corrected data. This is reported as
not estimable, not as a negative or positive result.

The collapse is caused by the estimator rather than an implementation
fallback. Across the 516 eligible pre-period wallets and 8,024 adjusted
position observations, the observed between-wallet variance is 55.024,
slightly below the mean estimated sampling variance of 55.809. The
empirical-Bayes estimate therefore sets `tau^2` to zero, yielding zero
reliability for every wallet and one distinct score. For the rolling
decision-score rows, more than 99.99% are tied. Adjusted raw returns are
highly skewed (SD 6.057; maximum 498.349), so noisy sampling variance
dominates. We do not force a positive prior variance or manufacture ranks.

The score files contain 215,284 US, 295,044 Non-US, and 41,256 GE scored
decision rows; each sample has one distinct score. After matching corrected
evaluation positions, the score has no variation across 1,266 US wallets
(73 events), 710 Non-US wallets (50 events), and 132 GE wallets (85 events).
These are not estimable persistence correlations. The shared pre-period
outcome-availability cutoff is 2026-04-29 22:16:38 UTC; score-decision rows
after that cutoff number 197,588 US, 96,036 Non-US, and 34,727 GE.

## 4. A1, B, and C24h

### 4.1 Entry timing and corrected concentration

The rolling point-in-time score was matched to position `entry_ts`.
Differences below are descriptive high-minus-low tercile comparisons.

| Sample | A1 high-low entry life | B corrected build HHI high-low | Eligible positions | Events |
|---|---:|---:|---:|---:|
| US | +0.042 | +0.018 | 18,635 | 74 |
| Non-US | +0.156 | +0.037 | 13,676 | 71 |
| GE | +0.412 | +0.004 | 3,688 | 85 |

These results do not establish the sign of an active A1 or B verdict.
They show the correct position/build fields can be routed through the
point-in-time score, but uncertainty and preregistered clustering need
separate confirmatory inference before an active verdict.

### 4.2 C24h transaction-price markouts

| Sample | Eligible executions | Markets | Events | High 24h markout | Low 24h markout | High-low |
|---|---:|---:|---:|---:|---:|---:|
| US | 67,716 | 134 | 74 | +0.0194 | +0.0520 | -0.0325 |
| Non-US | 53,677 | 136 | 71 | -0.0133 | -0.0023 | -0.0110 |
| GE | 6,844 | 118 | 83 | +0.0230 | +0.0111 | +0.0119 |

Coverage is not full; all markouts are transaction-price proxies and
missing observations remain missing. The C24h corrected high-low gaps do
not provide a uniform positive signal.

## 5. Historical-versus-corrected comparison

| Test | Original result | Corrected result | Coverage | Conclusion change |
|---|---|---|---|---|
| US Design 1 Q1 | Historical EB rho -0.028; gap -0.017 | Fixed rho -0.119; rolling rho -0.082 | 472 fixed; 1,315 rolling wallets | No positive persistence |
| US Design 2 Q1 | Raw skill_t rho 0.130; gap -0.159 | Fixed-pre EB rho 0.050; gap -0.227 | 94 chronology-eligible wallets | No positive persistence |
| Non-US Q1 | Historical EB rho 0.509; gap 0.398 | Fixed rho 0.427; gap 0.416; rolling rho 0.020 | 266 fixed; 1,057 rolling wallets | Fixed evidence remains positive; rolling weakens |
| GE Q1 | Historical score rho 0.358; gap 0.015 | Rolling gross rho 0.123; gap -0.082 | 175 rolling wallets | No robust positive rolling evidence |
| GE fixed-pre EB (exploratory) | Not previously estimated | rho 0.306; gap 0.224 | 58 chronology-eligible wallets | Positive association in additional spec |

These comparisons do not attribute change to one correction without
supporting diagnostics. Plausible contributors include corrected
completeness filters, gross rather than legacy return fields, training
outcome availability restrictions, entry-timestamp joins, event-block
resampling, and reduced style-adjusted rank variation.

## 6. Robustness

- **Gross versus entry-price-adjusted:** gross fixed and rolling scores
  are available. Entry-price-adjusted rolling scores are not estimable in
  the corrected data because residual EB ranking collapsed.
- **Fixed versus rolling:** fixed resolution-split and fixed pre-period
  estimates remain the clearest positive evidence only for the Non-US
  fixed split. Rolling estimates are weaker.
- **Fixed training chronology:** fixed specifications retain only evaluation
  positions entered strictly after the latest training outcome used for that
  wallet's score. Among scored evaluation positions, eligible versus
  excluded counts are US Design 1 5,821/4,581; Non-US 3,386/4,820; US
  Design 2 2,550/2,940; GE fixed-pre 2,066/1,575.
- **Minimum history:** Phase 1C minimum-history diagnostics remain
  applicable. Three-market rolling coverage is lower in sparse samples.
- **Accounting:** complete-position and positive gross-capital filters
  replace legacy `incomplete` use for corrected 1E estimates.
- **Linked markets:** primary uncertainty clusters all contracts in
  `event_slug`; individual contract legs are not resampled independently.
- **Markouts:** 24-hour markouts use the 2-hour tolerance and transaction
  prices. Missing and stale matches remain missing.
- **Outcome delay:** the 1C closed/resolution availability proxy and
  strict backward-looking join remain in use; external publication
  timestamps are unavailable.

## 7. Stage 1 conclusion

The corrected evidence supports persistent economic performance in the
**fixed-resolution Non-US sample**: rho is 0.427 with a positive 95%
event-bootstrap interval and a +0.416 clipped high-low gross-ROI gap. The
positive-alternative label permutation p-value is 0.001.

The corrected US Design 1, US Design 2, and GE rolling specifications do
not support positive persistence. The additional GE fixed-pre-period EB
specification is positive after point-in-time filtering, but it is
exploratory and does not replace the preregistered GE Q1 specification.

The Stage 1 conclusion is therefore:

- **Persistent economic performance:** supported for the corrected Non-US
  fixed specification.
- **Predictive or informational advantage:** not established. Persistence
  may reflect betting style, correlated outcomes, market structure, or
  market selection.
- **US:** insufficient to establish persistent wallet-level skill beyond
  luck under either fixed or rolling corrected specifications.
- **GE:** rolling evidence is inconclusive; the exploratory fixed-pre score
  is positively associated with subsequent gross performance, but does not
  by itself establish the preregistered GE skill hypothesis.

Validated specifications reasonably reusable in later phases are:

- corrected fixed-resolution gross empirical-Bayes score for Non-US;
- rolling gross point-in-time scores where coverage is sufficient;
- Phase 1C eligibility and outcome-availability rules.

Entry-price-style-adjusted rolling scores should not be used as a validated
Stage 2 feature until the variance/rank non-estimability issue is resolved.
Raw `skill_t` and high-low descriptive classifications remain unsuitable
as standalone informational-advantage evidence.

## 8. Validation

The focused Phase 1E, Phase 1D, Phase 1C, and Phase 1B suites pass:

```text
42 passed
```

Phase 1E real-data outputs were generated without live recollection.
No large generated datasets were committed. Historical outputs were not
modified.
