# WP6: does skill persist into the November 3, 2026 general election?

Pre-registered in `PREREGISTRATION.md`, Addendum 2, committed before any general-election (GE) data were
downloaded. Skill comes only from the 134 May-Sep US primary / CPI markets.

## Pre-registered hypothesis and rules

**Hypothesis:** information in a general election is public, so May-Sep skill does NOT persist. With a
one-sided rule this means: Q1 NOT SUPPORTED, with an MDE small enough that a persistence like the non-US
sample's (rho ~ 0.4) would have been detected. A1-C and WP2 tests run regardless (no gate).

- **Q1 (s10 rule):** Spearman(May-Sep skill_t, GE skill_t over >= 3 GE markets) > 0, one-sided p < 0.05, AND
  High - Low GE ROI > 0.
- **A1, A2, B, C:** s14 specs and rule (Design 2 structure; R1 market controls, R2 |skill_t| >= 1.645, R3 pooled
  ROI terciles, R4 equal market weights; H1 / H2 statewide vs House, H3-H5 liquidity, H6 / H7 resolved within
  24h of the state's last poll closing vs later).
- **WP2 H2.1** (mean AS_24h > 0) and **H2.4a / b** (taker / maker role skill persists; R3 estimation on the 134
  + 22 pre-period markets): WP2's rules.
- SEs clustered by race (event); secondary clustering by **state** (one election date for every market; the
  tables' "date cl." column is state-clustered). MDE = 2.487 x SE (Spearman 2.487 / sqrt(n - 2)).

## Sample

| outcome | markets |
|---|---|
| lifetime < 3d | 2783 |
| not a race-level US House/Senate/governor market | 2094 |
| not scheduled | 486 |
| KEPT | 120 |
| excluded keyword/tag | 95 |
| not cleanly resolved | 18 |

Kept 120 markets (0 statewide, 120 House), 85 races, 31 states; 101,227 taker / 166,600 maker fill rows; price history for 120 markets.

**Note.** Statewide Senate / governor markets almost all fail s01's "scheduled" filter through its
by-date phrase rule (questions ending "... in 2026?"), not through timing (they closed on time). The
pre-registered "same filters" are applied as written, so the GE sample is House-seat markets.

Share of GE taker USDC traded after the state's last poll closing: **13.8%**.

## Q1. Does May-Sep skill persist into the general election?

- Spearman, May-Sep vs GE skill_t: **0.358** (one-sided p = 1.35e-25, 737 wallets with >= 3 GE markets); MDE rho = 0.092
- High - Low GE ROI: **+0.052** (one-sided p = 0.0708)

| May-Sep skill_t tercile | wallets | sample_ROI | sample_hit | median_markets |
|---|---|---|---|---|
| low | 408 | -0.040 | 0.450 | 5.000 |
| mid | 311 | 0.042 | 0.508 | 4.000 |
| high | 393 | 0.012 | 0.513 | 4.000 |

**Verdict: skill IS identified (persists).** The pre-registered hypothesis (no persistence) is rejected; a persistence of rho ~ 0.4 would have been detectable (MDE 0.09).

**Reading the A1-C tables:** rows reuse s14's labels. "H1: politics markets" = statewide races (none
in this sample), "H2: economics markets" = House races, "H6 / H7: first / second half" = markets resolved
within 24h of the state's last poll closing / later, and "date cl." = clustered by state.

## A1 timing

y = log_hours; coefficient high, predicted < 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | -0.777 | 0.099 | -7.882 | 1.62e-15 | -6.251 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| PRIMARY: controls + market FE | -0.643 | 0.087 | -7.374 | 8.26e-14 | -6.252 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| R1: market liquidity controls, no FE | -0.650 | 0.087 | -7.489 | 3.47e-14 | -6.118 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.094 | 0.109 | -0.861 | 0.195 | -0.855 | 1,298 | 120 | 85 | 31 | 234 |  |
| R3: pooled-ROI terciles | -0.738 | 0.083 | -8.899 | 2.83e-19 | -8.637 | 2,109 | 120 | 85 | 31 | 1,397 |  |
| R4: markets weighted equally | -0.557 | 0.084 | -6.610 | 1.92e-11 | -6.141 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| H1: politics markets |  |  |  |  |  | 0 | 0 | 0 | 0 | 0 | small cell |
| H2: economics markets | -0.643 | 0.087 | -7.374 | 8.26e-14 | -6.252 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| H3: low-liquidity tercile | -0.592 | 0.137 | -4.333 | 7.35e-06 | -3.641 | 779 | 40 | 37 | 19 | 373 |  |
| H4: mid-liquidity tercile | -0.475 | 0.115 | -4.122 | 1.88e-05 | -3.919 | 936 | 40 | 34 | 19 | 487 |  |
| H5: high-liquidity tercile | -0.831 | 0.153 | -5.444 | 2.6e-08 | -5.227 | 985 | 40 | 29 | 21 | 540 |  |
| H6: first half of sample period | -0.516 | 0.097 | -5.316 | 5.3e-08 | -4.646 | 1,941 | 86 | 67 | 25 | 974 |  |
| H7: second half of sample period | -0.958 | 0.184 | -5.202 | 9.86e-08 | -4.244 | 759 | 34 | 18 | 12 | 426 |  |

Leave one event out: coefficient ranges -0.6689 to -0.6131 (full -0.6428); same sign in 100% of drops; most influential event *fl-14-house-election-winner* (without it -0.6131, t = -7.20).

- Primary -0.6428: t = -7.37 clustered by event, t = -6.25 by date; predicted sign in 4 of 4 robustness specs and 6 of 6 subsamples (0 significantly opposite).

**Verdict: SUPPORTED** (event-clustered; with date clustering: SUPPORTED). Hypothesis: high-skill wallets enter closer to resolution. Heterogeneity: SYSTEMATIC across subsamples.

## A1 secondary (entry_life)

y = entry_life; coefficient high, predicted > 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.130 | 0.019 | 7.031 | 1.03e-12 | 5.092 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| PRIMARY: controls + market FE | 0.103 | 0.016 | 6.360 | 1.01e-10 | 4.873 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| R1: market liquidity controls, no FE | 0.108 | 0.017 | 6.301 | 1.48e-10 | 4.595 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.007 | 0.025 | -0.289 | 0.614 | -0.247 | 1,298 | 120 | 85 | 31 | 234 |  |
| R3: pooled-ROI terciles | 0.162 | 0.016 | 9.995 | 8.02e-24 | 9.504 | 2,109 | 120 | 85 | 31 | 1,397 |  |
| R4: markets weighted equally | 0.086 | 0.016 | 5.219 | 9e-08 | 4.323 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| H1: politics markets |  |  |  |  |  | 0 | 0 | 0 | 0 | 0 | small cell |
| H2: economics markets | 0.103 | 0.016 | 6.360 | 1.01e-10 | 4.873 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| H3: low-liquidity tercile | 0.088 | 0.026 | 3.312 | 0.000462 | 2.250 | 779 | 40 | 37 | 19 | 373 |  |
| H4: mid-liquidity tercile | 0.070 | 0.022 | 3.233 | 0.000614 | 3.259 | 936 | 40 | 34 | 19 | 487 |  |
| H5: high-liquidity tercile | 0.145 | 0.026 | 5.504 | 1.85e-08 | 5.006 | 985 | 40 | 29 | 21 | 540 |  |
| H6: first half of sample period | 0.070 | 0.016 | 4.434 | 4.63e-06 | 3.540 | 1,941 | 86 | 67 | 25 | 974 |  |
| H7: second half of sample period | 0.185 | 0.036 | 5.099 | 1.71e-07 | 4.019 | 759 | 34 | 18 | 12 | 426 |  |

Leave one event out: coefficient ranges +0.0972 to +0.1060 (full +0.1027); same sign in 100% of drops; most influential event *nj-02-house-election-winner* (without it +0.0972, t = 6.23).

- Primary +0.1027: t = 6.36 clustered by event, t = 4.87 by date; predicted sign in 3 of 4 robustness specs and 6 of 6 subsamples (0 significantly opposite).

**Verdict: SUPPORTED** (event-clustered; with date clustering: SUPPORTED). Hypothesis: high-skill wallets enter later in market life. Heterogeneity: SYSTEMATIC across subsamples.

## A2 late informativeness

y = z_res; coefficient hxl, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | -0.024 | 0.091 | -0.263 | 0.604 | -0.237 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| PRIMARY: controls + market FE | -0.033 | 0.086 | -0.386 | 0.65 | -0.360 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| R1: market liquidity controls, no FE | -0.014 | 0.091 | -0.149 | 0.559 | -0.136 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.261 | 0.223 | -1.172 | 0.879 | -1.258 | 4,127 | 120 | 85 | 31 | 728 |  |
| R3: pooled-ROI terciles | -0.181 | 0.100 | -1.807 | 0.965 | -2.118 | 5,651 | 120 | 85 | 31 | 4,068 |  |
| R4: markets weighted equally | -0.011 | 0.076 | -0.147 | 0.559 | -0.150 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| H1: politics markets |  |  |  |  |  | 0 | 0 | 0 | 0 | 0 | small cell |
| H2: economics markets | -0.033 | 0.086 | -0.386 | 0.65 | -0.360 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| H3: low-liquidity tercile | 0.078 | 0.115 | 0.674 | 0.25 | 0.924 | 1,695 | 40 | 37 | 19 | 797 |  |
| H4: mid-liquidity tercile | -0.181 | 0.160 | -1.129 | 0.871 | -1.133 | 2,972 | 40 | 34 | 19 | 1,618 |  |
| H5: high-liquidity tercile | 0.012 | 0.143 | 0.085 | 0.466 | 0.081 | 3,017 | 40 | 29 | 21 | 1,631 |  |
| H6: first half of sample period | -0.116 | 0.109 | -1.065 | 0.857 | -1.070 | 5,077 | 86 | 67 | 25 | 2,570 |  |
| H7: second half of sample period | 0.170 | 0.128 | 1.327 | 0.0923 | 1.219 | 2,607 | 34 | 18 | 12 | 1,476 |  |

Leave one event out: coefficient ranges -0.0757 to +0.0038 (full -0.0333); same sign in 99% of drops; most influential event *mo-02-house-election-winner* (without it -0.0757, t = -0.99).

- Primary -0.0333: t = -0.39 clustered by event, t = -0.36 by date; predicted sign in 0 of 4 robustness specs and 3 of 6 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill wallets' late trades are more informative. Heterogeneity: NOT systematic across subsamples.

## B splitting

y = build_hhi; coefficient high, predicted < 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.019 | 0.013 | 1.472 | 0.929 | 1.504 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| PRIMARY: controls + market FE | -0.060 | 0.009 | -6.477 | 4.68e-11 | -6.811 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| R1: market liquidity controls, no FE | -0.056 | 0.009 | -5.928 | 1.53e-09 | -6.143 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.006 | 0.019 | 0.334 | 0.631 | 0.352 | 1,298 | 120 | 85 | 31 | 234 |  |
| R3: pooled-ROI terciles | 0.003 | 0.014 | 0.238 | 0.594 | 0.235 | 2,109 | 120 | 85 | 31 | 1,397 |  |
| R4: markets weighted equally | -0.056 | 0.010 | -5.356 | 4.26e-08 | -5.889 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| H1: politics markets |  |  |  |  |  | 0 | 0 | 0 | 0 | 0 | small cell |
| H2: economics markets | -0.060 | 0.009 | -6.477 | 4.68e-11 | -6.811 | 2,700 | 120 | 85 | 31 | 1,400 |  |
| H3: low-liquidity tercile | -0.053 | 0.020 | -2.699 | 0.00347 | -2.886 | 779 | 40 | 37 | 19 | 373 |  |
| H4: mid-liquidity tercile | -0.068 | 0.013 | -5.314 | 5.36e-08 | -6.370 | 936 | 40 | 34 | 19 | 487 |  |
| H5: high-liquidity tercile | -0.058 | 0.015 | -3.761 | 8.46e-05 | -4.041 | 985 | 40 | 29 | 21 | 540 |  |
| H6: first half of sample period | -0.075 | 0.011 | -6.877 | 3.05e-12 | -7.522 | 1,941 | 86 | 67 | 25 | 974 |  |
| H7: second half of sample period | -0.020 | 0.015 | -1.373 | 0.0849 | -1.565 | 759 | 34 | 18 | 12 | 426 |  |

Leave one event out: coefficient ranges -0.0632 to -0.0572 (full -0.0604); same sign in 100% of drops; most influential event *fl-25-house-election-winner* (without it -0.0572, t = -6.37).

- Primary -0.0604: t = -6.48 clustered by event, t = -6.81 by date; predicted sign in 2 of 4 robustness specs and 6 of 6 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill wallets build positions in more, smaller slices. Heterogeneity: SYSTEMATIC across subsamples.

## C short horizon (24h)

y = z_24h; coefficient high, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.019 | 0.009 | 2.132 | 0.0165 | 2.241 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| PRIMARY: controls + market FE | 0.017 | 0.009 | 1.846 | 0.0324 | 2.020 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| R1: market liquidity controls, no FE | 0.016 | 0.009 | 1.845 | 0.0325 | 1.888 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.031 | 0.017 | 1.810 | 0.0351 | 1.617 | 4,127 | 120 | 85 | 31 | 728 |  |
| R3: pooled-ROI terciles | 0.004 | 0.013 | 0.262 | 0.397 | 0.310 | 5,651 | 120 | 85 | 31 | 4,068 |  |
| R4: markets weighted equally | 0.018 | 0.009 | 1.890 | 0.0294 | 1.964 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| H1: politics markets |  |  |  |  |  | 0 | 0 | 0 | 0 | 0 | small cell |
| H2: economics markets | 0.017 | 0.009 | 1.846 | 0.0324 | 2.020 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| H3: low-liquidity tercile | -0.010 | 0.016 | -0.613 | 0.73 | -0.764 | 1,695 | 40 | 37 | 19 | 797 |  |
| H4: mid-liquidity tercile | 0.011 | 0.009 | 1.289 | 0.0988 | 1.367 | 2,972 | 40 | 34 | 19 | 1,618 |  |
| H5: high-liquidity tercile | 0.042 | 0.018 | 2.322 | 0.0101 | 2.574 | 3,017 | 40 | 29 | 21 | 1,631 |  |
| H6: first half of sample period | 0.006 | 0.009 | 0.608 | 0.271 | 0.832 | 5,077 | 86 | 67 | 25 | 2,570 |  |
| H7: second half of sample period | 0.045 | 0.021 | 2.118 | 0.0171 | 2.425 | 2,607 | 34 | 18 | 12 | 1,476 |  |

Leave one event out: coefficient ranges +0.0119 to +0.0200 (full +0.0172); same sign in 100% of drops; most influential event *nc-09-house-election-winner* (without it +0.0119, t = 1.48).

- Primary +0.0172: t = 1.85 clustered by event, t = 2.02 by date; predicted sign in 4 of 4 robustness specs and 5 of 6 subsamples (0 significantly opposite).

**Verdict: SUPPORTED** (event-clustered; with date clustering: SUPPORTED). Hypothesis: high-skill trades predict 24h price moves. Heterogeneity: SYSTEMATIC across subsamples.

## C short horizon (1h), secondary

y = z_1h; coefficient high, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.007 | 0.005 | 1.362 | 0.0866 | 1.348 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| PRIMARY: controls + market FE | 0.006 | 0.005 | 1.134 | 0.128 | 1.079 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| R1: market liquidity controls, no FE | 0.005 | 0.005 | 0.962 | 0.168 | 0.886 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.021 | 0.011 | -1.981 | 0.976 | -2.899 | 4,127 | 120 | 85 | 31 | 728 |  |
| R3: pooled-ROI terciles | 0.005 | 0.007 | 0.627 | 0.265 | 0.777 | 5,651 | 120 | 85 | 31 | 4,068 |  |
| R4: markets weighted equally | 0.005 | 0.006 | 0.918 | 0.179 | 0.764 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| H1: politics markets |  |  |  |  |  | 0 | 0 | 0 | 0 | 0 | small cell |
| H2: economics markets | 0.006 | 0.005 | 1.134 | 0.128 | 1.079 | 7,684 | 120 | 85 | 31 | 4,046 |  |
| H3: low-liquidity tercile | -0.015 | 0.009 | -1.569 | 0.942 | -1.798 | 1,695 | 40 | 37 | 19 | 797 |  |
| H4: mid-liquidity tercile | 0.002 | 0.006 | 0.409 | 0.341 | 0.456 | 2,972 | 40 | 34 | 19 | 1,618 |  |
| H5: high-liquidity tercile | 0.024 | 0.009 | 2.855 | 0.00215 | 2.927 | 3,017 | 40 | 29 | 21 | 1,631 |  |
| H6: first half of sample period | -0.003 | 0.006 | -0.469 | 0.68 | -0.523 | 5,077 | 86 | 67 | 25 | 2,570 |  |
| H7: second half of sample period | 0.028 | 0.007 | 3.984 | 3.38e-05 | 4.653 | 2,607 | 34 | 18 | 12 | 1,476 |  |

Leave one event out: coefficient ranges +0.0044 to +0.0081 (full +0.0059); same sign in 100% of drops; most influential event *tx-06-house-election-winner* (without it +0.0081, t = 1.67).

- Primary +0.0059: t = 1.13 clustered by event, t = 1.08 by date; predicted sign in 3 of 4 robustness specs and 4 of 6 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill trades predict 1h price moves. Heterogeneity: NOT systematic across subsamples.

### Things to watch (A1-C)

- A1 timing: small cells in H1: politics markets.
- A1 secondary (entry_life): small cells in H1: politics markets.
- A2 late informativeness: small cells in H1: politics markets.
- A2 late informativeness: dropping event *mo-02-house-election-winner* moves the primary estimate -0.0333 -> -0.0757.
- B splitting: small cells in H1: politics markets.
- C short horizon (24h): small cells in H1: politics markets.
- C short horizon (1h), secondary: small cells in H1: politics markets.

## WP2 H2.1 on GE maker fills: adverse selection (mean AS_24h > 0)

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: share-weighted, price-history reference | 0.0258 | 0.0043 | 6.0657 | 6.57e-10 | 5.3427 | 166,600 | 120 | 85 | 31 |
| R1: each fill weighted equally | 0.0191 | 0.0019 | 10.1125 | 2.43e-24 | 8.4516 | 166,600 | 120 | 85 | 31 |
| R2: each market weighted equally | 0.0218 | 0.0024 | 8.9611 | 1.61e-19 | 7.6439 | 166,600 | 120 | 85 | 31 |
| R3: reference = last taker trade price | 0.0206 | 0.0044 | 4.7178 | 1.19e-06 | 4.1549 | 166,305 | 120 | 85 | 31 |
| R4: fills with p0 in [0.05, 0.95] | 0.0277 | 0.0047 | 5.8389 | 2.63e-09 | 5.0802 | 151,930 | 120 | 85 | 31 |

Leave one race out: +0.0219 to +0.0263. MDE 0.0106 dollars per share.

Verdict: **SUPPORTED** (state-clustered: SUPPORTED).

## WP2 H2.4a: taker-side skill persists into the GE

| specification | spearman | p | n | gap | gap_se | high | low |
|---|---|---|---|---|---|---|---|
| PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets | 0.054 | 0.106 | 527 | -0.002 | 0.047 | 297 | 238 |
| R1: ROI = PnL / USDC bought | 0.024 | 0.322 | 361 | -0.053 | 0.051 | 222 | 181 |
| R2: pooled role ROI | -0.024 | 0.707 | 538 | 0.001 | 0.051 | 305 | 245 |
| R3: estimation on the 134 + 22 pre-period markets | 0.057 | 0.093 | 545 | 0.002 | 0.046 | 308 | 244 |
| R4: >= 3 markets per role | 0.058 | 0.072 | 629 | -0.003 | 0.044 | 385 | 347 |

Verdict: **NOT SUPPORTED** (MDE rho 0.109).

## WP2 H2.4b: maker-side skill persists into the GE

| specification | spearman | p | n | gap | gap_se | high | low |
|---|---|---|---|---|---|---|---|
| PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets | 0.132 | 0.001 | 497 | 0.018 | 0.053 | 251 | 235 |
| R1: ROI = PnL / USDC bought | 0.159 | 0.000 | 468 | -0.003 | 0.053 | 243 | 229 |
| R2: pooled role ROI | 0.107 | 0.008 | 508 | 0.003 | 0.068 | 252 | 201 |
| R3: estimation on the 134 + 22 pre-period markets | 0.131 | 0.001 | 513 | 0.003 | 0.051 | 260 | 244 |
| R4: >= 3 markets per role | 0.147 | 0.000 | 567 | 0.002 | 0.056 | 320 | 304 |

Verdict: **SUPPORTED** (MDE rho 0.112).

## Summary

| test | estimate | t / p | MDE | verdict |
|---|---|---|---|---|
| Q1 persistence | 0.3579 | p = 1.35e-25 | 0.0917 | identified |
| A1 timing (log hours, High < Low) | -0.6428 | t = -7.37 (state-cl. -6.25) | 0.2168 | SUPPORTED / SUPPORTED |
| A1 entry_life (High > Low) | 0.1027 | t = 6.36 (state-cl. 4.87) | 0.0401 | SUPPORTED / SUPPORTED |
| A2 late informativeness | -0.0333 | t = -0.39 (state-cl. -0.36) | 0.2141 | NOT SUPPORTED / NOT SUPPORTED |
| B splitting (build_hhi, High < Low) | -0.0604 | t = -6.48 (state-cl. -6.81) | 0.0232 | NOT SUPPORTED / NOT SUPPORTED |
| C 24h markout | 0.0172 | t = 1.85 (state-cl. 2.02) | 0.0232 | SUPPORTED / SUPPORTED |
| C 1h markout | 0.0059 | t = 1.13 (state-cl. 1.08) | 0.0130 | NOT SUPPORTED / NOT SUPPORTED |
| WP2 H2.1 adverse selection | 0.0258 | t = 6.07 | 0.0106 | SUPPORTED / SUPPORTED |
| WP2 H2.4a | 0.0543 | n = 527 | 0.1085 | NOT SUPPORTED |
| WP2 H2.4b | 0.1323 | n = 497 | 0.1118 | SUPPORTED |
