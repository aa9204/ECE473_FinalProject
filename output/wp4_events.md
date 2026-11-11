# WP4: when does information reach prices around scheduled events?

Pre-registered in `PREREGISTRATION.md` (WP4) and Addendum 1; copied, not changed. Event times are in
`data/interim/event_times.csv` (committed before this analysis ran), with a source for every row.

## Pre-registered hypotheses and rule

p_t = 10-minute price history of outcome 0, p_open = its first point, y = outcome0, T = y - p_open (markets
with |T| < 0.05 dropped), e = event time (CPI 08:30 ET, FOMC 14:00 ET, last polls close, central-bank
announcement). One observation per market; mean with SEs clustered by event (date-clustered t alongside).

| id | hypothesis | statistic | predicted |
|---|---|---|---|
| H4.1 | most of the information arrives at the event | mean S_after - 0.5, S_after = (y - p_{e-}) / T | > 0 |
| H4.2 | information leaks before the event | mean L = sgn(T)[(p_{e-} - p_{e-1h}) - (p_{e-1h} - p_{e-25h})/24] | > 0 |
| H4.3 | trading jumps at the event | mean V = log((1 + USDC in [e, e+1h)) / (1 + mean hourly USDC in [e-25h, e-1h))) | > 0 |

**Rule.** SUPPORTED: predicted sign with one-sided p < 0.05 in the primary spec AND the same sign in >= 3 of
R1 first-close event time, R2 taker VWAP prices, R3 one observation per event, R4 |T| >= 0.2. OPPOSITE if
mirrored. (For H4.3, R2 changes only the price series, which V does not use, so R2 repeats the primary.)

## US

131 of 134 markets (73 events) have an event time; 131 remain with the event inside the market's life and |T| >= 0.05 (73 events, 25 dates). Median S_after 0.13.

### H4.1: most of the information arrives at the event

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: price history, last-close event time | -0.1150 | 0.0577 | -1.9943 | 0.977 | -1.8030 | 131 | 131 | 73 | 25 |
| R1: first-close event time | -0.0779 | 0.0574 | -1.3574 | 0.913 | -1.3542 | 131 | 131 | 73 | 25 |
| R2: taker VWAP per 10 minutes | 0.3152 | 0.1757 | 1.7944 | 0.0364 | 1.7844 | 122 | 122 | 73 | 25 |
| R3: one observation per event | -0.1312 | 0.0547 | -2.4011 | 0.992 | -2.1261 | 73 | 73 | 73 | 25 |
| R4: |T| >= 0.2 | -0.1150 | 0.0577 | -1.9943 | 0.977 | -1.8030 | 131 | 131 | 73 | 25 |

Leave one event out: -0.1364 to -0.1060 (same sign in 100%; most influential *wisconsin-governor-democratic-primary-winner*). MDE 0.1433.

Verdict (US): **OPPOSITE** (date-clustered: OPPOSITE).

### H4.2: information leaks before the event

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: price history, last-close event time | 0.0219 | 0.0094 | 2.3331 | 0.00982 | 1.9737 | 131 | 131 | 73 | 25 |
| R1: first-close event time | 0.0044 | 0.0048 | 0.9023 | 0.183 | 0.9157 | 131 | 131 | 73 | 25 |
| R2: taker VWAP per 10 minutes | 0.0240 | 0.0111 | 2.1700 | 0.015 | 1.8932 | 122 | 122 | 73 | 25 |
| R3: one observation per event | 0.0303 | 0.0137 | 2.2197 | 0.0132 | 1.7402 | 73 | 73 | 73 | 25 |
| R4: |T| >= 0.2 | 0.0219 | 0.0094 | 2.3331 | 0.00982 | 1.9737 | 131 | 131 | 73 | 25 |

Leave one event out: +0.0153 to +0.0240 (same sign in 100%; most influential *fl-19-republican-primary-winner*). MDE 0.0234.

Verdict (US): **SUPPORTED** (date-clustered: SUPPORTED).

