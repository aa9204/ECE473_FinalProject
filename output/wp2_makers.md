# WP2: do resting orders act as the market maker? Maker vs taker profits

Pre-registered in `PREREGISTRATION.md` (WP2) and Addendum 1 (non-US sample). The hypotheses, measures,
specifications and decision rule below are copied from there; nothing was changed after seeing results.

## Pre-registered hypotheses and rule

One observation per maker fill (a resting order being filled). Taker direction d = -(maker dir0), fill
price p = p0, reference m_t = last 10-minute price-history price at or before the fill:
ES = d (p - m_t), AS_h = d (m_{t+h} - m_t), RS_h = d (p - m_{t+h}) = ES - AS_h, with m = outcome0 at or after
resolution. RS_res is the maker's per-share profit to resolution. Means are share-weighted, SEs clustered
by event (date-clustered t alongside).

| id | hypothesis | statistic | predicted |
|---|---|---|---|
| H2.1 | adverse selection | mean AS_24h | > 0 |
| H2.2 | makers earn a spread at 1h | mean RS_1h | > 0 |
| H2.3 | makers profit to resolution | mean RS_res | > 0 |
| H2.4a / b | taker- / maker-side skill persists | Spearman and High - Low test ROI | > 0 and > 0 |

**Rule (s10 / s14).** SUPPORTED: predicted sign with one-sided p < 0.05 in the primary spec AND the same sign
in >= 3 of 4 robustness specs (H2.1-H2.3: R1 equal weights, R2 equal market weights, R3 taker-trade reference,
R4 p0 in [0.05, 0.95]; H2.4: R1 ROI on USDC bought, R2 pooled ROI, R3 Design 2 split / non-US 50% split, R4
>= 3 markets). OPPOSITE if mirrored. MDE = 2.487 x primary SE (Spearman: 2.487 / sqrt(n - 2)).

**Simulated check.** On `sim/` data, `simulate.py` already plants a known answer: takers pay 0.2-1.0 cents
over the price path (a maker spread) and informed takers trade toward the outcome (adverse selection).
The script was run there first; see `sim/output/wp2_makers.md` (not a result).

## Spread decomposition (descriptive, primary weighting)

| sample | statistic | mean | ±95% | t |
|---|---|---|---|---|
| US | ES | 0.0121 | 0.0029 | 8.0837 |
| US | AS_1h | 0.0177 | 0.0097 | 3.5753 |
| US | AS_24h | 0.0196 | 0.0133 | 2.8965 |
| US | AS_res | 0.0225 | 0.0180 | 2.4564 |
| US | RS_1h | -0.0056 | 0.0077 | -1.4211 |
| US | RS_24h | -0.0075 | 0.0114 | -1.2819 |
| US | RS_res | -0.0104 | 0.0170 | -1.1949 |
| Non-US | ES | 0.0110 | 0.0059 | 3.6686 |
| Non-US | AS_1h | 0.0105 | 0.0065 | 3.1411 |
| Non-US | AS_24h | 0.0110 | 0.0069 | 3.1227 |
| Non-US | AS_res | 0.0136 | 0.0105 | 2.5510 |
| Non-US | RS_1h | 0.0006 | 0.0022 | 0.5102 |
| Non-US | RS_24h | 0.0001 | 0.0031 | 0.0380 |
| Non-US | RS_res | -0.0026 | 0.0083 | -0.6132 |

Maker fills: US 307,999 in 134 markets, Non-US 534,757 in 197 markets. Units: dollars per share.

## H2.1: adverse selection: prices move toward takers within 24h

**US**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: share-weighted, price-history reference | 0.0196 | 0.0068 | 2.8965 | 0.00189 | 3.0124 | 307,999 | 134 | 74 | 26 |
| R1: each fill weighted equally | 0.0210 | 0.0041 | 5.0721 | 1.97e-07 | 4.7096 | 307,999 | 134 | 74 | 26 |
| R2: each market weighted equally | 0.0254 | 0.0039 | 6.5187 | 3.55e-11 | 8.2680 | 307,999 | 134 | 74 | 26 |
| R3: reference = last taker trade price | 0.0145 | 0.0060 | 2.4320 | 0.00751 | 2.5697 | 307,797 | 134 | 74 | 26 |
| R4: fills with p0 in [0.05, 0.95] | 0.0292 | 0.0106 | 2.7393 | 0.00308 | 2.9439 | 242,530 | 131 | 74 | 26 |

