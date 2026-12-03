# Stage 3 Preflight: Sample Attrition, Trader Behavior, and Predictive Feasibility

**Status:** Exploratory Stage 3 preflight diagnostics (descriptive & coverage phase).
**Authoritative data:** `data/processed/corrected/phase1b.v1/{us,nonus,ge}/{executions,positions}.csv.gz`, `data/interim/markets*.csv`, and `output/phase1c/*_rolling_skill_point_in_time_v2.csv`.
**Generated tables:** `output/stage3_preflight/table_{stage1_eligibility_waterfall,stage1_chronology_exclusions,alternative_design_coverage,retained_excluded_wallet_comparison,wallet_specialization,sample_selection,economic_directional_relationship,behavior_feature_coverage}.csv`.
**Execution note:** Per the preflight protocol, this document covers the Stage 1 sample attrition investigation, all descriptive/coverage diagnostics, and the approved Section 5 preliminary predictive comparison (`src/s40_preliminary_predictive.py`, `table_preliminary_predictive_comparison.csv`). All analyses remain exploratory.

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
- **Historically observable behavioral feature availability on unscored wallets:**
  - **100% coverage:** `usdc`, `p0`, `exposure_before`, `prior_build_count`, `prior_red_or_rev`, `same_dir_streak`, `recent_usdc_24h`, `hours_to_scheduled_end`, `market_life_sched`.
  - **High coverage (`70%–93%`):** `rel_exec_size_vs_24h_mkt` (`88%–93%`), `volatility_24h` (`78%–86%`), `mkt_dir_imbalance_1h` (`70%–81%`), `time_since_prev_exec_sec` (`53%–70%` among unscored).
  - **Sparse coverage (`19%–38%`):** `prior_move_1h` (limited by 1h transaction-price matching).

![Historically Observable Behavioral Feature Coverage](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3_preflight/fig4_behavior_feature_coverage.png)

---

## Part III. Preliminary Predictive Comparison (Section 5 — Completed)

**Runner:** `src/s40_preliminary_predictive.py`
**Tables:** `output/stage3_preflight/table_preliminary_predictive_comparison.csv` and `table_preliminary_predictive_coefficients.csv`

### 1. Design, Coverage, and Leakage Safeguards

- **Observation unit & non-overlapping grid:** Hourly market-time grid `(condition_id, t_grid)` where at least one exposure-increasing execution occurred in `(t_grid - 1h, t_grid]`, filtered to non-overlapping `1h` intervals for `y_1h` and `24h` intervals for `y_24h` and `outcome0`.
- **Rolling PIT skill & coverage distinction:** Rolling `eb_skill` (`min_hist = 3`) is matched via backward `merge_asof` on `score_available_ts <= timestamp` (noting that in `src/s31_dynamic_skill.py`, `outcome_available_ts < timestamp` is already enforced). Eligible wallets account for `67.2%` (US), `55.3%` (Non-US), and `41.7%` (GE) of exposure-increasing volume, whereas **decisions where historical scores were actually available point-in-time** account for **`50.1%` (US), `21.7%` (Non-US), and `17.5%` (GE)**.
- **Maker/taker & target-boundary safeguards:** Signed market flow (`mkt_signed_build_vol_1h`, `mkt_dir_imbalance_1h`) is computed on taker-preferred deduplicated `(condition_id, tx_hash)` rows so maker and taker sides do not cancel or duplicate. Training rows require `t_grid + h <= cutoff_ts`, and evaluation rows require `t_grid > cutoff_ts` and `t_grid + h < resolution_ts`. Scaling and median imputation are fit on training data only.

### 2. Out-of-Sample Model Performance (`table_preliminary_predictive_comparison.csv`)

#### A. Matched Sample (`M0–M3` on identical scored observations)

