# Stage 3 Validation: Statistical Validity, Confounding, and Economic Relevance

**Status:** Exploratory Stage 3 validation (no Stage 4 strategy backtesting or preregistration changes).  
**Scripts:** `src/s43_stage3a_validation.py`, `src/s44_stage3b_validation.py`, `src/s45_stage3_validation_plots.py`  
**Validation tables:** `output/stage3/table_stage3a_{coefficient_inference,oos_stability,confounding_controls}.csv`, `output/stage3/table_stage3b_{predictive_performance,incremental_inference,temporal_stability,signal_quantiles}.csv`  
**Preliminary outputs preserved:** `output/stage3/table_stage3a_behavioral_characterization.csv`, `table_stage3b_predictability.csv`, `table_stage3b_selected_features.csv`, `fig_stage3_results.png`

---

## 1. Stage 3A — Behavioral Characterization Validation

### A. Specification, Standardization, and Inference (`table_stage3a_coefficient_inference.csv`)

- **Dependent variable ($Y$):** Each of the 11 point-in-time observable execution behaviors (`market_life_sched`, `log_hours_to_sched_end`, `abs_exposure_before`, `prior_build_count`, `log_build_speed`, `prior_red_or_rev`, `exec_frag_1h`, `log_time_since_prev_exec`, `log_rel_exec_size`, `log_usdc`, `same_dir_streak`) measured on exposure-increasing executions strictly prior to `resolution_ts`.
- **Independent variable ($X$):** Rolling point-in-time historical directional skill t-statistic `pit_D_24h` (`min_hist = 3` resolved markets strictly prior to execution timestamp `t`, using `avail_ts = max(t + 86400, p_fwd_24h_actual_ts) < t_exec`). `pit_ROI_t` (`outcome_available_ts < t_exec`) is included as an economic benchmark.
- **Baseline controls:** `p0`, `volatility_24h`, `log_recent_usdc_24h`, `market_life_sched`, `log_prior_execs` (excluding `Y` when `Y == market_life_sched`).
- **Standardization:** $Y$, $X$, and all continuous controls are standardized to mean $0$ and sample SD $1$ (`ddof=1`) within each estimation subsample.
- **Inference:** Cameron-Gelbach-Miller (2011) two-way cluster-robust SEs (`wallet_l`, `event_slug`) with one-way variance floor; two-sided normal p-values `p_raw = erfc(|t| / sqrt(2))`; 95% CIs `beta_std ± 1.96 * se_twoway`; Holm-Bonferroni adjustment `p_holm` across the 11 behavioral tests within each `(sample, split, score_type)` family.

**Training-split `D_24h_primary` results:**
- **US** (`n_obs = 53,792` [49,433 for `log_build_speed`], `760` wallets, `67` markets, `34` events): Only `abs_exposure_before` (`beta = +0.193`, SE `0.047`, 95% CI `[+0.102, +0.284]`, `p_raw = 3.4e-5`, **`p_holm = 0.00037`**) survives Holm correction. `log_rel_exec_size` (`+0.035`, `p_raw = 0.013`, `p_holm = 0.129`), `log_usdc` (`+0.070`, `p_raw = 0.030`, `p_holm = 0.268`), and `log_build_speed` (`+0.084`, `p_raw = 0.044`, `p_holm = 0.352`) do not survive Holm adjustment.
- **Non-US** (`n_obs = 125,467`, `675` wallets, `79` markets, `39` events): **No** behavior survives Holm correction (`log_usdc`: `+0.168`, 95% CI `[+0.015, +0.322]`, `p_raw = 0.031`, `p_holm = 0.336`; `prior_red_or_rev`: `-0.187`, 95% CI `[-0.356, -0.018]`, `p_raw = 0.031`, `p_holm = 0.336`).
- **GE** (`n_obs = 25,301`, `362` wallets, `60` markets, `47` events): `prior_red_or_rev` (`-0.147`, `p_holm = 2.5e-5`), `log_time_since_prev_exec` (`-0.074`, `p_holm = 0.019`), and `exec_frag_1h` (`+0.066`, `p_holm = 0.030`) survive Holm correction.