Leave one event out: +0.0142 to +0.0228 (same sign in 100%; most influential *wisconsin-governor-democratic-primary-winner*). MDE 0.0168 dollars per share.

Verdict (US): **SUPPORTED** (date-clustered: SUPPORTED).

**Non-US**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: share-weighted, price-history reference | 0.0110 | 0.0035 | 3.1227 | 0.000896 | 3.3145 | 534,752 | 197 | 99 | 50 |
| R1: each fill weighted equally | 0.0088 | 0.0012 | 7.3168 | 1.27e-13 | 7.2290 | 534,752 | 197 | 99 | 50 |
| R2: each market weighted equally | 0.0161 | 0.0032 | 5.0027 | 2.83e-07 | 3.8175 | 534,752 | 197 | 99 | 50 |
| R3: reference = last taker trade price | 0.0065 | 0.0019 | 3.3706 | 0.000375 | 3.7488 | 534,475 | 197 | 99 | 50 |
| R4: fills with p0 in [0.05, 0.95] | 0.0187 | 0.0048 | 3.8972 | 4.87e-05 | 5.4904 | 293,401 | 190 | 99 | 50 |

Leave one event out: +0.0084 to +0.0125 (same sign in 100%; most influential *bank-of-russia-decision-in-february*). MDE 0.0087 dollars per share.

Verdict (Non-US): **SUPPORTED** (date-clustered: SUPPORTED).

## H2.2: makers earn a spread at 1h

**US**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: share-weighted, price-history reference | -0.0056 | 0.0039 | -1.4211 | 0.922 | -1.3246 | 307,999 | 134 | 74 | 26 |
| R1: each fill weighted equally | -0.0030 | 0.0015 | -1.9485 | 0.974 | -1.9921 | 307,999 | 134 | 74 | 26 |
| R2: each market weighted equally | -0.0066 | 0.0027 | -2.4681 | 0.993 | -2.2909 | 307,999 | 134 | 74 | 26 |
| R3: reference = last taker trade price | -0.0056 | 0.0039 | -1.4364 | 0.925 | -1.3447 | 307,999 | 134 | 74 | 26 |
| R4: fills with p0 in [0.05, 0.95] | -0.0083 | 0.0056 | -1.4667 | 0.929 | -1.3568 | 242,530 | 131 | 74 | 26 |

Leave one event out: -0.0075 to -0.0023 (same sign in 100%; most influential *wisconsin-governor-democratic-primary-winner*). MDE 0.0097 dollars per share.

Verdict (US): **NOT SUPPORTED** (date-clustered: NOT SUPPORTED).

**Non-US**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: share-weighted, price-history reference | 0.0006 | 0.0011 | 0.5102 | 0.305 | 0.4785 | 534,757 | 197 | 99 | 50 |
| R1: each fill weighted equally | 0.0018 | 0.0007 | 2.6051 | 0.00459 | 2.3015 | 534,757 | 197 | 99 | 50 |
| R2: each market weighted equally | -0.0002 | 0.0013 | -0.1269 | 0.55 | -0.1005 | 534,757 | 197 | 99 | 50 |
| R3: reference = last taker trade price | -0.0000 | 0.0012 | -0.0135 | 0.505 | -0.0122 | 534,757 | 197 | 99 | 50 |
| R4: fills with p0 in [0.05, 0.95] | -0.0002 | 0.0025 | -0.0770 | 0.531 | -0.0733 | 293,403 | 190 | 99 | 50 |

Leave one event out: +0.0001 to +0.0012 (same sign in 100%; most influential *mecklenburg-vorpommern-parliamentary-election-winner*). MDE 0.0027 dollars per share.

Verdict (Non-US): **NOT SUPPORTED** (date-clustered: NOT SUPPORTED).

## H2.3: makers profit net of adverse selection, to resolution

