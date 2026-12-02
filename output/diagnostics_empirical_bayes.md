# Empirical-Bayes skill persistence and style-only permutation (POST HOC)

**Post hoc diagnostic; it adds outputs and changes no earlier result or verdict.**

**Skill measure.** Replace the raw mean-ROI t-statistic with an empirical-Bayes posterior mean of per-market ROI. The prior mean and between-wallet variance are estimated from estimation-period wallet means and then held fixed for test-period and permutation scores; each wallet's mean is shrunk according to its estimated sampling variance. This removes the division by near-zero within-wallet standard deviations that made raw `skill_t` numerically explosive.

**Q1.** Estimation and test-period posterior means are ranked for persistence. Wallet terciles use the estimation-period posterior means; the high-minus-low test ROI gap uses the original pooled-ROI definition and clipping rule.

| result | estimation wallets | test wallets | matched wallets | EB Spearman | one-sided p | high-low test ROI | skill identified | raw |skill_t| > 1e6 | EB estimation score values |
|---|---|---|---|---|---|---|---|---|---|
| Design 1 Q1 (US) | 1142 | 2609 | 702 | -0.028 | 0.772 | -0.017 | False | 13 | 1059 |
| Extension A Q1 (non-US) | 815 | 3828 | 448 | 0.509 | 0.000 | 0.398 | True | 73 | 745 |

**Style-only permutation.** Bets are held fixed and outcomes are redrawn under independent-leg and shared-event assumptions. Because the documented fill data provide `p0` (price of outcome 0) but no separate price-history table, each market's draw probability is proxied by its size-weighted mean fill `p0`; missing market proxies use 0.5 and are counted in the table. This differs from s28's 24-hour pre-resolution history price, and is reported as a post hoc approximation. The posterior-mean ROI measure is recomputed for each draw, preserving each wallet's held-fixed price/position style while avoiding the raw skill_t variance-denominator explosion. p is the share of draws with rho at least the observed EB rho.

| result | Q1 EB rho reference | observed EB rho | null mean (independent legs) | null 95% (independent legs) | p (independent legs) | null mean (shared draw per event) | null 95% (shared draw per event) | p (shared draw per event) |
|---|---|---|---|---|---|---|---|---|
| Extension A Q1 (non-US) | 0.509 | 0.509 | 0.340 | [+0.213, +0.451] | 0.000 | 0.339 | [+0.218, +0.446] | 0.000 |
| WP2 H2.4a taker skill (non-US) | 0.474 | 0.474 | 0.273 | [+0.056, +0.459] | 0.017 | 0.279 | [+0.079, +0.460] | 0.015 |
| WP2 H2.4b maker skill (non-US) | 0.465 | 0.465 | 0.340 | [+0.211, +0.450] | 0.013 | 0.338 | [+0.195, +0.463] | 0.024 |
| Design 1 Q1 (US) | -0.028 | -0.028 | -0.033 | [-0.125, +0.104] | 0.413 | -0.034 | [-0.126, +0.066] | 0.431 |

If the estimation-period prior's between-wallet variance is zero, all posterior means tie and rank persistence is reported as not estimable rather than falling back to raw skill.
