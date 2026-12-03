# Stage 3 Results: Behavioral Characterization (3A) & Predictability (3B)

**Status:** Exploratory Stage 3 analysis (no Stage 4 replication or preregistration changes).
**Scripts:** `src/s41_stage3a_characterization.py`, `src/s42_stage3b_predictability.py`
**Outputs:** `output/stage3/table_stage3a_behavioral_characterization.csv`, `output/stage3/table_stage3b_predictability.csv`, `output/stage3/table_stage3b_selected_features.csv`, `output/stage3/fig_stage3_results.png`.

---

## 1. Stage 3A — Behavioral Characterization

Using continuous rolling point-in-time historical scores (`min_hist = 3` resolved markets strictly prior to execution timestamp `t`), we regress standardized observable behaviors on standardized `D_24h` (primary directional measure), `ROI_t` (economic benchmark), and `A_clean_24h` (exploratory), controlling for `p0`, `volatility_24h`, `log_recent_usdc_24h`, `market_life_sched`, and `log_prior_execs`, with Cameron-Gelbach-Miller (2011) two-way (`wallet`, `event_slug`) cluster-robust standard errors.

### Key Training-Split Associations (`D_24h_primary`, `|t_twoway| >= 2.0`)

- **US:** Stronger directional traders hold larger prior exposure (`abs_exposure_before`: `beta = +0.193`, `t = +4.15`), accumulate faster (`log_build_speed`: `+0.084`, `t = +2.01`), and place larger executions (`log_rel_exec_size`: `+0.035`, `t = +2.49`; `log_usdc`: `+0.070`, `t = +2.17`).
- **Non-US:** Stronger directional traders place larger executions (`log_usdc`: `+0.168`, `t = +2.15`) and exhibit fewer prior reductions/reversals (`prior_red_or_rev`: `-0.187`, `t = -2.16`).
- **GE:** Stronger directional traders exhibit fewer prior reductions/reversals (`prior_red_or_rev`: `-0.147`, `t = -4.73`), shorter inter-execution gaps (`log_time_since_prev_exec`: `-0.074`, `t = -3.11`), higher 1h fragmentation (`exec_frag_1h`: `+0.066`, `t = +2.93`), later entries (`log_hours_to_sched_end`: `-0.069`, `t = -2.58`), and stronger same-direction streaks (`same_dir_streak`: `+0.069`, `t = +2.08`).
- **Descriptive completed-position outcomes (not predictors):** In Non-US and GE, higher `D_24h` and `ROI_t` traders are less likely to close out early (`closed_out_flag`: `-0.044` to `-0.218`; `has_reduction_flag`: `-0.074` to `-0.218`).

---

## 2. Stage 3B — Behavioral Predictability (`1h` and `24h`)

On non-overlapping market-time grids `(condition_id, t_grid)` with strict target-boundary safeguards (`t_grid + h <= cutoff` for training; `t_grid > cutoff` and `t_grid + h < resolution_ts` for evaluation), we compare:
- `Benchmark`: `y_hat = 0`
- `M0`: observable market state
- `M2_flow`: `M0` + taker-deduplicated aggregate order flow (`mkt_signed_build_vol_1h`, `mkt_dir_imbalance_1h`)
- `M2_skill_beh`: `M0` + directional-weighted Stage 3A behaviors selected **strictly from training-split** `D_24h` regressions (`|t_twoway| >= 2.0`)
- `M2_all_beh`: `M0` + `M2_flow` + `M2_skill_beh`

### Key Out-of-Sample Results (`table_stage3b_predictability.csv`)

| Sample | Target (`Comp.`) | `Benchmark` MAE | `M0` MAE / `R2` / `rho` | `M2_flow` MAE / `R2` / `rho` | `M2_skill_beh` MAE / `R2` / `rho` | `M2_all_beh` MAE / `R2` / `rho` |
|---|---|---:|---|---|---|---|
| **US** | `y_1h` (`A_matched`) | `0.02220` | `0.02367` / `+0.000` / `-0.012` | `0.02386` / `-0.003` / **`+0.052`** | `0.02409` / `-0.007` / `-0.015` | `0.02416` / `-0.007` / `+0.018` |
| **US** | `y_1h` (`B_broad`) | `0.02103` | `0.02203` / `+0.001` / `-0.043` | `0.02218` / `-0.000` / **`+0.037`** | `0.02224` / `-0.004` / `-0.048` | `0.02230` / `-0.004` / `-0.002` |
| **US** | `y_24h` (`A_matched`) | `0.04265` | `0.04386` / `+0.004` / `-0.059` | `0.04366` / **`+0.009`** / `-0.034` | `0.04426` / `+0.007` / `+0.007` | `0.04426` / `+0.007` / `+0.010` |
| **US** | `y_24h` (`B_broad`) | `0.04200` | `0.04338` / `+0.006` / `-0.040` | `0.04349` / `+0.008` / `-0.012` | `0.04368` / **`+0.008`** / `+0.014` | `0.04387` / `+0.008` / `+0.023` |
| **Non-US** | `y_1h` (`A_matched`) | `0.01970` | `0.02101` / `-0.000` / `-0.031` | `0.02128` / `+0.002` / `+0.002` | `0.02129` / `-0.000` / `-0.007` | `0.02188` / `+0.001` / `+0.002` |
| **Non-US** | `y_1h` (`B_broad`) | `0.01714` | `0.01762` / `+0.002` / `-0.007` | `0.01773` / **`+0.004`** / `+0.027` | `0.01779` / `+0.001` / `-0.000` | `0.01780` / `+0.003` / `+0.025` |
| **Non-US** | `y_24h` (`A_matched`) | `0.03183` | `0.03455` / `+0.006` / `-0.086` | `0.03495` / `+0.005` / `-0.026` | `0.03496` / `-0.001` / `-0.061` | `0.03549` / `-0.004` / `-0.016` |
| **Non-US** | `y_24h` (`B_broad`) | `0.02971` | `0.03155` / `-0.004` / `-0.091` | `0.03183` / `-0.003` / `+0.006` | `0.03185` / `-0.010` / `-0.037` | `0.03202` / `-0.008` / `+0.019` |
| **GE** | `y_1h` (`A_matched`, `n=23`) | `0.01710` | `0.01870` / `-0.066` / `+0.001` | `0.01768` / `-0.033` / `+0.377` | `0.02345` / `-0.443` / `-0.272` | `0.02214` / `-0.399` / `-0.040` |

- **Skill-linked behaviors vs. aggregate order flow:** Across all regimes and horizons, `M2_skill_beh` does **not** reduce MAE or improve $R^2$ over `M0` or `M2_flow`. In `US y_1h`, `M2_flow` outperforms `M2_skill_beh` on rank correlation (`+0.052` vs `-0.015` matched; `+0.037` vs `-0.048` broad). Neither `M2_flow` nor `M2_skill_beh` beats the `y_hat = 0` benchmark on MAE.

![Stage 3A and 3B Summary](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage3/fig_stage3_results.png)

---

## 3. Conclusion

Stage 3A confirms that historically stronger directional traders exhibit distinct observable execution patterns (larger relative sizes, faster exposure accumulation, and fewer prior reductions/reversals). However, Stage 3B shows that **these skill-linked behavioral signatures do not carry incremental out-of-sample predictive power for subsequent market price movements** beyond observable market conditions (`M0`) or generic aggregate order flow (`M2_flow`), and no linear specification beats the no-price-change benchmark on MAE.