**US**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: share-weighted, price-history reference | -0.0104 | 0.0087 | -1.1949 | 0.884 | -1.1854 | 307,999 | 134 | 74 | 26 |
| R1: each fill weighted equally | -0.0046 | 0.0040 | -1.1633 | 0.878 | -1.1256 | 307,999 | 134 | 74 | 26 |
| R2: each market weighted equally | -0.0106 | 0.0049 | -2.1564 | 0.984 | -3.5154 | 307,999 | 134 | 74 | 26 |
| R3: reference = last taker trade price | -0.0104 | 0.0087 | -1.1949 | 0.884 | -1.1854 | 307,999 | 134 | 74 | 26 |
| R4: fills with p0 in [0.05, 0.95] | -0.0197 | 0.0143 | -1.3782 | 0.916 | -1.3526 | 242,530 | 131 | 74 | 26 |

Leave one event out: -0.0133 to -0.0029 (same sign in 100%; most influential *maine-democratic-senate-primary-winner*). MDE 0.0216 dollars per share.

Verdict (US): **NOT SUPPORTED** (date-clustered: NOT SUPPORTED).

**Non-US**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: share-weighted, price-history reference | -0.0026 | 0.0043 | -0.6132 | 0.73 | -0.6482 | 534,757 | 197 | 99 | 50 |
| R1: each fill weighted equally | 0.0009 | 0.0019 | 0.4777 | 0.316 | 0.4338 | 534,757 | 197 | 99 | 50 |
| R2: each market weighted equally | -0.0027 | 0.0043 | -0.6353 | 0.737 | -0.6546 | 534,757 | 197 | 99 | 50 |
| R3: reference = last taker trade price | -0.0026 | 0.0043 | -0.6132 | 0.73 | -0.6482 | 534,757 | 197 | 99 | 50 |
| R4: fills with p0 in [0.05, 0.95] | -0.0090 | 0.0103 | -0.8713 | 0.808 | -0.8713 | 293,403 | 190 | 99 | 50 |

Leave one event out: -0.0041 to +0.0007 (same sign in 99%; most influential *bank-of-israel-decision-in-february*). MDE 0.0106 dollars per share.

Verdict (Non-US): **NOT SUPPORTED** (date-clustered: NOT SUPPORTED).

## H2.4a: taker-side skill persists

**US**

| specification | spearman | p | n | gap | gap_se | high | low |
|---|---|---|---|---|---|---|---|
| PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets | -0.178 | 1.000 | 517 | -0.090 | 0.037 | 222 | 216 |
| R1: ROI = PnL / USDC bought | -0.199 | 1.000 | 407 | -0.168 | 0.046 | 179 | 174 |
| R2: pooled role ROI | -0.068 | 0.940 | 522 | -0.010 | 0.049 | 225 | 221 |
| R3: Design 2 split (Jan-Apr pre-period estimation) | -0.042 | 0.654 | 91 | -0.079 | 0.116 | 33 | 31 |
| R4: >= 3 markets per role | -0.131 | 1.000 | 717 | -0.069 | 0.030 | 378 | 377 |

Spearman -0.178 (p = 1, n = 517), High - Low test ROI -0.090. Leave one event out: Spearman -0.215 to +0.424. MDE rho = 0.110; ROI gap MDE 0.093.

Verdict (US): **OPPOSITE**.

**Non-US**

| specification | spearman | p | n | gap | gap_se | high | low |
|---|---|---|---|---|---|---|---|
| PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets | 0.498 | 0.000 | 260 | 0.180 | 0.053 | 116 | 115 |
| R1: ROI = PnL / USDC bought | 0.466 | 0.000 | 183 | 0.119 | 0.061 | 77 | 86 |
| R2: pooled role ROI | 0.236 | 0.000 | 267 | 0.086 | 0.066 | 136 | 112 |
| R3: estimation share 50% | 0.477 | 0.000 | 323 | 0.219 | 0.045 | 149 | 154 |
| R4: >= 3 markets per role | 0.419 | 0.000 | 418 | 0.107 | 0.043 | 226 | 189 |

Spearman 0.498 (p = 1.29e-20, n = 260), High - Low test ROI +0.180. Leave one event out: Spearman +0.470 to +0.531. MDE rho = 0.155; ROI gap MDE 0.132.

Verdict (Non-US): **SUPPORTED**.

## H2.4b: maker-side skill persists

**US**

