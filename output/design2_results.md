# Design 2: pre-period skill, tested on all 134 sample markets

**Design 2, specified after seeing the Milestone II results.** It is an additional design; nothing in
`skill_and_informativeness.md`, `milestone2_results.md` or `exploratory_skill_measure.md` changes.

## Data

- Pre-period: 22 markets resolving 2026-01-01 to 2026-04-30 that pass the same s01 filters (economics: 13, politics: 9); no overall or per-topic cap, at most 3 per event. 31,183 taker and 44,290 maker fill rows; 0 markets without trades.
- Skill labels (>= 5 complete pre-period positions): 169 wallets, of which 159 trade in the sample markets. High/Low wallets: skill_t terciles 113; |skill_t| >= 1.645 51; pooled-ROI terciles 113.
- Test sample: 134 sample markets (74 events, 26 election/release dates). Restricting to markets that opened after the wallet's first trade in our data keeps 1,758 of 3,154 High/Low complete positions.

## Design and decision rules (fixed before the results below)

| spec | what it is |
|---|---|
| Baseline | skill_t terciles, no controls, no FE (reference only) |
| PRIMARY | skill_t terciles, observation controls + first active date + market FE |
| R1 | as primary, market liquidity controls instead of FE |
| R2 | label: skill_t >= 1.645 vs <= -1.645 |
| R3 | label: pooled-ROI terciles |
| R4 | as primary, each market weighted equally |
| H1-H7 | primary within politics / economics; low / mid / high liquidity tercile; first / second half of the sample period |

Observation controls are s11's (positions: log size, taker share; trades: log trailing-24h volume,
|p0 - 0.5|, log trade size) plus the wallet's first active date. SEs are clustered by **event**
(primary) and, reported alongside, by **election/release date** (date of the scheduled end).

