# GitHub Copilot Instructions — ECE473 Prediction Market Research

## Context and execution instructions

Treat this prompt and the current repository as the authoritative sources of context.

- Do not retrieve or rely on previous conversations unless explicitly requested.
- Read only repository documentation and source files relevant to the current task.
- Use completed phase reports as summaries rather than reconstructing the history of previous phases.
- Prioritize the current prompt if it conflicts with earlier implementation plans. Flag any conflict with preregistration or established methodological constraints before proceeding.
- Avoid repeatedly reading unchanged files or rerunning completed diagnostics without justification.
- Do not repeat completed phases unless a specific regression or defect is identified.
- Keep intermediate tool outputs concise. Save extensive diagnostics to files rather than printing them into the conversation.
- Document new methodological decisions, implementation changes, test results, and unresolved limitations in the current phase report.

The repository should contain sufficient context for another agent to continue the project without access to previous conversations.


## 1. Project Context

This repository investigates trading skill, information aggregation, strategic trading behavior, and market microstructure using publicly available Polymarket wallet-level transaction data.

The expanded research project has five interconnected stages:

1. Identify persistent trading skill beyond luck and betting style.
2. Differentiate anticipatory and reactive trading skill.
3. Extract information from skilled traders to improve market-implied forecasts.
4. Replicate skilled trading policies using observable market information.
5. Formalize strategic trader interactions as a dynamic game and characterize its equilibrium.

The overarching research question is:

Can informational advantages in transparent financial markets be identified, extracted, replicated, and sustained in strategic equilibrium?

The immediate priority is auditing and correcting the existing empirical pipeline before implementing these extensions.

## 2. Required Context

Before making substantive changes, read:

- README.md
- PREREGISTRATION.md
- DATA_DICTIONARY.md
- copilot-instructions.md
- docs/CODE_AUDIT.md
- docs/RESEARCH_ROADMAP.md

Inspect the actual source code and relevant output files before making assumptions about implementation details.

The root-level copilot-instructions.md contains existing empirical scope restrictions and deprecated tests. Preserve those restrictions unless explicitly superseded by the new research roadmap.

## 3. Immediate Priority: Code Audit

Do not begin implementing the expanded research stages until the existing data reconstruction and skill estimation pipelines have been audited.

Address the issues documented in docs/CODE_AUDIT.md.

For each issue:

1. Independently inspect and verify the problem.
2. Identify affected scripts, functions, datasets, and downstream results.
3. Construct a minimal reproducible example demonstrating the issue.
4. Write regression tests before implementing the correction.
5. Implement the smallest scientifically defensible correction.
6. Run the relevant unit tests and pipeline components.
7. Compare corrected outputs against the original outputs.
8. Document changes to sample sizes, effect sizes, standard errors, statistical significance, and conclusions.

Do not assume that every concern in the audit is a confirmed empirical error. Some are methodological limitations or risks that require investigation.

Do not claim a correction is successful unless it has been tested.

## 4. Preserve Existing Research

The existing repository contains preregistered analyses, extensions, and post hoc robustness diagnostics.

These must remain distinguishable.

- Do not silently overwrite original empirical outputs.
- Do not change preregistered hypotheses based on observed results.
- Do not modify historical significance thresholds to obtain favorable results.
- Do not delete null, opposite, or statistically insignificant findings.
- Do not present post hoc analyses as preregistered.
- Preserve original configurations, sample definitions, and output tables.
- Record the exact Git commit associated with the original results.
- Store corrected outputs separately from historical outputs.
- Document every methodological deviation.

Although documentation may reside on main, substantive code corrections should preferably be developed on a dedicated audit branch.

## 5. Existing Empirical Scope

### Primary Samples

- Non-US elections and central banks: 197 markets.
- November 2026 US general election: 120 House markets.
- US primaries and CPI Design 1: 134 markets.

Do not assume persistent trading skill has been established equally across these samples.

The non-US sample provides the strongest evidence of persistent skill.

US primary results do not establish robust skill persistence.

General election persistence is sensitive to betting-style and common-shock explanations.

### Active Core Tests

Preserve and extend:

- Q1: Out-of-sample skill persistence.
- A1: Entry timing.
- B: Order splitting and position concentration.
- C24h: 24-hour trade informativeness.
- WP2 H2.1: Maker adverse selection.
- WP2 H2.4: Role-specific skill persistence.
- WP4 H4.1–H4.3: Scheduled-event information arrival.
- WP5 H5.1–H5.2: Price impact and market lifetime.

### Deprecated Tests

Do not unnecessarily revive:

- Design 2 US pre-period analysis.
- Test A2 High × Late interaction.
- Original C1h behavioral hypothesis.
- Original WP3 favorite-longshot bias hypothesis.
- Raw maker spread profitability tests.
- Underpowered official-only event sensitivity.
- Empty preregistered statewide subsample.

Exceptions:

The new forecasting stage requires market calibration as a predictive benchmark. This is distinct from reviving the original WP3 hypothesis.

The unexpected-event research may require short-horizon markouts. These constitute a new research design, not a revival of the original C1h test.

## 6. Point-in-Time Data Integrity

Every predictive feature must be available at the time of the corresponding forecast or trading decision.

For a decision at time t:

- Wallet skill must use only outcomes and returns known before t.
- Market prices must come from observations available at or before t.
- Order-flow features must exclude future transactions.
- External event features must respect publication and dissemination timestamps.
- Normalization parameters must be fitted using training data only.
- Model parameters must not be estimated using test observations.
- Final market volume, realized resolution time, terminal outcomes, and future price changes must not be used as predictive features.

