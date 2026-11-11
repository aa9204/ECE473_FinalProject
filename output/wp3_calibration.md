# WP3 (secondary, context only): are prices calibrated?

Pre-registered in `PREREGISTRATION.md` (WP3) and Addendum 1. Copied, not changed.

## Pre-registered hypothesis and rule

Observations: each market x horizon h in {30d, 7d, 1d, 6h, 1h} before resolution (if the market was open):
the last 10-minute price-history price of outcome 0 and the realized outcome. Pooled regression
outcome0 = a + b p, SEs clustered by event (date-clustered t alongside).

| id | hypothesis | statistic | predicted |
|---|---|---|---|
| H3.1 | favorite-longshot bias (longshots overpriced, favorites underpriced) | b - 1 | > 0 |

**Rule.** SUPPORTED if b - 1 > 0 with one-sided p < 0.05 in the primary spec AND > 0 in >= 3 of: R1 (US: + the
22 Jan-Apr pre-period markets; non-US: election markets only), R2 logit model (slope on logit(p) - 1), R3 the
1-day horizon only, R4 price = taker VWAP in the hour before. OPPOSITE (b < 1: prices overconfident) if
mirrored. Context only: it tells us how much a trader can gain from direction alone.

## US

641 market x horizon observations, 134 markets, 74 events.

Calibration, all horizons pooled (outcome frequency vs mean price per bucket):

| bucket | n | mean price | outcome freq | ±95% |
|---|---|---|---|---|
| 0.0-0.1 | 252 | 0.013 | 0.028 | 0.035 |
| 0.1-0.2 | 41 | 0.151 | 0.146 | 0.103 |
| 0.2-0.3 | 36 | 0.251 | 0.278 | 0.164 |
| 0.3-0.4 | 33 | 0.346 | 0.364 | 0.195 |
| 0.4-0.5 | 22 | 0.453 | 0.455 | 0.214 |
| 0.5-0.6 | 17 | 0.536 | 0.471 | 0.279 |
| 0.6-0.7 | 26 | 0.655 | 0.846 | 0.147 |
| 0.7-0.8 | 35 | 0.754 | 0.686 | 0.204 |
| 0.8-0.9 | 49 | 0.853 | 0.857 | 0.123 |
| 0.9-1.0 | 130 | 0.978 | 0.985 | 0.030 |

Outcome frequency by price bucket x horizon:

| bucket | 30d | 7d | 1d | 6h | 1h |
|---|---|---|---|---|---|
| 0.0-0.1 | 0.091 | 0.024 | 0.043 | 0.019 | 0.000 |
| 0.1-0.2 | 0.182 | 0.182 | 0.182 | 0.000 |  |
| 0.2-0.3 | 0.444 | 0.333 | 0.111 | 0.167 |  |
| 0.3-0.4 | 0.250 | 0.364 | 0.364 | 0.429 |  |
| 0.4-0.5 | 0.636 | 0.250 | 0.000 | 0.400 |  |
| 0.5-0.6 | 0.167 | 0.500 | 1.000 | 0.667 |  |
| 0.6-0.7 | 0.857 | 0.833 | 0.833 | 0.857 |  |
| 0.7-0.8 | 0.667 | 0.692 | 0.800 | 0.333 |  |
| 0.8-0.9 | 0.875 | 0.929 | 0.750 | 0.909 |  |
| 0.9-1.0 | 1.000 | 0.929 | 0.952 | 1.000 | 1.000 |

H3.1 specifications (coef = b - 1):

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: linear, all horizons, price history | -0.0106 | 0.0396 | -0.2679 | 0.606 | -0.2632 | 641 | 134 | 74 | 26 |
| R1: + 22 pre-period markets | -0.0023 | 0.0348 | -0.0673 | 0.527 | -0.0665 | 743 | 156 | 84 | 31 |
| R2: logit model, slope on logit(p) - 1 | -0.0775 | 0.1529 | -0.5069 | 0.694 | -0.4909 | 641 | 134 | 74 | 26 |
| R3: 1-day horizon only | -0.0471 | 0.0816 | -0.5769 | 0.718 | -0.5796 | 134 | 134 | 74 | 26 |
| R4: price = taker VWAP in the prior hour | 0.0237 | 0.0554 | 0.4287 | 0.334 | 0.4186 | 301 | 110 | 69 | 25 |

Leave one event out: b - 1 from -0.015 to +0.010 (same sign in 96%; most influential *wisconsin-governor-democratic-primary-winner*). MDE for b: 0.098.