### B. Out-of-Sample Stability (`table_stage3a_oos_stability.csv`)

Using frozen feature definitions and training selection rules (`|t_twoway| >= 2.0`):
- **US:** `abs_exposure_before` remains positive and significant in evaluation (`+0.193` train vs `+0.0045` eval, `p_holm_eval = 2.4e-5`), though attenuated by ~98% in standardized magnitude. `log_build_speed` (`+0.084` vs `+0.107`, `p_raw = 0.010`, `p_holm = 0.092`) and `log_rel_exec_size` (`+0.035` vs `+0.0014`, `p_raw = 0.021`) are sign-consistent; `log_usdc` becomes null (`+0.0007`, `p_raw = 0.593`).
- **Non-US:** `log_usdc` **flips sign** (`+0.168` train vs `-0.030` eval, `p_raw = 0.402`). `prior_red_or_rev` remains negative (`-0.187` vs `-0.119`, `p_raw = 0.012`, `p_holm = 0.122`).
- **GE:** `prior_red_or_rev` (`-0.147` vs `-0.006`, `p_holm = 2.5e-8`), `exec_frag_1h` (`+0.066` vs `+0.0035`, `p_holm = 2.6e-12`), and `log_hours_to_sched_end` (`-0.069` vs `-0.0067`, `p_holm = 0.0007`) remain sign-consistent and significant, though attenuated to tiny magnitudes (`|beta| < 0.007`).

### C. Confounding Controls & Wallet-Activity Horse Race (`table_stage3a_confounding_controls.csv`)

On matched full-sample observations across four nested specifications (`Spec0_baseline` → `Spec1_plus_activity` [adding `log_prior_usdc`, `log_prior_markets`, `log_prior_mkt_execs`, `log_prior_mkt_usdc`] → `Spec2_plus_mkt_liquidity` [adding `p0_extremity`, `log_recent_execs_24h`, `log_hours_to_sched_end`] → `Spec3_plus_event_fe` [adding `neg_risk_flag`, `log_lifetime_days`, and exact within-`event_slug` fixed effects]):
- **US:** `abs_exposure_before` collapses from `beta = +0.00375` (`t = 5.65`, `p = 1.6e-8`) in `Spec0` to **`+0.00007` (`t = 0.14`, `p = 0.885`)** in `Spec3`; `log_build_speed` collapses from `+0.099` (`t = 2.87`) to **`+0.017` (`t = 0.80`, `p = 0.422`)**; `log_rel_exec_size` collapses to `-0.0007` (`p = 0.418`); `log_usdc` and `same_dir_streak` turn slightly negative (`-0.0019`, `-0.0024`).
- **Non-US:** Only `prior_red_or_rev` (`beta = -0.115`, `t = -3.04`, `p_raw = 0.0023`, `p_holm = 0.026`) survives `Spec3`. All other highlighted behaviors (`abs_exposure_before`: `p = 0.070`, `log_build_speed`: `p = 0.550`, `log_usdc`: `p = 0.091`, `same_dir_streak`: `p = 0.118`) are not statistically significant.
- **Activity horse race (`Spec3`):** Including both `pit_D_24h` and `log_prior_usdc`, **wallet prior USDC volume** dominates every accumulation behavior across all three cohorts (`beta = +0.10 to +0.45`, `t = 2.11 to 10.13`, `p <= 0.035`, mostly `p < 1e-5`, and `-0.43 to -0.69` on `prior_red_or_rev`). Thus, the preliminary accumulation signatures primarily reflect **larger, more active wallets** rather than directional skill `D_24h`.

---

## 2. Stage 3B — Behavioral Predictability Validation

> **Leakage & inspection acknowledgment:** Preliminary Stage 3B results (`output/stage3/table_stage3b_predictability.csv`) were already inspected prior to this validation. Subsequent diagnostics on the same evaluation observations are therefore **not** independent confirmation. All models use non-overlapping hourly (`1h`) or 24h (`24h`) grids, taker-preferred deduplicated flow, strict `t_grid + h <= cutoff` (train) / `t_grid > cutoff` and `t_grid + h < resolution_ts` (eval), and training-only imputation/scaling.

