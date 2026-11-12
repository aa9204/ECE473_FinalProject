# WP6 robustness (POST HOC)

**Post hoc, not pre-registered.** `wp6_general.md` (the pre-registered WP6) is unchanged. Section 5 is a
**deviation from Addendum 2** (it adds markets the pre-registered filters excluded).

## 1. Partisan exposure

Outcome 0 of each GE market pays on the party named in the question ("Will the Democratic / Republican Party
win ..."). 119 of 120 markets are coded; ambiguous (candidate-named) markets, excluded from the
partisan measures: Will Sydney Kamlager-Dove win the CA-37 House seat?.

**National result.** Across 84 races, the Democratic side's realized outcome minus its pre-election price (last price before the state's last poll closing) averages **+0.052** (SE 0.027). Democrats won 45 races against 40.7 implied by prices, so **Democrats beat their market-implied expectation**.

Wallet partisan share (share of GE USDC betting on Democratic wins): median 0.52; 36% of wallets bet only on Democrats, 31% only on Republicans.

## 2. Q1 net of partisan exposure

Q1 rule as in WP6: Spearman(May-Sep skill_t, GE skill_t over >= 3 GE markets) and High - Low GE ROI.

| check | wallets | rho | p | gap | high | low |
|---|---|---|---|---|---|---|
| WP6 primary (all wallets) | 737 | 0.358 | 0.000 | 0.052 | 393 | 408 |
| (b) balanced partisan share 0.3-0.7 | 383 | 0.416 | 0.000 | 0.017 | 126 | 192 |
| (c) single-party bettors (share <= 0.01 or >= 0.99) | 109 | 0.128 | 0.090 | 0.056 | 161 | 112 |
| (c) Democrat-only bettors | 75 | 0.187 | 0.052 | -0.017 | 97 | 55 |
| (c) Republican-only bettors | 34 | 0.246 | 0.076 | 0.000 | 64 | 57 |

(a) Partial Spearman controlling for partisan share and its square: **+0.363** (one-sided p = 2.94e-26, 737 wallets).

(a) GE ROI regressed on May-Sep skill rank (standardized), partisan share and its square (HC1 SEs):

| GE ROI | coef | se | t |
|---|---|---|---|
| const | -0.2373 | 0.0456 | -5.2051 |
| skill rank (z) | 0.0151 | 0.0139 | 1.0854 |
| share_D | 0.3982 | 0.1790 | 2.2250 |
| share_D^2 | 0.0879 | 0.1599 | 0.5500 |

(a) GE ROI on High (vs Low tercile), partisan share and its square:

| GE ROI | coef | se | t |
|---|---|---|---|
| const | -0.3098 | 0.0413 | -7.4993 |
| High (vs Low) | 0.0291 | 0.0352 | 0.8269 |
| share_D | 0.5702 | 0.1543 | 3.6960 |
| share_D^2 | -0.0108 | 0.1590 | -0.0682 |

## 3. Favorite style

Price style = a wallet's share-weighted mean price paid for the side it bets on (primaries: the 134 May-Sep
markets; GE: the general-election markets).

Partial Spearman controlling for both price styles: **+0.353** (one-sided p = 7.31e-25, 737 wallets).

| check | mean price | wallets | rho | p | gap | high | low |
|---|---|---|---|---|---|---|---|
| primary price style tercile: low (longshots) | 0.231 | 263 | 0.308 | 0.000 | -0.062 | 172 | 138 |
| primary price style tercile: mid | 0.527 | 333 | 0.456 | 0.000 | 0.134 | 137 | 207 |
| primary price style tercile: high (favorites) | 0.838 | 141 | 0.119 | 0.079 | 0.108 | 84 | 63 |
| GE price style tercile: low (longshots) | 0.211 | 209 | 0.314 | 0.000 | 0.086 | 127 | 145 |
| GE price style tercile: mid | 0.474 | 302 | 0.401 | 0.000 | 0.073 | 111 | 148 |
| GE price style tercile: high (favorites) | 0.731 | 226 | 0.288 | 0.000 | 0.006 | 155 | 115 |

## 4. Common-shock permutation

Wallets' bets are held fixed (cash and shares per position); GE outcomes are redrawn from pre-election prices.
Each race's Democratic win is 1{Phi(z_r) < p_D,r} with z_r = sqrt(c) g + sqrt(1 - c) e_r, a shared national
shock g. c = 0.078, the mean pairwise correlation of daily Democratic-price changes across races in the 35
days before polls closed. Legs of a race share its draw; candidate-named markets are drawn independently.
rho is recomputed 1,000 times (and 200 times with c = 0). Check: holdings x actual outcomes reproduce stored
position PnL (max abs difference 1.46e-11).

- Observed rho (same computation): **+0.358**
- Simulated with the common shock: mean +0.336, 95% range [+0.292, +0.382]; observed exceeds **81.1%** of draws (p = 0.189)
- Simulated without a common shock: mean +0.337, 95% range [+0.298, +0.379]

## 5. Senate / governor sensitivity (DEVIATION FROM ADDENDUM 2)

Adds 90 statewide markets (Senate and governor races) that s01 excluded only because the question ends
"... in 2026?" (its by-date phrase rule) although they closed on schedule (`s25_wp6_collect.py --statewide`,
same 3-per-event draw). Same specifications as WP6.

| test | House only (WP6) | House + statewide | verdict (House + statewide) |
|---|---|---|---|
| Q1 rho | 0.3579 | 0.3139 | identified |
| Q1 High - Low GE ROI | 0.0523 | 0.0276 |  |
| A1 log hours (High < Low) | -0.6428 | -0.5964 | SUPPORTED (t -7.71; state-cl. -7.47) |
| A1 entry_life (High > Low) | 0.1027 | 0.0880 | SUPPORTED (t 5.98; state-cl. 5.26) |
| C 24h markout | 0.0172 | 0.0091 | NOT SUPPORTED (t 1.17; state-cl. 1.19) |
| WP2 H2.1 AS_24h | 0.0258 | 0.0076 | NOT SUPPORTED (t 1.49) |

## Does persistence survive? (post hoc reading)

| check | rho | one-sided p |
|---|---|---|
| Partisan share controls (partial rho) | +0.363 | 2.94e-26 |
| Balanced bettors | +0.416 | 2.19e-19 |
| Single-party bettors | +0.128 | 0.0902 |
| Price-style controls (partial rho) | +0.353 | 7.31e-25 |
| Common-shock permutation (share of draws below observed) | +0.358 | 0.189 |
