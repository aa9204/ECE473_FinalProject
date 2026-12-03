# Stage 3 Preflight: Sample Attrition, Trader Behavior, and Predictive Feasibility

**Status:** Exploratory Stage 3 preflight diagnostics (descriptive & coverage phase).
**Authoritative data:** `data/processed/corrected/phase1b.v1/{us,nonus,ge}/{executions,positions}.csv.gz`, `data/interim/markets*.csv`, and `output/phase1c/*_rolling_skill_point_in_time_v2.csv`.
**Generated tables:** `output/stage3_preflight/table_{stage1_eligibility_waterfall,stage1_chronology_exclusions,alternative_design_coverage,retained_excluded_wallet_comparison,wallet_specialization,sample_selection,economic_directional_relationship,behavior_feature_coverage}.csv`.
**Execution note:** Per the preflight protocol, this document completes the Stage 1 sample attrition investigation and all descriptive/coverage diagnostics, recommends an evaluation design, and specifies the proposed Section 5 preliminary predictive design for approval **before** running new persistence estimations or predictive models (`table_preliminary_predictive_comparison.csv` is pending approval).

---

## Part I. Stage 1 Sample Attrition Investigation (Priority A–G)

### A. Verification of Reported Counts

Using `src/s37_stage1_attrition.py` on corrected `phase1b.v1` positions and `src/s34_phase1e_estimator_robustness.py` rules (`MIN_HISTORY = 5`, `MIN_EVAL = 3`, fixed resolution split `50%` US / `40%` Non-US / `50%` GE), we confirm that the reported counts correspond to the **full estimator-specific `ROI_t` fixed-split analysis**:

- **US:** `472` of `24,553` reconstructed wallets (`1.92%`).
- **Non-US:** `236` of `53,136` reconstructed wallets (`0.44%`).
- **GE:** `15` of `5,847` reconstructed wallets (`0.26%`).

### B. Sequential Eligibility Waterfall (`table_stage1_eligibility_waterfall.csv`)

| Sample | Step 1: All Wallets | Step 2–3: Complete & `Cap > 0` | Step 4: In Train Split | Step 5: `>= 5` Train Mkts | Step 6: `Var > 0` (`ROI_t`) | Step 7: In Eval Split | Step 8: Strict PIT Chronology | Step 9–10: `>= 3` Eval Mkts (Final) | Final Share of Vol / Build Vol / Execs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **US** | 24,553 (100%) | 24,385 (99.3%) | 16,134 (65.7%) | 1,142 (4.65%) | 1,129 (4.60%) | 902 (3.67%) | 586 (2.39%) | **472 (1.92%)** | **35.4% / 36.6% / 42.6%** |
| **Non-US** | 53,136 (100%) | 52,950 (99.6%) | 30,021 (56.5%) | 740 (1.39%) | 711 (1.34%) | 484 (0.91%) | 312 (0.59%) | **236 (0.44%)** | **20.9% / 25.0% / 27.9%** |
| **GE** | 5,847 (100%) | 5,817 (99.5%) | 5,193 (88.8%) | 654 (11.19%) | 654 (11.19%) | 637 (10.89%) | 31 (0.53%) | **15 (0.26%)** | **1.76% / 2.42% / 0.96%** |

**Primary sources of attrition:**
1. **Discretionary minimum-history requirement (`>= 5` training markets):** Sequentially eliminates `14,992` US wallets, `29,281` Non-US wallets, and `4,539` GE wallets (`93%–97%` of all wallets trade `< 5` training markets; `67%–72%` in US/Non-US trade only `1` market total).
2. **Necessary PIT chronology safeguard (Step 8):** Eliminates `316` of `902` US wallets, `172` of `484` Non-US wallets, and **`606` of `637` GE wallets** (`95%` of historically eligible GE wallets!).
3. **Accounting completeness & zero-variance (`Steps 2, 3, 6`):** Negligible attrition (`< 1%` for accounting; `13` US, `29` Non-US, `0` GE for zero variance).

### C. Overlapping Market Lifetimes (`table_stage1_chronology_exclusions.csv`)

