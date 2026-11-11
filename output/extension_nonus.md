# Extension A: does skill persist where information is less public?

**Specified after the Design 2 results.** Adds outputs only; no earlier output changes.

**Hypothesis.** Skill persists in markets where information is less public (non-US elections and
non-US central-bank decisions), unlike US primaries and CPI.

## Decision rules (fixed before the results below)

- **Sample.** s01 filters (binary, clean resolution, scheduled, >= 3 days, $50k-$3M) on both saved Gamma pulls (end dates Jan-Sep 2026), topics = non-US elections (global-elections / world-elections tags) and non-US central-bank decisions (central-bank names in the question); US-tagged markets dropped; every condition_id of the old 229-market run excluded; at most 3 markets per event.
- **Design (Design 2 structure, forward in time).** Skill from the earliest-resolving 40% of markets (skill_t terciles, >= 5 complete positions); tests on the later-resolving rest, restricted to markets that opened after the wallet's first trade here.
- **Q1 (s10 rule).** Skill identified if Spearman(estimation skill_t, test-period skill_t) > 0 with one-sided p < 0.05 AND High - Low test-period ROI > 0.
- **Gate.** A1, A2, B and C run only if Q1 identifies skill; otherwise the analysis stops at Q1.
- **A1-C.** Exactly s14's specifications, controls, event- and date-clustered SEs and verdict rule (SUPPORTED: primary one-sided p < 0.05 and predicted sign in >= 3 of R1-R4; OPPOSITE if mirrored). H1 / H2 are non-US elections / central banks.

## Sample

| outcome | markets |
|---|---|
| lifetime < 3d | 90342 |
| no topic match | 48238 |
| not cleanly resolved | 452 |
| not scheduled | 409 |
| KEPT | 197 |
| in old 229-market run | 118 |
| not drawn (over 3 per event) | 59 |
| excluded keyword/tag | 12 |

Kept 197 markets (nonus_elections: 144, nonus_central_banks: 53), 99 events. Estimation: 79 markets resolving by 2026-04-13; test: 118. 334,369 taker / 534,761 maker fill rows; 0 markets without trades; price history for 197 markets. Skill labels: 745 wallets.

## Q1. Does skill persist?

- Spearman, estimation vs test-period skill_t: **0.417** (one-sided p = 2.62e-20, 400 wallets with >= 3 test markets)
- High - Low test-period ROI: **+0.161** (one-sided p = 1.92e-05)
- Pooled-ROI label (reported): Spearman 0.232 (p = 9.49e-07), High - Low ROI +0.115

| estimation skill_t tercile | wallets | sample_ROI | sample_hit | median_markets |
|---|---|---|---|---|
| low | 180 | -0.093 | 0.429 | 9.000 |
| mid | 197 | -0.032 | 0.486 | 9.000 |
| high | 176 | 0.068 | 0.666 | 5.000 |

**Verdict: skill IS identified.**

## A1 timing

y = log_hours; coefficient high, predicted < 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | -0.662 | 0.084 | -7.871 | 1.76e-15 | -6.114 | 3,293 | 118 | 61 | 30 | 959 |  |
| PRIMARY: controls + market FE | -0.683 | 0.078 | -8.737 | 1.19e-18 | -7.414 | 3,293 | 118 | 61 | 30 | 959 |  |
| R1: market liquidity controls, no FE | -0.733 | 0.086 | -8.568 | 5.29e-18 | -6.510 | 3,293 | 118 | 61 | 30 | 959 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.870 | 0.090 | -9.698 | 1.54e-22 | -7.235 | 1,865 | 118 | 61 | 30 | 613 |  |
| R3: pooled-ROI terciles | -0.141 | 0.048 | -2.910 | 0.00181 | -2.452 | 3,118 | 118 | 61 | 30 | 1,600 |  |
| R4: markets weighted equally | -0.509 | 0.086 | -5.928 | 1.53e-09 | -4.304 | 3,293 | 118 | 61 | 30 | 959 |  |
| H1: politics markets | -0.567 | 0.092 | -6.148 | 3.93e-10 | -4.537 | 2,412 | 97 | 51 | 22 | 647 |  |
| H2: economics markets | -0.942 | 0.123 | -7.680 | 7.97e-15 | -6.971 | 881 | 21 | 10 | 9 | 312 |  |
| H3: low-liquidity tercile | -0.661 | 0.156 | -4.248 | 1.08e-05 | -3.343 | 898 | 40 | 32 | 19 | 250 |  |
| H4: mid-liquidity tercile | -0.655 | 0.105 | -6.269 | 1.82e-10 | -6.647 | 1,180 | 39 | 30 | 18 | 353 |  |
| H5: high-liquidity tercile | -0.740 | 0.115 | -6.455 | 5.42e-11 | -8.323 | 1,215 | 39 | 24 | 13 | 356 |  |
| H6: first half of sample period | -0.850 | 0.085 | -10.022 | 6.11e-24 | -9.777 | 2,057 | 59 | 26 | 14 | 641 |  |
| H7: second half of sample period | -0.390 | 0.139 | -2.808 | 0.0025 | -2.277 | 1,236 | 59 | 36 | 17 | 318 |  |