Distinguish scheduled resolution timestamps from actual outcome-availability timestamps.

Resolution-date market splits alone do not guarantee point-in-time validity because markets may overlap in calendar time.

All joins involving historical features must enforce backward-looking availability constraints.

## 7. Trading Skill Estimation

Avoid using unregularized mean ROI divided by its standard error as the sole skill measure.

Near-zero return variance can generate extreme and economically misleading skill scores.

Prefer:

- Empirical Bayes shrinkage.
- Regularized estimates of historical returns.
- Style-adjusted excess returns.
- Category-specific skill estimates.
- Dynamic point-in-time skill scores.

Retain the original skill statistic for historical comparison.

Skill must be evaluated out of sample.

Control for:

- Favorite versus longshot preferences.
- Persistent directional exposure.
- Market category.
- Correlated underlying events.
- Market liquidity.
- Sample selection and survivorship.

Persistent profitability alone does not establish private information or causal trading expertise.

## 8. Statistical and Econometric Standards

For the existing econometric specifications, preserve the documented market fixed effects and event/date clustering conventions unless a verified correction requires otherwise.

For new predictive models:

- Use chronological train, validation, and test splits.
- Group related contracts by underlying event.
- Prevent overlapping information between training and test samples.
- Use event-block bootstrap confidence intervals where appropriate.
- Report effective sample sizes and cluster counts.
- Evaluate robustness to sample definitions.
- Report effect sizes alongside statistical significance.
- Correct for multiple comparisons when conducting exploratory hypothesis searches.

For Monte Carlo permutation tests, use finite-simulation p-values:

p = (1 + number of simulated statistics at least as extreme as observed) / (B + 1)

Do not report a Monte Carlo p-value of exactly zero.

## 9. Position and Execution Accounting

Distinguish:

- Individual fills.
- Executions.
- Transactions.
- Orders, when identifiable.
- Position-building episodes.
- Position reductions.
- Position reversals.
- Complete-set holdings.
- Maker and taker activity.

A transaction is not necessarily equivalent to a single order.

Do not assume that signed directional exposure fully represents token inventory.

Validate token-level inventory throughout each wallet's trading history.

Account for splits, merges, transfers, fees, and redemption activity when observable.

If complete accounting is impossible, flag affected observations and report the limitation.

Distinguish gross trading returns from net executable profits.

## 10. Historical Backtesting Standards

Do not assume that historical transaction prices were available for arbitrary synthetic orders.

Historical replay must incorporate, where supported:

- Execution delay.
- Trading fees.
- Bid-ask spreads.
- Slippage.
- Available liquidity.
- Market impact.
- Inventory constraints.
- Capital constraints.

If historical order books are unavailable, distinguish signal-level backtests from execution-level backtests.

Use conservative execution assumptions and sensitivity analysis.

Do not present hypothetical fills as verified historical executions.

## 11. Unexpected Information Shocks

Identify information shocks independently of the prediction market price response whenever possible.

For sports markets, use external play-by-play or timestamped event data.

Include unsuccessful comeback attempts and comparable non-shock observations.

Do not select events based on their eventual outcomes.

Distinguish:

- Information available before the shock.
- Information available immediately after the shock.
- Subsequent market reactions.
- Information available only retrospectively.

Do not interpret profitable pre-event trades as proof of private information.

## 12. Machine Learning Standards

Start with interpretable baseline models before introducing complex architectures.

Complex models must demonstrate incremental out-of-sample performance.

For forecasting:

- Compare against raw market probabilities.
- Compare against recalibrated market probabilities.
- Compare against ordinary order flow.
- Control for independently observable public information.
- Isolate the incremental contribution of wallet identity and historical skill.

For imitation learning:

- Separate copying current trades from independently learning trading policies.
- Construct realistic decision opportunities.
- Do not automatically interpret every absence of a trade as an intentional decision to wait.
- Evaluate learned policies on unseen events.

## 13. Game-Theoretic Standards

The theoretical model should explicitly specify:

- Players.
- Information sets.
- Timing.
- Action spaces.
- Payoff functions.
- Belief updating.
- Market pricing mechanism.
- Equilibrium concept.

Begin with a tractable finite-period game.

Do not claim that a simulation or multi-agent reinforcement learning model constitutes an equilibrium without appropriate optimality checks.

For computational equilibria, report unilateral deviation gains, convergence diagnostics, and belief-consistency checks where applicable.

Distinguish empirically estimated parameters from assumed or calibrated structural parameters.

## 14. Software Engineering

- Follow existing repository conventions.
- Use modular, reusable functions.
- Avoid duplicating position accounting or feature construction logic.
- Add deterministic tests with synthetic fixtures.
- Use explicit random seeds.
- Validate schemas and join cardinality.
- Check timestamp units and time zones.
- Preserve token IDs as strings.
- Avoid silently dropping missing observations.
- Report exclusions and their reasons.
- Avoid hard-coded local file paths.
- Keep simulated and empirical outputs separate.
- Document dependencies and configuration parameters.

Inspect existing script numbering before creating new files.

The repository already contains multiple s29 scripts and an s30 position-rebuilding script.

## 15. Reporting

Every substantive change should report:

- What changed.
- Why it changed.
- Which files were affected.
- Whether the issue was confirmed.
- Which tests were executed.
- Whether tests passed.
- Which empirical results changed.
- Which limitations remain.

Never fabricate data, results, citations, or successful test execution.

Clearly distinguish:

- Established empirical findings.
- Proposed hypotheses.
- Illustrative examples.
- Simulated results.
- Theoretical predictions.
- Unverified assumptions.
