# Pre-registration: final-project work packages WP2-WP5

**Date:** 2026-11-10. **Branch:** `final-extensions`. Committed before any WP2-WP5 analysis code was
written or run.

**What had been seen when this was written.** The Milestone II results (`skill_and_informativeness.md`,
`milestone2_results.md`), Design 2 (`design2_results.md`), the exploratory skill diagnostic and the power
analysis (`power.md`). None of those compute maker vs taker PnL, calibration tables, event-time price paths
or price-impact coefficients, so none of the WP2-WP5 quantities below has been looked at. The data are fixed:
the 134-market US sample (117 primaries, 17 CPI / single-meeting Fed markets; `config.yaml`), its fills
(maker and taker, `data/processed/fills.csv.gz`) and 10-minute price history (`data/raw/prices.csv`). No
new data are downloaded for WP2-WP5 except the event-time table for WP4, which is built from public
schedules before any WP4 result is computed.

## Common rules

- **Decision rule (as in s10 / s14).** A hypothesis is **SUPPORTED** if its pre-named statistic has the
  predicted sign with one-sided p < 0.05 in the primary specification AND the same sign in at least 3 of
  the 4 robustness specifications. **OPPOSITE** if the same holds for the opposite sign. Otherwise **NOT
  SUPPORTED**.
- **Inference.** Standard errors are clustered by **event** (`event_slug`; the legs of one election or
  release share an outcome-generating event). Date-clustered SEs (election / release date) are reported
  alongside and do not change the verdict.
- **Prices** are in outcome-0 terms (`p0`). Trades with self-trade flags are excluded, as in s06.
- **Multiple tests** are reported as they come; no test is dropped or added after results are seen. Any
  analysis not listed here is labeled exploratory.
- **Known limitation.** Polymarket's maker rebates and liquidity rewards are paid off-book and are not in the
  fills, so maker PnL here excludes them.

---

## WP2 (main): do resting orders act as the market maker? Maker vs taker profits

**Theory.** In Glosten-Milgrom (1985) competitive market makers set a spread that compensates for losses to
informed traders, so (i) prices move in the direction of takers' trades after they trade (adverse
selection), (ii) makers earn the spread on uninformed flow, and (iii) expected maker profit net of adverse
selection is about zero. Kyle (1985) gives the same logic for price impact. The proposal assumes resting limit
orders play this market-maker role. If they do, skill should look different on the two sides: taker skill =
information, maker skill = spread capture net of adverse selection.