| Sample | Target (`n_tr` / `n_ev`, `mkts`/`evts`) | Benchmark | `M0_Market` | `M1_Identity` | `M2_Behavior` | `M3_Combined` | Paired `M0-M1` / `M0-M2` / `M2-M3` (95% Event-Block CI) |
|---|---|---:|---:|---:|---:|---:|---|
| **US** | `y_1h` (`1,626` / `1,348`, `63`/`40`) | MAE `0.02220` | `0.02367` (`rho=-.012`) | `0.02362` (`rho=-.010`) | `0.02423` (`rho=+.053`) | `0.02425` (`rho=+.053`) | `+5.3e-5 [+.15e-4, +.10e-3]` / `-5.6e-4 [-8.5e-4, -3.1e-4]` / `-2.3e-5 [-4.2e-5, -0.9e-5]` |
| **US** | `y_24h` (`942` / `457`, `62`/`39`) | MAE `0.04265` | `0.04386` (`R2=+.004`) | `0.04365` (`R2=+.003`) | `0.04376` (`R2=+.007`) | `0.04371` (`R2=+.004`) | `+2.1e-4 [-3.2e-4, +7.3e-4]` / `+9.9e-5 [-3.3e-4, +5.3e-4]` / `+5.8e-5 [-4.6e-4, +5.8e-4]` |
| **US** | `outcome0` (`6,626` / `3,662`, `64`/`40`) | Brier `0.14390` | `0.13859` (`BSS=+.037`) | `0.13852` (`BSS=+.037`) | `0.13886` (`BSS=+.035`) | `0.13880` (`BSS=+.035`) | `+7.3e-5 [-8.9e-5, +2.1e-4]` / `-2.7e-4 [-1.0e-3, +3.3e-4]` / `+5.2e-5 [-3.2e-5, +1.2e-4]` |
| **Non-US** | `y_1h` (`1,418` / `2,437`, `108`/`59`) | MAE `0.01970` | `0.02101` (`rho=-.031`) | `0.02117` (`rho=+.007`) | `0.02149` (`rho=+.002`) | `0.02179` (`rho=+.027`) | `-1.6e-4 [-4.2e-4, +7.9e-5]` / `-4.8e-4 [-7.3e-4, -2.4e-4]` / `-2.9e-4 [-5.5e-4, -7.5e-5]` |
| **Non-US** | `y_24h` (`698` / `1,150`, `102`/`56`) | MAE `0.03235` | `0.03455` (`R2=+.011`) | `0.03538` (`R2=+.009`) | `0.03505` (`R2=+.006`) | `0.03685` (`R2=+.002`) | `-8.3e-4 [-1.1e-3, -4.4e-4]` / `-5.0e-4 [-8.7e-4, -6.4e-5]` / `-1.8e-3 [-2.2e-3, -1.3e-3]` |
| **Non-US** | `outcome0` (`4,767` / `7,857`, `113`/`60`) | Brier `0.07268` | `0.07178` (`BSS=+.013`) | `0.07259` (`BSS=+.001`) | `0.07266` (`BSS=+.000`) | `0.07404` (`BSS=-.019`) | `-8.1e-4 [-2.2e-3, +7.1e-4]` / `-8.9e-4 [-2.0e-3, +4.6e-4]` / `-1.4e-3 [-3.1e-3, +4.6e-4]` |
| **GE** | `y_1h` (`675` / `23`, `12`/`10`) | MAE `0.01710` | `0.01870` (`R2=-.066`) | `0.01878` (`R2=-.052`) | `0.02262` (`R2=-.548`) | `0.02244` (`R2=-.576`) | `-8.4e-5 [-9.1e-4, +4.3e-4]` / `-3.9e-3 [-1.5e-2, +3.1e-3]` / `+1.8e-4 [-1.0e-3, +1.4e-3]` |
| **GE** | `outcome0` (`3,686` / `104`, `33`/`20`) | Brier `0.00168` | `0.02014` (`BSS=-11.0`) | `0.02307` (`BSS=-12.7`) | `0.02179` (`BSS=-12.0`) | `0.02401` (`BSS=-13.3`) | `-2.9e-3 [-3.9e-3, -2.1e-3]` / `-1.6e-3 [-2.8e-3, -7.4e-4]` / `-2.2e-3 [-3.2e-3, -1.3e-3]` |

