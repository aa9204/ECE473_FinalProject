# EXPLORATORY: is test A1 an artifact of the skill measure?

**EXPLORATORY.** Written after seeing the US-only Milestone II results. It does not change any
specification or verdict in `skill_and_informativeness.md` or `milestone2_results.md`. Treat every
number here as hypothesis-generating.

## Summary

The profiles give mixed support for the low-variance story: in the estimation markets the skill_t high tercile has somewhat lower within-wallet ROI SD (median 0.30 vs 0.38 for low) and puts more of its buy USDC at prices >= 0.90 (35% vs 20%), but makes a similar share of its buys there by count (12% vs 13%) and enters only slightly later (median entry_life 0.90 vs 0.87). A1 is not an artifact of the variance penalty: with pooled-ROI labels it is SUPPORTED and slightly larger (+0.088, t = 9.8), but pooled ROI persists even less than skill_t (Spearman -0.015, evaluation ROI gap -0.037), so neither label identifies skill. Holding entry price fixed roughly halves the A1 gap (+0.039, t = 5.3), and the gap is concentrated among positions bought at 0.70 or more, so part of A1 is late buying of favorites; in Wisconsin 131 of 141 high-tercile wallets trading late were on the losing side, mostly buying Hong at a median 0.67, not near-certain prices.

**Hypothesis.** skill_t = mean ROI / SE rewards low variance. Buying near-certain outcomes late
(e.g. at 0.95) earns a small, steady return, so it scores a high skill_t. If the high tercile is
dominated by that strategy, "high-skill wallets enter later" (A1) is mechanical.

**What would support it:** (1) the skill_t high tercile enters late and pays high prices in the
estimation markets; (2) the A1 gap shrinks or vanishes with a label that does not reward low
variance (pooled ROI = pnl / capital); (3) the A1 gap shrinks with entry price held fixed.

## 1. Who is in the high tercile? (estimation-period positions)

Complete positions with capital > 0 (the positions skill is estimated on). Price paid = share-weighted
price of the side bet on. Buys = BUY executions (taker and maker) in estimation markets.

By **skill_t** tercile (the label used in s10/s11):

| tercile | wallets | positions | median entry_life | share entered last 10% | mean price paid | share of buys >= 0.90 | USDC share of buys >= 0.90 | mean ROI | SD ROI (all positions) | median within-wallet ROI SD |
|---|---|---|---|---|---|---|---|---|---|---|
| low | 377 | 4523 | 0.875 | 0.467 | 0.461 | 0.129 | 0.201 | -0.220 | 0.526 | 0.375 |
| mid | 376 | 4385 | 0.838 | 0.429 | 0.513 | 0.192 | 0.451 | -0.061 | 0.853 | 0.657 |
| high | 377 | 3669 | 0.900 | 0.500 | 0.535 | 0.120 | 0.354 | 0.216 | 1.031 | 0.300 |

By **pooled ROI** tercile:

| tercile | wallets | positions | median entry_life | share entered last 10% | mean price paid | share of buys >= 0.90 | USDC share of buys >= 0.90 | mean ROI | SD ROI (all positions) | median within-wallet ROI SD |
|---|---|---|---|---|---|---|---|---|---|---|
| low | 377 | 3856 | 0.888 | 0.484 | 0.475 | 0.133 | 0.192 | -0.191 | 0.789 | 0.542 |
| mid | 376 | 5028 | 0.739 | 0.363 | 0.515 | 0.173 | 0.454 | -0.046 | 0.659 | 0.267 |
| high | 377 | 3693 | 0.954 | 0.578 | 0.508 | 0.129 | 0.300 | 0.134 | 1.034 | 0.580 |

How the two labels overlap (wallets):

| skill_t \ pooled ROI | low | mid | high |
|---|---|---|---|
| low | 225 | 140 | 12 |
| mid | 131 | 156 | 89 |
| high | 21 | 80 | 276 |

## 2. Re-label skill by pooled ROI

Pooled ROI = pnl_est / capital_est over the same eligible wallets (>= 5 complete estimation
markets), cut into terciles. Same s11 specs, except R2 becomes top vs bottom quintile of pooled ROI
and R3 uses pooled-ROI terciles estimated on the later markets.

