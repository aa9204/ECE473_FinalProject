# Descriptive statistics

Markets: 134  |  wallets: 24,553  |  positions: 67,054  |  executions: 492,231

| Market level | n | mean | sd | p10 | median | p90 |
|---|---|---|---|---|---|---|
| Market lifetime (days) | 134.000 | 153.903 | 98.370 | 25.660 | 175.367 | 267.366 |
| Gamma volume (USDC) | 134.000 | 252,511.058 | 449,818.402 | 55,390.757 | 91,935.142 | 651,022.757 |
| Taker executions per market | 134.000 | 1,481.836 | 1,556.817 | 476.400 | 1,000.500 | 2,410.200 |
| Wallets per market | 134.000 | 500.403 | 403.181 | 193.900 | 393.500 | 879.300 |

| Position level | n | mean | sd | p10 | median | p90 |
|---|---|---|---|---|---|---|
| Holding period (hours) | 67,054.000 | 523.081 | 1,042.674 | 0.596 | 98.858 | 1,722.704 |
| Executions per position | 67,054.000 | 7.341 | 22.042 | 1.000 | 2.000 | 14.000 |
| Build executions per position | 67,054.000 | 4.843 | 14.910 | 1.000 | 1.000 | 9.000 |
| Build-size HHI | 67,054.000 | 0.734 | 0.336 | 0.196 | 1.000 | 1.000 |
| Entry point (share of market life) | 67,054.000 | 0.730 | 0.296 | 0.228 | 0.857 | 0.995 |
| Position volume (USDC) | 67,054.000 | 477.936 | 3,533.143 | 1.920 | 22.287 | 651.690 |
| ROI | 66,140.000 | -0.047 | 0.775 | -1.000 | 0.000 | 0.500 |
| Correct direction | 67,054.000 | 0.565 | 0.496 | 0.000 | 1.000 | 1.000 |

## Wallets by skill tercile (skill from estimation markets, behavior from evaluation markets)

| Skill tercile | wallets | skill_t | hit_rate_est | hit_rate_eval | vw_life | late_share | markout_res | build_exec | build_hhi | holding_h |
|---|---|---|---|---|---|---|---|---|---|---|
| low | 290.000 | -2.021 | 0.391 | 0.495 | 0.642 | 0.283 | 0.009 | 5.051 | 0.690 | 389.153 |
| mid | 288.000 | -0.222 | 0.520 | 0.531 | 0.704 | 0.395 | -0.008 | 7.161 | 0.656 | 532.964 |
| high | 326.000 | 1.560 | 0.720 | 0.552 | 0.790 | 0.578 | -0.107 | 5.393 | 0.747 | 177.095 |

hit_rate_eval > hit_rate of low tercile is the out-of-sample check that the skill label
means something: if skill does not persist across market sets, the label is noise.

## Preliminary test (no controls)

Late = last 10% of market life. Sample: 49,657 taker executions by skill-labeled wallets in 67 evaluation markets; SEs clustered by market.

| markout_res | coef | se | t |
|---|---|---|---|
| const | -0.011 | 0.017 | -0.679 |
| high | 0.010 | 0.027 | 0.372 |
| late | 0.076 | 0.054 | 1.403 |
| high_x_late | -0.059 | 0.067 | -0.876 |

high_x_late > 0: high-skill wallets' late trades are more informative than their early
trades, beyond the general late-trading effect. Treat as descriptive until Milestone 2.
