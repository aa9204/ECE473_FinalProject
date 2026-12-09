# Research Roadmap

> **Historical document (research plan).** For current results and status see the repository
> [`README.md`](../README.md) and the index in [`docs/README.md`](README.md).

# Trading Skill, Information Aggregation, and Strategic Equilibria in Prediction Markets

## 1. Research Motivation

Traditional equity, bond, and debt markets have extensive theoretical and empirical literatures on informed trading, information asymmetry, adverse selection, execution strategies, and price discovery.

Blockchain-based prediction markets provide a distinct empirical environment because they combine:

- Publicly observable pseudonymous trading histories.
- Explicitly defined terminal contract payoffs.
- Finite and event-dependent trading horizons.
- Heterogeneous market participants.
- Scheduled and unexpected information arrivals.

These characteristics create an opportunity to investigate whether trading skill can be identified, extracted, replicated, and sustained when market participants can observe one another's historical behavior.

The project combines empirical market microstructure, predictive modeling, imitation learning, and dynamic game theory.

## 2. Overarching Research Question

Can informational advantages in transparent financial markets be identified, extracted, replicated, and sustained in strategic equilibrium?

## 3. Research Architecture

The project consists of five interconnected stages.

| Stage | Research Objective | Primary Method |
|---|---|---|
| 1. Identify | Distinguish persistent skill from luck and betting style | Empirical econometrics and hierarchical estimation |
| 2. Differentiate | Separate anticipatory and reactive trading skill | External event studies |
| 3. Extract | Improve market-implied forecasts using observable trader behavior | Predictive modeling |
| 4. Replicate | Independently reproduce skilled trading policies | Imitation learning and historical replay |
| 5. Formalize | Characterize strategic adaptation and market equilibrium | Dynamic Bayesian games |

The stages are complementary rather than independent.

Stage 1 identifies potentially skilled traders.

Stage 2 investigates the sources of their skill.

Stage 3 determines whether observing their behavior provides incremental information.

Stage 4 investigates whether that informational advantage can be reproduced without observing their current decisions.

Stage 5 investigates how the market changes when participants exploit observable or replicable trading skill.

Positive results in every stage are not required.

Null results can inform subsequent model design and the information structure of the theoretical game.

## 4. Prerequisite: Empirical Pipeline Audit

Complete docs/CODE_AUDIT.md before relying on reconstructed positions or skill estimates in the expanded project.

Preserve the original preregistered results.

The expanded research constitutes a new research design and should have its own documented hypotheses, sample definitions, evaluation criteria, and methodological decisions.

# Stage 1 — Identify Persistent Trading Skill

## 1.1 Research Question

Can historical wallet performance predict future performance beyond what can be explained by luck, persistent betting preferences, and correlated market outcomes?

## 1.2 Existing Implementation

The repository already contains:

- Signed fill reconstruction.
- Wallet-level execution reconstruction.
- Position-level PnL and ROI.
- Estimation/evaluation market splits.
- Historical skill terciles.
- Out-of-sample rank persistence.
- High-minus-low ROI comparisons.
- Style-only permutation tests.
- Empirical Bayes skill diagnostics.
- General election common-shock robustness analysis.

Relevant files include:

    src/s05_build_fills.py
    src/s06_build_positions.py
    src/s07_build_measures.py
    src/s10_skill_and_informativeness.py
    src/s17_nonus.py
    src/s26_wp6_general.py
    src/s27_wp6_robustness.py
    src/s28_permutation.py
    src/s29_empirical_bayes_persistence.py
    src/s29_shrinkage_skill.py
    src/s30_rebuild_positions.py

## 1.3 Existing Findings

The strongest evidence of persistent skill occurs in the non-US sample.

The original non-US persistence analysis reports a Spearman correlation of approximately 0.417.

The post hoc empirical Bayes diagnostic reports:

- Non-US persistence correlation: 0.509.
- Non-US high-minus-low held-out ROI gap: 0.398.
- US primary persistence correlation: -0.028.
- US primary high-minus-low held-out ROI gap: -0.017.

The non-US empirical Bayes persistence statistic exceeds all 1,000 draws in the documented style-only permutation experiments.

The general election sample exhibits positive original persistence, but the common-shock permutation does not clearly distinguish it from the specified betting-style null.

These findings are sample-specific and do not establish universal trading skill.

All findings must be revisited after the code audit.