**Measures.** For each fill with taker direction d (= the taker's `dir0`, +1 = buys outcome 0), fill price p
(`p0`), and reference price m_t = last price-history point at or before t:

| quantity | formula | meaning |
|---|---|---|
| effective half-spread | ES = d (p - m_t) | what the taker pays over the reference price |
| adverse selection at h | AS_h = d (m_{t+h} - m_t), h = 1h, 24h; at resolution m = outcome0 | price move toward the taker after the trade |
| realized spread at h | RS_h = ES - AS_h = d (p - m_{t+h}) | the maker's per-share profit at horizon h |

The maker's per-share PnL to resolution is RS_res = d (p - outcome0). Statistics are share-weighted means
over fills (price units = dollars per share).

**Role-specific skill.** For each wallet x market x role (maker / taker), PnL = sum over that role's fills of
(token paid out - price) x size for buys and (price - token paid out) x size for sells; role ROI = PnL / USDC
traded in that role. Role skill_t = mean per-market role ROI / its SE over >= 5 markets with that role.

**Sample.** All non-self-trade fills in the 134 sample markets. Role-skill persistence uses the Design 1 split
(estimate on the earlier-resolving half, test on the later half).

**Hypotheses and primary statistics** (primary spec: share-weighted, all fills, price-history reference,
event-clustered):

| id | hypothesis | statistic | predicted |
|---|---|---|---|
| H2.1 | adverse selection: prices move toward takers after they trade | mean AS_24h | > 0 |
| H2.2 | makers earn a spread on short horizons | mean RS_1h | > 0 |
| H2.3 | makers profit net of adverse selection, to resolution | mean RS_res | > 0 |
| H2.4a | taker-side skill persists | Spearman(est, test taker skill_t) and High - Low test taker ROI | > 0 and > 0 |
| H2.4b | maker-side skill persists | same, maker side | > 0 and > 0 |

For H2.4 the s10 rule applies in the primary spec (Spearman > 0 with one-sided p < 0.05 AND High - Low
test-period ROI > 0), and the Spearman must be positive in >= 3 of 4 robustness specs.

**Robustness specifications.**
- H2.1-H2.3: R1 each fill weighted equally; R2 each market weighted equally; R3 reference price = the last
  taker trade price before the fill instead of price history; R4 fills with p0 in [0.05, 0.95] only.
- H2.4: R1 role ROI = PnL / USDC bought (capital) instead of PnL / USDC traded; R2 pooled role ROI terciles
  instead of skill_t; R3 Design 2 split (role skill estimated on the Jan-Apr 2026 pre-period markets);
  R4 >= 3 markets per role instead of 5.

**What outcomes would mean.**
- H2.1 supported and H2.3 not supported or opposite: resting liquidity behaves like a Glosten-Milgrom market
  maker that is picked off by informed takers. The market-maker assumption holds, and the information is on
  the taker side.
- H2.2 and H2.3 both supported: makers earn rents beyond adverse selection, which suggests limited
  competition among liquidity providers.
- H2.1 not supported: trades carry no detectable information at 24h. That agrees with the null A2/C results in
  Milestone II.
- H2.4b supported and H2.4a not: skill on Polymarket is a liquidity-provision skill, not an information skill,
  which would explain why taker-based skill labels did not persist.

---

## WP3 (secondary, context only): are prices calibrated?

**Theory.** If prices are efficient forecasts, P(outcome | price p) = p at every horizon. Prediction-market and
betting literature often finds a favorite-longshot bias: longshots are overpriced and favorites underpriced.
Calibration determines how much a trader can gain from direction alone, which is context for Q1 (skill showed
in prices paid rather than in hit rates).

**Measures and sample.** For each of the 134 markets and horizon h in {30d, 7d, 1d, 6h, 1h} before resolution,
the last price-history price at or before resolution minus h (only if the market was open then), and
outcome0. Calibration table: price buckets [0, 0.1), [0.1, 0.2), ..., [0.9, 1] x the five horizons, with the
mean price, the outcome frequency and an event-clustered 95% CI per cell.

**Specification.** Pooled over horizons: outcome0 = a + b p + e, clustered by event.

| id | hypothesis | statistic | predicted |
|---|---|---|---|
| H3.1 | favorite-longshot bias | b - 1 | > 0 |

**Robustness.** R1 adds the 22 Design 2 pre-period markets; R2 logit scale: outcome0 regressed on logit(p) in a
logit model, slope > 1; R3 the 1-day horizon only; R4 price = taker VWAP in the hour before the horizon
instead of price history.

**What outcomes would mean.** b > 1: longshots are overpriced, so a trader who buys favorites cheaply earns
without a better hit rate. b < 1: prices are overconfident. Neither: prices are calibrated, so any trader edge
must come from timing or execution, not from systematic mispricing.

---

## WP4: when does information reach prices around scheduled events?

**Theory.** Kyle (1985) and Holden & Subrahmanyam (1992): informed traders trade on private information before
it is public, and competition among them speeds its incorporation, so part of the price move should precede
the public event. Nechepurenko (2026) motivates testing for leakage before scheduled releases. Chen et al.
(2010) show that in prediction markets informed traders may delay or bluff when their signals interact, so
the timing of information arrival is an equilibrium outcome, not a given.

**Event times** (written to `data/interim/event_times.csv` from public schedules BEFORE any WP4 result is
computed, with the source per row):
- CPI markets: the BLS release for the reference month, 08:30 ET on the scheduled release date.
- Fed (FOMC dissent) markets: the FOMC statement, 14:00 ET on the last day of the meeting.
- Primaries: the time the **last** polls close statewide on election day (state law), converted to UTC.

**Measures.** p_t = price-history price of outcome 0; p_open = the first price-history point; y = outcome0;
event time e; total move T = y - p_open; markets with |T| < 0.05 are dropped (no move to apportion).
- Share of the move realized after the event: S_after = (y - p_{e-}) / T, where p_{e-} = last price before e.
- Leakage: excess pre-event drift L = sgn(T) [(p_{e-} - p_{e-1h}) - (p_{e-1h} - p_{e-25h}) / 24], the drift
  toward the outcome in the last hour beyond the average hourly drift of the preceding 24 hours.
- Event-time profiles (descriptive): taker USDC volume and |delta p| per hour from e - 48h to e + 24h.
- Volume response V = log(taker USDC in [e, e+1h) / mean hourly taker USDC in [e-25h, e-1h)), with 1 USDC
  added to each before logs.

**Sample and specification.** The 134 sample markets with an event time; one observation per market; mean
of the statistic, event-clustered SE.

| id | hypothesis | statistic | predicted |
|---|---|---|---|
| H4.1 | most of the information arrives at the scheduled event | mean S_after - 0.5 | > 0 |
| H4.2 | information leaks before the event | mean L | > 0 |
| H4.3 | trading jumps when the event happens | mean V | > 0 |

**Robustness.** R1 primaries' event time = the first poll closing in the state (CPI / Fed unchanged); R2 trade
prices (taker VWAP per 10 minutes) instead of price history; R3 one observation per event (legs averaged);
R4 markets with |T| >= 0.2 only.

**What outcomes would mean.** H4.1 supported and H4.2 not: information reaches prices mainly through the
public event, so there is little private information to trade on beforehand, which is consistent with no
persistent skill. H4.2 supported: prices move toward the outcome just before the event beyond their trend,
which is consistent with leakage or informed pre-positioning. H4.1 opposite: most of the move happens before
the event, so prices largely anticipate scheduled outcomes.

---

## WP5: price impact (Kyle lambda) over market life

**Theory.** In Kyle (1985) price impact lambda = (sd of the value) / (2 x sd of noise flow): it falls with
noise-trading depth (liquidity) and rises with the informativeness of flow. Holden & Subrahmanyam (1992):
competing informed traders reveal information quickly, so impact is front-loaded. Near resolution the
remaining uncertainty shrinks, which lowers impact in price units, while the informed share of flow may rise.
The direction of H5.1 is therefore the hypothesis stated in the proposal, and R2 (standardized price changes)
separates it from the scale effect.

**Measures.** 10-minute intervals on the price-history grid. For interval k of market m: delta p_k = p_{k+1} -
p_k, and Q_k = sum of d x USDC over taker executions in (t_k, t_{k+1}], in thousands of USDC. Intervals with p
outside [0.02, 0.98] are dropped. lambda_{m,b} = OLS slope of delta p on Q (with intercept) within market m and
life bin b (s07's bins: 0-50%, 50-75%, 75-90%, 90-97%, 97-100% of market life), estimated only with >= 30
intervals with nonzero Q. lambda is winsorized at 1% / 99%. lambda_m = the same slope over the whole market
life.

**Specification.**
- H5.1: lambda_{m,b} = market FE + beta x Late_b + e, where Late = last 10% of life (bins 90-97% and
  97-100%); equal weights; event-clustered.
- H5.2: lambda_m = a + gamma x log(market taker USDC volume) + delta x economics + e; event-clustered.

| id | hypothesis | statistic | predicted |
|---|---|---|---|
| H5.1 | impact rises near resolution | beta | > 0 |
| H5.2 | impact falls with liquidity | gamma | < 0 |

**Robustness.** R1 1-hour intervals; R2 standardized price changes delta p / sqrt(p (1 - p)); R3 price changes
from taker VWAP per interval instead of price history; R4 one-step pooled estimation (delta p on Q interacted
with Late plus market x bin FE for H5.1; Q x log volume for H5.2) instead of two steps.

**What outcomes would mean.** H5.1 supported: order flow carries more information per dollar near resolution,
consistent with informed trading concentrating late, though Milestone II found no late informativeness by
skilled wallets. H5.1 opposite in raw but not standardized units: the change in impact is the shrinking
uncertainty, not informed trading. H5.2 supported: deeper markets absorb flow with less impact, as Kyle
predicts, which validates the fills-based liquidity controls used in Milestone II.

---

## References

- Chen, Y., Dimitrov, S., Sami, R., Reeves, D. M., Pennock, D. M., Hanson, R. D., Fortnow, L., & Gonen, R. (2010).
  Gaming prediction markets: Equilibrium strategies with a market maker. *Algorithmica*, 58(4).
- Glosten, L. R., & Milgrom, P. R. (1985). Bid, ask and transaction prices in a specialist market with
  heterogeneously informed traders. *Journal of Financial Economics*, 14(1).
- Holden, C. W., & Subrahmanyam, A. (1992). Long-lived private information and imperfect competition.
  *Journal of Finance*, 47(1).
- Kyle, A. S. (1985). Continuous auctions and insider trading. *Econometrica*, 53(6).
- Nechepurenko (2026), as cited in the project proposal.

---

## Addendum 1: non-US sample (2026-11-10)

Committed before any WP2-WP5 analysis code was written or run.

**What was known when this was written.** The Extension A results on the 197-market non-US sample
(`extension_nonus.md`): skill persists there (Spearman 0.42 between estimation- and test-period skill_t;
High - Low test ROI +0.16), high-skill wallets enter later, split less, and their trades predict 24-hour
price moves (event-clustered only). The WP1 on-chain verification (`onchain_verification.md`). No WP2-WP5
quantity has been computed on either sample.

**Scope.** Every WP2-WP5 hypothesis, measure, specification, robustness spec and decision rule above is also
run on the non-US sample built by `s17_nonus.py`: 197 markets (non-US elections and non-US central-bank
decisions), with its fills, executions, positions and 10-minute price history. Where a rule needs a skill split,
the non-US split is used: estimation = the earliest-resolving 40% of markets, test = the rest. "Politics /
economics" become non-US elections / non-US central banks.

**Substitutes where a US spec uses US-only data** (fixed now):
- WP2 H2.4 R3 (Design 2 pre-period split): non-US uses an estimation share of 50% instead of 40%.
- WP3 R1 (adds the 22 US pre-period markets): non-US uses election markets only (central banks dropped).
- WP4 event times for the non-US sample, recorded in `data/interim/event_times.csv` with a source per row
  before any WP4 result is computed:
  - central-bank decisions: the bank's official policy-announcement time on the decision date;
  - elections and referendums: the official time polls close on election day in the relevant jurisdiction
    (the latest closing time if the jurisdiction spans time zones);
  - events without a single documented public event time (party-internal votes, leadership contests,
    "snap election called" markets, voting spread over more than one day) are excluded from WP4.
  - WP4 R1 (primaries' first poll closing): for non-US elections spanning time zones, the earliest closing
    time; all other non-US events unchanged.
- WP5 H5.2: the "economics" dummy is the central-bank dummy.

**US vs non-US comparison (secondary).** For each WP's primary coefficient: difference = b_US - b_nonUS,
z = difference / sqrt(SE_US^2 + SE_nonUS^2) using each sample's primary event-clustered SE (independent
samples), two-sided p reported. It is descriptive and does not affect any verdict.

**Reporting.** Each WP output shows US and non-US side by side, the leave-one-event-out range of the primary
estimate, and the minimum detectable effect (2.487 x primary SE; for Spearman 2.487 / sqrt(n - 2)).

---

## Addendum 2: WP6, the November 3, 2026 general election (2026-11-11)

Committed before any general-election market list, trade or price was downloaded.

**What was known when this was written.** Everything in Addendum 1, plus the WP2-WP5 results and the post hoc
diagnostics (`diagnostics_influence.md`; WP2 rewards and WP4 official-source sensitivities): US skill
persistence is weak and dominated by single events, non-US persistence is stable. No general-election data
had been looked at.

**Hypothesis (from the US / non-US contrast).** Information in a US general election is public (polls,
forecasts, early returns), so skill estimated on the May-Sep US markets does NOT persist into the general
election. Because the decision rule is one-sided, "does not persist" is read as: Q1 NOT SUPPORTED together
with a minimum detectable effect small enough that a persistence of the size seen in the non-US sample
(rho ~ 0.4) would have been detected. A1-C and WP2 tests are run regardless of Q1 (no gate).

**Sample.** s01 filters and code, applied to a new Gamma query: closed markets with end date 2026-11-01 to
2026-11-30, volume $50,000-$50,000,000 (the only change: volume_max raised from $3M), binary, clean 1/0
resolution, lifetime >= 3 days, scheduled resolution (closed within 48h of the end date; races called later
fail this filter and are reported in the funnel), the same exclusions. Topic: race-level US general-election
markets for a House seat, a Senate seat or a governorship in a named state or district (US-election tags or a
state / district name with House, Senate or governor; primaries, nominations, chamber-control and national
aggregate markets excluded). Same seeded draw and caps as s01 (3 per event; a single topic, so the per-topic cap
of 150 binds if more qualify). Trades via s02's `pull()`, prices via s03's `fetch_window()`, in new files.

**Skill labels (estimated only on the 134 May-Sep US markets).**
- Overall: skill_t terciles from all 134 markets (complete positions, >= 5 markets), as s07.
- Taker-side and maker-side: WP2's role skill_t (ROI = PnL / USDC traded per role, >= 5 markets).

**Tests on the general-election markets** (Design 2 structure: wallets' positions / trades restricted to markets
that opened after the wallet's first trade in our data; first-active-date control; market FE):
- Q1 (s10 rule): Spearman(May-Sep skill_t, general-election skill_t over >= 3 GE markets) > 0 with one-sided
  p < 0.05 AND High - Low GE ROI > 0.
- A1 (log hours before resolution at entry, High < 0; entry_life secondary), A2 (High x Late on z_res > 0),
  B (build_hhi, High < 0), C (z_24h, High > 0; z_1h secondary): s14 specifications and rule. R1 market controls
  without FE, R2 |skill_t| >= 1.645, R3 pooled-ROI terciles, R4 markets weighted equally. Subsamples: H1 / H2
  statewide (Senate, governor) vs House races; H3-H5 liquidity terciles; H6 / H7 markets resolved within 24h of
  the state's last poll closing vs later.
- WP2 H2.1 (mean AS_24h on GE maker fills > 0; WP2's R1-R4) and H2.4a / b (taker / maker role skill from the 134
  markets persists into GE markets; WP2's rule; R3 becomes estimation on the 134 + 22 pre-period markets).
- Event = the state's last statewide poll-closing time on November 3, 2026 (same statute compilation as WP4; for
  states not in the WP4 table, the same source). Used for the H6 / H7 split and reported descriptively (share of
  GE taker volume after polls close).

**Inference.** SEs clustered by event (race); because every market shares one election date, the secondary
clustering is by state instead of by date. Verdicts as in s10 / s14. MDEs (2.487 x SE; Spearman 2.487 /
sqrt(n - 2)) reported for every test.