### A. Predictive Performance (`table_stage3b_predictive_performance.csv`)

In broad coverage (`B_broad_all`, identical observations per comparison):
- **US `y_1h` (`n_eval = 1,462`, `63` mkts, `40` events, `9.3%` zero-change):**
  - `Benchmark (y_hat=0)`: MAE `0.02103`, RMSE `0.06678`, $R^2 = 0.0000$.
  - `M0`: `rho = -0.0428` (95% CI `[-0.1007, +0.0085]`), MAE `0.02203`, $R^2 = +0.0007$, non-zero directional accuracy `47.4%`.
  - `M2_flow`: `rho = +0.0370` (95% CI `[-0.0354, +0.0927]`), MAE `0.02218`, $R^2 = -0.0003$, non-zero dir. acc. `50.8%`.
  - `M2_skill_beh`: `rho = -0.0481` (95% CI `[-0.1038, +0.0128]`), MAE `0.02224`, $R^2 = -0.0039$, non-zero dir. acc. `48.6%`.
  - `M2_all_beh`: `rho = -0.0016` (95% CI `[-0.0538, +0.0441]`), MAE `0.02230`, $R^2 = -0.0035$, non-zero dir. acc. `49.1%`.
- **Non-US `y_1h` (`n_eval = 2,959`, `109` mkts, `59` events, `11.9%` zero-change):**
  - `Benchmark`: MAE `0.01714`, RMSE `0.04957`. `M0`: `rho = -0.0072` (`[-0.0404, +0.0276]`), MAE `0.01763`, $R^2 = +0.0017$. `M2_flow`: `rho = +0.0272` (`[-0.0145, +0.0750]`), MAE `0.01773`, $R^2 = +0.0037$, non-zero dir. acc. `49.9%`. `M2_all_beh`: `rho = +0.0247`, MAE `0.01780`.
- **24h horizon (`y_24h`):** `US` (`n_eval = 509`): `M2_all_beh` `rho = +0.0230` (`[-0.0537, +0.1134]`), `R^2 = +0.0080`, MAE `0.04387` vs Benchmark `0.04200`. `Non-US` (`n_eval = 1,501`): `M2_flow` `rho = +0.0059` (`[-0.0323, +0.0495]`), `R^2 = -0.0032`. `GE y_1h` (`n_eval = 25`): severely underpowered, all CIs span `[-0.39, +0.69]`.

### B. Paired Event-Block Bootstrap Inference (`table_stage3b_incremental_inference.csv`, 1,000 draws)

- **`M2_flow minus M0`:** Aggregate order flow significantly improves `Spearman rho` over `M0` in **US `y_1h`** (`delta_rho = +0.0798`, 95% CI `[+0.0361, +0.1136]` broad; `+0.0634`, `[+0.0192, +0.0962]` matched), **Non-US `y_1h`** (`+0.0343`, `[+0.0030, +0.0692]` broad), and **Non-US `y_24h`** (`+0.0969`, `[+0.0478, +0.1425]` broad). However, `M2_flow`'s **absolute** `rho` CI includes zero in every cohort, and `M2_flow` **worsens MAE** relative to `M0` (`delta_mae = +0.00015`, `[+0.00003, +0.00029]` in US `1h`; `+0.00011`, `[+0.00005, +0.00017]` in Non-US `1h`).
- **`M2_skill_beh minus M0`:** Null in US `1h` (`-0.0053`, `[-0.0583, +0.0551]`) and Non-US `1h` (`+0.0068`, `[-0.0086, +0.0245]`).
- **`M2_all_beh minus M2_flow`:** **Zero incremental value** beyond aggregate order flow: US `1h` `delta_rho = -0.0386` (`[-0.0749, +0.0074]`), Non-US `1h` `-0.0025` (`[-0.0099, +0.0040]`), US `24h` `+0.0348` (`[-0.0161, +0.1016]`), Non-US `24h` `+0.0131` (`[-0.0162, +0.0456]`).

### C. Chronological Robustness (`table_stage3b_temporal_stability.csv`)