Leave one event out: coefficient ranges -0.7042 to -0.6451 (full -0.6833); same sign in 100% of drops; most influential event *bank-of-russia-decision-in-april* (without it -0.6451, t = -8.71).

- Primary -0.6833: t = -8.74 clustered by event, t = -7.41 by date; predicted sign in 4 of 4 robustness specs and 7 of 7 subsamples (0 significantly opposite).

**Verdict: SUPPORTED** (event-clustered; with date clustering: SUPPORTED). Hypothesis: high-skill wallets enter closer to resolution. Heterogeneity: SYSTEMATIC across subsamples.

## A1 secondary (entry_life)

y = entry_life; coefficient high, predicted > 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.165 | 0.020 | 8.404 | 2.15e-17 | 7.657 | 3,293 | 118 | 61 | 30 | 959 |  |
| PRIMARY: controls + market FE | 0.175 | 0.018 | 9.842 | 3.7e-23 | 9.324 | 3,293 | 118 | 61 | 30 | 959 |  |
| R1: market liquidity controls, no FE | 0.167 | 0.018 | 9.172 | 2.32e-20 | 7.933 | 3,293 | 118 | 61 | 30 | 959 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.226 | 0.019 | 11.774 | 2.66e-32 | 9.218 | 1,865 | 118 | 61 | 30 | 613 |  |
| R3: pooled-ROI terciles | 0.067 | 0.015 | 4.317 | 7.9e-06 | 3.813 | 3,118 | 118 | 61 | 30 | 1,600 |  |
| R4: markets weighted equally | 0.134 | 0.019 | 6.961 | 1.68e-12 | 5.010 | 3,293 | 118 | 61 | 30 | 959 |  |
| H1: politics markets | 0.150 | 0.020 | 7.705 | 6.55e-15 | 6.822 | 2,412 | 97 | 51 | 22 | 647 |  |
| H2: economics markets | 0.232 | 0.033 | 7.053 | 8.75e-13 | 5.888 | 881 | 21 | 10 | 9 | 312 |  |
| H3: low-liquidity tercile | 0.159 | 0.031 | 5.181 | 1.1e-07 | 4.004 | 898 | 40 | 32 | 19 | 250 |  |
| H4: mid-liquidity tercile | 0.159 | 0.024 | 6.577 | 2.4e-11 | 6.690 | 1,180 | 39 | 30 | 18 | 353 |  |
| H5: high-liquidity tercile | 0.203 | 0.026 | 7.726 | 5.55e-15 | 10.159 | 1,215 | 39 | 24 | 13 | 356 |  |
| H6: first half of sample period | 0.203 | 0.021 | 9.821 | 4.57e-23 | 10.409 | 2,057 | 59 | 26 | 14 | 641 |  |
| H7: second half of sample period | 0.123 | 0.029 | 4.219 | 1.22e-05 | 3.590 | 1,236 | 59 | 36 | 17 | 318 |  |