| specification | spearman | p | n | gap | gap_se | high | low |
|---|---|---|---|---|---|---|---|
| PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets | 0.066 | 0.093 | 406 | 0.084 | 0.071 | 177 | 167 |
| R1: ROI = PnL / USDC bought | 0.115 | 0.012 | 383 | 0.128 | 0.075 | 174 | 162 |
| R2: pooled role ROI | -0.005 | 0.544 | 413 | 0.062 | 0.079 | 183 | 162 |
| R3: Design 2 split (Jan-Apr pre-period estimation) | -0.090 | 0.825 | 110 | -0.331 | 0.202 | 36 | 39 |
| R4: >= 3 markets per role | 0.045 | 0.149 | 523 | 0.058 | 0.066 | 259 | 250 |

Spearman 0.066 (p = 0.0926, n = 406), High - Low test ROI +0.084. Leave one event out: Spearman +0.035 to +0.119. MDE rho = 0.124; ROI gap MDE 0.177.

Verdict (US): **NOT SUPPORTED**.

**Non-US**

| specification | spearman | p | n | gap | gap_se | high | low |
|---|---|---|---|---|---|---|---|
| PRIMARY: skill_t, ROI = PnL / USDC traded, >= 5 markets | 0.377 | 0.000 | 309 | 0.280 | 0.050 | 142 | 136 |
| R1: ROI = PnL / USDC bought | 0.332 | 0.000 | 295 | 0.305 | 0.051 | 137 | 131 |
| R2: pooled role ROI | 0.347 | 0.000 | 341 | 0.308 | 0.063 | 146 | 143 |
| R3: estimation share 50% | 0.401 | 0.000 | 379 | 0.277 | 0.045 | 175 | 170 |
| R4: >= 3 markets per role | 0.322 | 0.000 | 445 | 0.165 | 0.039 | 203 | 224 |

Spearman 0.377 (p = 4.98e-13, n = 309), High - Low test ROI +0.280. Leave one event out: Spearman +0.333 to +0.439. MDE rho = 0.142; ROI gap MDE 0.125.

Verdict (Non-US): **SUPPORTED**.

## Summary: US and non-US side by side

| sample | hypothesis | primary | t (event) | t (date) | robust same sign | MDE | leave-one-event-out range | verdict |
|---|---|---|---|---|---|---|---|---|
| US | H2.1 mean AS_24h > 0 | 0.0196 | 2.8965 | 3.0124 | 4/4 | 0.0168 | +0.0142 to +0.0228 | SUPPORTED / SUPPORTED |
| Non-US | H2.1 mean AS_24h > 0 | 0.0110 | 3.1227 | 3.3145 | 4/4 | 0.0087 | +0.0084 to +0.0125 | SUPPORTED / SUPPORTED |
| US | H2.2 mean RS_1h > 0 | -0.0056 | -1.4211 | -1.3246 | 0/4 | 0.0097 | -0.0075 to -0.0023 | NOT SUPPORTED / NOT SUPPORTED |
| Non-US | H2.2 mean RS_1h > 0 | 0.0006 | 0.5102 | 0.4785 | 1/4 | 0.0027 | +0.0001 to +0.0012 | NOT SUPPORTED / NOT SUPPORTED |
| US | H2.3 mean RS_res > 0 | -0.0104 | -1.1949 | -1.1854 | 0/4 | 0.0216 | -0.0133 to -0.0029 | NOT SUPPORTED / NOT SUPPORTED |
| Non-US | H2.3 mean RS_res > 0 | -0.0026 | -0.6132 | -0.6482 | 1/4 | 0.0106 | -0.0041 to +0.0007 | NOT SUPPORTED / NOT SUPPORTED |
| US | H2.4a taker skill persists | -0.1782 |  |  | 0/4 | 0.1096 | -0.215 to +0.424 | OPPOSITE |
| Non-US | H2.4a taker skill persists | 0.4984 |  |  | 4/4 | 0.1548 | +0.470 to +0.531 | SUPPORTED |
| US | H2.4b maker skill persists | 0.0658 |  |  | 2/4 | 0.1237 | +0.035 to +0.119 | NOT SUPPORTED |
| Non-US | H2.4b maker skill persists | 0.3770 |  |  | 4/4 | 0.1419 | +0.333 to +0.439 | SUPPORTED |

## US vs non-US (secondary, Addendum 1)

