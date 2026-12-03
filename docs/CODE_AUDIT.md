# Code Audit and Empirical Pipeline Validation

## 1. Purpose

Before extending the project to dynamic skill estimation, unexpected-event analysis, probability forecasting, imitation learning, and game theory, we must validate the existing empirical pipeline.

This audit identifies potential implementation errors, statistical weaknesses, and methodological limitations discovered during a preliminary static review of the repository.

The concerns documented here have not all been quantified using the underlying empirical datasets.

Each issue must be independently verified before modifying the original analysis.

## 2. Audit Status

| ID | Issue | Priority | Initial Assessment |
|---|---|---|---|
| A01 | Incomplete token inventory accounting | Critical | Confirmed limitation of current completeness check |
| A02 | Position-building classification | Critical | Potential misclassification in complex positions |
| A03 | Point-in-time skill leakage | Critical | Structural risk for predictive applications |
| A04 | Unstable skill statistic | High | Documented numerical problem |
| A05 | Stale prices and markout construction | High | Confirmed absence of maximum matching tolerance |
| A06 | Correlated outcomes and permutation design | High | Existing robustness work requires extension |
| A07 | Trading costs and capital accounting | High | Documented accounting limitation |
| A08 | Cross-pipeline consistency | High | Requires investigation |
| A09 | Sample selection and timestamp validity | High | Requires investigation |
| A10 | Data collection and execution integrity | High | Requires investigation |

## 3. Preserve a Baseline

Before modifying code:

1. Record the current Git commit.
2. Record the current configuration.
3. Inventory all existing empirical datasets.
4. Record dataset hashes where practical.
5. Preserve existing output tables and figures.
6. Record package versions.
7. Attempt to reproduce the current results using cached data.
8. Document any reproduction failures.

Inspect run_all.sh before executing it.

Avoid unnecessary API collection or overwriting existing raw datasets.

Suggested structure:

    output/
        baseline/
        audit/
            inventory/
            position_episodes/
            point_in_time/
            skill/
            markouts/
            permutation/
            accounting/
        corrected/

The baseline must remain unchanged throughout the audit.

# A01 — Token Inventory and Position Completeness

## Affected Files

- src/s06_build_positions.py
- src/s30_rebuild_positions.py
- src/s07_build_measures.py
- src/s17_nonus.py
- Other scripts consuming reconstructed positions

## Existing Implementation

In s06_build_positions.py, position_stats calculates terminal token inventory:

    shares = (
        ex.assign(q=sgn * ex["size"])
        .groupby("outcome_index")["q"]
        .sum()
    )

    incomplete = bool((shares < -1e-6).any())

This flags positions that end with negative token balances.

However, a wallet can have negative inventory earlier in its trading history and nonnegative inventory at the end.

## Example

Consider a wallet with the following observed transactions:

| Transaction | Inventory change | Observed inventory |
|---|---:|---:|
| Sell 100 YES shares | -100 | -100 |
| Buy 100 YES shares | +100 | 0 |

The terminal inventory is zero, so the current completeness check does not flag the position.

However, the initial sale requires inventory that is not represented in the observed trade history.

Possible explanations include:

- Missing historical trades.
- Token transfers.
- Complete-set splitting.
- Other unobserved inventory activity.
- Incomplete API coverage.

This is not necessarily evidence of invalid trading. It indicates that the observed transaction history may be insufficient to reconstruct complete economic PnL.

## Required Correction

Reconstruct token-level inventory through time.

For each wallet and market:

1. Sort transactions using reliable chronological identifiers.
2. Group simultaneous transaction components appropriately.
3. Track inventory separately for each outcome token.
4. Compute cumulative token balances.
5. Record minimum observed inventory.
6. Flag negative inventory beyond numerical tolerance.
7. Distinguish terminal incompleteness from path incompleteness.

Where possible, incorporate verified split, merge, transfer, and redemption activity.

Do not invent missing inventory or assign arbitrary acquisition costs.

If activity cannot be reconstructed, flag the position as economically incomplete.