Leave one event out: coefficient ranges +0.1664 to +0.1786 (full +0.1746); same sign in 100% of drops; most influential event *bank-of-japan-decision-in-april* (without it +0.1664, t = 9.53).

- Primary +0.1746: t = 9.84 clustered by event, t = 9.32 by date; predicted sign in 4 of 4 robustness specs and 7 of 7 subsamples (0 significantly opposite).

**Verdict: SUPPORTED** (event-clustered; with date clustering: SUPPORTED). Hypothesis: high-skill wallets enter later in market life. Heterogeneity: SYSTEMATIC across subsamples.

## A2 late informativeness

y = z_res; coefficient hxl, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.048 | 0.130 | 0.366 | 0.357 | 0.366 | 11,576 | 114 | 60 | 29 | 898 |  |
| PRIMARY: controls + market FE | 0.104 | 0.147 | 0.709 | 0.239 | 0.756 | 11,576 | 114 | 60 | 29 | 898 |  |
| R1: market liquidity controls, no FE | 0.060 | 0.141 | 0.423 | 0.336 | 0.437 | 11,576 | 114 | 60 | 29 | 898 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.026 | 0.179 | -0.144 | 0.557 | -0.154 | 6,712 | 113 | 59 | 28 | 651 |  |
| R3: pooled-ROI terciles | -0.178 | 0.072 | -2.463 | 0.993 | -2.485 | 7,855 | 113 | 60 | 29 | 4,166 |  |
| R4: markets weighted equally | 0.134 | 0.160 | 0.838 | 0.201 | 0.886 | 11,576 | 114 | 60 | 29 | 898 |  |
| H1: politics markets | 0.115 | 0.185 | 0.621 | 0.267 | 0.671 | 8,540 | 94 | 51 | 22 | 637 |  |
| H2: economics markets | 0.159 | 0.125 | 1.275 | 0.101 | 1.514 | 3,036 | 20 | 9 | 8 | 261 |  |
| H3: low-liquidity tercile | -0.138 | 0.414 | -0.334 | 0.631 | -0.383 | 1,806 | 37 | 30 | 18 | 150 |  |
| H4: mid-liquidity tercile | 0.127 | 0.132 | 0.957 | 0.169 | 0.978 | 4,112 | 38 | 30 | 18 | 383 |  |
| H5: high-liquidity tercile | 0.182 | 0.194 | 0.940 | 0.174 | 0.906 | 5,658 | 39 | 24 | 13 | 365 |  |
| H6: first half of sample period | 0.184 | 0.196 | 0.939 | 0.174 | 1.053 | 8,265 | 56 | 26 | 14 | 645 |  |
| H7: second half of sample period | -0.043 | 0.171 | -0.254 | 0.6 | -0.220 | 3,311 | 58 | 35 | 16 | 253 |  |

Leave one event out: coefficient ranges +0.0182 to +0.1889 (full +0.1043); same sign in 100% of drops; most influential event *hungary-election-tisza-wins-at-least-seats* (without it +0.0182, t = 0.13).

- Primary +0.1043: t = 0.71 clustered by event, t = 0.76 by date; predicted sign in 2 of 4 robustness specs and 5 of 7 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill wallets' late trades are more informative. Heterogeneity: SYSTEMATIC across subsamples.

## B splitting