A fixed chronological resolution split is **structurally mismatched** for concurrently trading prediction markets:

| Sample | Eval Mkts Started Before Cutoff | Eval Positions Excluded by PIT (for Hist-Eligible) | Wallets with `>=3` Eval Mkts Excluded Solely by PIT | Prior Resolved Mkts at Decision (p50 / p90 / `>=3`%) | Prior Resolved Events at Decision (p50 / p90 / `>=3`%) |
|---|---:|---:|---:|---|---|
| **US** | 65 / 67 (97.0%) | 4,568 / 10,386 (44.0%) | 228 (`700 -> 472`) | 0.0 / 12.0 / 25.2% | 0.0 / 9.0 / 22.9% |
| **Non-US** | 76 / 118 (64.4%) | 4,689 / 7,766 (60.4%) | 172 (`408 -> 236`) | 0.0 / 7.0 / 16.1% | 0.0 / 5.0 / 14.4% |
| **GE** | 60 / 60 (100.0%) | 12,269 / 12,377 (99.1%) | 586 (`601 -> 15`) | 0.0 / 0.0 / 1.5% | 0.0 / 0.0 / 1.4% |

In **GE**, all 120 House-race markets trade concurrently and resolve around the same November election date (`100%` of evaluation markets started before the resolution cutoff). Consequently, `99.1%` of evaluation positions occur before any training outcome becomes available, reducing `601` otherwise-eligible wallets to `15`.

### D–E. Alternative Evaluation Designs & Pooled Feasibility (`table_alternative_design_coverage.csv`)

| Design (Coverage Only) | US Wallets (% / Vol Share / Obs) | Non-US Wallets (% / Vol Share / Obs) | GE Wallets (% / Vol Share / Obs) |
|---|---|---|---|
| **Baseline Fixed `ROI_t` (`5 / 3`)** | 472 (1.92% / 35.4% / 5,652) | 236 (0.44% / 20.9% / 2,882) | 15 (0.26% / 1.76% / 74) |
| **Fixed EB (`min_hist=3, min_eval=1`)** | 945 (3.85% / 43.5% / 7,455) | 767 (1.44% / 29.8% / 5,129) | 67 (1.15% / 4.18% / 180) |
| **Fixed Event-Hist (`min_ev=3, min_eval=1`)** | 829 (3.38% / 41.1% / 6,890) | 615 (1.16% / 27.0% / 4,454) | 61 (1.04% / 3.92% / 170) |
| **Rolling PIT (`min_hist=3, min_eval=3`)** | 1,315 (5.36% / 54.6% / 17,504) | 1,057 (1.99% / 40.4% / 12,345) | 175 (2.99% / 18.3% / 3,560) |
| **Pooled Rolling PIT (`min_hist=3, obs>=1`)** | **2,095 (8.53% / 61.7% / 18,635)** | **2,016 (3.79% / 46.3% / 13,676)** | **268 (4.58% / 23.6% / 3,688)** |

**Pooled subsequent market-return feasibility (`Future_ROI(i,m) = a + b * Historical_Skill(i,t) + controls + e`):**
- Expands coverage to **all 134 US markets (74 events)**, **136 Non-US markets (71 events)**, and **all 120 GE markets (85 events)** while strictly preserving point-in-time availability (`score_available_ts <= entry_ts`).
- **Statistical considerations:** Pooled regression is *not* equivalent to wallet-level rank persistence (wallets with many subsequent markets receive more weight unless inverse-weighted by `1/n_i`). It introduces **crossed wallet and event dependence** (requiring two-way cluster-robust SEs by `wallet` and `event_slug`, or event-level/wallet-level block inference) and remains sensitive to extreme `gross_roi` outliers.

### F. Representativeness (`table_retained_excluded_wallet_comparison.csv`)

- **US & Non-US:** Retained Stage 1 `ROI_t` wallets (`1.92%` US, `0.44%` Non-US) are vastly more active than excluded wallets (median volume `\$2,112` vs `\$28` in US; `\$6,033` vs `\$48` in Non-US; median `118.5` vs `2.0` executions in US; `271.0` vs `2.0` in Non-US) and represent a substantial share of economic activity (`35.4%` US, `20.9%` Non-US). However, `64.6%` of US volume and `79.1%` of Non-US volume remain excluded.
- **GE:** Retained Stage 1 wallets (`15` wallets, `1.76%` of volume) are **not representative** of GE trading (`98.2%` of volume is excluded).