## 1.4 Dynamic Skill Estimation

Replace static skill labels in prospective applications with time-varying skill estimates.

For wallet i at time t:

    S(i,t) = f(historical returns available before t)

Use only markets whose relevant economic outcomes were observable before the decision timestamp.

A starting estimator is the empirical Bayes posterior mean:

    S(i,t) = mu_t + reliability(i,t) * (mean_roi(i,t) - mu_t)

where:

    reliability(i,t) =
        tau_t^2 / (tau_t^2 + sampling_variance(i,t))

Estimate prior parameters using eligible historical data only.

Retain uncertainty estimates alongside point estimates.

## 1.5 Style-Adjusted Skill

Investigate whether skill remains after controlling for persistent trading characteristics.

Potential controls include:

- Average probability paid.
- Favorite/longshot exposure.
- Market category.
- Directional exposure.
- Trade timing.
- Market liquidity.
- Position size.
- Maker/taker role.

A style-adjusted return can be represented as:

    adjusted_return =
        realized_return - expected_return_given_style

Estimate the expected-return model using historical training observations only.

Compare raw, shrinkage-based, and style-adjusted skill estimates.

## 1.6 Validation

Use chronological walk-forward evaluation.

Evaluate:

- Spearman rank persistence.
- High-minus-low future ROI.
- Predictive relationship between historical skill and future returns.
- Event-block bootstrap confidence intervals.
- Event-consistent style-only permutation tests.
- Sensitivity to minimum historical market counts.
- Category-specific persistence.

Investigate whether wallet skill transfers across prediction market categories.

Direct transfer to traditional financial markets is outside the current empirical scope.

## 1.7 Deliverables

    data/processed/dynamic_wallet_skill.parquet
    output/skill/persistence_results.csv
    output/skill/style_adjustment_results.csv
    output/skill/skill_diagnostics.md

Suggested module:

    src/s31_dynamic_skill.py

# Stage 2 — Differentiate Anticipatory and Reactive Skill

## 2.1 Research Questions

- Do skilled traders anticipate information before it becomes public?
- Do skilled traders respond more effectively after unexpected information arrives?
- Are anticipatory and reactive skill distinct and persistent?
- Does trading skill vary across information environments?

## 2.2 Existing Foundation

The repository already examines:

- Entry timing.
- Position concentration.
- Trade informativeness.
- Scheduled-event price adjustment.
- Event-time trading volume.
- Price impact.

Relevant scripts include:

    src/s07_build_measures.py
    src/s11_milestone2.py
    src/s20_wp4_events.py
    src/s21_wp5_impact.py

The existing scheduled-event analysis does not explicitly identify wallet-level anticipatory and reactive skill.

## 2.3 Expand the Market Sample

Initially investigate sports prediction markets, particularly NBA game-winner contracts.

Sports markets offer observable game states and frequent information arrivals.

Potential external information shocks include:

- Unexpected scoring runs.
- Large reductions in score deficits.
- Comeback attempts.
- Unexpected player departures or injuries.
- Other independently identifiable changes in game conditions.

Data availability must be verified before committing to the sample.

Required data:

- Historical Polymarket trades.
- Market and contract metadata.
- Wallet identifiers.
- Signed executions.
- Timestamped price observations.
- External play-by-play data.
- Game identifiers and final outcomes.
- Injury or player availability timestamps, where reliable.

Historical order-book availability is a separate requirement for realistic execution analysis.

## 2.4 Define Unexpected Information Shocks

Identify shocks independently of Polymarket price movements.

An initial rule might identify a team reducing a substantial deficit by a specified number of points within a predefined game-time interval.

The exact thresholds must be selected and documented before test-set evaluation.

Include:

- Successful comebacks.
- Failed comeback attempts.
- Comparable non-shock periods.
- Games with different initial win probabilities.

Do not select games based on their eventual winners.

A more advanced shock measure could compare realized game-state changes against an independently estimated expectation.

For example:

    shock_t =
        observed_game_state_change
        - expected_game_state_change_given_prior_information

Estimate the expectation model on historical training data.

## 2.5 Timestamp Alignment

Construct a common event-time representation.

    event_time = trade_timestamp - shock_available_timestamp

Distinguish:

- Game-clock time.
- Actual wall-clock event time.
- External feed publication time.
- Market execution time.
- Blockchain recording time.

If only coarse timestamps are available, restrict the analysis to defensible time horizons.

