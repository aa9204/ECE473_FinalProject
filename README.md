# Trading Skill, Information Aggregation, and Strategic Equilibria in Prediction Markets

## Overview

Prediction markets aggregate dispersed information through the trading decisions of heterogeneous market participants. Unlike traditional equity and debt markets, blockchain-based prediction markets provide publicly observable wallet-level transaction histories and contracts with explicitly defined terminal outcomes. These characteristics create an opportunity to investigate the sources, informational value, and strategic implications of trading skill.

This project examines whether persistent trading skill can be distinguished from luck, how that skill manifests under different information environments, whether it can be extracted and replicated using observable information, and how its exploitation affects market equilibrium.

The project combines empirical market microstructure analysis, predictive modeling, imitation learning, and computational game theory.

## Research Objectives

| Stage | Objective |
|---|---|
| 1. Identify | Distinguish persistent trading skill from luck and persistent betting style. |
| 2. Differentiate | Identify anticipatory and reactive sources of trading skill under scheduled and unexpected information shocks. |
| 3. Extract | Determine whether observable skilled-trader behavior improves market-implied forecasts. |
| 4. Replicate | Learn skilled traders' decision-making policies and evaluate their performance in unseen markets. |
| 5. Formalize | Develop a dynamic game of heterogeneous traders and characterize its equilibrium under different information and transparency structures. |

## Stage 1: Identification of Persistent Trading Skill

We reconstruct wallet-level positions, executions, holding periods, realized profits, and trading returns using publicly available Polymarket transactions.

Trading skill is estimated using historical market performance, with chronological separation between estimation and evaluation samples. Empirical Bayes shrinkage is used to reduce estimation noise and prevent unstable skill classifications among wallets with limited trading histories.

The expanded methodology constructs point-in-time wallet skill scores using only information available at each observation date.

Skill persistence is evaluated through out-of-sample rank correlations, portfolio return comparisons, and permutation tests that preserve persistent betting styles and account for correlated market outcomes.

**Research question:** Does historical wallet performance predict future performance beyond what can be explained by luck, market exposure, and persistent betting preferences?

**Status:** Initial empirical analysis implemented. Dynamic skill estimation and additional data validation are proposed extensions.

## Stage 2: Anticipatory and Reactive Trading Skill

We distinguish between traders who successfully anticipate information before it becomes public and traders who respond effectively after information arrives.

The existing scheduled-event analysis will be extended to unexpected information shocks, particularly in sports prediction markets, where external play-by-play data provide an observable sequence of information arrivals.

Potential shocks include unexpected scoring runs, comeback attempts, and player injuries.

Wallet-level performance is evaluated before and after independently identified information shocks. Separate anticipatory and reactive skill measures are constructed and evaluated on held-out events.

**Research questions:**

- Are skilled anticipatory traders also skilled reactive traders?
- Does trading skill vary across market categories and information environments?
- Do skilled traders recognize and exploit unexpected information more effectively than other participants?

**Status:** Existing behavioral and scheduled-event analyses provide the foundation. Unexpected-event data collection and skill decomposition are proposed.

## Stage 3: Behavior-Adjusted Probability Forecasting

Prediction market prices provide estimates of event probabilities. However, prices may not immediately incorporate all the information contained in observable trading activity.

We construct forecasting models that augment market-implied probabilities with wallet-level skill, signed order flow, execution behavior, and external event information.

Models distinguish ordinary order flow from skill-weighted order flow and examine whether anticipatory and reactive specialists provide different predictive signals.

Forecasts are evaluated on chronologically held-out events using Brier scores, log loss, and calibration measures.

**Research questions:**

- Does skilled-trader activity contain incremental information beyond market prices and ordinary order flow?
- Can behavior-adjusted forecasts outperform raw and recalibrated market probabilities?
- Is observable trading skill particularly valuable following unexpected information shocks?

**Status:** Market calibration, signed trading data, and wallet skill estimation are implemented. Integrated forecasting models are proposed.

## Stage 4: Replication of Skilled Trading Policies

We investigate whether skilled traders' informational advantages can be independently reproduced using publicly observable market states.