Difference in the primary statistic (US - non-US), z on independent samples with event-clustered SEs
(Spearman SE ~ 1/sqrt(n - 2)). Descriptive; does not affect any verdict.

| hypothesis | difference | z | p (two-sided) |
|---|---|---|---|
| H2.1 | 0.0086 | 1.1316 | 0.2578 |
| H2.2 | -0.0061 | -1.5063 | 0.1320 |
| H2.3 | -0.0078 | -0.8036 | 0.4216 |
| H2.4a | -0.6766 | -8.8708 | 0.0000 |
| H2.4b | -0.3112 | -4.1102 | 0.0000 |

Limitation (pre-registered): maker rebates and liquidity rewards are paid off-book and are not in the fills.

## Post hoc diagnostic: maker liquidity rewards and rebates

**Post hoc diagnostic, not pre-registered.** The WP2 verdicts above are unchanged.

**Are rewards available?** Polymarket's per-market reward earnings endpoint
(`GET https://clob.polymarket.com/rewards/user`, documented at
https://docs.polymarket.com/api-reference/rewards/get-earnings-for-user-by-date) "Requires CLOB L2 Auth
headers", so only each maker can read its own. The public activity feed
(`GET https://data-api.polymarket.com/v2/activity`, type `REWARD` or `MAKER_REBATE`, see
https://docs.polymarket.com/api-reference/data-api/overview) does return daily payments per wallet, but
every such row has an empty `condition_id`: payments cannot be attributed to a market. So rewards can
only be bounded here.

**Method.** Break-even = the per-share payment that would make the mean realized spread zero. Upper bound = all REWARD + MAKER_REBATE payments received by the wallets covering 90% of the sample's maker shares, during the sample window (first sample fill to last resolution), divided by those wallets' maker shares in the sample, i.e. as if every payment came from sample markets. H2.2 / H2.3 are then re-estimated with each fill's realized spread plus its wallet's upper-bound rate.

**US, H2.2 (mean RS_1h, dollars per share):**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| WP2 primary (no rewards) | -0.0056 | 0.0039 | -1.4211 | 0.922 | -1.3246 | 307,999 | 134 | 74 | 26 |
| with upper-bound rewards | 0.3324 | 0.0349 | 9.5183 | 8.8e-22 | 8.6146 | 307,999 | 134 | 74 | 26 |

**US, H2.3 (mean RS_res, dollars per share):**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| WP2 primary (no rewards) | -0.0104 | 0.0087 | -1.1949 | 0.884 | -1.1854 | 307,999 | 134 | 74 | 26 |
| with upper-bound rewards | 0.3275 | 0.0377 | 8.6818 | 1.95e-18 | 7.8092 | 307,999 | 134 | 74 | 26 |

**Non-US, H2.2 (mean RS_1h, dollars per share):**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| WP2 primary (no rewards) | 0.0006 | 0.0011 | 0.5102 | 0.305 | 0.4785 | 534,757 | 197 | 99 | 50 |
| with upper-bound rewards | 0.1725 | 0.0222 | 7.7877 | 3.41e-15 | 5.6164 | 534,757 | 197 | 99 | 50 |

**Non-US, H2.3 (mean RS_res, dollars per share):**

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| WP2 primary (no rewards) | -0.0026 | 0.0043 | -0.6132 | 0.73 | -0.6482 | 534,757 | 197 | 99 | 50 |
| with upper-bound rewards | 0.1693 | 0.0226 | 7.4934 | 3.36e-14 | 5.3219 | 534,757 | 197 | 99 | 50 |

**Bounds:**

| sample | wallets queried | maker shares covered | REWARD USDC | MAKER_REBATE USDC | upper bound (cents/share) | break-even RS_1h (cents/share) | break-even RS_res (cents/share) |
|---|---|---|---|---|---|---|---|
| US | 1596 | 0.900 | 9,274,801.593 | 2,159,378.010 | 37.545 | 0.557 | 1.037 |
| Non-US | 3667 | 0.900 | 9,131,527.468 | 1,924,169.665 | 19.106 | 0.000 | 0.261 |

Reading: if the upper bound is below break-even, rewards cannot make makers whole. If it is above, the
data cannot rule out that rewards compensate makers, because the bound attributes every payment to sample
markets.