**Q1 persistence (s10 rule: Spearman > 0 with one-sided p < 0.05 AND High - Low eval ROI > 0):**

- Spearman, estimation vs evaluation pooled ROI: **-0.015** (one-sided p = 0.655)
- For comparison, skill_t: 0.093 (p = 0.00704)
- High - Low evaluation ROI (pooled-ROI terciles): **-0.037** (one-sided p = 0.794)

| pooled ROI tercile | wallets | eval_ROI | eval_hit |
|---|---|---|---|
| low | 297 | 0.018 | 0.498 |
| mid | 281 | -0.018 | 0.556 |
| high | 325 | -0.019 | 0.522 |

Q1 with pooled ROI: **skill NOT identified**.

**A1 with pooled-ROI labels** (y = entry_life, coefficient on High, predicted > 0):

| specification | coef | se | t | p (predicted dir.) | obs | markets | markets w/ both groups | high obs | note |
|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.097 | 0.013 | 7.610 | 1.37e-14 | 6,458 | 67 | 67 | 3,648 |  |
| PRIMARY: controls + market FE | 0.088 | 0.009 | 9.805 | 5.35e-23 | 6,458 | 67 | 67 | 3,648 |  |
| R1: market liquidity controls, no FE | 0.090 | 0.010 | 8.726 | 1.32e-18 | 6,458 | 67 | 67 | 3,648 |  |
| R2: alt: top vs bottom quintile of pooled ROI | 0.065 | 0.008 | 8.345 | 3.56e-17 | 4,131 | 67 | 67 | 2,581 |  |
| R3: reversed split (skill late, test early) | -0.027 | 0.011 | -2.386 | 0.991 | 5,854 | 67 | 67 | 3,619 |  |
| R4: markets weighted equally | 0.071 | 0.010 | 7.335 | 1.11e-13 | 6,458 | 67 | 67 | 3,648 |  |
| H1: politics markets | 0.092 | 0.009 | 10.005 | 7.25e-24 | 5,984 | 59 | 59 | 3,420 |  |
| H2: economics markets | -0.027 | 0.020 | -1.337 | 0.909 | 474 | 8 | 8 | 228 | small cell |
| H3: low-liquidity tercile | 0.073 | 0.023 | 3.137 | 0.000853 | 1,487 | 23 | 23 | 828 |  |
| H4: mid-liquidity tercile | 0.088 | 0.017 | 5.230 | 8.47e-08 | 1,909 | 22 | 22 | 1,049 |  |
| H5: high-liquidity tercile | 0.093 | 0.012 | 7.881 | 1.62e-15 | 3,062 | 22 | 22 | 1,771 |  |
| H6: first half of evaluation period | 0.100 | 0.012 | 8.051 | 4.09e-16 | 3,650 | 34 | 34 | 2,131 |  |
| H7: second half of evaluation period | 0.070 | 0.011 | 6.284 | 1.65e-10 | 2,808 | 33 | 33 | 1,517 |  |

- Primary coefficient +0.0875 (t = 9.81, one-sided p in predicted direction = 5.35e-23); predicted sign in 3 of 4 robustness specs; in 6 of 7 subsamples (0 significantly opposite).

**Verdict: SUPPORTED** (hypothesis: high pooled-ROI wallets enter later). Heterogeneity: SYSTEMATIC across subsamples.

## 3. A1 with entry price held fixed (skill_t labels)

Adds the price paid for the side bought, linearly or as buckets (base 0.30-0.70), to the s11 A1
specs. Caveat: prices drift toward 0 or 1 as markets age, so price is partly an outcome of timing;
controlling for it can absorb some of a real timing difference.

| model | primary coef | t | verdict | robust same sign | subsamples same sign |
|---|---|---|---|---|---|
| s11 A1 (no price control) | 0.077 | 8.493 | SUPPORTED | 3/4 | 7/7 |
| + price paid (linear) | 0.076 | 9.257 | SUPPORTED | 3/4 | 7/7 |
| + price buckets | 0.039 | 5.253 | SUPPORTED | 3/4 | 7/7 |

