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

### 2.3 Null and dependence

Rank-persistence inference uses 500 event-block bootstrap draws for the
primary continuity tables. Linked contracts are retained within their
`event_slug` cluster. Finite label-permutation p-values use
`(1 + exceedances)/(1001)` and are never reported as exactly zero.

The label permutation holds test outcomes and wallet positions fixed and
permutes skill labels; it is a finite-simulation diagnostic, not a direct
linked-market outcome simulation. It does not claim to establish private
information.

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

| Sample/specification | Spearman rho | 95% event-bootstrap CI | One-sided p | Finite permutation p | High-low gap | Wallets | Events |
|---|---:|---:|---:|---:|---:|---:|---:|
| US fixed resolution split, gross ROI | -0.042 | [-0.103, 0.163] | 0.131 | 0.871 | +0.445 | 702 | 40 |
| Non-US fixed resolution split, gross ROI | 0.348 | [0.224, 0.416] | <0.001 | 0.001 | +0.372 | 448 | 61 |
| GE fixed pre-period, gross ROI | 0.117 | [-0.012, 0.296] | 0.121 | 0.110 | +0.059 | 100 | 85 |

The fixed US result is negative and inconclusive. The fixed Non-US result
remains positive with a positive high-low gap. The fixed GE evidence is
positive in point estimate but does not clear the preregistered positive
threshold at event-clustered bootstrap uncertainty.

### 3.2 Rolling point-in-time specifications

| Sample/specification | Spearman rho | 95% event-bootstrap CI | One-sided p | High-low gap | Wallets | Events |
|---|---:|---:|---:|---:|---:|---:|
| US rolling gross EB | -0.082 | [-0.138, 0.056] | 0.001 | -0.388 | 1,315 | 74 |
| Non-US rolling gross EB | 0.020 | [-0.057, 0.083] | 0.258 | -0.008 | 1,057 | 71 |
| GE rolling gross EB | 0.123 | [-0.048, 0.136] | 0.052 | -0.082 | 175 | 85 |

For US the negative rolling coefficient is accompanied by a negative
high-low gap. It does not support persistence. For Non-US, the rolling
gross estimate is near zero despite the positive fixed-resolution result.
For GE, the rolling estimate is positive but uncertain and has a negative
high-low gap.

Entry-price-style-adjusted rolling scores were not estimable in all three
samples: the point-in-time residual specification produced no rank
variation in the available corrected data. This is reported as
not estimable, not as a negative or positive result.

## 4. A1, B, and C24h

### 4.1 Entry timing and corrected concentration

The rolling point-in-time score was matched to position `entry_ts`.
Differences below are descriptive high-minus-low tercile comparisons.

| Sample | A1 high-low entry life | B corrected build quantity high-low | Eligible positions | Events |
|---|---:|---:|---:|---:|
| US | +0.042 | -480.540 | 18,635 | 74 |
| Non-US | +0.156 | +422.218 | 13,676 | 71 |
| GE | +0.412 | +417.234 | 3,688 | 85 |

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
| US Q1 EB | -0.028 rho; -0.017 gap | -0.042 fixed; -0.082 rolling | 702 fixed; 1,315 rolling | No positive conclusion |
| Non-US Q1 EB | 0.509 rho; 0.398 gap | 0.348 fixed; 0.372 fixed gap; 0.020 rolling | 448 fixed; 1,057 rolling | Fixed persistence remains positive; rolling weakens |
| GE raw Q1 | 0.358 rho; 0.015 gap | 0.117 fixed-pre rho; +0.059 gap | 100 wallets | Weakens to inconclusive |
| GE EB Q1 | 0.091 rho; -0.009 gap | 0.123 rolling gross rho | 175 wallets | Remains inconclusive |

These comparisons do not attribute change to one correction without
supporting diagnostics. Plausible contributors include corrected
completeness filters, gross rather than legacy return fields, pre-period
score overlap, entry-timestamp joins, event-block uncertainty, and reduced
style-adjusted rank variation.

## 6. Robustness

- **Gross versus entry-price-adjusted:** gross fixed and rolling scores
  are available. Entry-price-adjusted rolling scores are not estimable in
  the corrected data because residual EB ranking collapsed.
- **Fixed versus rolling:** fixed resolution-split and fixed pre-period
  estimates remain the clearest positive evidence only for the Non-US
  fixed split. Rolling estimates are weaker.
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
**fixed-resolution Non-US sample**: rho is 0.348 with a positive 95%
event-bootstrap interval and a +0.372 high-low gross-ROI gap. That result
is persistent across the fixed accounting and label-permutation checks.

The evidence does **not** establish persistent skill in the corrected US
or GE fixed/rolling specifications. The US rolling result is negative, and
GE rolling and fixed-pre estimates are positive only at uncertain
point estimates.

The Stage 1 conclusion is therefore:

- **Persistent economic performance:** supported for the corrected Non-US
  fixed specification.
- **Predictive or informational advantage:** not established. Persistence
  may reflect betting style, correlated outcomes, market structure, or
  market selection.
- **US and GE:** insufficient to establish wallet-level skill beyond luck.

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
38 passed
```

Phase 1E real-data outputs were generated without live recollection.
No large generated datasets were committed. Historical outputs were not
modified.