### H4.3: trading jumps at the event

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: price history, last-close event time | 1.1587 | 0.2550 | 4.5445 | 2.75e-06 | 3.7049 | 131 | 131 | 73 | 25 |
| R1: first-close event time | 1.4866 | 0.2293 | 6.4846 | 4.45e-11 | 5.0819 | 131 | 131 | 73 | 25 |
| R2: taker VWAP per 10 minutes | 1.1496 | 0.2681 | 4.2875 | 9.04e-06 | 3.4589 | 122 | 122 | 73 | 25 |
| R3: one observation per event | 1.1486 | 0.2607 | 4.4056 | 5.28e-06 | 3.4144 | 73 | 73 | 73 | 25 |
| R4: |T| >= 0.2 | 1.1587 | 0.2550 | 4.5445 | 2.75e-06 | 3.7049 | 131 | 131 | 73 | 25 |

Leave one event out: +1.1064 to +1.2558 (same sign in 100%; most influential *maine-democratic-senate-primary-winner*). MDE 0.6340.

Verdict (US): **SUPPORTED** (date-clustered: SUPPORTED).

## Non-US

50 of 197 markets (24 events) have an event time; 50 remain with the event inside the market's life and |T| >= 0.05 (24 events, 13 dates). Median S_after 0.02.

### H4.1: most of the information arrives at the event

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: price history, last-close event time | -0.2742 | 0.0742 | -3.6967 | 1 | -5.8092 | 50 | 50 | 24 | 13 |
| R1: first-close event time | -0.2742 | 0.0742 | -3.6967 | 1 | -5.8092 | 50 | 50 | 24 | 13 |
| R2: taker VWAP per 10 minutes | -0.0799 | 0.1121 | -0.7128 | 0.762 | -0.8386 | 40 | 40 | 23 | 12 |
| R3: one observation per event | -0.1850 | 0.0984 | -1.8790 | 0.97 | -2.2513 | 24 | 24 | 24 | 13 |
| R4: |T| >= 0.2 | -0.2701 | 0.0758 | -3.5622 | 1 | -5.5185 | 49 | 49 | 23 | 12 |

Leave one event out: -0.3246 to -0.2598 (same sign in 100%; most influential *2026-gyeongsangnam-province-gubernatorial-election-winner*). MDE 0.1844.

Verdict (Non-US): **OPPOSITE** (date-clustered: OPPOSITE).

### H4.2: information leaks before the event

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: price history, last-close event time | -0.0083 | 0.0134 | -0.6196 | 0.732 | -1.2877 | 50 | 50 | 24 | 13 |
| R1: first-close event time | -0.0083 | 0.0134 | -0.6196 | 0.732 | -1.2877 | 50 | 50 | 24 | 13 |
| R2: taker VWAP per 10 minutes | -0.0114 | 0.0158 | -0.7197 | 0.764 | -1.3336 | 40 | 40 | 23 | 12 |
| R3: one observation per event | -0.0100 | 0.0138 | -0.7245 | 0.766 | -1.2955 | 24 | 24 | 24 | 13 |
| R4: |T| >= 0.2 | -0.0085 | 0.0137 | -0.6188 | 0.732 | -1.2974 | 49 | 49 | 23 | 12 |

Leave one event out: -0.0110 to +0.0048 (same sign in 96%; most influential *2026-gyeongsangnam-province-gubernatorial-election-winner*). MDE 0.0333.

Verdict (Non-US): **NOT SUPPORTED** (date-clustered: NOT SUPPORTED).

### H4.3: trading jumps at the event

| specification | coef | se | t | p (predicted dir.) | t (date cl.) | obs | markets | events | dates |
|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: price history, last-close event time | 1.0890 | 0.4138 | 2.6316 | 0.00425 | 2.5926 | 50 | 50 | 24 | 13 |
| R1: first-close event time | 1.0890 | 0.4138 | 2.6316 | 0.00425 | 2.5926 | 50 | 50 | 24 | 13 |
| R2: taker VWAP per 10 minutes | 1.4837 | 0.4680 | 3.1701 | 0.000762 | 2.9138 | 40 | 40 | 23 | 12 |
| R3: one observation per event | 0.8295 | 0.4283 | 1.9365 | 0.0264 | 1.9665 | 24 | 24 | 24 | 13 |
| R4: |T| >= 0.2 | 1.0540 | 0.4219 | 2.4984 | 0.00624 | 2.4824 | 49 | 49 | 23 | 12 |

Leave one event out: +0.7809 to +1.2390 (same sign in 100%; most influential *bank-of-russia-decision-in-february*). MDE 1.0289.

Verdict (Non-US): **SUPPORTED** (date-clustered: SUPPORTED).

## Summary: US and non-US side by side