Account for transactions with multiple token operations before interpreting temporary negative balances.

## Proposed Additional Columns

- min_inventory_outcome0
- min_inventory_outcome1
- terminal_inventory_outcome0
- terminal_inventory_outcome1
- incomplete_terminal
- incomplete_path
- accounting_complete
- accounting_exclusion_reason

## Required Tests

- Ordinary buy followed by sell.
- Sell before any observed acquisition.
- Negative intermediate inventory with zero terminal inventory.
- Multiple outcome tokens.
- Simultaneous transaction components.
- Complete-set splitting and merging, if activity data are available.
- Floating-point inventory tolerances.
- Missing or duplicated transactions.

## Required Empirical Checks

Report:

- Number and percentage of newly flagged positions.
- Number of affected wallets.
- Affected trading volume.
- Changes by market category.
- Changes by maker/taker role.
- Changes by historical skill tercile.
- Changes to Q1, A1, B, C24h, and role-specific skill persistence.

Do not assume stricter exclusion necessarily improves representativeness.

Report whether the correction disproportionately excludes market makers or sophisticated traders.

# A02 — Position-Building and Order-Splitting Classification

## Affected Files

- src/s06_build_positions.py
- src/s30_rebuild_positions.py
- Scripts implementing Test B
- Scripts using build_hhi or n_build_exec

## Existing Implementation

The current position_stats function identifies the direction of peak absolute exposure:

    net = ex["signed0"].cumsum().to_numpy()
    peak_i = int(np.argmax(np.abs(net)))
    direction = int(np.sign(net[peak_i]))

It then classifies executions in that direction as building trades:

    build = ex[np.sign(ex["signed0"]) == direction]

This can be a reasonable approximation for a simple directional position.

It may misclassify executions when wallets reduce, reopen, hedge, or reverse positions.

## Example

| Trade | Exposure before | Exposure after |
|---|---:|---:|
| Buy YES 100 | 0 | +100 |
| Sell YES 150 equivalent | +100 | -50 |
| Buy YES 25 equivalent | -50 | -25 |

The final positive-direction execution reduces an existing negative exposure rather than building a positive position.

A classification based only on the direction of peak exposure can therefore misidentify position-building activity.

This example concerns directional exposure. Actual token-level feasibility must be checked separately.

## Required Correction

Track directional exposure immediately before and after each execution.

Classify each execution as:

- Opening a position.
- Increasing an existing position.
- Reducing an existing position.
- Closing a position.
- Reversing a position.
- Economically neutral or hedging activity.

For a reversal, separate the quantity that closes the existing position from the quantity that opens the opposite position.

Construct position episodes rather than assuming every wallet-market history represents one uninterrupted directional position.

Calculate concentration measures using actual building quantities.

For episode e:

    HHI_e = sum_j (build_quantity_j / total_build_quantity_e)^2

Investigate how episode-level measures should be aggregated to the wallet-market level.

Retain the original wallet-market HHI for comparison.

## Important Execution Limitation

build_executions groups fills by wallet, transaction hash, token, side, and role.

This does not guarantee a one-to-one correspondence with economic orders.

Investigate whether order identifiers are available.

Do not claim order-level splitting is exactly observed when only transaction-level executions are identifiable.

## Required Tests

- Single directional position.
- Multiple position-building executions.
- Partial position reduction.
- Full position closure.
- Reopening in the same direction.
- Position reversal.
- Repeated reversals.
- Simultaneous transactions.
- Equal-sized versus unequal-sized building executions.

## Required Empirical Checks

Compare original and corrected:

- n_build_exec
- build_hhi
- max_exec_share
- median_gap_min
- build_span_hours
- holding_hours
- Test B coefficients and inference

Determine whether the existing conclusion that skilled wallets split orders less remains robust.

# A03 — Point-in-Time Skill Estimation and Look-Ahead Bias

## Affected Files

- src/s07_build_measures.py
- src/wp_common.py
- src/s10_skill_and_informativeness.py
- src/s11_milestone2.py
- src/s17_nonus.py
- src/s26_wp6_general.py
- Future forecasting and trading-policy scripts