y = build_hhi; coefficient high, predicted < 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.105 | 0.013 | 7.840 | 1 | 6.866 | 3,293 | 118 | 61 | 30 | 959 |  |
| PRIMARY: controls + market FE | 0.076 | 0.013 | 5.989 | 1 | 4.257 | 3,293 | 118 | 61 | 30 | 959 |  |
| R1: market liquidity controls, no FE | 0.070 | 0.012 | 5.641 | 1 | 4.006 | 3,293 | 118 | 61 | 30 | 959 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.075 | 0.017 | 4.453 | 1 | 3.113 | 1,865 | 118 | 61 | 30 | 613 |  |
| R3: pooled-ROI terciles | -0.046 | 0.012 | -3.868 | 5.49e-05 | -3.098 | 3,118 | 118 | 61 | 30 | 1,600 |  |
| R4: markets weighted equally | 0.043 | 0.015 | 2.795 | 0.997 | 2.021 | 3,293 | 118 | 61 | 30 | 959 |  |
| H1: politics markets | 0.065 | 0.016 | 4.149 | 1 | 2.753 | 2,412 | 97 | 51 | 22 | 647 |  |
| H2: economics markets | 0.099 | 0.020 | 4.869 | 1 | 4.890 | 881 | 21 | 10 | 9 | 312 |  |
| H3: low-liquidity tercile | 0.064 | 0.033 | 1.925 | 0.973 | 1.906 | 898 | 40 | 32 | 19 | 250 |  |
| H4: mid-liquidity tercile | 0.074 | 0.020 | 3.791 | 1 | 3.176 | 1,180 | 39 | 30 | 18 | 353 |  |
| H5: high-liquidity tercile | 0.088 | 0.030 | 2.964 | 0.998 | 2.366 | 1,215 | 39 | 24 | 13 | 356 |  |
| H6: first half of sample period | 0.094 | 0.014 | 6.614 | 1 | 4.141 | 2,057 | 59 | 26 | 14 | 641 |  |
| H7: second half of sample period | 0.043 | 0.023 | 1.883 | 0.97 | 1.889 | 1,236 | 59 | 36 | 17 | 318 |  |

Leave one event out: coefficient ranges +0.0716 to +0.0799 (full +0.0761); same sign in 100% of drops; most influential event *bulgaria-parliamentary-election-winner* (without it +0.0716, t = 5.67).

- Primary +0.0761: t = 5.99 clustered by event, t = 4.26 by date; predicted sign in 1 of 4 robustness specs and 0 of 7 subsamples (5 significantly opposite).

**Verdict: OPPOSITE** (event-clustered; with date clustering: OPPOSITE). Hypothesis: high-skill wallets build positions in more, smaller slices. Heterogeneity: NOT systematic across subsamples.

## C short horizon (24h)

y = z_24h; coefficient high, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.036 | 0.018 | 2.030 | 0.0212 | 1.966 | 11,576 | 114 | 60 | 29 | 898 |  |
| PRIMARY: controls + market FE | 0.036 | 0.019 | 1.942 | 0.0261 | 1.635 | 11,576 | 114 | 60 | 29 | 898 |  |
| R1: market liquidity controls, no FE | 0.037 | 0.018 | 2.026 | 0.0214 | 1.823 | 11,576 | 114 | 60 | 29 | 898 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.026 | 0.014 | 1.889 | 0.0294 | 1.913 | 6,712 | 113 | 59 | 28 | 651 |  |
| R3: pooled-ROI terciles | 0.003 | 0.010 | 0.276 | 0.391 | 0.247 | 7,855 | 113 | 60 | 29 | 4,166 |  |
| R4: markets weighted equally | 0.056 | 0.019 | 2.904 | 0.00184 | 2.311 | 11,576 | 114 | 60 | 29 | 898 |  |
| H1: politics markets | 0.036 | 0.026 | 1.380 | 0.0838 | 1.161 | 8,540 | 94 | 51 | 22 | 637 |  |
| H2: economics markets | 0.037 | 0.012 | 2.986 | 0.00141 | 3.886 | 3,036 | 20 | 9 | 8 | 261 |  |
| H3: low-liquidity tercile | 0.038 | 0.055 | 0.686 | 0.246 | 0.649 | 1,806 | 37 | 30 | 18 | 150 |  |
| H4: mid-liquidity tercile | 0.019 | 0.022 | 0.866 | 0.193 | 0.868 | 4,112 | 38 | 30 | 18 | 383 |  |
| H5: high-liquidity tercile | 0.049 | 0.033 | 1.453 | 0.0731 | 1.443 | 5,658 | 39 | 24 | 13 | 365 |  |
| H6: first half of sample period | 0.039 | 0.024 | 1.610 | 0.0537 | 1.476 | 8,265 | 56 | 26 | 14 | 645 |  |
| H7: second half of sample period | 0.034 | 0.028 | 1.221 | 0.111 | 0.810 | 3,311 | 58 | 35 | 16 | 253 |  |