| sample | hypothesis | primary | t (event) | t (date) | robust same sign | MDE | leave-one-event-out range | verdict |
|---|---|---|---|---|---|---|---|---|
| US | H4.1 most of the information arrives at the event | -0.1150 | -1.9943 | -1.8030 | 1/4 | 0.1433 | -0.1364 to -0.1060 | OPPOSITE / OPPOSITE |
| US | H4.2 information leaks before the event | 0.0219 | 2.3331 | 1.9737 | 4/4 | 0.0234 | +0.0153 to +0.0240 | SUPPORTED / SUPPORTED |
| US | H4.3 trading jumps at the event | 1.1587 | 4.5445 | 3.7049 | 4/4 | 0.6340 | +1.1064 to +1.2558 | SUPPORTED / SUPPORTED |
| Non-US | H4.1 most of the information arrives at the event | -0.2742 | -3.6967 | -5.8092 | 0/4 | 0.1844 | -0.3246 to -0.2598 | OPPOSITE / OPPOSITE |
| Non-US | H4.2 information leaks before the event | -0.0083 | -0.6196 | -1.2877 | 0/4 | 0.0333 | -0.0110 to +0.0048 | NOT SUPPORTED / NOT SUPPORTED |
| Non-US | H4.3 trading jumps at the event | 1.0890 | 2.6316 | 2.5926 | 4/4 | 1.0289 | +0.7809 to +1.2390 | SUPPORTED / SUPPORTED |

## US vs non-US (secondary, Addendum 1)

| hypothesis | difference | z | p (two-sided) |
|---|---|---|---|
| H4.1 | 0.1592 | 1.6949 | 0.0901 |
| H4.2 | 0.0302 | 1.8465 | 0.0648 |
| H4.3 | 0.0698 | 0.1435 | 0.8859 |

Coverage caveat: the non-US sample has an event time for only 24 of 99 events (Addendum 1: only times read
on a fetched page), dominated by the June 3 Korean local elections; US poll-closing hours come from a 2014
compilation of state statutes (see `event_times.csv`).

## Post hoc diagnostic: officially sourced event times only

**Post hoc diagnostic, not pre-registered.** The WP4 verdicts above are unchanged. Same measures, specs and
rule, restricted to events whose time in `event_times.csv` comes from an official source (`source_type` =
official): BLS CPI releases (08:30 ET) and FOMC statements (14:00 ET) in the US; Bank of Russia and Bank of
Canada decisions in the non-US sample. US primaries (official date, poll-closing time from a secondary
compilation) and non-US elections (reference pages) are excluded.

Counts:

| sample | official events in table | markets used | events used | dates | event types |
|---|---|---|---|---|---|
| US | 8 | 17 | 8 | 6 | CPI release, FOMC statement |
| Non-US | 5 | 13 | 5 | 5 | central bank |

Results (primary statistic, event- and date-clustered t, robustness, MDE, leave-one-event-out, verdict):

| sample | hypothesis | primary | t (event) | t (date) | robust same sign | MDE | leave-one-event-out range | verdict |
|---|---|---|---|---|---|---|---|---|
| US | H4.1 most of the information arrives at the event | 0.1398 | 1.0836 | 1.1118 | 3/4 | 0.3207 | +0.0238 to +0.1982 | NOT SUPPORTED / NOT SUPPORTED |
| US | H4.2 information leaks before the event | 0.0163 | 1.0580 | 0.9637 | 3/4 | 0.0383 | +0.0028 to +0.0234 | NOT SUPPORTED / NOT SUPPORTED |
| US | H4.3 trading jumps at the event | 2.1641 | 4.6013 | 4.8693 | 3/4 | 1.1695 | +1.9016 to +2.4031 | SUPPORTED / SUPPORTED |
| Non-US | H4.1 most of the information arrives at the event | -0.3840 | -4.0215 | -4.0215 | 0/4 | 0.2374 | -0.4819 to -0.3522 | OPPOSITE / OPPOSITE |
| Non-US | H4.2 information leaks before the event | 0.0052 | 1.8343 | 1.8343 | 3/4 | 0.0071 | +0.0027 to +0.0072 | SUPPORTED / SUPPORTED |
| Non-US | H4.3 trading jumps at the event | 3.1593 | 3.5752 | 3.5752 | 3/4 | 2.1972 | +2.3326 to +3.6063 | SUPPORTED / SUPPORTED |

With so few events these estimates rest on a handful of clusters; read them as a check on direction, not
as tests with the power of the main WP4 sample.