Do not claim second-level reaction advantages from minute-level or delayed data.

## 2.6 Anticipatory Skill

Evaluate trades occurring before independently identified information shocks.

Potential measures:

- Directional accuracy.
- Pre-event position accumulation.
- Subsequent markouts.
- Profitability conditional on prior public information.
- Performance relative to matched non-shock periods.

Construct a historical anticipatory skill estimate:

    S_A(i,t)

using only completed historical evaluation windows available before t.

Profitable pre-event trading does not necessarily imply private information.

It may reflect statistical forecasting, persistent exposure, or luck.

## 2.7 Reactive Skill

Evaluate trades occurring after the information shock becomes observable.

Potential measures:

- Reaction latency.
- Directional accuracy.
- Post-event markouts.
- Profitability after realistic costs.
- Ability to identify incomplete price adjustment.

Construct a historical reactive skill estimate:

    S_R(i,t)

using only historical observations available before t.

Reaction speed should be evaluated relative to observable data dissemination, not assumed perfect knowledge of when each trader learned the information.

## 2.8 Skill Decomposition

Investigate the joint distribution of anticipatory and reactive skill.

Potential trader classifications:

- Anticipatory specialists.
- Reactive specialists.
- Dual-skilled traders.
- Lower-skilled traders.
- Insufficient-history traders.

Avoid arbitrary hard classifications when estimates are uncertain.

Continuous skill scores may be preferable for downstream forecasting.

Evaluate:

- Correlation between anticipatory and reactive skill.
- Persistence of each skill dimension.
- Performance across different shock types.
- Whether one skill dimension predicts the other.
- Sensitivity to event selection.

## 2.9 Deliverables

    data/interim/external_events.parquet
    data/processed/information_shocks.parquet
    data/processed/wallet_skill_decomposition.parquet

    output/event_studies/
        anticipatory_results.csv
        reactive_results.csv
        specialization_results.csv
        event_time_profiles.png
        event_study_report.md

Suggested modules:

    src/s32_collect_external_events.py
    src/s33_construct_information_shocks.py
    src/s34_decompose_trader_skill.py

# Stage 3 — Extract Information from Skilled Traders

## 3.1 Research Question

Can observable wallet-level trading behavior improve the accuracy of prediction market forecasts beyond information already reflected in market prices and publicly observable events?

## 3.2 Motivation

If Stage 1 establishes persistent skill and Stage 2 identifies heterogeneous sources of that skill, the next question is whether other participants can benefit from observing skilled traders.

This stage investigates the incremental informational value of trader identity and historical behavior.

## 3.3 Construct a Forecasting Dataset

Create market-time observations at predefined intervals.

Each observation must contain only information available at the corresponding timestamp.

Potential features:

Market state:

- Current probability.
- Recent price changes.
- Historical volatility.
- Recent trading volume.
- Observable time until scheduled resolution.
- Liquidity proxies.

Public event information:

- Current score.
- Time remaining.
- Recent scoring runs.
- Information shock indicators.
- Shock magnitude.

Trader behavior:

- Ordinary signed order flow.
- Skill-weighted signed order flow.
- Skilled trader participation.
- Recent execution sizes.
- Anticipatory specialist activity.
- Reactive specialist activity.
- Concentration of recent trading activity.

The target is the eventual binary contract payoff.

Do not use the realized resolution time, final market volume, or future game information as features.

## 3.4 Skill-Weighted Order Flow

For market m and timestamp t:

    skill_flow(m,t) =
        sum_i [w(i,t) * q(i,m,t)]
        / sum_i abs(q(i,m,t))

where:

- w(i,t) is a point-in-time historical skill weight.
- q(i,m,t) is signed trading volume in a predefined trailing window.

Initially use nonnegative, bounded, training-calibrated skill weights.

Define the zero-volume case explicitly.

Construct separate features for:

    anticipatory_skill_flow
    reactive_skill_flow
    ordinary_order_flow

Consider multiple predefined trailing windows.

Do not optimize window lengths using test performance.

## 3.5 Forecasting Models

Start with logistic regression.

    logit(adjusted_probability) =
        alpha
        + beta * logit(market_probability)
        + gamma * skill_weighted_flow
        + delta' * other_observable_features

Clip probabilities away from exactly zero and one using a documented numerical convention.

Compare nested models:

M0: Raw market probability.

M1: Recalibrated market probability.

