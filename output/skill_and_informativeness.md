# Skill identification and late-trade informativeness

## Q1. Did we identify high-skill traders?

**Method.** Markets are split by resolution date: skill is estimated only on the earlier half
(67 markets) and tested on the later half (67 markets). For each wallet
with at least 5 complete positions in the earlier half, skill_t = mean per-market ROI divided by
its standard error (a t-statistic: high when a wallet earns consistently, not from one lucky bet).
Wallets are ranked into terciles. 1,130 wallets received a label.

**Persistence test (decision rule fixed in advance):** skill is identified if estimation-period
skill_t predicts evaluation-period skill_t (Spearman correlation > 0, one-sided p < 0.05) and
high-tercile wallets earn more than low-tercile wallets in the evaluation markets.

- Spearman correlation, estimation vs. evaluation skill_t: **0.093** (one-sided p = 0.00704, 693 wallets with at least 3 evaluation markets)
- High minus low evaluation ROI: **-0.000** (one-sided p = 0.503)

| tercile | wallets | est_skill_t (median) | est_ROI | est_hit | eval_ROI | eval_ROI ±95% | eval_hit | eval_hit ±95% |
|---|---|---|---|---|---|---|---|---|
| low | 289 | -2.021 | -0.161 | 0.390 | -0.012 | 0.042 | 0.491 | 0.036 |
| mid | 288 | -0.222 | -0.019 | 0.520 | 0.006 | 0.048 | 0.527 | 0.035 |
| high | 326 | 1.560 | 0.941 | 0.720 | -0.012 | 0.070 | 0.551 | 0.032 |

**Verdict: skill is NOT reliably identified - the label does not clearly persist out of sample.**

## Q2. Are high-skill traders' late trades more informative?

**Measure.** For each taker trade, excess accuracy m = dir x (outcome - price): how much more
likely the trade was to be right than the market price implied. Uninformed trades average zero.
Because prices near resolution sit close to 0 or 1, m mechanically shrinks late, so we divide by
the outcome's standard deviation at the trade price: z = m / sqrt(p(1-p)). For an uninformed
trade z averages 0 with variance 1 at every price, so early and late trades are comparable.

**Decision rule (fixed in advance):** late trades of high-skill wallets are more informative if the
interaction b3 in z = a + b1 High + b2 Late + b3 High x Late is positive with one-sided p < 0.05
in the primary specification and positive in at least 3 of 4 robustness specifications.

Primary sample: 27,944 taker trades by high- and low-tercile wallets in 66 evaluation markets.

| z (primary) | coef | se | t |
|---|---|---|---|
| const | -0.046 | 0.041 | -1.125 |
| high | 0.095 | 0.053 | 1.790 |
| late | 0.039 | 0.044 | 0.874 |
| high_x_late | -0.567 | 0.340 | -1.668 |

| skill | timing | mean z | ±95% | trades |
|---|---|---|---|---|
| low | early | -0.046 | 0.080 | 7345 |
| low | late (last 10%) | -0.008 | 0.109 | 7130 |
| high | early | 0.049 | 0.070 | 6289 |
| high | late (last 10%) | -0.479 | 0.642 | 7180 |

| specification | b3 (high x late) | se | t | one-sided p | trades | markets |
|---|---|---|---|---|---|---|
| Primary: late = last 10%, cell-weighted | -0.567 | 0.340 | -1.668 | 0.952 | 27944 | 66 |
| Late = last 5%, cell-weighted | -0.645 | 0.382 | -1.689 | 0.954 | 27944 | 66 |
| Late = last 25%, cell-weighted | -0.515 | 0.281 | -1.832 | 0.967 | 27944 | 66 |
| Late = last 10%, trade-weighted | -0.068 | 0.154 | -0.439 | 0.670 | 27944 | 66 |
| Late = last 10%, USDC-weighted | -0.003 | 0.231 | -0.012 | 0.505 | 27944 | 66 |

- High-skill late trades, mean z = -0.479 (are they informative at all: > 0?)
- Primary b3 = -0.567, one-sided p = 0.952; b3 > 0 in 0 of 4 robustness specs

**Verdict: NO - we do not find that high-skill wallets' late trades are more informative.**
