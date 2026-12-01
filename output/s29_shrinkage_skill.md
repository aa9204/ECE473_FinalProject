# Shrinkage and style-adjusted skill persistence (Extension 1)

This is a post hoc extension; it does not change earlier results or verdicts.

## Splits and eligibility

- US Design 1: 67 estimation / 67 evaluation markets, split at the configured 50% resolution-date quantile (s07).
- Non-US: 79 earliest-resolving estimation / 118 later test markets (s17, 40/60 split).
- General Election: all 134 US Primaries/CPI markets are estimation and all 120 GE markets are test, matching s26 WP6.
- Overall scores use `complete == True` (equivalent to `incomplete == 0`) and positive USDC capital. Wallets need at least five estimation positions and three test positions.
- H2.4a/b use `s18_wp2_makers.role_table`: separate taker and maker ROI = PnL / USDC traded, with the same five/three-market thresholds.

## Results

Empirical Bayes uses a normal-normal posterior mean. Its prior mean is the unweighted grand mean of wallet mean ROI; between-wallet variance is the observed variance of wallet means minus average within-wallet sampling variance, floored at zero. Estimation priors are fixed for test scores and permutations.

Style adjustment subtracts the estimation-window mean ROI for the position's entry-price decile. Decile cutpoints and bucket means are learned only from estimation rows and applied unchanged to test rows. Both raw residual means and shrunk residual means are reported.

The style-only null follows s28: positions/fills are held fixed and 1,000 outcome draws are made with independent markets and with one shared uniform per event. Since price-history files are unavailable, market outcome probabilities are proxied by the capital-weighted market average of position `entry_price`, converted to outcome-0 probability using position direction; missing proxies use 0.5. Thus the permutation is s28-style, not an exact reproduction of its 24-hour price-history null.

“Zero-SD wallets” counts eligible estimation wallets whose within-wallet ROI variance is at most 1e-12; `|raw t| > 1e6` also flags numerical explosions. Degenerate raw scores are excluded from rank correlations/permutation correlations when non-finite. Permutation p-values are the fraction of finite draws with rho at least the observed permutation rho.

When the estimated between-wallet variance is zero, all EB posterior scores equal the prior mean; the corresponding rank correlation, tercile gap, and permutation p-value are not estimable and remain blank. No raw-score fallback is substituted.

