# Is skill persistence more than betting style? (POST HOC DIAGNOSTIC)

**Post hoc diagnostic, not pre-registered; no earlier result or verdict changes.**

WP6's common-shock permutation found that skill_t rank persistence arises even when outcomes carry no
information: skill_t = mean ROI / SE depends on betting style (a longshot bettor's returns are skewed), and
wallets keep their style. This applies the same test to the earlier persistence results.

**Method.** Estimation-period skill and every wallet's test-period bets (cash and shares per market) are held
fixed. Test-period outcomes are redrawn from each market's price 24 hours before resolution, so test returns
keep each wallet's style but contain no information. rho is recomputed 1,000 times under two assumptions
for the legs of one event: independent, or one shared uniform draw (legs move together). p = share of
draws with rho >= observed. Observed rho uses the same rows and a two-pass SD; it should match the
published value up to the numerical-noise wallets flagged in `diagnostics_influence.md`.

| result | published rho | observed rho | null mean (independent legs) | null 95% (independent legs) | p (independent legs) | null mean (shared draw per event) | null 95% (shared draw per event) | p (shared draw per event) |
|---|---|---|---|---|---|---|---|---|
| Extension A Q1 (non-US) | 0.417 | 0.417 | 0.317 | [+0.201, +0.395] | 0.003 | 0.317 | [+0.206, +0.386] | 0.000 |
| WP2 H2.4a taker skill (non-US) | 0.498 | 0.446 | 0.355 | [+0.149, +0.469] | 0.087 | 0.356 | [+0.175, +0.450] | 0.037 |
| WP2 H2.4b maker skill (non-US) | 0.377 | 0.306 | 0.184 | [+0.075, +0.289] | 0.009 | 0.183 | [+0.058, +0.293] | 0.012 |
| Design 1 Q1 (US) | 0.093 | 0.093 | 0.371 | [+0.057, +0.515] | 0.933 | 0.369 | [+0.051, +0.517] | 0.933 |

## Reading

- **Extension A Q1 (non-US):** observed rho +0.417 vs a style-only null of +0.317 / +0.317 (p = 0.003 / 0.000). **Persistence exceeds what style alone produces.**
- **WP2 H2.4a taker skill (non-US):** observed rho +0.446 vs a style-only null of +0.355 / +0.356 (p = 0.087 / 0.037). **Not distinguishable from persistent betting style.**
- **WP2 H2.4b maker skill (non-US):** observed rho +0.306 vs a style-only null of +0.184 / +0.183 (p = 0.009 / 0.012). **Persistence exceeds what style alone produces.**
- **Design 1 Q1 (US):** observed rho +0.093 vs a style-only null of +0.371 / +0.369 (p = 0.933 / 0.933). **Not distinguishable from persistent betting style.**