Leave one event out: coefficient ranges +0.0236 to +0.0435 (full +0.0360); same sign in 100% of drops; most influential event *hungary-election-tisza-wins-at-least-seats* (without it +0.0236, t = 1.58).

- Primary +0.0360: t = 1.94 clustered by event, t = 1.63 by date; predicted sign in 4 of 4 robustness specs and 7 of 7 subsamples (0 significantly opposite).

**Verdict: SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill trades predict 24h price moves. Heterogeneity: SYSTEMATIC across subsamples.

## C short horizon (1h), secondary

y = z_1h; coefficient high, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.018 | 0.008 | 2.348 | 0.00944 | 2.769 | 11,576 | 114 | 60 | 29 | 898 |  |
| PRIMARY: controls + market FE | 0.013 | 0.008 | 1.641 | 0.0504 | 1.878 | 11,576 | 114 | 60 | 29 | 898 |  |
| R1: market liquidity controls, no FE | 0.016 | 0.008 | 1.960 | 0.025 | 2.068 | 11,576 | 114 | 60 | 29 | 898 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.022 | 0.009 | 2.459 | 0.00696 | 2.493 | 6,712 | 113 | 59 | 28 | 651 |  |
| R3: pooled-ROI terciles | -0.000 | 0.005 | -0.014 | 0.506 | -0.020 | 7,855 | 113 | 60 | 29 | 4,166 |  |
| R4: markets weighted equally | 0.018 | 0.009 | 1.931 | 0.0268 | 1.907 | 11,576 | 114 | 60 | 29 | 898 |  |
| H1: politics markets | 0.010 | 0.011 | 0.939 | 0.174 | 1.073 | 8,540 | 94 | 51 | 22 | 637 |  |
| H2: economics markets | 0.021 | 0.006 | 3.680 | 0.000117 | 3.347 | 3,036 | 20 | 9 | 8 | 261 |  |
| H3: low-liquidity tercile | -0.010 | 0.018 | -0.554 | 0.71 | -0.540 | 1,806 | 37 | 30 | 18 | 150 |  |
| H4: mid-liquidity tercile | 0.010 | 0.010 | 0.977 | 0.164 | 0.945 | 4,112 | 38 | 30 | 18 | 383 |  |
| H5: high-liquidity tercile | 0.024 | 0.013 | 1.897 | 0.0289 | 1.970 | 5,658 | 39 | 24 | 13 | 365 |  |
| H6: first half of sample period | 0.009 | 0.009 | 0.942 | 0.173 | 1.172 | 8,265 | 56 | 26 | 14 | 645 |  |
| H7: second half of sample period | 0.018 | 0.013 | 1.434 | 0.0757 | 1.184 | 3,311 | 58 | 35 | 16 | 253 |  |

Leave one event out: coefficient ranges +0.0090 to +0.0157 (full +0.0125); same sign in 100% of drops; most influential event *hungary-election-tisza-wins-at-least-seats* (without it +0.0090, t = 1.24).

- Primary +0.0125: t = 1.64 clustered by event, t = 1.88 by date; predicted sign in 3 of 4 robustness specs and 6 of 7 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: SUPPORTED). Hypothesis: high-skill trades predict 1h price moves. Heterogeneity: SYSTEMATIC across subsamples.

### Things to watch

- A2 late informativeness: dropping event *hungary-election-tisza-wins-at-least-seats* moves the primary estimate +0.1043 -> +0.0182.
- C short horizon (24h): verdict changes with date clustering (SUPPORTED -> NOT SUPPORTED).
- C short horizon (1h), secondary: verdict changes with date clustering (NOT SUPPORTED -> SUPPORTED).

## Comparison with the US designs

US Design 1: split-half on the 134 US markets. US Design 2: Jan-Apr 2026 pre-period skill. Non-US:
this extension. Verdicts for Design 2 and non-US are event- / date-clustered.