M2: Market probability plus ordinary order flow.

M3: Market probability, ordinary order flow, and external public information.

M4: M3 plus wallet-level skill information.

M5: M4 plus anticipatory/reactive skill decomposition.

The primary incremental-information comparison is M4 or M5 against M3.

This controls for ordinary trading activity and independently observable public information.

## 3.6 Advanced Models

After establishing baseline performance, consider:

- Regularized logistic regression.
- Gradient-boosted decision trees.
- Temporal sequence models.
- Attention-based models over recent executions.

Model complexity is justified only by incremental out-of-sample performance.

Avoid using neural networks solely to increase apparent sophistication.

## 3.7 Evaluation

Use chronological, event-grouped training, validation, and test samples.

Evaluate:

- Brier score.
- Log loss.
- Calibration intercept and slope.
- Reliability diagrams.
- Forecast performance by market horizon.
- Forecast performance during unexpected shocks.
- Event-block confidence intervals for score improvements.

Because repeated forecasts within the same market share one terminal outcome, do not treat all market-time observations as independent.

Define whether the primary evaluation weights markets equally or weights forecast opportunities equally.

Report both where useful.

## 3.8 Interpretation

If skill-weighted flow improves forecasting performance, observable trader behavior contains incremental predictive information under the tested design.

If it does not, possible explanations include:

- Market prices already incorporate the information.
- Historical skill scores are noisy.
- Observable wallet activity is delayed.
- Relevant information is unobserved.
- The forecasting model is misspecified.

A null result is scientifically meaningful.

## 3.9 Deliverables

    data/processed/forecast_features.parquet

    output/forecasting/
        model_comparison.csv
        calibration_results.csv
        shock_performance.csv
        out_of_sample_predictions.parquet
        forecast_report.md

Suggested modules:

    src/s35_build_forecast_features.py
    src/s36_train_forecast_models.py
    src/s37_evaluate_forecasts.py

# Stage 4 — Replicate Skilled Trading Policies

## 4.1 Research Question

Can skilled traders' decision-making policies and profitability be independently reproduced using observable market information?

## 4.2 Connection to Stage 3

Stage 3 investigates whether observing skilled traders provides useful information.

Stage 4 investigates whether we can independently generate similar decisions without observing the target trader's current action.

Distinguish three approaches:

1. Wallet following: react to observed skilled-trader transactions.
2. Forecast-based trading: use the behavior-adjusted probability model from Stage 3.
3. Independent imitation learning: learn a policy from historical trader decisions and apply it without observing their current trades.

These strategies answer different research questions and must be evaluated separately.

## 4.3 Construct Market States

Represent the observable state at time t as:

    state_t = (
        market_probability,
        recent_returns,
        volatility,
        liquidity,
        current_inventory,
        available_capital,
        scheduled_time_remaining,
        public_event_information
    )

For sports markets, include:

- Score difference.
- Game-clock time.
- Recent scoring runs.
- Observable player availability.
- Information shock indicators.

All state variables must be available at the decision timestamp.

## 4.4 Define Actions

Initial discrete action space:

    BUY
    SELL
    WAIT

Subsequent extensions may include:

- Trade size.
- Limit versus marketable execution.
- Order splitting.
- Inventory reduction.
- Position closure.

Do not assume that unfilled or canceled limit orders are observable from completed transactions.

Initially distinguish executed trading behavior from intended order-placement behavior.

## 4.5 Construct Decision Opportunities

Historical transaction data reveal observed executions but do not reveal every decision not to trade.

Construct plausible decision intervals for active wallet-market pairs.

Investigate:

- When wallets enter and exit active trading periods.
- Whether wallets hold existing positions.
- Whether wallet activity is observable in related markets.
- Whether sampled non-trading intervals represent meaningful decision opportunities.

Avoid treating all inactive wallet-market combinations as deliberate WAIT decisions.

Evaluate sensitivity to the construction of negative examples.

## 4.6 Behavioral Cloning

Construct a dataset:

    D = {(state_t, action_t)}

Learn a policy:

    pi_theta(action | state)

For discrete actions, minimize negative log-likelihood:

    loss = -sum_t log pi_theta(action_t | state_t)

Start with interpretable classification models.

Consider gradient-boosted trees or neural policies if justified by out-of-sample performance.

Train separate policies using:

- Historically high-skilled traders.
- Anticipatory specialists.
- Reactive specialists.
- Lower-skilled traders.