## Existing Implementation

Markets are assigned to estimation and evaluation sets according to their resolution dates:

    cut = markets["resolution_ts"].quantile(split_quantile)

    markets["set"] = np.where(
        markets["resolution_ts"] <= cut,
        "estimation",
        "evaluation"
    )

Wallet skill is estimated using estimation markets and then attached to evaluation trades.

This separates the market samples but does not guarantee that the skill estimate was available at the time of every evaluation trade.

## Example

- Market A resolves on July 1.
- Market B resolves on September 1.
- A wallet trades Market B on June 1.

If Market A contributes to the wallet's skill score attached to the June 1 trade, that score contains information from the future.

## Interpretation

The original design may remain useful for retrospective market-level persistence analysis.

However, it cannot automatically be interpreted as a deployable real-time skill signal.

The extent of contamination must be measured.

## Required Correction

Construct point-in-time skill scores.

For every decision timestamp t:

    eligible_history = historical_positions[
        historical_positions["outcome_available_ts"] < t
    ]

Use only returns that were economically determined and observable before t.

Do not use final resolution timestamps without verifying their meaning.

Fit empirical Bayes prior parameters using eligible historical observations only.

Use backward-looking as-of joins to attach skill scores to transactions.

Store the information cutoff used for every skill estimate.

## Proposed Output Schema

    wallet
    asof_ts
    category
    n_resolved_markets
    skill_mean
    skill_uncertainty
    prior_mean
    prior_variance
    history_start_ts
    history_end_ts
    score_available_ts

## Required Tests

- A market resolves after the decision timestamp.
- Overlapping estimation and evaluation markets.
- A market outcome becomes known before formal settlement.
- Delayed data availability.
- A previously unseen wallet.
- A wallet with insufficient historical observations.
- Multiple transactions sharing a timestamp.
- Training-only estimation of prior parameters.

## Required Empirical Checks

Report:

- Percentage of evaluation trades with potential future-information exposure.
- Number of affected wallets and markets.
- Difference between static and point-in-time skill rankings.
- Changes in skill-tercile membership.
- Changes to downstream behavioral coefficients.

For new forecasting and backtesting stages, point-in-time validity is mandatory.

# A04 — Numerically Unstable Skill Scores

## Affected Files

- src/s07_build_measures.py
- src/s29_empirical_bayes_persistence.py
- src/s29_shrinkage_skill.py
- Other scripts using skill_t

## Existing Implementation

The original skill statistic is:

    skill_t = mean_roi / (roi_sd / sqrt(n_markets))

When roi_sd is very small but nonzero, skill_t can become extremely large.

When variance is exactly zero, the original implementation may exclude the wallet.

This creates discontinuous behavior around zero variance.

## Existing Evidence

output/diagnostics_empirical_bayes.md documents:

- US sample: 13 wallets with absolute raw skill_t above 1 million.
- Non-US sample: 73 wallets with absolute raw skill_t above 1 million.

The existing empirical Bayes diagnostic already provides a more stable alternative.

## Required Correction

Preserve the original skill_t for historical comparisons.

Use empirical Bayes or another defensible regularized measure for new research.

The existing empirical Bayes approach estimates:

    posterior_mean =
        prior_mean
        + reliability * (wallet_mean - prior_mean)

where:

    reliability =
        prior_variance /
        (prior_variance + sampling_variance)

Audit the existing empirical_bayes function before reuse.

In particular, investigate:

- Zero estimated within-wallet variance.
- Very small sample sizes.
- Zero estimated between-wallet variance.
- Identical posterior scores.
- Arbitrary tercile assignment when scores tie.
- Outlier returns.
- Sensitivity to prior specification.
- Correlated returns across related markets.

Do not automatically assign high and low skill groups when all posterior means are identical.

Consider a pooled variance estimate or hierarchical variance regularization if individual variance estimates are unreliable.

## Style Adjustment

Investigate whether skill scores should measure returns beyond expected performance associated with:

- Favorite/longshot preference.
- Market category.
- Trade timing.
- Liquidity.
- Directional exposure.