| test | Design 1 | Design 1 verdict | Design 2 | Design 2 verdict | Non-US | Non-US verdict |
|---|---|---|---|---|---|---|
| Q1 persistence (Spearman; ROI gap) | 0.093; -0.000 | not identified | 0.130; -0.159 | not identified | 0.417; +0.161 | identified |
| A1 timing: entry_life (High > Low) | +0.0766 (t 8.49) | SUPPORTED | -0.0777 (t -3.38; date-cl. -3.11) | OPPOSITE / OPPOSITE | +0.1746 (t 9.84; date-cl. 9.32) | SUPPORTED / SUPPORTED |
| A1 timing: log hours to resolution (High < Low), D2 only |  |  | +0.3705 (t 2.86; date-cl. 2.63) | OPPOSITE / OPPOSITE | -0.6833 (t -8.74; date-cl. -7.41) | SUPPORTED / SUPPORTED |
| A2 late informativeness (High x Late > 0) | -0.3510 (t -1.56) | NOT SUPPORTED | -0.0081 (t -0.08; date-cl. -0.09) | NOT SUPPORTED / NOT SUPPORTED | +0.1043 (t 0.71; date-cl. 0.76) | NOT SUPPORTED / NOT SUPPORTED |
| B splitting: build_hhi (High < Low) | +0.0448 (t 3.54) | OPPOSITE | +0.0521 (t 2.95; date-cl. 2.86) | OPPOSITE / OPPOSITE | +0.0761 (t 5.99; date-cl. 4.26) | OPPOSITE / OPPOSITE |
| C short horizon 24h (High > Low) | +0.0152 (t 0.73) | NOT SUPPORTED | -0.0099 (t -0.60; date-cl. -0.86) | NOT SUPPORTED / NOT SUPPORTED | +0.0360 (t 1.94; date-cl. 1.63) | SUPPORTED / NOT SUPPORTED |
| C short horizon 1h (High > Low) | +0.0037 (t 0.51) | NOT SUPPORTED | +0.0070 (t 0.88; date-cl. 1.01) | NOT SUPPORTED / NOT SUPPORTED | +0.0125 (t 1.64; date-cl. 1.88) | NOT SUPPORTED / SUPPORTED |

## Addendum: power (from s16_power.py)

Same rules as above, applied to the 197-market non-US sample (s17: skill from the earliest 40% of markets,
tests on the rest; event-clustered, date-clustered MDE alongside). Check: the 6 regression estimates
and SEs reproduce `extension_nonus.md` (max absolute difference 2.2e-16).

| test | predicted | estimate | SE | MDE | MDE (units) | MDE / SD(y) | |estimate| / MDE | detection at MDE | MDE (date-clustered) | clusters |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 timing | - | -0.683 | 0.078 | 0.194 | 0.194 log points = 18% fewer hours before resolution | 0.116 | 3.514 | 0.785 | 0.229 | 61 |
| A1 timing (entry_life) | + | 0.175 | 0.018 | 0.044 | 4.4 points of market life | 0.129 | 3.958 | 0.805 | 0.047 | 61 |
| A2 late informativeness | + | 0.104 | 0.147 | 0.366 | 0.366 z units | 0.394 | 0.285 | 0.775 | 0.343 | 60 |
| B splitting | - | 0.076 | 0.013 | 0.032 | 0.032 HHI (6% of the mean HHI 0.50) | 0.088 | 2.409 | 0.800 | 0.044 | 61 |
| C 24h markout | + | 0.036 | 0.019 | 0.046 | 0.046 z units | 0.138 | 0.781 | 0.814 | 0.055 | 60 |
| C 1h markout | + | 0.013 | 0.008 | 0.019 | 0.019 z units | 0.141 | 0.660 | 0.800 | 0.017 | 60 |
| Q1 persistence (Spearman) | + | 0.417 | 0.050 | 0.125 | rho = 0.125 |  | 3.348 | 0.801 |  |  |
| Q1 High - Low ROI | + | 0.161 | 0.039 | 0.097 | 9.7 points of ROI |  | 1.656 | 0.765 |  |  |

Simulated detection at the MDE ranges 76%-81% (target 80%).