Historical training labels must not depend on future outcomes relative to the decision period.

## 4.7 Advanced Imitation Learning

Possible extensions include:

- Sequential behavioral cloning.
- Hierarchical policies.
- Inverse reinforcement learning.
- Distributional policy learning.

Inverse reinforcement learning should only be attempted if the state, action, transition, and reward assumptions are sufficiently defensible.

Do not assume trader preferences are identifiable from transaction data alone.

## 4.8 Forecast-Based Trading

Use Stage 3 probabilities to construct an additional trading strategy.

For a binary contract:

    estimated_buy_edge =
        adjusted_probability - executable_ask_price

Trade only when the estimated advantage exceeds:

- Transaction costs.
- Execution costs.
- An uncertainty buffer.
- Applicable risk constraints.

Use executable prices rather than assuming the last transaction price is available.

This strategy uses observable skilled-trader activity and is distinct from independent imitation.

## 4.9 Historical Replay

Evaluate policies on unseen historical events.

The replay environment must enforce:

- Chronological information availability.
- Trading latency.
- Available capital.
- Inventory constraints.
- Transaction fees.
- Spread and slippage assumptions.
- Liquidity limits.
- Position settlement.

If historical order books are unavailable, report a signal-level replay and conservative execution scenarios.

Do not claim exact execution feasibility from transaction prices alone.

## 4.10 Benchmark Strategies

Compare against:

- Random trading with matched activity and risk.
- Momentum.
- Mean reversion.
- Public-information-only forecasting.
- Wallet following.
- Stage 3 forecast-based trading.
- High-skill behavioral cloning.
- Lower-skill behavioral cloning.
- Anticipatory specialist policies.
- Reactive specialist policies.

Use comparable capital and execution assumptions.

## 4.11 Evaluation Metrics

Evaluate:

- Gross and net PnL.
- Return on committed capital.
- Maximum drawdown.
- Risk-adjusted performance.
- Turnover.
- Execution costs.
- Trading frequency.
- Action prediction accuracy.
- Performance during unexpected shocks.

Compute portfolio returns on a consistent time grid before reporting Sharpe ratios.

Avoid annualizing extremely short or sparse return samples without appropriate qualification.

## 4.12 Interpretation

If imitation policies reproduce skilled-trader performance, some of the observed advantage may be recoverable from observable information.

If reactive policies outperform anticipatory policies, publicly observable shocks may make reactive expertise easier to reproduce.

These are hypotheses, not predetermined conclusions.

Failure to replicate performance does not prove private information.

## 4.13 Deliverables

    data/processed/trader_states.parquet
    data/processed/trader_actions.parquet

    output/trading_policies/
        policy_comparison.csv
        execution_sensitivity.csv
        shock_performance.csv
        historical_replay_results.parquet
        portfolio_equity_curves.png
        policy_report.md

Suggested modules:

    src/s38_build_trader_states.py
    src/s39_train_imitation_policies.py
    src/s40_historical_replay.py
    src/s41_evaluate_trading_policies.py

# Stage 5 — Formalize Strategic Behavior as a Dynamic Game

## 5.1 Research Question

How do heterogeneous traders and liquidity providers strategically adapt when trading skill becomes observable and replicable?

## 5.2 Connection to Earlier Stages

Stage 1 identifies heterogeneity in historical trading performance.

Stage 2 investigates differences in information acquisition and reaction.

Stage 3 estimates the informational value of observable wallet activity.

Stage 4 investigates the replicability of trading decisions.

Stage 5 studies the equilibrium consequences of participants exploiting these informational advantages.

A strategy that is profitable in historical data may cease to be profitable when widely adopted.

The game should investigate this endogenous adaptation.

## 5.3 Initial Game

Begin with a finite-horizon binary prediction market.

The terminal payoff is:

    V in {0,1}

Nature determines the terminal state.

Participants receive signals about V with heterogeneous accuracy.

An unexpected public information shock arrives between trading periods.

Start with a tractable two-period model before introducing a richer dynamic environment.

## 5.4 Players

### Informed Traders

Possess informative private signals or superior processing of observable information.

Choose:

- Whether to acquire information, if endogenous.
- Entry timing.
- Trade direction.
- Position size.
- Execution concentration.

Objective:

Maximize expected trading profits net of execution and information acquisition costs.

### Observing Traders

Observe public information and potentially identifiable wallet activity.