### G. Recommended Evaluation Design (Before Running New Persistence Estimations)

For **Stage 3** (and any future non-preregistered skill evaluation):
1. **Do not** rely on fixed-split `min_eval >= 3` for concurrent-market regimes like GE, and **do not** relax PIT chronology.
2. **Use a Rolling PIT + Pooled Market-Time / Position Design** (with `min_hist = 3` resolved markets for identity-based features, alongside **behavior-only features** that require **zero** wallet history) with two-way clustering (`event_slug` and `wallet` or chronological market-time blocks). This preserves strict leakage safeguards while raising volume coverage to `61.7%` (US), `46.3%` (Non-US), and `23.6%` (GE) for scored wallets, and `100%` for behavior-only features.

![Wallet Coverage vs. Trading-Volume Coverage](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3_preflight/fig1_stage1_attrition_and_coverage.png)

---

## Part II. Stage 3 Preflight Descriptive Diagnostics

### 1. Trader Specialization (`table_wallet_specialization.csv`)

- **Metadata assessment:** `markets*.csv` has an empty `category` column, but reliable coarse `topic` (`politics` vs `economics` in US; `nonus_elections` vs `nonus_central_banks` in Non-US; uniform `general_election` with `state` in GE) and `event_slug` (`74` US, `99` Non-US, `85` GE).
- **Concentration by activity tier:**
  - Single-market wallets (`67.1%` US, `71.8%` Non-US, `50.5%` GE) trivially have HHI `= 1.0`.
  - Among **highly active wallets (`>= 10` markets)**:
    - **US (`1,112` wallets, `48.5%` of volume):** `45.2%` trade both `politics` and `economics`, yet mean topic HHI remains `0.912` (median `1.0`), while event HHI drops to `0.154` (median `12` events).
    - **Non-US (`1,019` wallets, `39.7%` of volume):** `71.1%` trade *both* elections and central banks (mean topic HHI `0.813`, median max topic share `0.784`, median event HHI `0.179`).
    - **GE (`714` wallets, `80.3%` of volume):** Diversify broadly across states (median state HHI `0.157`) and events (median event HHI `0.113`).
- **Within-primary vs. outside-primary performance:** Assigning each wallet's primary `topic` strictly from training volume, out-of-sample `ROI_t` persistence in **Non-US** is actually **higher outside** the primary topic (`rho = +0.325`, `n = 208`) than within it (`rho = +0.186`, `n = 309`); in **US**, `rho = -0.203` within primary (`n = 570`) vs `+0.166` outside (`n = 188`). Coarse topic heterogeneity does not explain away the US/Non-US divergence.

![Wallet Specialization by Activity Tier](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3_preflight/fig2_wallet_specialization.png)

### 2. Sample Selection & Eligibility (`table_sample_selection.csv`)

Comparing all 6 Stage 1/2 populations (`All`, `ROI_t hist`, `ROI_t eval`, `D_24h`, `A_clean_24h`, `R_24h`) plus `R_1h` and `Unscored`:
- **Stage 2 `D` (`min_n = 5`, 24h)** retains `510` US wallets (`27.9%` volume), `366` Non-US (`25.7%` volume), and `158` GE (`57.1%` volume).
- **Stage 2 `A_clean` (24h)** retains `172` US (`22.0%` vol), `163` Non-US (`22.8%` vol), and `17` GE (`15.0%` vol), heavily selecting ultra-frequent traders (median `669`–`1,872` executions/wallet).
- **Stage 2 `R` (24h)** is severely underpowered: `10` US (`1.66%` vol), `81` Non-US (`17.7%` vol), `0` GE.

### 3. Economic vs. Directional Performance (`table_economic_directional_relationship.csv`)

