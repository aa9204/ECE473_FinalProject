# Influence diagnostics for skill persistence (POST HOC DIAGNOSTIC)

**Post hoc diagnostic, not pre-registered.** It does not change any verdict. For each skill-persistence
result, every event is dropped in turn (all of its markets, in both the estimation and test sets) and the
result is re-estimated with the original script's rules; then events are resampled with replacement
(1,000 draws, seed 20261111) for percentile 95% confidence intervals.

**Classification (post hoc):** STABLE = every leave-one-event-out rho keeps the full estimate's sign AND the
bootstrap 95% CI for rho excludes 0. DOMINATED BY ONE EVENT = dropping a single event flips the sign of rho
or moves it by more than half. MIXED = neither.

## Rank correlation of skill (rho)

| result | events | rho | published rho | LOO rho min | LOO rho median | LOO rho max | LOO rho same sign | bootstrap 95% CI rho | classification |
|---|---|---|---|---|---|---|---|---|---|
| Design 1 Q1 (US split-half) | 74 | 0.093 | 0.093 | 0.074 | 0.092 | 0.499 | 1.000 | [-0.063, +0.557] | DOMINATED BY ONE EVENT |
| Design 2 Q1 (US pre-period) | 84 | 0.130 | 0.130 | 0.062 | 0.130 | 0.223 | 1.000 | [-0.063, +0.342] | DOMINATED BY ONE EVENT |
| Extension A Q1 (non-US) | 99 | 0.417 | 0.417 | 0.390 | 0.416 | 0.441 | 1.000 | [+0.264, +0.478] | STABLE |
| WP2 H2.4a taker skill (US) | 74 | -0.178 | -0.178 | -0.215 | -0.180 | 0.426 | 0.946 | [-0.350, +0.512] | DOMINATED BY ONE EVENT |
| WP2 H2.4b maker skill (US) | 74 | 0.066 | 0.066 | 0.035 | 0.066 | 0.119 | 1.000 | [-0.030, +0.216] | DOMINATED BY ONE EVENT |
| WP2 H2.4a taker skill (Non-US) | 99 | 0.498 | 0.498 | 0.462 | 0.490 | 0.524 | 1.000 | [+0.226, +0.518] | STABLE |
| WP2 H2.4b maker skill (Non-US) | 99 | 0.377 | 0.377 | 0.339 | 0.382 | 0.445 | 1.000 | [+0.175, +0.454] | STABLE |

Published rho is the value in the original output (rounded); the rebuilt rho should match it.

## High - Low test-period ROI gap

| result | gap | LOO gap min | LOO gap median | LOO gap max | LOO gap same sign | bootstrap 95% CI gap |
|---|---|---|---|---|---|---|
| Design 1 Q1 (US split-half) | -0.000 | -0.026 | -0.001 | 0.088 | 0.568 | [-0.180, +0.161] |
| Design 2 Q1 (US pre-period) | -0.159 | -0.226 | -0.159 | 0.027 | 0.988 | [-0.268, +0.262] |
| Extension A Q1 (non-US) | 0.161 | 0.119 | 0.161 | 0.182 | 1.000 | [+0.024, +0.212] |
| WP2 H2.4a taker skill (US) | -0.090 | -0.151 | -0.091 | 0.036 | 0.946 | [-0.309, +0.117] |
| WP2 H2.4b maker skill (US) | 0.084 | 0.030 | 0.084 | 0.134 | 1.000 | [-0.116, +0.175] |
| WP2 H2.4a taker skill (Non-US) | 0.180 | 0.137 | 0.181 | 0.237 | 1.000 | [+0.007, +0.308] |
| WP2 H2.4b maker skill (Non-US) | 0.280 | 0.147 | 0.251 | 0.272 | 1.000 | [+0.020, +0.278] |

## Numerical fragility in skill_t

skill_t = mean ROI / (SD / sqrt(n)). A wallet whose per-market ROI is the same up to rounding (for example
it lost every share in every market) has an SD of ~1e-16, so its skill_t is ~1e15 and its rank among such
wallets is floating-point noise. These wallets sit at the extremes of every ranking. Counts (|skill_t| > 1e6):

| result | degenerate est wallets | degenerate test wallets |
|---|---|---|
| Design 1 Q1 (US split-half) | 1/1130 | 1/2559 |
| Design 2 Q1 (US pre-period) | 0/169 | 4/4316 |
| Extension A Q1 (non-US) | 3/745 | 6/3668 |
| WP2 H2.4a taker skill (US) | 6/838 | 16/2115 |
| WP2 H2.4b maker skill (US) | 5/642 | 19/1289 |
| WP2 H2.4a taker skill (Non-US) | 15/527 | 56/3003 |
| WP2 H2.4b maker skill (Non-US) | 46/510 | 43/1793 |

## The three most influential events per result