Choose:

- Whether to follow observed traders.
- Whether to trade independently.
- Trade direction.
- Trade size.

Objective:

Maximize expected trading profits given their information sets.

### Liquidity Providers

Observe available market information and incoming orders.

Initially use a competitive, risk-neutral pricing benchmark.

A subsequent extension may introduce strategic market makers with inventory risk and endogenous spread choices.

Include noise or liquidity-motivated demand if needed to prevent the pricing mechanism from perfectly revealing informed orders.

## 5.5 Information Structure

Specify:

- Prior probability of the terminal outcome.
- Private signal distributions.
- Public signal distributions.
- Signal arrival times.
- Wallet identity visibility.
- Observable aggregate order flow.
- Market-maker information sets.

Distinguish information quality from trading skill.

Historical ROI cannot be directly equated with private signal precision without a structural identification argument.

## 5.6 Wallet Transparency

Introduce:

    eta in [0,1]

where eta represents the probability that trading activity can be attributed to an identifiable trader type or historical wallet identity.

Cases:

    eta = 0: anonymous trading
    eta = 1: fully attributable trading

Intermediate values represent imperfect observability.

The timing of identity disclosure must be specified.

Distinguish immediate observability from delayed public transaction disclosure.

## 5.7 Timing

An initial two-period structure:

1. Nature determines the terminal state.
2. Traders receive private signals.
3. Period 1 trading occurs.
4. Orders and wallet identities become observable according to the information structure.
5. Public information shock arrives.
6. Participants update beliefs.
7. Period 2 trading occurs.
8. Contracts settle.

Specify when quotes are posted and when execution prices are determined.

The market maker's pricing rule must be consistent with the order-observation and execution sequence.

## 5.8 Payoffs

For trader i:

    U_i =
        E[
            sum_t q(i,t) * (V - execution_price(i,t))
            - execution_costs
            - information_costs
        ]

Subject to applicable inventory and capital constraints.

For the competitive market-maker benchmark, prices reflect conditional expected terminal value given the specified observable information.

A strategic market-maker extension should explicitly define spread revenue, adverse selection, inventory exposure, and liquidity costs.

## 5.9 Equilibrium Concept

Initially investigate Perfect Bayesian Equilibrium.

An equilibrium must specify:

- A strategy for every player type.
- Beliefs at relevant information sets.
- Sequentially optimal actions.
- Belief updates consistent with Bayes' rule wherever applicable.

Solve the finite game analytically or computationally.

Use backward induction where appropriate.

Do not equate simulated behavior with equilibrium behavior.

## 5.10 Computational Extension

After validating the basic game, investigate:

- Multiple trading periods.
- Heterogeneous signal quality.
- Endogenous information acquisition.
- Multiple observing traders.
- Continuous or discretized trade sizes.
- Endogenous liquidity.
- More complex information shocks.

Possible computational methods include:

- Dynamic programming.
- Iterative best responses.
- Sequence-form methods where applicable.
- Regret-minimization methods for compatible game structures.

Choose the solver according to the mathematical properties of the game.

Generic multi-agent reinforcement learning does not guarantee equilibrium convergence.

## 5.11 Equilibrium Verification

For a proposed equilibrium:

- Compute each player's expected payoff.
- Evaluate feasible unilateral deviations.
- Measure maximum deviation gains.
- Check belief consistency.
- Report numerical convergence.
- Investigate sensitivity to initialization.
- Investigate multiple equilibria.

Report approximate equilibria as approximate.

## 5.12 Empirical Calibration

Use earlier research to inform the model:

| Empirical Estimate | Potential Model Application |
|---|---|
| Skill heterogeneity | Distribution of trader types |
| Anticipatory/reactive performance | Information arrival and processing assumptions |
| Skill-weighted forecast improvement | Informativeness of observable trader activity |
| Learned trading policies | Behavioral benchmarks |
| Price impact | Execution and liquidity calibration |
| Maker adverse selection | Liquidity-provider information exposure |
| Position concentration | Execution-strategy validation |

Not all structural parameters will be identified from observational data.

Clearly distinguish estimated parameters from calibrated and assumed parameters.

## 5.13 Comparative Equilibrium Experiments

Investigate changes in:

- Wallet transparency.
- Information acquisition costs.
- Signal precision.
- Number of observing traders.
- Information shock frequency.
- Market liquidity.
- Time until resolution.
- Trading costs.