**Decision rule (s10/s11's).** SUPPORTED if the pre-named coefficient has the predicted sign with
one-sided p < 0.05 in the PRIMARY spec (event-clustered) AND the predicted sign in at least 3 of
R1-R4; OPPOSITE if the same holds for the opposite sign; otherwise NOT SUPPORTED. The verdict is
repeated with date clustering. SYSTEMATIC: predicted sign in at least 5 of 7 subsamples, none
significantly opposite. Q1 uses s10's rule: Spearman(pre-period skill_t, sample-period skill_t) > 0
with one-sided p < 0.05 AND High - Low sample-period ROI > 0.

| test | outcome | coefficient | predicted |
|---|---|---|---|
| A1 timing | log hours before resolution at entry | High | < 0 (later) |
| A1 secondary | entry_life | High | > 0 |
| A2 late informativeness | z_res | High x Late | > 0 |
| B splitting | build_hhi | High | < 0 |
| C short horizon | z_24h (primary), z_1h | High | > 0 |

## Q1. Does pre-period skill persist into the sample period?

- Spearman, pre-period vs sample-period skill_t: **0.130** (one-sided p = 0.0571, 146 wallets with >= 3 sample markets)
- High - Low sample-period ROI (skill_t terciles): **-0.159** (one-sided p = 0.876)
- Pooled-ROI label (reported): Spearman 0.179 (p = 0.0147), High - Low ROI -0.105 (p = 0.773)

| pre-period skill_t tercile | wallets | sample_ROI | sample_hit | median_markets |
|---|---|---|---|---|
| low | 54 | 0.149 | 0.415 | 26.500 |
| mid | 55 | -0.045 | 0.476 | 34.000 |
| high | 50 | -0.011 | 0.506 | 14.000 |

**Verdict: skill is NOT identified** (pooled-ROI label: not identified).

## A1 timing

y = log_hours; coefficient high, predicted < 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.308 | 0.158 | 1.950 | 0.974 | 1.838 | 1,758 | 132 | 73 | 26 | 600 |  |
| PRIMARY: controls + market FE | 0.370 | 0.130 | 2.857 | 0.998 | 2.630 | 1,758 | 132 | 73 | 26 | 600 |  |
| R1: market liquidity controls, no FE | 0.622 | 0.147 | 4.223 | 1 | 3.782 | 1,758 | 132 | 73 | 26 | 600 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.486 | 0.147 | 3.315 | 1 | 2.852 | 626 | 127 | 72 | 25 | 153 |  |
| R3: pooled-ROI terciles | 0.178 | 0.116 | 1.525 | 0.936 | 1.561 | 2,155 | 132 | 73 | 26 | 1,137 |  |
| R4: markets weighted equally | 0.442 | 0.106 | 4.187 | 1 | 3.596 | 1,758 | 132 | 73 | 26 | 600 |  |
| H1: politics markets | 0.569 | 0.101 | 5.634 | 1 | 4.682 | 1,423 | 115 | 65 | 21 | 484 |  |
| H2: economics markets | -0.592 | 0.317 | -1.864 | 0.0311 | -1.765 | 335 | 17 | 8 | 6 | 116 |  |
| H3: low-liquidity tercile | 0.571 | 0.210 | 2.723 | 0.997 | 2.466 | 580 | 45 | 38 | 20 | 196 |  |
| H4: mid-liquidity tercile | 0.185 | 0.212 | 0.871 | 0.808 | 0.807 | 628 | 44 | 38 | 18 | 211 |  |
| H5: high-liquidity tercile | 0.384 | 0.134 | 2.862 | 0.998 | 2.911 | 550 | 43 | 29 | 13 | 193 |  |
| H6: first half of sample period | 0.032 | 0.160 | 0.198 | 0.579 | 0.177 | 905 | 65 | 33 | 13 | 341 |  |
| H7: second half of sample period | 0.813 | 0.158 | 5.143 | 1 | 5.114 | 853 | 67 | 40 | 13 | 259 |  |

Leave one event out: coefficient ranges +0.3369 to +0.4593 (full +0.3705); same sign in 100% of drops; most influential event *june-inflation-us-annual-20260610151727862* (without it +0.4593, t = 4.41).

- Primary +0.3705: t = 2.86 clustered by event, t = 2.63 by date; predicted sign in 0 of 4 robustness specs and 1 of 7 subsamples (4 significantly opposite).

**Verdict: OPPOSITE** (event-clustered; with date clustering: OPPOSITE). Hypothesis: high-skill wallets enter closer to resolution. Heterogeneity: NOT systematic across subsamples.

## A1 secondary (entry_life)

y = entry_life; coefficient high, predicted > 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | -0.045 | 0.025 | -1.831 | 0.966 | -1.799 | 1,758 | 132 | 73 | 26 | 600 |  |
| PRIMARY: controls + market FE | -0.078 | 0.023 | -3.384 | 1 | -3.113 | 1,758 | 132 | 73 | 26 | 600 |  |
| R1: market liquidity controls, no FE | -0.076 | 0.023 | -3.256 | 0.999 | -3.242 | 1,758 | 132 | 73 | 26 | 600 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.033 | 0.035 | -0.953 | 0.83 | -0.935 | 626 | 127 | 72 | 25 | 153 |  |
| R3: pooled-ROI terciles | -0.001 | 0.019 | -0.057 | 0.523 | -0.065 | 2,155 | 132 | 73 | 26 | 1,137 |  |
| R4: markets weighted equally | -0.084 | 0.020 | -4.254 | 1 | -3.645 | 1,758 | 132 | 73 | 26 | 600 |  |
| H1: politics markets | -0.101 | 0.019 | -5.311 | 1 | -4.593 | 1,423 | 115 | 65 | 21 | 484 |  |
| H2: economics markets | 0.048 | 0.079 | 0.603 | 0.273 | 0.607 | 335 | 17 | 8 | 6 | 116 |  |
| H3: low-liquidity tercile | -0.136 | 0.030 | -4.500 | 1 | -3.772 | 580 | 45 | 38 | 20 | 196 |  |
| H4: mid-liquidity tercile | -0.045 | 0.043 | -1.036 | 0.85 | -0.991 | 628 | 44 | 38 | 18 | 211 |  |
| H5: high-liquidity tercile | -0.060 | 0.026 | -2.316 | 0.99 | -2.426 | 550 | 43 | 29 | 13 | 193 |  |
| H6: first half of sample period | -0.027 | 0.032 | -0.860 | 0.805 | -0.726 | 905 | 65 | 33 | 13 | 341 |  |
| H7: second half of sample period | -0.145 | 0.028 | -5.218 | 1 | -6.818 | 853 | 67 | 40 | 13 | 259 |  |

Leave one event out: coefficient ranges -0.0947 to -0.0713 (full -0.0777); same sign in 100% of drops; most influential event *june-inflation-us-annual-20260610151727862* (without it -0.0947, t = -5.58).

- Primary -0.0777: t = -3.38 clustered by event, t = -3.11 by date; predicted sign in 0 of 4 robustness specs and 1 of 7 subsamples (4 significantly opposite).

**Verdict: OPPOSITE** (event-clustered; with date clustering: OPPOSITE). Hypothesis: high-skill wallets enter later in market life. Heterogeneity: NOT systematic across subsamples.

## A2 late informativeness

y = z_res; coefficient hxl, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.042 | 0.115 | 0.366 | 0.357 | 0.418 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| PRIMARY: controls + market FE | -0.008 | 0.107 | -0.075 | 0.53 | -0.085 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| R1: market liquidity controls, no FE | 0.029 | 0.115 | 0.256 | 0.399 | 0.303 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.043 | 0.143 | 0.304 | 0.381 | 0.349 | 2,216 | 117 | 71 | 25 | 546 |  |
| R3: pooled-ROI terciles | 0.129 | 0.095 | 1.357 | 0.0874 | 1.312 | 15,921 | 130 | 73 | 26 | 6,008 |  |
| R4: markets weighted equally | 0.007 | 0.113 | 0.059 | 0.476 | 0.075 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| H1: politics markets | -0.041 | 0.136 | -0.301 | 0.618 | -0.356 | 11,359 | 112 | 65 | 21 | 2,430 |  |
| H2: economics markets | 0.141 | 0.166 | 0.848 | 0.198 | 0.824 | 1,783 | 17 | 8 | 6 | 547 |  |
| H3: low-liquidity tercile | 0.030 | 0.112 | 0.270 | 0.393 | 0.252 | 3,304 | 43 | 37 | 19 | 697 |  |
| H4: mid-liquidity tercile | -0.201 | 0.163 | -1.235 | 0.892 | -1.825 | 3,869 | 44 | 38 | 18 | 879 |  |
| H5: high-liquidity tercile | 0.141 | 0.227 | 0.620 | 0.268 | 0.620 | 5,969 | 42 | 29 | 13 | 1,401 |  |
| H6: first half of sample period | -0.015 | 0.147 | -0.103 | 0.541 | -0.101 | 6,613 | 64 | 33 | 13 | 2,083 |  |
| H7: second half of sample period | -0.126 | 0.143 | -0.883 | 0.811 | -1.196 | 6,529 | 65 | 40 | 13 | 894 |  |

Leave one event out: coefficient ranges -0.0950 to +0.0182 (full -0.0081); same sign in 85% of drops; most influential event *colorado-governor-democratic-primary-winner* (without it -0.0950, t = -1.38).

- Primary -0.0081: t = -0.08 clustered by event, t = -0.09 by date; predicted sign in 4 of 4 robustness specs and 3 of 7 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill wallets' late trades are more informative. Heterogeneity: NOT systematic across subsamples.

## B splitting

y = build_hhi; coefficient high, predicted < 0 ; positions (incomplete positions dropped).

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.105 | 0.018 | 5.753 | 1 | 6.503 | 1,758 | 132 | 73 | 26 | 600 |  |
| PRIMARY: controls + market FE | 0.052 | 0.018 | 2.951 | 0.998 | 2.855 | 1,758 | 132 | 73 | 26 | 600 |  |
| R1: market liquidity controls, no FE | 0.037 | 0.016 | 2.219 | 0.987 | 2.091 | 1,758 | 132 | 73 | 26 | 600 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.010 | 0.026 | 0.380 | 0.648 | 0.419 | 626 | 127 | 72 | 25 | 153 |  |
| R3: pooled-ROI terciles | 0.012 | 0.012 | 0.941 | 0.827 | 0.991 | 2,155 | 132 | 73 | 26 | 1,137 |  |
| R4: markets weighted equally | 0.052 | 0.018 | 2.931 | 0.998 | 2.767 | 1,758 | 132 | 73 | 26 | 600 |  |
| H1: politics markets | 0.053 | 0.016 | 3.362 | 1 | 2.963 | 1,423 | 115 | 65 | 21 | 484 |  |
| H2: economics markets | 0.045 | 0.061 | 0.732 | 0.768 | 0.768 | 335 | 17 | 8 | 6 | 116 |  |
| H3: low-liquidity tercile | 0.021 | 0.031 | 0.664 | 0.747 | 0.721 | 580 | 45 | 38 | 20 | 196 |  |
| H4: mid-liquidity tercile | 0.074 | 0.028 | 2.649 | 0.996 | 2.417 | 628 | 44 | 38 | 18 | 211 |  |
| H5: high-liquidity tercile | 0.071 | 0.025 | 2.798 | 0.997 | 2.371 | 550 | 43 | 29 | 13 | 193 |  |
| H6: first half of sample period | 0.079 | 0.024 | 3.286 | 0.999 | 2.996 | 905 | 65 | 33 | 13 | 341 |  |
| H7: second half of sample period | 0.020 | 0.024 | 0.804 | 0.789 | 0.964 | 853 | 67 | 40 | 13 | 259 |  |

Leave one event out: coefficient ranges +0.0440 to +0.0605 (full +0.0521); same sign in 100% of drops; most influential event *july-inflation-us-annual-20260714150613267* (without it +0.0605, t = 3.80).

- Primary +0.0521: t = 2.95 clustered by event, t = 2.86 by date; predicted sign in 0 of 4 robustness specs and 0 of 7 subsamples (4 significantly opposite).

**Verdict: OPPOSITE** (event-clustered; with date clustering: OPPOSITE). Hypothesis: high-skill wallets build positions in more, smaller slices. Heterogeneity: NOT systematic across subsamples.

## C short horizon (24h)

y = z_24h; coefficient high, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | -0.000 | 0.014 | -0.034 | 0.514 | -0.049 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| PRIMARY: controls + market FE | -0.010 | 0.017 | -0.598 | 0.725 | -0.863 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| R1: market liquidity controls, no FE | -0.002 | 0.016 | -0.151 | 0.56 | -0.240 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.004 | 0.016 | -0.253 | 0.6 | -0.304 | 2,216 | 117 | 71 | 25 | 546 |  |
| R3: pooled-ROI terciles | -0.012 | 0.014 | -0.846 | 0.801 | -0.988 | 15,921 | 130 | 73 | 26 | 6,008 |  |
| R4: markets weighted equally | -0.011 | 0.022 | -0.497 | 0.69 | -0.760 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| H1: politics markets | -0.015 | 0.021 | -0.725 | 0.766 | -1.071 | 11,359 | 112 | 65 | 21 | 2,430 |  |
| H2: economics markets | 0.004 | 0.017 | 0.252 | 0.401 | 0.247 | 1,783 | 17 | 8 | 6 | 547 |  |
| H3: low-liquidity tercile | -0.031 | 0.029 | -1.060 | 0.855 | -0.918 | 3,304 | 43 | 37 | 19 | 697 |  |
| H4: mid-liquidity tercile | -0.019 | 0.023 | -0.840 | 0.8 | -0.947 | 3,869 | 44 | 38 | 18 | 879 |  |
| H5: high-liquidity tercile | 0.002 | 0.026 | 0.071 | 0.472 | 0.060 | 5,969 | 42 | 29 | 13 | 1,401 |  |
| H6: first half of sample period | -0.019 | 0.024 | -0.793 | 0.786 | -1.921 | 6,613 | 64 | 33 | 13 | 2,083 |  |
| H7: second half of sample period | -0.007 | 0.020 | -0.356 | 0.639 | -0.287 | 6,529 | 65 | 40 | 13 | 894 |  |

Leave one event out: coefficient ranges -0.0156 to +0.0005 (full -0.0099); same sign in 99% of drops; most influential event *co-03-democratic-primary-winner-20260624153934367* (without it +0.0005, t = 0.04).

- Primary -0.0099: t = -0.60 clustered by event, t = -0.86 by date; predicted sign in 0 of 4 robustness specs and 2 of 7 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill trades predict 24h price moves. Heterogeneity: NOT systematic across subsamples.

## C short horizon (1h), secondary

y = z_1h; coefficient high, predicted > 0 ; cell-weighted taker trades at p0 in [0.02, 0.98], Late = last 10% of life.

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates | high obs | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.009 | 0.008 | 1.097 | 0.136 | 1.333 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| PRIMARY: controls + market FE | 0.007 | 0.008 | 0.879 | 0.19 | 1.010 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| R1: market liquidity controls, no FE | 0.010 | 0.008 | 1.334 | 0.0911 | 1.591 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| R2: alt skill (|skill_t| >= 1.645) | -0.009 | 0.010 | -0.903 | 0.817 | -0.963 | 2,216 | 117 | 71 | 25 | 546 |  |
| R3: pooled-ROI terciles | -0.001 | 0.006 | -0.175 | 0.569 | -0.293 | 15,921 | 130 | 73 | 26 | 6,008 |  |
| R4: markets weighted equally | 0.002 | 0.009 | 0.259 | 0.398 | 0.243 | 13,142 | 129 | 73 | 26 | 2,977 |  |
| H1: politics markets | 0.007 | 0.010 | 0.741 | 0.229 | 0.853 | 11,359 | 112 | 65 | 21 | 2,430 |  |
| H2: economics markets | 0.006 | 0.005 | 1.217 | 0.112 | 1.676 | 1,783 | 17 | 8 | 6 | 547 |  |
| H3: low-liquidity tercile | 0.000 | 0.013 | 0.021 | 0.492 | 0.017 | 3,304 | 43 | 37 | 19 | 697 |  |
| H4: mid-liquidity tercile | -0.017 | 0.013 | -1.296 | 0.902 | -1.032 | 3,869 | 44 | 38 | 18 | 879 |  |
| H5: high-liquidity tercile | 0.028 | 0.012 | 2.350 | 0.0094 | 3.673 | 5,969 | 42 | 29 | 13 | 1,401 |  |
| H6: first half of sample period | 0.008 | 0.010 | 0.810 | 0.209 | 1.016 | 6,613 | 64 | 33 | 13 | 2,083 |  |
| H7: second half of sample period | 0.000 | 0.011 | 0.003 | 0.499 | 0.003 | 6,529 | 65 | 40 | 13 | 894 |  |

Leave one event out: coefficient ranges +0.0038 to +0.0100 (full +0.0070); same sign in 100% of drops; most influential event *ny-13-democratic-primary-winner* (without it +0.0038, t = 0.50).

- Primary +0.0070: t = 0.88 clustered by event, t = 1.01 by date; predicted sign in 2 of 4 robustness specs and 6 of 7 subsamples (0 significantly opposite).

**Verdict: NOT SUPPORTED** (event-clustered; with date clustering: NOT SUPPORTED). Hypothesis: high-skill trades predict 1h price moves. Heterogeneity: SYSTEMATIC across subsamples.

## Comparison with Design 1

Design 1 = skill from the earlier half of the 134 markets, tested on the later half (s10/s11; market-
clustered). Design 2 verdicts are shown event-clustered / date-clustered.

| test | Design 1 | Design 1 verdict | Design 2 | Design 2 verdict |
|---|---|---|---|---|
| Q1 persistence (Spearman; ROI gap) | 0.093; -0.000 | not identified | 0.130; -0.159 | not identified |
| A1 timing: entry_life (High > Low) | +0.0766 (t 8.49) | SUPPORTED | -0.0777 (t -3.38; date-cl. -3.11) | OPPOSITE / OPPOSITE |
| A1 timing: log hours to resolution (High < Low), D2 only |  | n/a | +0.3705 (t 2.86; date-cl. 2.63) | OPPOSITE / OPPOSITE |
| A2 late informativeness (High x Late > 0) | -0.3510 (t -1.56) | NOT SUPPORTED | -0.0081 (t -0.08; date-cl. -0.09) | NOT SUPPORTED / NOT SUPPORTED |
| B splitting: build_hhi (High < Low) | +0.0448 (t 3.54) | OPPOSITE | +0.0521 (t 2.95; date-cl. 2.86) | OPPOSITE / OPPOSITE |
| C short horizon 24h (High > Low) | +0.0152 (t 0.73) | NOT SUPPORTED | -0.0099 (t -0.60; date-cl. -0.86) | NOT SUPPORTED / NOT SUPPORTED |
| C short horizon 1h (High > Low) | +0.0037 (t 0.51) | NOT SUPPORTED | +0.0070 (t 0.88; date-cl. 1.01) | NOT SUPPORTED / NOT SUPPORTED |

## Things to watch

- A2 late informativeness: dropping event *colorado-governor-democratic-primary-winner* moves the primary estimate -0.0081 -> -0.0950.
- C short horizon (24h): dropping event *co-03-democratic-primary-winner-20260624153934367* moves the primary estimate -0.0099 -> +0.0005.
- Only 26 election/release dates: date-clustered SEs rest on few clusters.