- **Divergence between directional prediction and economic return:**
  - In **US**, `A_clean_24h` strongly predicts `Future_D_24h` (`rho = +0.375`, `n = 134`) yet has `rho = -0.046` (`n = 123`) with `Future_gross_roi`.
  - Among wallets with **positive** `Future_D_24h > 0`, **`54.9%` in US** (`n = 255`, median ROI `-0.029`) and **`41.7%` in Non-US** (`n = 223`, median ROI `+0.013`) still earn **negative** `Future_gross_roi`.
- **Position-level correlates of `A_24h`:**
  - `A_24h` tracks `exec_markout_24h` tightly (`rho = 0.892–0.915`) and `gross_roi` moderately (`rho = 0.256` US, `0.286` Non-US, `0.455` GE).
  - `A_24h` correlates **positively with `entry_price`** (`rho = +0.115` to `+0.122`), and near-zero with `gross_capital` (`-0.027` to `+0.041`), observed `holding_hours` (`-0.029` to `+0.021`), and `closed_out_flag` (`-0.037` to `+0.023`).
- **Interpretation:** Directional scores (`D`, `A_clean`) are equal-weighted across markets and measure **24h price moves**, whereas `gross_roi` reflects **terminal resolution or exit payoffs**, **entry-price convexity** (high-probability entries cap upside ROI while retaining `-100%` downside), and **execution-vs-reference slippage**. Observed `holding_hours` only reflects closed-out trades and cannot establish actual holding periods for held-to-resolution positions.

![Economic vs. Directional Performance](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3_preflight/fig3_economic_vs_directional.png)

### 4 & 6. Observable Behavior Features & Pseudonymous Identity Coverage (`table_behavior_feature_coverage.csv`)

- **Unscored volume share (Section 6):** Wallets with **no** historical skill score (`ROI_t`, `D`, `A_clean`, or `R_24h`) represent **`95.4%` of US wallets (`57.4%` of volume, `55.9%` of build volume, `41.4%` of executions)**, **`98.6%` of Non-US wallets (`68.9%` of volume, `63.6%` of build volume, `54.1%` of executions)**, and **`88.8%` of GE wallets (`21.4%` of volume)**.
- **Causal behavioral feature availability on unscored wallets:**
  - **100% coverage:** `usdc`, `p0`, `exposure_before`, `prior_build_count`, `prior_red_or_rev`, `same_dir_streak`, `recent_usdc_24h`, `hours_to_scheduled_end`, `market_life_sched`.
  - **High coverage (`70%–93%`):** `rel_exec_size_vs_24h_mkt` (`88%–93%`), `volatility_24h` (`78%–86%`), `mkt_dir_imbalance_1h` (`70%–81%`), `time_since_prev_exec_sec` (`53%–70%` among unscored).
  - **Sparse coverage (`19%–38%`):** `prior_move_1h` (limited by 1h transaction-price matching).

![Causal Behavioral Feature Coverage](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3_preflight/fig4_behavior_feature_coverage.png)

---

## Part III. Proposed Preliminary Predictive Design (Section 5 — Pending Approval)

Per Section 9, we request approval of the following specification before running `table_preliminary_predictive_comparison.csv`:

1. **Common Market-Time Observation Unit:** Market-hour grid `(condition_id, t_grid)` sampled at non-overlapping **24h** intervals (for 24h & terminal targets) and **1h** intervals (for 1h targets) where at least one exposure-increasing execution occurred in `(t_grid - 1h, t_grid]`. Wallet-level features (historical scores, execution sizes, streaks, build counts) are aggregated to `(condition_id, t_grid)` via **USDC-weighted directional sums/averages** (signed by `dir0`) so repeated executions do not duplicate the same market target.
2. **Targets (consistent outcome-0 orientation):**
   - `y_1h = p(m, t_grid + 1h) - p(m, t_grid)` (transaction-price proxy, 15m tolerance, no outcome substitution).
   - `y_24h = p(m, t_grid + 24h) - p(m, t_grid)` (2h tolerance, strictly `< resolution_ts`).
   - `y_outcome = outcome0 in {0, 1}` (evaluated on one non-overlapping snapshot per market or weighted `1 / n_snapshots_m` with `event_slug`-clustered SEs).