Verdict (US): **NOT SUPPORTED** (date-clustered: NOT SUPPORTED). Slope b = 0.989.

## Non-US

927 market x horizon observations, 197 markets, 99 events.

Calibration, all horizons pooled (outcome frequency vs mean price per bucket):

| bucket | n | mean price | outcome freq | ±95% |
|---|---|---|---|---|
| 0.0-0.1 | 514 | 0.009 | 0.004 | 0.005 |
| 0.1-0.2 | 41 | 0.146 | 0.244 | 0.169 |
| 0.2-0.3 | 24 | 0.251 | 0.208 | 0.155 |
| 0.3-0.4 | 32 | 0.353 | 0.281 | 0.163 |
| 0.4-0.5 | 17 | 0.459 | 0.471 | 0.244 |
| 0.5-0.6 | 15 | 0.547 | 0.533 | 0.261 |
| 0.6-0.7 | 28 | 0.657 | 0.714 | 0.197 |
| 0.7-0.8 | 16 | 0.748 | 0.875 | 0.152 |
| 0.8-0.9 | 30 | 0.847 | 0.867 | 0.128 |
| 0.9-1.0 | 210 | 0.986 | 0.995 | 0.009 |

Outcome frequency by price bucket x horizon:

| bucket | 30d | 7d | 1d | 6h | 1h |
|---|---|---|---|---|---|
| 0.0-0.1 | 0.000 | 0.000 | 0.019 | 0.000 | 0.000 |
| 0.1-0.2 | 0.167 | 0.263 | 0.300 |  |  |
| 0.2-0.3 | 0.286 | 0.250 | 0.167 | 0.000 |  |
| 0.3-0.4 | 0.250 | 0.429 | 0.273 | 0.000 |  |
| 0.4-0.5 | 0.571 | 0.286 | 0.667 |  |  |
| 0.5-0.6 | 1.000 | 0.545 | 0.333 |  |  |
| 0.6-0.7 | 0.571 | 0.800 | 0.667 | 1.000 |  |
| 0.7-0.8 | 0.600 | 1.000 | 1.000 | 1.000 |  |
| 0.8-0.9 | 1.000 | 0.800 | 0.900 | 0.500 |  |
| 0.9-1.0 | 1.000 | 1.000 | 0.974 | 1.000 | 1.000 |

H3.1 specifications (coef = b - 1):

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: linear, all horizons, price history | 0.0160 | 0.0153 | 1.0480 | 0.147 | 0.9175 | 927 | 197 | 99 | 50 |
| R1: election markets only | 0.0104 | 0.0212 | 0.4931 | 0.311 | 0.4241 | 664 | 144 | 75 | 31 |
| R2: logit model, slope on logit(p) - 1 | 0.1978 | 0.1228 | 1.6112 | 0.0536 | 1.2555 | 927 | 197 | 99 | 50 |
| R3: 1-day horizon only | 0.0041 | 0.0351 | 0.1174 | 0.453 | 0.1072 | 197 | 197 | 99 | 50 |
| R4: price = taker VWAP in the prior hour | 0.0209 | 0.0174 | 1.2012 | 0.115 | 1.0005 | 420 | 165 | 89 | 46 |

Leave one event out: b - 1 from +0.014 to +0.024 (same sign in 100%; most influential *venice-mayoral-election-winner*). MDE for b: 0.038.

Verdict (Non-US): **NOT SUPPORTED** (date-clustered: NOT SUPPORTED). Slope b = 1.016.

## Summary: US and non-US side by side

| sample | hypothesis | primary | t (event) | t (date) | robust same sign | MDE | leave-one-event-out range | verdict |
|---|---|---|---|---|---|---|---|---|
| US | H3.1 b - 1 > 0 | -0.0106 | -0.2679 | -0.2632 | 1/4 | 0.0985 | -0.0154 to +0.0102 | NOT SUPPORTED / NOT SUPPORTED |
| Non-US | H3.1 b - 1 > 0 | 0.0160 | 1.0480 | 0.9175 | 4/4 | 0.0380 | +0.0137 to +0.0241 | NOT SUPPORTED / NOT SUPPORTED |

## US vs non-US (secondary, Addendum 1)

| hypothesis | difference | z | p (two-sided) |
|---|---|---|---|
| H3.1 (b - 1) | -0.0266 | -0.6276 | 0.5302 |
