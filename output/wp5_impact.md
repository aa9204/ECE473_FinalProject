# WP5: price impact (Kyle lambda) over market life

Pre-registered in `PREREGISTRATION.md` (WP5) and Addendum 1; copied, not changed.

## Pre-registered hypotheses and rule

10-minute intervals on the price-history grid: dp = change in the outcome-0 price, Q = signed taker USDC
(thousands) in the interval (p outside [0.02, 0.98] dropped). lambda_{m,b} = OLS slope of dp on Q within
market x life bin (>= 30 intervals with Q != 0), winsorized 1/99. lambda is the price change per $1,000 of
net taker buying. SEs clustered by event (date-clustered t alongside).

| id | hypothesis | specification | predicted |
|---|---|---|---|
| H5.1 | impact rises near resolution | lambda_{m,b} = market FE + beta Late (last 10% of life) | beta > 0 |
| H5.2 | impact falls with liquidity | lambda_m = a + gamma log(taker volume) + delta econ | gamma < 0 |

**Rule.** SUPPORTED: predicted sign with one-sided p < 0.05 in the primary spec AND the same sign in >= 3 of
R1 1-hour intervals, R2 standardized dp / sqrt(p(1-p)), R3 taker-VWAP prices, R4 one-step pooled regression.
OPPOSITE if mirrored. Theory note (pre-registered): shrinking uncertainty near resolution lowers raw-price
impact, so R2 separates informed trading from that scale effect.

## US: H5.1 impact rises near resolution

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: two-step, 10-minute price history | -0.1319 | 0.0219 | -6.0270 | 1 | -4.4925 | 494 | 122 | 74 | 26 |
| R1: 1-hour intervals | -0.1740 | 0.0226 | -7.6880 | 1 | -6.2323 | 421 | 118 | 72 | 26 |
| R2: standardized dp | -0.2961 | 0.0488 | -6.0715 | 1 | -4.4338 | 494 | 122 | 74 | 26 |
| R3: taker-VWAP prices | -0.1405 | 0.0255 | -5.5204 | 1 | -4.3495 | 491 | 122 | 74 | 26 |
| R4: one-step pooled regression | 0.0002 | 0.0009 | 0.1750 | 0.431 | 0.1736 | 2,374,689 | 588 | 74 | 26 |

Leave one event out: -0.1419 to -0.1233 (same sign in 100%; most influential *april-inflation-us-annual*). MDE 0.0544.

Verdict (US): **OPPOSITE** (date-clustered: OPPOSITE).

## US: H5.2 impact falls with liquidity

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: two-step, 10-minute price history | -0.0080 | 0.0014 | -5.5546 | 1.39e-08 | -5.3774 | 122 | 122 | 74 | 26 |
| R1: 1-hour intervals | -0.0078 | 0.0016 | -4.7335 | 1.1e-06 | -5.2286 | 122 | 122 | 74 | 26 |
| R2: standardized dp | -0.0210 | 0.0035 | -6.0222 | 8.6e-10 | -6.1684 | 122 | 122 | 74 | 26 |
| R3: taker-VWAP prices | -0.0070 | 0.0013 | -5.3439 | 4.55e-08 | -6.5101 | 122 | 122 | 74 | 26 |
| R4: one-step pooled regression | -0.0023 | 0.0004 | -5.2923 | 6.04e-08 | -4.4294 | 2,374,689 | 134 | 74 | 26 |

Leave one event out: -0.0084 to -0.0072 (same sign in 100%; most influential *tn-05-republican-primary-winner-20260722205329746*). MDE 0.0036.

Verdict (US): **SUPPORTED** (date-clustered: SUPPORTED).

US: 2,374,689 intervals in 134 markets; lambda estimated for 494 market x bin cells and 122 markets.