3. **Models & Benchmarks:**
   - **Benchmarks:** `y_hat = 0` (no-price-change) for `y_1h / y_24h`; `p_hat = p(m, t_grid)` for `y_outcome`.
   - **M0 (Market):** `p(m, t_grid)`, `recent_usdc_24h`, `volatility_24h`, `hours_to_scheduled_end`, `market_life_sched`.
   - **M1 (Identity):** M0 + USDC-weighted directional rolling PIT `eb_skill` (and `ROI_t` / `D_24h` where available).
   - **M2 (Behavior):** M0 + `mkt_signed_build_vol_1h`, `mkt_dir_imbalance_1h`, `rel_exec_size_vs_24h_mkt`, `avg_same_dir_streak`, `share_prior_build`.
   - **M3 (Combined):** M0 + Identity + Behavior.
   - Simple OLS (for `y_1h`, `y_24h`: MAE, OOS $R^2$, Spearman $\rho$) and Logistic Regression (for `y_outcome`: Brier score, log loss), fit strictly on training-split markets (`<= cutoff_ts`) and evaluated on held-out evaluation-split markets (`> cutoff_ts`) with `event_slug`-block bootstrap CIs.
   - **Identical vs. broader coverage:** Compare M0–M3 on identical observations where M1 is defined, and separately report M0 vs. M2 on the full behavior-eligible universe (including unscored wallets).
4. **Leakage & Compute:** All features use timestamps `<= t_grid`; `end_ts` (never `resolution_ts`) is used for time-remaining; runtime is expected to be `< 30` seconds.

---

## Part IV. Final Assessment (Section 8)

1. **Are eligibility requirements excluding most economically important activity?** Partly: in **US (`35.4%` vol)** and **Non-US (`20.9%` vol)**, the `0.4%–1.9%` retained wallets still capture substantial volume, but **65%–79% of volume is excluded** (and **98.2% in GE**).
2. **Evidence of specialization?** Yes at the **event** level (`>=10`-market wallets trade `12–19` events with event HHI `0.11–0.18`), and moderate at the **topic** level in US (`mean topic HHI = 0.912`), whereas active Non-US wallets diversify across elections and central banks (`71.1%` trade both).
3. **Is market heterogeneity diluting skill estimates?** Coarse 2-topic heterogeneity does **not** explain the US/Non-US gap: Non-US `ROI_t` persists *more* strongly outside a wallet's primary topic (`+0.325`) than within it (`+0.186`).
4. **What explains economic vs. directional divergence?** Equal-weighted 24h price moves (`D`, `A_clean`) ignore **capital weighting**, **entry-price convexity**, **execution slippage (`p0` vs `p(m, t-)`)**, and **post-24h holding/resolution risk**—explaining why `42%–55%` of directionally accurate wallets still lose gross ROI.
5. **Which behavioral features are reliable and available?** Execution size (`usdc`), entry price (`p0`), causal `exposure_before`, `prior_build_count`, `same_dir_streak`, `recent_usdc_24h`, `hours_to_scheduled_end` (`100%` coverage), plus `rel_exec_size_vs_24h_mkt`, `volatility_24h`, and `mkt_dir_imbalance_1h` (`70%–93%` coverage).
6. **Does historical wallet identity add predictive info beyond prices?** *Pending Section 5 approval* (Stage 1–2 shows weak/regime-dependent persistence in US/GE and positive gross-ROI persistence in fixed Non-US).
7. **Does observable behavior add predictive info beyond prices?** *Pending Section 5 approval.*
8. **Is combining identity and behavior worthwhile?** *Pending Section 5 approval.*
9. **What cannot be answered with available data?** Order-book midpoint execution/slippage, fees/rewards/external transfers, true order splitting (`order_id` unavailable), actual holding periods for held-to-resolution positions, and whether sparse wallets are sybil accounts of a single trader.
10. **Simplest defensible Stage 3 implementation?** A **pooled market-time (`condition_id, t_grid`)** forecasting framework comparing M0 (market state), M1 (rolling PIT skill), M2 (causal behavioral flow), and M3 (combined) on non-overlapping chronological windows with `event_slug`-clustered evaluation.