Estimate expected-return adjustments using training data only.

Do not assume market-implied probabilities are perfectly calibrated.

## Required Tests

- Identical ROI observations.
- Near-identical ROI observations.
- One eligible wallet.
- Insufficient observations.
- All posterior means tied.
- Extreme positive and negative ROI.
- Zero between-wallet variance.
- Repeated event exposure.

## Required Empirical Checks

Compare:

- Original skill_t.
- Empirical Bayes skill.
- Style-adjusted skill.
- Point-in-time skill.

Report rank correlations, classification changes, held-out ROI gaps, and permutation-test results.

# A05 — Stale Prices and Markout Construction

## Affected Files

- src/s07_build_measures.py
- src/wp_common.py
- src/s19_wp3_calibration.py
- src/s20_wp4_events.py
- Other scripts using historical reference prices

## Existing Implementation

The markout function uses backward as-of matching:

    pd.merge_asof(
        q,
        r,
        on="t",
        by="condition_id",
        direction="backward"
    )

No maximum matching tolerance is specified.

A reference price can therefore be arbitrarily stale.

For a trade at time t, the intended h-hour markout is:

    markout_h = direction * (price_at_t_plus_h - execution_price)

If the matched price precedes the original trade, it does not measure the intended subsequent price movement.

## Required Correction

Preserve the matched reference timestamp.

Calculate:

    price_age = target_timestamp - matched_timestamp

Require a defensible maximum price age.

Choose tolerances according to:

- Source sampling frequency.
- Market liquidity.
- Intended markout horizon.
- Whether the market is actively trading.

For pre-resolution markouts, reject reference observations that precede the original execution timestamp.

Report missing markouts rather than silently accepting stale prices.

## Resolution Substitution

The existing code substitutes the terminal payoff when the requested horizon extends beyond resolution.

This creates a mixed-horizon measure.

Retain separate variables:

- markout_24h_strict
- markout_24h_or_resolution
- markout_resolution
- markout_reference_age
- markout_resolution_substituted

Report the frequency of resolution substitution.

Determine whether the existing C24h result is driven by these substituted observations.

Do not silently redefine the preregistered markout.

## Required Tests

- Exact target timestamp.
- Valid backward price match.
- Stale price match.
- Matched price before the execution.
- Missing price history.
- Resolution before the requested horizon.
- Multiple markets with interleaved timestamps.
- Duplicate reference timestamps.

## Required Empirical Checks

Report:

- Distribution of reference-price age.
- Missingness under alternative tolerances.
- Percentage of substituted resolution markouts.
- Changes in C24h coefficients.
- Changes in maker adverse-selection estimates.

# A06 — Correlated Outcomes and Style-Only Permutations

## Affected Files

- src/s27_wp6_robustness.py
- src/s28_permutation.py
- src/s29_empirical_bayes_persistence.py
- src/s29_shrinkage_skill.py

## Existing Foundation

The repository already investigates whether apparent skill persistence can arise from persistent betting style.

Existing diagnostics hold observed positions fixed and redraw market outcomes.

The general election analysis also incorporates a shared national shock.

These are useful robustness checks and should be preserved.

## Concerns

1. Related contracts may represent the same underlying event.
2. Some contracts are mutually exclusive or complementary.
3. Outcomes across events may be correlated.
4. Market-implied probabilities may be miscalibrated.
5. Wallets may trade after the reference probability timestamp.
6. Conditioning on realized trading decisions while redrawing outcomes is a model-dependent null experiment.
7. Different permutation scripts use different probability proxies.

The empirical Bayes diagnostic uses size-weighted mean fill prices.

The earlier permutation uses prices 24 hours before resolution.

These are not equivalent probability references.

## Required Improvements

Define a coherent event-level null model.

Where possible:

- Draw one underlying event outcome.
- Derive all associated contract outcomes consistently.
- Preserve complementary and mutually exclusive relationships.
- Incorporate common shocks across related events.
- Estimate dependence parameters without using test outcomes improperly.
- Use comparable probability-reference conventions.
- Report sensitivity to alternative null assumptions.