Measure equilibrium outcomes including:

- Forecast accuracy.
- Price discovery speed.
- Informational trading profits.
- Incentives to acquire information.
- Execution concentration.
- Adverse selection.
- Market liquidity.
- Market-maker profitability, where identifiable.

## 5.14 Central Theoretical Hypothesis

Greater wallet transparency may improve information aggregation by allowing participants to identify informative traders.

However, it may also reduce informational profits and discourage costly information acquisition.

The resulting relationship between transparency and market efficiency may be nonlinear.

This is a hypothesis to investigate, not an established result.

Testing this mechanism requires endogenous information acquisition or another explicitly modeled channel through which transparency affects the production of information.

## 5.15 Deliverables

    output/equilibrium/
        game_specification.md
        equilibrium_strategies.csv
        equilibrium_beliefs.csv
        deviation_diagnostics.csv
        transparency_experiments.csv
        comparative_statics.png
        theoretical_results.md

Suggested modules:

    src/s42_define_dynamic_game.py
    src/s43_solve_equilibrium.py
    src/s44_calibrate_game.py
    src/s45_equilibrium_experiments.py

# 6. Relationship to Traditional Financial Markets

The project should explicitly engage with the established literature on equity, bond, and debt market microstructure.

Relevant theoretical foundations include:

- Kyle-style informed trading and price impact.
- Glosten-Milgrom-style adverse selection.
- Grossman-Stiglitz information acquisition incentives.
- Strategic execution and order splitting.
- Information diffusion and price discovery.
- Empirical persistence of investor performance.

These are starting points for a literature review, not claims of academic novelty.

Investigate how prediction markets differ from conventional markets in:

| Dimension | Prediction Markets | Traditional Financial Markets |
|---|---|---|
| Payoff structure | Often explicitly defined event-contingent payoff | Asset-dependent cash flows and valuations |
| Horizon | Frequently finite and event-dependent | Varies by instrument |
| Participant visibility | Public pseudonymous wallet histories on some platforms | Generally limited public participant identification |
| Information arrival | Frequently tied to identifiable external events | Macroeconomic, corporate, and continuous information |
| Liquidity | Highly heterogeneous across contracts | Highly heterogeneous across instruments and venues |
| Strategic observability | Potentially identifiable historical wallet behavior | Often mediated by anonymous order flow or restricted datasets |

Avoid implying that all traditional financial markets are liquid or anonymous.

Bond, debt, and equity markets have different trading structures and disclosure regimes.

Direct empirical transfer of trading policies to traditional markets is deferred.

The immediate objective is theoretical and empirical comparison with established literature.

# 7. Research Contributions

Potential contributions include:

1. A robust framework for identifying dynamic trading skill beyond persistent betting style.

2. An empirical decomposition of anticipatory and reactive trading expertise.

3. A forecasting framework that incorporates heterogeneous trader skill into market-implied probabilities.

4. An assessment of whether skilled trading behavior can be independently learned and replicated.

5. A dynamic game-theoretic framework linking wallet transparency, strategic adaptation, information acquisition, and market efficiency.

Academic novelty must be established through a dedicated literature review.

Do not claim that a method or research question is unprecedented without supporting evidence.

# 8. Implementation Priorities

Phase 0: Complete the empirical pipeline audit.

Phase 1: Construct validated dynamic skill estimates.

Phase 2: Verify sports data availability and build external event datasets.

Phase 3: Estimate anticipatory and reactive skill.

Phase 4: Train and evaluate behavior-adjusted forecasting models.

Phase 5: Construct historical trading states and imitation policies.

Phase 6: Evaluate strategies through conservative historical replay.

Phase 7: Formulate and solve a tractable dynamic Bayesian game.

Phase 8: Calibrate and extend the equilibrium model.

The initial theoretical game can be developed in parallel with empirical work once its assumptions are clearly specified.

# 9. Research Success Criteria

The project does not require every proposed hypothesis to be supported.

Success consists of producing defensible answers to the research questions.

For each stage:

- State the hypothesis.
- Define the sample.
- Document the information set.
- Specify the methodology.
- Establish appropriate benchmarks.
- Evaluate out of sample where applicable.
- Quantify uncertainty.
- Report limitations.
- Preserve negative and inconclusive results.

The project should ultimately explain not only whether trading skill exists, but what information it represents, whether it can be reproduced, and how its exploitation affects strategic market behavior.