*(Note: GE `y_24h` has only `n_eval = 12` observations strictly after `cutoff_ts` and is flagged `INSUFFICIENT_DATA`.)*

#### B. Broad Coverage (`M0` vs. `M2` including unscored wallets)

- **US:** `y_1h` (`n_eval = 1,462`): `M2` achieves `Spearman rho = +0.037` vs `M0 = -0.043`, but higher MAE (`0.02223` vs `0.02203`, diff `-1.9e-4`, CI `[-3.3e-4, -7.2e-5]`). `y_24h` (`n_eval = 509`): `M2` `R2 = +0.0087` vs `M0 = +0.0057` (MAE diff `-1.5e-4`, CI `[-5.4e-4, +1.6e-4]`). `outcome0` (`n_eval = 3,995`): `M0` `BSS = +0.050` vs `M2` `BSS = +0.047` (diff `-3.8e-4`, CI `[-1.0e-3, +3.1e-4]`).
- **Non-US:** `y_1h` (`n_eval = 2,959`): `M2` MAE `0.01857` vs `M0 = 0.01815` (diff `-4.2e-4`, CI `[-6.8e-4, -1.9e-4]`). `y_24h` (`n_eval = 1,501`): `M2` `R2 = -0.0023` vs `M0 = -0.0039` (`rho = +0.009` vs `-0.091`). `outcome0` (`n_eval = 9,920`): `M0` `BSS = +0.034` vs `M2` `BSS = +0.033`.
- **Market-balanced metrics:** Across US and Non-US, market-balanced MAE (`0.025–0.057`) is slightly higher than observation-weighted MAE (`0.017–0.044`), and `outcome0` market-balanced Brier (`0.081–0.130`) confirms that `M1–M3` do not improve upon `M0` after balancing across markets.

### 3. Coefficient Summary & Limitations (`table_preliminary_predictive_coefficients.csv`)

- **Standardized `M3` coefficients:** For `y_1h`, `mkt_signed_build_vol_1h` is consistently positive across all three regimes (`+0.0061` US, `+0.0051` Non-US, `+0.0067` GE) while `mkt_dir_imbalance_1h` is negative (`-0.0040` US, `-0.0024` Non-US, `-0.0074` GE). For `outcome0`, `p_cur` dominates (`+1.64` US, `+2.07` Non-US, `+1.12` GE), while `eb_skill_dir_wt` is small/inconsistent (`+0.011` US, `-0.129` Non-US, `-0.098` GE).
- **Limitations:** Transaction-price proxies introduce noise and missingness; linear OLS predicts non-zero moves on zero-change intervals (hurting MAE relative to `y_hat = 0`); GE's simultaneous election-night resolution leaves almost no post-cutoff trading window; and `end_ts` is a metadata proxy for scheduled resolution.

![Preliminary Predictive Comparison](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3_preflight/fig5_preliminary_predictive.png)

### 4. Answers to Section 5 Evaluation Questions (1–7)

