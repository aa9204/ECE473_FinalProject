# Extension B: statistical power of Designs 1 and 2

**Specified after the Design 2 results.** Adds outputs only; no earlier output changes.

## Rules (fixed before the results below)

- **MDE** at 80% power, one-sided alpha 0.05: MDE = (1.645 + 0.842) x SE = 2.486 x SE, with the SE of
  each test's primary specification (Design 1: market-clustered as in s11; Design 2: event-clustered as
  in s14, date-clustered MDE alongside). For Q1: Spearman SE ~= 1/sqrt(n - 2); ROI-gap SE as in s10.
- **Units:** points of market life (entry_life), % fewer hours before resolution (log hours), HHI,
  z units (standardized markouts), Spearman rho, points of ROI. MDE / SD(y) is shown for scale.
- **Simulation check** (R = 1000 per test): in the real primary sample, remove the estimated effect, inject
  an effect of exactly the MDE in the predicted direction, redraw residuals with a wild cluster bootstrap
  (random sign per cluster), re-estimate with the same FE, weights, controls and clustered SE, and count
  one-sided p < 0.05 in the predicted direction. Correct SEs give ~80% (Monte Carlo SE ~1.3 points).
  Q1: real n and estimation-period ranks, test ranks drawn at Spearman = MDE; ROI gap: wallet ROIs
  resampled under H0 plus the MDE for High wallets.

## Results

Check: the 11 regression estimates and SEs reproduce the published s11 / s14 primary results (max absolute difference 1.1e-16).

| design | test | predicted | estimate | SE | MDE | MDE (units) | MDE / SD(y) | |estimate| / MDE | detection at MDE | clusters |
|---|---|---|---|---|---|---|---|---|---|---|
| Design 1 | A1 timing | + | 0.077 | 0.009 | 0.022 | 2.2 points of market life | 0.069 | 3.416 | 0.783 | 67 |
| Design 1 | A2 late informativeness | + | -0.351 | 0.225 | 0.558 | 0.558 z units | 0.500 | 0.629 | 0.798 | 66 |
| Design 1 | B splitting | - | 0.045 | 0.013 | 0.031 | 0.031 HHI (5% of the mean HHI 0.61) | 0.088 | 1.425 | 0.811 | 67 |
| Design 1 | C 24h markout | + | 0.015 | 0.021 | 0.052 | 0.052 z units | 0.120 | 0.292 | 0.813 | 66 |
| Design 1 | C 1h markout | + | 0.004 | 0.007 | 0.018 | 0.018 z units | 0.076 | 0.204 | 0.783 | 66 |
| Design 2 | A1 timing | - | 0.370 | 0.130 | 0.322 | 0.322 log points = 28% fewer hours before resolution | 0.159 | 1.149 | 0.802 | 73 |
| Design 2 | A1 timing (entry_life) | + | -0.078 | 0.023 | 0.057 | 5.7 points of market life | 0.163 | 1.361 | 0.779 | 73 |
| Design 2 | A2 late informativeness | + | -0.008 | 0.107 | 0.267 | 0.267 z units | 0.227 | 0.030 | 0.785 | 73 |
| Design 2 | B splitting | - | 0.052 | 0.018 | 0.044 | 0.044 HHI (9% of the mean HHI 0.47) | 0.124 | 1.187 | 0.788 | 73 |
| Design 2 | C 24h markout | + | -0.010 | 0.017 | 0.041 | 0.041 z units | 0.105 | 0.241 | 0.771 | 73 |
| Design 2 | C 1h markout | + | 0.007 | 0.008 | 0.020 | 0.020 z units | 0.093 | 0.353 | 0.817 | 73 |
| Design 1 | Q1 persistence (Spearman) | + | 0.093 | 0.038 | 0.095 | rho = 0.095 |  | 0.983 | 0.813 |  |
| Design 1 | Q1 High - Low ROI | + | -0.000 | 0.042 | 0.104 | 10.4 points of ROI |  | 0.003 | 0.782 |  |
| Design 2 | Q1 persistence (Spearman) | + | 0.130 | 0.083 | 0.207 | rho = 0.207 |  | 0.630 | 0.823 |  |
| Design 2 | Q1 High - Low ROI | + | -0.159 | 0.138 | 0.343 | 34.3 points of ROI |  | 0.465 | 0.787 |  |

Design 2, event- vs date-clustered MDE:

| test | MDE | MDE (date-clustered) | date clusters |
|---|---|---|---|
| A1 timing | 0.322 | 0.350 | 26 |
| A1 timing (entry_life) | 0.057 | 0.062 | 26 |
| A2 late informativeness | 0.267 | 0.236 | 26 |
| B splitting | 0.044 | 0.045 | 26 |
| C 24h markout | 0.041 | 0.028 | 26 |
| C 1h markout | 0.020 | 0.017 | 26 |

Simulated detection at the MDE ranges 77%-82% (target 80%).

## Addendum: power on the non-US sample (Extension A)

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