Historical trading decisions are represented as state-action pairs. Imitation learning is used to estimate policies governing entry timing, trade direction, position sizing, and execution behavior.

Separate policies are trained using the historical decisions of anticipatory specialists, reactive specialists, and lower-skilled traders.

The learned policies are evaluated through historical market replay, with explicit assumptions regarding transaction costs, execution latency, available liquidity, and capital constraints.

Forecast-based strategies derived from Stage 3 are evaluated separately from policies that independently imitate historical trader behavior.

**Research questions:**

- Can observable market information explain skilled traders' historical decisions?
- Can learned policies reproduce skilled traders' out-of-sample profitability?
- Is reactive trading skill more readily replicable than anticipatory trading skill?

**Status:** Proposed extension.

## Stage 5: Dynamic Games and Equilibrium Characterization

We develop a dynamic Bayesian game involving heterogeneous informed traders, observing traders, and liquidity providers.

The game incorporates asymmetric information, public information shocks, finite contract horizons, trading costs, and varying levels of wallet transparency.

Participants strategically determine their trading and execution policies while accounting for the informational consequences of their actions and the responses of other market participants.

We initially characterize equilibrium in a tractable finite-period game, before extending the framework to richer computational environments.

Empirical estimates of trading skill, price impact, execution behavior, and adverse selection are used to inform model calibration and validation.

Comparative equilibrium analysis investigates how transparency, information acquisition costs, liquidity, and the prevalence of observing traders affect price discovery and informational profits.

**Research questions:**

- How do informed traders adapt when their behavior becomes observable and replicable?
- How does wallet transparency affect market efficiency and adverse selection?
- Can the exploitation of trading skill reduce the incentives to acquire information?
- Under what market structures can informational advantages persist in equilibrium?

**Status:** Proposed theoretical and computational extension.

## Relationship to Traditional Financial Markets

The project draws on the established literature on informed trading, asymmetric information, adverse selection, market microstructure, information acquisition, and price discovery in equity, bond, and debt markets.

Prediction markets provide a contrasting environment characterized by explicitly defined terminal payoffs, heterogeneous event-driven information arrival, and publicly observable pseudonymous trading histories.

Throughout the analysis, we examine which established market microstructure mechanisms remain applicable and which require modification to account for these structural differences.

Direct empirical transfer of learned trading policies to traditional financial markets is reserved for future research.

## Expected Contributions

1. A robust, time-varying framework for identifying persistent trading skill.
2. An empirical decomposition of anticipatory and reactive trading expertise.
3. A behavior-adjusted probability forecasting framework incorporating heterogeneous trader skill.
4. An assessment of the extent to which skilled trading policies can be learned and independently reproduced.
5. A dynamic game-theoretic framework connecting trader observability, strategic adaptation, and market efficiency.

## Repository Structure

The existing empirical pipeline is retained. The following modules represent proposed extensions.

```
src/
    s01–s30    Existing empirical pipeline and robustness analysis

    s31        Dynamic wallet skill estimation
    s32–s34    External events and skill decomposition
    s35–s37    Behavior-adjusted forecasting
    s38–s41    Imitation learning and historical replay
    s42–s45    Dynamic games and equilibrium analysis

data/
    raw/
    interim/
    processed/

output/
    skill/
    event_studies/
    forecasting/
    trading_policies/
    equilibrium/
```
## Methodological Principles

- All predictive features must be available at the time of the corresponding forecast or trading decision.
- Training, validation, and test samples must be separated chronologically and account for shared underlying events.
- Skill estimates must distinguish persistent performance from luck and betting-style effects.
- Trading simulations must incorporate realistic execution and capital constraints.
- Empirical findings, theoretical predictions, simulated results, and proposed extensions must be clearly distinguished.
- Computational equilibrium claims must be supported by appropriate optimality and belief-consistency checks.

## Current Progress

The existing project implements wallet-level data reconstruction, historical skill estimation, behavioral hypothesis testing, market calibration, event-time analysis, adverse-selection analysis, price-impact estimation, and multiple robustness diagnostics.

The expanded project builds on this foundation to investigate the informational value, replicability, and equilibrium consequences of trading skill.

Existing preregistered analyses and post hoc diagnostics are preserved separately from the proposed extensions.