| result | rank | event dropped | rho without | change in rho | gap without |
|---|---|---|---|---|---|
| Design 1 Q1 (US split-half) | 1 | wisconsin-governor-democratic-primary-winner | 0.499 | 0.406 | 0.075 |
| Design 1 Q1 (US split-half) | 2 | colorado-democratic-senate-primary-winner | 0.284 | 0.191 | 0.088 |
| Design 1 Q1 (US split-half) | 3 | ut-01-democratic-primary-winner | 0.275 | 0.182 | 0.087 |
| Design 2 Q1 (US pre-period) | 1 | tx-02-republican-primary-winner | 0.223 | 0.092 | -0.171 |
| Design 2 Q1 (US pre-period) | 2 | march-inflation-us-annual-higher-brackets | 0.062 | -0.069 | -0.226 |
| Design 2 Q1 (US pre-period) | 3 | march-inflation-us-annual | 0.065 | -0.065 | -0.222 |
| Extension A Q1 (non-US) | 1 | bank-of-korea-decision-in-april-586 | 0.390 | -0.027 | 0.149 |
| Extension A Q1 (non-US) | 2 | reserve-bank-of-australia-decision-in-february | 0.441 | 0.024 | 0.163 |
| Extension A Q1 (non-US) | 3 | bank-of-england-decision-in-april | 0.399 | -0.018 | 0.168 |
| WP2 H2.4a taker skill (US) | 1 | wisconsin-governor-democratic-primary-winner | 0.426 | 0.604 | 0.036 |
| WP2 H2.4a taker skill (US) | 2 | colorado-democratic-senate-primary-winner | 0.084 | 0.262 | 0.032 |
| WP2 H2.4a taker skill (US) | 3 | who-will-be-the-democratic-nominee-for-ny-17 | 0.063 | 0.241 | 0.024 |
| WP2 H2.4b maker skill (US) | 1 | wisconsin-governor-democratic-primary-winner | 0.119 | 0.053 | 0.134 |
| WP2 H2.4b maker skill (US) | 2 | june-inflation-us-annual-20260610151727862 | 0.107 | 0.041 | 0.053 |
| WP2 H2.4b maker skill (US) | 3 | michigan-governor-republican-primary-winner | 0.035 | -0.031 | 0.085 |
| WP2 H2.4a taker skill (Non-US) | 1 | bangladesh-parliamentary-election-winner-154 | 0.462 | -0.037 | 0.196 |
| WP2 H2.4a taker skill (Non-US) | 2 | bank-of-korea-decision-in-april-586 | 0.468 | -0.031 | 0.188 |
| WP2 H2.4a taker skill (Non-US) | 3 | incheon-mayoral-election-winner | 0.468 | -0.030 | 0.157 |
| WP2 H2.4b maker skill (Non-US) | 1 | santa-cruz-governor-election-winner-bolivia | 0.445 | 0.068 | 0.267 |
| WP2 H2.4b maker skill (Non-US) | 2 | thailand-legislative-election-3rd-place | 0.339 | -0.038 | 0.147 |
| WP2 H2.4b maker skill (Non-US) | 3 | berlin-state-election-winner | 0.413 | 0.036 | 0.259 |

## Plain reading

- **Design 1 Q1 (US split-half): DOMINATED BY ONE EVENT.** rho +0.093, leave-one-event-out +0.074 to +0.499, bootstrap CI [-0.063, +0.557]; most influential event *wisconsin-governor-democratic-primary-winner* (rho without it +0.499).
- **Design 2 Q1 (US pre-period): DOMINATED BY ONE EVENT.** rho +0.130, leave-one-event-out +0.062 to +0.223, bootstrap CI [-0.063, +0.342]; most influential event *tx-02-republican-primary-winner* (rho without it +0.223).
- **Extension A Q1 (non-US): STABLE.** rho +0.417, leave-one-event-out +0.390 to +0.441, bootstrap CI [+0.264, +0.478]; most influential event *bank-of-korea-decision-in-april-586* (rho without it +0.390).
- **WP2 H2.4a taker skill (US): DOMINATED BY ONE EVENT.** rho -0.178, leave-one-event-out -0.215 to +0.426, bootstrap CI [-0.350, +0.512]; most influential event *wisconsin-governor-democratic-primary-winner* (rho without it +0.426).
- **WP2 H2.4b maker skill (US): DOMINATED BY ONE EVENT.** rho +0.066, leave-one-event-out +0.035 to +0.119, bootstrap CI [-0.030, +0.216]; most influential event *wisconsin-governor-democratic-primary-winner* (rho without it +0.119).
- **WP2 H2.4a taker skill (Non-US): STABLE.** rho +0.498, leave-one-event-out +0.462 to +0.524, bootstrap CI [+0.226, +0.518]; most influential event *bangladesh-parliamentary-election-winner-154* (rho without it +0.462).
- **WP2 H2.4b maker skill (Non-US): STABLE.** rho +0.377, leave-one-event-out +0.339 to +0.445, bootstrap CI [+0.175, +0.454]; most influential event *santa-cruz-governor-election-winner-bolivia* (rho without it +0.445).