| Sample | Role | Score | OOS rho | High-Low ROI | Est. zero-SD wallets | Est. |raw t| > 1e6 | Perm p (ind.) | Perm p (event) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| US Design 1 | overall | raw_skill_t | 0.093 | 0.019 | 13 | 13 | 0.293 | 0.240 |
| US Design 1 | overall | EB_shrunk_mean_ROI | -0.028 | -0.025 | 13 | 13 | 0.507 | 0.467 |
| US Design 1 | overall | style_adjusted_mean_ROI | 0.019 | -0.114 | 13 | 13 | 0.256 | 0.207 |
| US Design 1 | overall | style_adjusted_EB | 0.008 | -0.116 | 13 | 13 | 0.246 | 0.212 |
| US Design 1 | H2.4a taker | raw_skill_t | -0.185 | -0.137 | 17 | 17 | 0.498 | 0.538 |
| US Design 1 | H2.4a taker | EB_shrunk_mean_ROI | -0.112 | -0.135 | 17 | 17 | 0.559 | 0.587 |
| US Design 1 | H2.4a taker | style_adjusted_mean_ROI | 0.003 | 0.003 | 17 | 17 | 0.812 | 0.803 |
| US Design 1 | H2.4a taker | style_adjusted_EB | 0.039 | 0.003 | 17 | 17 | 0.731 | 0.691 |
| US Design 1 | H2.4b maker | raw_skill_t | 0.072 | 0.066 | 12 | 12 | 0.290 | 0.267 |
| US Design 1 | H2.4b maker | EB_shrunk_mean_ROI | 0.010 | 0.033 | 12 | 12 | 0.780 | 0.734 |
| US Design 1 | H2.4b maker | style_adjusted_mean_ROI | 0.041 | 0.106 | 12 | 12 | 0.209 | 0.207 |
| US Design 1 | H2.4b maker | style_adjusted_EB | 0.233 | 0.014 | 12 | 12 | 0.835 | 0.844 |
| Non-US | overall | raw_skill_t | 0.417 | 0.137 | 75 | 73 | 0.000 | 0.000 |
| Non-US | overall | EB_shrunk_mean_ROI | 0.509 | 0.377 | 75 | 73 | 0.000 | 0.000 |
| Non-US | overall | style_adjusted_mean_ROI | 0.550 | 0.367 | 75 | 73 | 0.000 | 0.000 |
| Non-US | overall | style_adjusted_EB | 0.621 | 0.367 | 75 | 73 | 0.002 | 0.003 |
| Non-US | H2.4a taker | raw_skill_t | 0.447 | 0.123 | 24 | 24 | 0.008 | 0.004 |
| Non-US | H2.4a taker | EB_shrunk_mean_ROI | 0.474 | 0.172 | 24 | 24 | 0.023 | 0.017 |
| Non-US | H2.4a taker | style_adjusted_mean_ROI | 0.377 | 0.103 | 24 | 24 | 0.014 | 0.020 |
| Non-US | H2.4a taker | style_adjusted_EB | 0.555 | 0.090 | 24 | 24 | 0.065 | 0.055 |
| Non-US | H2.4b maker | raw_skill_t | 0.311 | 0.023 | 67 | 67 | 0.036 | 0.070 |
| Non-US | H2.4b maker | EB_shrunk_mean_ROI | 0.465 | 0.337 | 67 | 67 | 0.016 | 0.021 |
| Non-US | H2.4b maker | style_adjusted_mean_ROI | 0.247 | 0.352 | 67 | 67 | 0.021 | 0.046 |
| Non-US | H2.4b maker | style_adjusted_EB | 0.394 | 0.366 | 67 | 67 | 0.024 | 0.031 |
| General Election | overall | raw_skill_t | 0.358 | 0.015 | 23 | 23 | 0.179 | 0.176 |
| General Election | overall | EB_shrunk_mean_ROI | 0.091 | -0.009 | 23 | 23 | 0.322 | 0.349 |
| General Election | overall | style_adjusted_mean_ROI | 0.173 | 0.026 | 23 | 23 | 0.160 | 0.157 |
| General Election | overall | style_adjusted_EB | 0.183 | 0.027 | 23 | 23 | 0.113 | 0.115 |
| General Election | H2.4a taker | raw_skill_t | 0.054 | -0.041 | 27 | 27 | 0.194 | 0.195 |
| General Election | H2.4a taker | EB_shrunk_mean_ROI |  |  | 27 | 27 |  |  |
| General Election | H2.4a taker | style_adjusted_mean_ROI | 0.076 | 0.015 | 27 | 27 | 0.406 | 0.399 |
| General Election | H2.4a taker | style_adjusted_EB |  |  | 27 | 27 |  |  |
| General Election | H2.4b maker | raw_skill_t | 0.132 | 0.129 | 23 | 23 | 0.026 | 0.010 |
| General Election | H2.4b maker | EB_shrunk_mean_ROI | 0.123 | 0.134 | 23 | 23 | 0.044 | 0.043 |
| General Election | H2.4b maker | style_adjusted_mean_ROI | 0.176 | 0.085 | 23 | 23 | 0.014 | 0.012 |
| General Election | H2.4b maker | style_adjusted_EB | 0.206 | 0.132 | 23 | 23 | 0.000 | 0.001 |

The CSV includes the unshrunk style-adjusted score, matched-wallet counts, non-finite score counts, prior moments, price-bucket counts, missing-proxy counts, and finite permutation draw counts.

## Data note

Inputs are the rebuilt files at `data/processed/positions.csv.gz`, `data/processed/nonus/positions.csv.gz`, and `data/processed/ge/positions.csv.gz`, joined to their respective saved market lists. No `data/raw/prices.csv` or other price-history file is read. The repository's General Election analysis is `s26_wp6_general.py` (with collection in `s25_wp6_collect.py`); its estimation window is all US Primaries/CPI markets, tested on all GE markets.