Do not claim a permutation design eliminates every possible betting-style explanation.

## Monte Carlo p-values

Replace zero-valued Monte Carlo p-values with:

    p = (1 + exceedances) / (B + 1)

Report the number of simulations and exceedances.

For 1,000 simulations with zero exceedances:

    p = 1 / 1001

## Required Tests

- Complementary binary contracts.
- Mutually exclusive outcomes.
- Shared underlying event.
- Correlated events.
- Missing probability reference.
- Degenerate probability.
- Reproduction of observed PnL from observed outcomes.
- Finite-simulation p-value correction.

## Required Empirical Checks

Compare observed persistence against:

- Independent-market null.
- Event-consistent null.
- Common-shock null.
- Alternative probability-reference specifications.
- Style-adjusted return models.

Preserve the distinction between evidence consistent with skill and proof of private information.

# A07 — PnL, Fees, Capital, and Executability

## Affected Files

- src/s06_build_positions.py
- src/s30_rebuild_positions.py
- src/s18_wp2_makers.py
- src/s23_wp2_rewards.py
- Future historical replay scripts

## Existing Implementation

Position PnL is reconstructed as:

    pnl = cash + terminal_payoff

Capital is defined as gross USDC spent buying shares.

This is a useful retrospective return measure, but it is not necessarily the same as net economic profit or maximum capital committed.

## Required Investigation

Determine which components are observable:

- Trading fees.
- Maker rebates.
- Liquidity rewards.
- Token acquisition costs.
- Transfers.
- Complete-set creation and redemption.
- Realized and unrealized PnL.
- Collateral requirements.
- Capital reused across positions.

Do not allocate wallet-level rewards to individual markets without supporting attribution data.

## Proposed Accounting Measures

Preserve the original ROI definition.

Add clearly distinguished alternatives where identifiable:

- gross_pnl
- observed_fees
- net_pnl_excluding_unattributed_rewards
- gross_purchase_notional
- peak_capital_committed
- gross_roi
- net_roi
- accounting_coverage

A measure of peak capital committed must reflect a defined cash and inventory accounting convention.

Do not label gross purchase notional as maximum capital at risk.

## Required Tests

- Buy and hold to resolution.
- Buy and sell before resolution.
- Repeated capital reuse.
- Fee-paying execution.
- Complete-set holdings.
- Multiple simultaneous positions.
- Unattributed maker rewards.
- Incomplete transaction histories.

## Required Empirical Checks

Report sensitivity of skill rankings to alternative return definitions.

For future backtests, explicitly model execution delay, spread, slippage, liquidity, and capital constraints.

# A08 — Cross-Pipeline Consistency

## Motivation

The repository contains several sample-specific pipelines and multiple skill estimation scripts.

It also contains s30_rebuild_positions.py, which rebuilds datasets and supplies compatibility columns for downstream consumers.

A correction to one script may not automatically propagate to all samples.

## Required Investigation

Trace position and skill construction across:

- Original US sample.
- Non-US extension.
- General election extension.
- Pre-period sample.
- Maker/taker role-specific analyses.
- Simulated datasets.

Identify duplicated implementations of:

- Position reconstruction.
- PnL.
- Capital.
- ROI.
- Execution aggregation.
- Skill scoring.
- Markouts.
- Market splits.

Verify which downstream scripts consume rebuilt versus legacy datasets.

Check whether s30 output schemas and compatibility columns are economically consistent with their original definitions.

## Acceptance Criteria

- Shared accounting logic has one authoritative implementation where feasible.
- All active sample pipelines use the intended implementation.
- Legacy reproduction remains possible.
- Corrected outputs identify their data and methodology versions.
- Duplicate or conflicting definitions are documented.

# A09 — Sample Selection and Timestamp Validity

## Required Investigation

Audit market collection and sample construction for:

- Selection based on final lifetime volume.
- Selection based on successful or clean resolution.
- Market survivorship.
- Missing or canceled markets.
- Actual versus scheduled resolution.
- Market opening timestamps.
- Event publication timestamps.
- Time-zone conversion.
- Unix seconds versus milliseconds.
- Post-resolution trades.
- Market category classification.

The original resolved-market sample is appropriate for certain retrospective questions.

However, selecting markets using final volume or eventual resolution status can create hindsight bias in prospective trading and forecasting experiments.

Construct future research samples using eligibility criteria observable at the time of inclusion.

Do not use actual eventual market lifetime as a live predictive feature.

## Acceptance Criteria

- Timestamp meanings are documented.
- Point-in-time availability is verifiable.
- Sample inclusion rules distinguish retrospective and prospective analysis.
- All exclusions are reported.
- External event timestamps include source and precision metadata.

# A10 — Data Collection and Execution Integrity

## Affected Files

- src/common.py
- src/s01_collect_markets.py
- src/s02_collect_trades.py
- src/s03_collect_prices.py
- src/s05_build_fills.py
- src/s15_onchain_verify.py
- src/s30_rebuild_positions.py

## Required Investigation

Verify:

- API pagination completeness.
- Restart and cache behavior.
- Duplicate fills.
- Missing transaction identifiers.
- Maker/taker matching.
- Token mapping.
- Outcome direction.
- Price and quantity units.
- Transaction ordering.
- Self-trade classification.
- Multiple executions within a transaction.
- Raw data coverage across market lifetime.

Reuse existing on-chain verification where appropriate.

Check whether the newer rebuilding pipeline resolves earlier collection problems.

Do not assume an API response contains complete historical activity without verifying pagination and coverage.

## Acceptance Criteria

- No unexplained duplicate executions.
- Consistent token and outcome mapping.
- Reproducible sample counts.
- Explicit missing-data reports.
- Valid maker/taker direction conventions.
- Verified reconciliation between reconstructed and source activity where possible.

# 4. Implementation Order

Recommended order:

Phase 0: Preserve baseline and inspect data lineage.

Phase 1: Audit data collection and timestamp validity (A09, A10).

Phase 2: Correct inventory and position accounting (A01, A07).

Phase 3: Correct position episodes and execution classification (A02).

Phase 4: Ensure consistency across sample pipelines (A08).

Phase 5: Correct point-in-time skill construction (A03).

Phase 6: Stabilize and validate skill measures (A04).

Phase 7: Correct reference prices and markouts (A05).

Phase 8: Improve statistical robustness and permutation design (A06).

Phase 9: Reproduce active empirical tests using corrected data.

Phase 10: Produce a consolidated audit report.

Do not proceed to the expanded research roadmap until the foundational audit is complete or remaining limitations have been explicitly documented.

# 5. Audit Deliverables

Produce:

    docs/
        CODE_AUDIT.md
        AUDIT_RESULTS.md

    tests/
        test_inventory.py
        test_position_episodes.py
        test_point_in_time.py
        test_skill_estimation.py
        test_markouts.py
        test_permutations.py
        test_accounting.py
        test_data_integrity.py

    output/
        baseline/
        audit/
        corrected/

The exact file structure may be adapted to existing repository conventions.

# 6. Required Results Comparison

For every active hypothesis, produce a comparison table:

| Test | Original estimate | Corrected estimate | Original SE | Corrected SE | Original N | Corrected N | Conclusion change |
|---|---|---|---|---|---|---|---|

Also compare:

- Skill rank persistence.
- High-minus-low ROI gaps.
- Entry timing.
- Position concentration.
- Trade informativeness.
- Maker adverse selection.
- Event-time information arrival.
- Price impact.

A correction that weakens or eliminates an original finding must be reported transparently.

# 7. Completion Criteria

The audit is complete when:

- Every issue has been classified as confirmed, resolved, not applicable, or unresolved.
- Confirmed corrections have regression tests.
- Original empirical results are preserved.
- Corrected results are reproducible where data permit.
- Remaining limitations are documented.
- No future research feature uses information unavailable at the relevant timestamp.
- The effect of corrections on the original research conclusions is explicitly reported.