Primary spec (controls + market FE) within each price bucket, evaluation markets:

| price bucket | positions | high share | mean entry_life | High - Low (FE) | t |
|---|---|---|---|---|---|
| <0.10 | 889 | 0.575 | 0.754 | -0.010 | -0.468 |
| 0.10-0.30 | 1425 | 0.376 | 0.633 | -0.055 | -3.087 |
| 0.30-0.70 | 1705 | 0.423 | 0.561 | 0.029 | 2.330 |
| 0.70-0.90 | 1557 | 0.395 | 0.686 | 0.094 | 5.432 |
| >=0.90 | 1257 | 0.678 | 0.855 | 0.131 | 4.681 |

Full spec table with bucket controls:

| specification | coef | se | t | p (predicted dir.) | obs | markets | markets w/ both groups | high obs | note |
|---|---|---|---|---|---|---|---|---|---|
| Baseline: no controls, no FE | 0.101 | 0.014 | 7.148 | 4.41e-13 | 6,833 | 67 | 67 | 3,235 |  |
| PRIMARY: controls + market FE | 0.039 | 0.007 | 5.253 | 7.49e-08 | 6,833 | 67 | 67 | 3,235 |  |
| R1: market liquidity controls, no FE | 0.050 | 0.008 | 6.121 | 4.65e-10 | 6,833 | 67 | 67 | 3,235 |  |
| R2: alt skill (|skill_t| >= 1.645) | 0.088 | 0.010 | 9.042 | 7.66e-20 | 3,541 | 67 | 67 | 1,225 |  |
| R3: reversed split (skill late, test early) | -0.038 | 0.007 | -5.221 | 1 | 6,012 | 67 | 67 | 2,867 |  |
| R4: markets weighted equally | 0.043 | 0.008 | 5.503 | 1.86e-08 | 6,833 | 67 | 67 | 3,235 |  |
| H1: politics markets | 0.040 | 0.008 | 5.257 | 7.34e-08 | 6,333 | 59 | 59 | 3,055 |  |
| H2: economics markets | 0.013 | 0.047 | 0.280 | 0.39 | 500 | 8 | 8 | 180 | small cell |
| H3: low-liquidity tercile | 0.042 | 0.012 | 3.564 | 0.000183 | 1,630 | 23 | 23 | 726 |  |
| H4: mid-liquidity tercile | 0.025 | 0.013 | 1.896 | 0.029 | 2,070 | 22 | 22 | 918 |  |
| H5: high-liquidity tercile | 0.050 | 0.013 | 3.805 | 7.1e-05 | 3,133 | 22 | 22 | 1,591 |  |
| H6: first half of evaluation period | 0.029 | 0.009 | 3.403 | 0.000333 | 3,837 | 34 | 34 | 1,912 |  |
| H7: second half of evaluation period | 0.051 | 0.013 | 3.771 | 8.13e-05 | 2,996 | 33 | 33 | 1,323 |  |

## 4. Wisconsin Democratic governor primary, last 10% of market life

Taker trades in the three Wisconsin legs (Crowley won). Losing side = the bought side paid 0.
Price paid = price of the side bought.

| tercile | wallets trading late | wallets on losing side | losing trades | losing USDC | median price paid (losing) | p10 price | p90 price | share losing buys >= 0.90 |
|---|---|---|---|---|---|---|---|---|
| low | 54 | 45 | 437 | 21,705.013 | 0.841 | 0.145 | 0.960 | 0.458 |
| mid | 71 | 63 | 869 | 69,687.274 | 0.398 | 0.097 | 0.955 | 0.196 |
| high | 141 | 131 | 681 | 96,614.678 | 0.667 | 0.106 | 0.958 | 0.382 |

High-tercile losing trades by leg and side bought:

| leg | bet | wallets | trades | usdc | median_price |
|---|---|---|---|---|---|
| David Crowley | No | 104 | 300 | 27,912.826 | 0.709 |
| Francesca Hong | Yes | 123 | 377 | 68,701.503 | 0.660 |
| Sara Rodriguez | Yes | 1 | 4 | 0.350 | 0.002 |