1. **Does historical wallet performance add information beyond observable market conditions?** No consistent improvement: `M1` yields a tiny MAE reduction only in US `y_1h` (`+5.3e-5`), is null on US `y_24h` and `outcome0`, and is neutral-to-negative in Non-US and GE.
2. **Does execution behavior add information beyond observable market conditions?** Weakly on rank ordering (`y_1h` Spearman `rho` improves from `-0.012` to `+0.053` in US, and `y_24h` `R^2` from `+0.0042` to `+0.0075`), but it does **not** reduce MAE or Brier score over `M0` or the `0` / `p_cur` benchmarks.
3. **Does execution behavior remain informative when historical wallet scores are unavailable?** In broad coverage (`B_broad`), `M2` preserves the modest positive rank correlation in US `y_1h` (`rho = +0.037` vs `M0 = -0.043`) and `y_24h` `R^2` (`+0.0087` vs `+0.0057`), though still without beating `M0` on MAE or Brier.
4. **Does combining identity and behavior improve predictive performance?** No: `M3` never outperforms the best of `M0`/`M1`/`M2` across any sample or target (`M2 - M3` CIs are zero or negative).
5. **Which behavioral features appear most economically relevant?** `mkt_signed_build_vol_1h` (positive `1h` directional continuation) and `mkt_dir_imbalance_1h` (short-horizon mean reversion), plus `p_cur` and `volatility_24h` in `M0`.
6. **Are any improvements statistically and economically meaningful?** No—effect sizes are tiny (`< 0.001` MAE, `< 0.01` OOS $R^2$, `0%` Brier gain over `M0`), and linear models underperform the `y_hat = 0` benchmark on `1h`/`24h` MAE.
7. **Which findings are sufficiently credible to motivate Stage 3?** Market prices already incorporate most terminal-outcome information (`p_cur` dominates `outcome0`), and short-horizon signed build volume (`mkt_signed_build_vol_1h`) carries a small, directionally consistent `1h` rank signal (`rho ~ +0.04–0.05` in US) that does not depend on wallet identity.

---

## Part IV. Final Assessment (Section 8)

1. **Are eligibility requirements excluding most economically important activity?** Partly: in **US (`35.4%` vol)** and **Non-US (`20.9%` vol)**, the `0.4%–1.9%` retained wallets still capture substantial volume, but **65%–79% of volume is excluded** (and **98.2% in GE**).
2. **Evidence of specialization?** Yes at the **event** level (`>=10`-market wallets trade `12–19` events with event HHI `0.11–0.18`), and moderate at the **topic** level in US (`mean topic HHI = 0.912`), whereas active Non-US wallets diversify across elections and central banks (`71.1%` trade both).
3. **Is market heterogeneity diluting skill estimates?** Coarse 2-topic heterogeneity does **not** explain the US/Non-US gap: Non-US `ROI_t` persists *more* strongly outside a wallet's primary topic (`+0.325`) than within it (`+0.186`).
4. **What explains economic vs. directional divergence?** Equal-weighted 24h price moves (`D`, `A_clean`) ignore **capital weighting**, **entry-price convexity**, **execution slippage (`p0` vs `p(m, t-)`)**, and **post-24h holding/resolution risk**—explaining why `42%–55%` of directionally accurate wallets still lose gross ROI.
5. **Which behavioral features are reliable and available?** Execution size (`usdc`), entry price (`p0`), point-in-time `exposure_before`, `prior_build_count`, `same_dir_streak`, `recent_usdc_24h`, `hours_to_scheduled_end` (`100%` coverage), plus `rel_exec_size_vs_24h_mkt`, `volatility_24h`, and `mkt_dir_imbalance_1h` (`70%–93%` coverage).
6. **Does historical wallet identity add predictive info beyond prices?** Not in this pooled market-time comparison (`M1` does not meaningfully improve over `M0` on `1h`, `24h`, or `outcome0`).
7. **Does observable behavior add predictive info beyond prices?** Only weakly in short-horizon rank correlation (`US y_1h rho = +0.053` matched / `+0.037` broad), with no MAE or Brier improvement over `M0` or benchmarks.
8. **Is combining identity and behavior worthwhile?** No—`M3` adds variance without out-of-sample gain over `M0` or `M2`.
9. **What cannot be answered with available data?** Order-book midpoint execution/slippage, fees/rewards/external transfers, true order splitting (`order_id` unavailable), actual holding periods for held-to-resolution positions, and whether sparse wallets are sybil accounts of a single trader.
10. **Simplest defensible Stage 3 implementation?** Keep Stage 3 focused on **short-horizon (`1h`) market-time order-flow predictability** (`mkt_signed_build_vol_1h`, `mkt_dir_imbalance_1h`, and market-state controls `M0` vs `M2`) using **rolling/expanding chronological windows** (and event-block inference), rather than relying on `M1` wallet-identity scores or `outcome0` terminal-outcome regressions where `p_cur` already dominates.