Across 4 expanding chronological windows (`W1–W4`, `t_grid + h <= t_start` strictly enforced):
- **US `y_1h`:** `M2_flow` outperforms `M0` on `rho` in all 4 windows (`delta_rho = +0.007, +0.076, +0.062, +0.074`; `max_event_share = 12.4%–28.8%`), though `M2_flow` `rho` remains small (`+0.019` to `+0.068`).
- **Non-US `y_1h`:** `M2_flow` `rho` is negative in `W1` (`-0.024`) and `W2` (`-0.028`), `+0.018` in `W3`, and `+0.093` in `W4`—showing temporal concentration in the final window.

---

## 3. Economic Relevance (`table_stage3b_signal_quantiles.csv`)

Reporting forward price changes in **cents per share / percentage points** (`y * 100`, **not** executable strategy returns):
- **US `y_1h` (`M2_flow`, `B_broad_all`):** `Q1` mean realized move is `-0.45 cents` (`median 0.00`), `Q5` is `+0.50 cents` (`median 0.00`), yielding a `Q5 - Q1` spread of **`+0.95 cents` (95% CI `[-0.04, +2.60]` cents, includes zero)** and `48.1%` favorable direction in `Q5`.
- **Non-US `y_1h` (`M2_flow`, `B_broad_all`):** `Q1` is `-0.22 cents`, `Q5` is `+0.67 cents`, `Q5 - Q1` spread is **`+0.89 cents` (95% CI `[+0.22, +1.71]` cents)**, vs `M0` spread `+0.75 cents` (`[+0.27, +1.45]`)—an incremental gain of only `0.14 cents/share`, with `0.00 cents` median move.
- **US `y_24h` (`M2_skill_beh`):** `Q5 - Q1` spread is `+2.27 cents` (`[+0.46, +4.15]`, `n=204`), but `M2_all_beh` (`+2.09`) does not beat `M2_flow` (`+2.05`) on MAE or paired `rho`.

![Stage 3 Validation Results with 95% CIs](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3/fig_stage3_validation.png)

![Stage 3 Validation Diagnostics: Confounding & Signal Quintiles](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3/fig_stage3_validation_diagnostics.png)

---

## 4. Final Interpretation & Stage 4 Recommendation

1. **Which behaviors are consistently and significantly associated with `D_24h`?** Only `abs_exposure_before` in US (`p_holm = 0.00037`) and `prior_red_or_rev`, `log_time_since_prev_exec`, `exec_frag_1h` in GE survive Holm correction in training; **none** survive Holm correction in Non-US.
2. **Do they survive activity and market-state controls?** **No** for accumulation size/speed/streaks: once wallet prior volume (`log_prior_usdc`) and event FEs are included, US `abs_exposure_before` collapses to `0.00007` (`p = 0.885`). Only Non-US `prior_red_or_rev` (`-0.115`, `p_holm = 0.026`) survives; `log_prior_usdc` (`+0.10 to +0.45`) drives the accumulation patterns.
3. **Do they persist outside the training sample?** Weakly and inconsistently: Non-US `log_usdc` flips sign (`+0.168` → `-0.030`); US `abs_exposure_before` attenuates by 98% (`+0.193` → `+0.0045`).
4. **Does aggregate order flow significantly improve price prediction?** On **relative** rank ordering (`M2_flow - M0`), yes (`+0.080` in US `1h`, `+0.034` in Non-US `1h`), but **absolute** `rho` (`+0.027 to +0.037`) has 95% CIs crossing zero, and `M2_flow` **increases** MAE over `M0` and `y_hat = 0`.
5. **Do skill-linked behaviors improve prediction beyond generic order flow?** **No.** `M2_all_beh - M2_flow` is null or negative across all cohorts and horizons.
6. **Are predictive effects economically meaningful?** **No.** The `1h` `Q5 - Q1` spread is `< 1 cent/share` (`0.00 cents` median), smaller than typical bid-ask spreads and transaction-price noise, with `~48%–51%` directional accuracy.
7. **Recommendation for Stage 4:** **Do not proceed to Stage 4 strategy backtesting.** The available evidence does not support replicating skill-linked behavioral signals or aggregate `1h` transaction-flow signals as executable trading policies using the current transaction-price dataset.