## Non-US: H5.1 impact rises near resolution

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: two-step, 10-minute price history | -0.0293 | 0.0076 | -3.8548 | 1 | -3.9108 | 533 | 161 | 92 | 47 |
| R1: 1-hour intervals | -0.0398 | 0.0097 | -4.1125 | 1 | -4.5999 | 437 | 144 | 84 | 46 |
| R2: standardized dp | -0.0686 | 0.0208 | -3.3065 | 1 | -3.3312 | 533 | 161 | 92 | 47 |
| R3: taker-VWAP prices | -0.0394 | 0.0115 | -3.4243 | 1 | -3.3632 | 529 | 157 | 91 | 47 |
| R4: one-step pooled regression | -0.0017 | 0.0008 | -2.0989 | 0.982 | -2.3345 | 1,511,430 | 719 | 99 | 50 |

Leave one event out: -0.0311 to -0.0248 (same sign in 100%; most influential *bank-of-mexico-decision-in-march*). MDE 0.0189.

Verdict (Non-US): **OPPOSITE** (date-clustered: OPPOSITE).

## Non-US: H5.2 impact falls with liquidity

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: two-step, 10-minute price history | -0.0106 | 0.0025 | -4.2468 | 1.08e-05 | -5.1299 | 164 | 164 | 93 | 47 |
| R1: 1-hour intervals | -0.0123 | 0.0033 | -3.7728 | 8.07e-05 | -4.4132 | 161 | 161 | 92 | 46 |
| R2: standardized dp | -0.0273 | 0.0084 | -3.2527 | 0.000571 | -3.8735 | 164 | 164 | 93 | 47 |
| R3: taker-VWAP prices | -0.0073 | 0.0058 | -1.2459 | 0.106 | -1.3739 | 162 | 162 | 93 | 47 |
| R4: one-step pooled regression | -0.0028 | 0.0005 | -6.1202 | 4.67e-10 | -6.4806 | 1,511,430 | 197 | 99 | 50 |

Leave one event out: -0.0120 to -0.0094 (same sign in 100%; most influential *2026-seoul-mayoral-election-winner*). MDE 0.0062.

Verdict (Non-US): **SUPPORTED** (date-clustered: SUPPORTED).

Non-US: 1,511,430 intervals in 197 markets; lambda estimated for 533 market x bin cells and 164 markets.

## Mean lambda by life bin (price change per $1,000 net taker buying)

| sample | life bin | cells | mean lambda | ±95% |
|---|---|---|---|---|
| US | 0-50% | 116 | 0.1749 | 0.0507 |
| US | 50-75% | 99 | 0.1386 | 0.0520 |
| US | 75-90% | 98 | 0.1052 | 0.0431 |
| US | 90-97% | 95 | 0.0403 | 0.0145 |
| US | 97-100% | 86 | 0.0242 | 0.0203 |
| Non-US | 0-50% | 139 | 0.0786 | 0.0218 |
| Non-US | 50-75% | 123 | 0.0376 | 0.0122 |
| Non-US | 75-90% | 117 | 0.0234 | 0.0063 |
| Non-US | 90-97% | 101 | 0.0184 | 0.0060 |
| Non-US | 97-100% | 53 | 0.0218 | 0.0149 |

## Summary: US and non-US side by side

| sample | hypothesis | primary | t (event) | t (date) | robust same sign | MDE | leave-one-event-out range | verdict |
|---|---|---|---|---|---|---|---|---|
| US | H5.1 impact rises near resolution | -0.1319 | -6.0270 | -4.4925 | 1/4 | 0.0544 | -0.1419 to -0.1233 | OPPOSITE / OPPOSITE |
| US | H5.2 impact falls with liquidity | -0.0080 | -5.5546 | -5.3774 | 4/4 | 0.0036 | -0.0084 to -0.0072 | SUPPORTED / SUPPORTED |
| Non-US | H5.1 impact rises near resolution | -0.0293 | -3.8548 | -3.9108 | 0/4 | 0.0189 | -0.0311 to -0.0248 | OPPOSITE / OPPOSITE |
| Non-US | H5.2 impact falls with liquidity | -0.0106 | -4.2468 | -5.1299 | 4/4 | 0.0062 | -0.0120 to -0.0094 | SUPPORTED / SUPPORTED |

## US vs non-US (secondary, Addendum 1)

| hypothesis | difference | z | p (two-sided) |
|---|---|---|---|
| H5.1 | -0.1026 | -4.4314 | 0.0000 |
| H5.2 | 0.0025 | 0.8833 | 0.3771 |
