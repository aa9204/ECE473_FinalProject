# Stage 2 v2 Validation: Mutually Exclusive Trading Contexts (`D`, `A_clean`, `R`)

**Status:** Exploratory Stage 2 methodological correction (`src/s36_stage2_v2.py`).
**Preserved v1 outputs:** All original files in `output/stage2/*.csv`, `docs/STAGE_2_METHODOLOGY.md`, and `docs/STAGE_2_RESULTS.md` remain untouched.
**Versioned v2 outputs:** `output/stage2/v2/table_{coverage,persistence,cross_skill_matrix,momentum_adjusted}_v2.csv`.

---

## 1. Terminology & Mutually Exclusive Context Definitions

To resolve the overlap in v1 (where reactive `R` executions were a strict subset of anticipatory `S_A` executions), v2 partitions exposure-increasing executions (`build_quantity > 0`, `< resolution_ts`) using only information strictly observable at or before execution time `t`:

- **`D` (General directional performance):** Existing `S_A` baseline across all eligible exposure-increasing executions.
- **`R` (Reactive directional performance):** Executions in `(t_event, t_event + 1h]` following a training-calibrated `L = 1h` price-movement event, excluding executions where the wallet participated in `event_tx_hash`.
- **`A_clean` (Non-reactive directional performance / anticipation proxy):** Executions with **no** qualifying price-movement event in `[t - 1h, t]` **and** finite backward price coverage (`p(m, t-)` and `p(m, t-1h)` both matched within tolerance). `A_clean` is an anticipation proxy, not direct proof of private information.
- **`unclassified`:** Split into `unclassified_event_participant` (excluded from `R` due to triggering-event participation; must not enter `A_clean`) and `unclassified_missing_backward` (missing `p_pre` or `p_lb_1h`; must not be misclassified as non-reactive).

## 2. Coverage & Overlap Diagnostics (`table_coverage_v2.csv`)

| Sample | `D` Execs | `A_clean` Execs | `R` Execs | Unclass. (Event Part.) | Unclass. (Missing Back.) | `A_clean ∩ R` Overlap | Shared Mkts / `R` Mkts | Train Wallets (`D` / `A_clean` / `R_24h` / `R_1h`) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| US | 332,968 | 64,199 | 32,141 | 4,016 | 232,612 | **0** | 99 / 99 (100%) | 510 / 172 / 10 / 45 |
| Non-US | 590,499 | 152,205 | 66,100 | 15,041 | 357,153 | **0** | 142 / 142 (100%) | 366 / 163 / 81 / 107 |
| GE | 162,704 | 14,679 | 16,074 | 2,292 | 129,659 | **0** | 66 / 66 (100%) | 158 / 17 / 0 / 42 |

- **Exact execution overlap:** `0` across all samples.
- **Residual market overlap:** Even with disjoint executions, 100% of `R` markets also contain `A_clean` executions, so shared market environments and correlated price windows remain.
- **Reactive sparsity:** `R` retains only `10` training wallets in US and `0` in GE at `24h` (`45` and `42` at `1h`).

## 3. Upper-Tail Persistence & Holm-Bonferroni Adjustment (`table_persistence_v2.csv`)

Multiple-testing family: 17 estimable upper-tail directional persistence tests (`D`, `A_clean`, `R` × 3 samples × 2 horizons; GE `R` at `24h` has `n = 0`).

| Sample | Horizon | Dimension | Wallets | `rho` | 95% Event-Block CI | Nominal `perm_p` | Holm `perm_p_holm` |
|---|---:|---|---:|---:|---:|---:|---:|
| US | 24h | `D -> Future D` | 286 | +0.314 | [+0.128, +0.357] | 0.001 | **0.017** |
| US | 24h | `A_clean -> Future A_clean` | 101 | +0.201 | [+0.052, +0.248] | 0.026 | 0.312 |
| US | 24h | `R -> Future R` | 5 | -0.100 | [-0.800, +0.700] | 0.596 | 1.000 |
| US | 1h | `D -> Future D` | 249 | +0.278 | [+0.123, +0.362] | 0.001 | **0.017** |
| US | 1h | `A_clean -> Future A_clean` | 89 | +0.299 | [+0.104, +0.334] | 0.004 | 0.060 |
| US | 1h | `R -> Future R` | 37 | +0.336 | [+0.079, +0.488] | 0.028 | 0.312 |
| Non-US | 24h | `D -> Future D` | 157 | +0.155 | [-0.012, +0.209] | 0.026 | 0.312 |
| Non-US | 24h | `A_clean -> Future A_clean` | 74 | +0.096 | [-0.023, +0.260] | 0.203 | 1.000 |
| Non-US | 24h | `R -> Future R` | 41 | -0.022 | [-0.283, +0.164] | 0.539 | 1.000 |
| Non-US | 1h | `D -> Future D` | 144 | +0.202 | [+0.113, +0.289] | 0.013 | 0.182 |
| Non-US | 1h | `A_clean -> Future A_clean` | 61 | +0.261 | [+0.067, +0.394] | 0.019 | 0.247 |
| Non-US | 1h | `R -> Future R` | 52 | +0.125 | [-0.035, +0.294] | 0.195 | 1.000 |
| GE | 24h | `D -> Future D` | 40 | -0.044 | [-0.341, +0.303] | 0.589 | 1.000 |
| GE | 24h | `A_clean -> Future A_clean` | 9 | -0.550 | [-0.929, +0.009] | 0.951 | 1.000 |
| GE | 1h | `D -> Future D` | 60 | -0.040 | [-0.208, +0.253] | 0.622 | 1.000 |
| GE | 1h | `A_clean -> Future A_clean` | 27 | +0.148 | [-0.293, +0.385] | 0.244 | 1.000 |
| GE | 1h | `R -> Future R` | 34 | -0.011 | [-0.295, +0.307] | 0.523 | 1.000 |

## 4. Cross-Dimensional Matrix & Contemporaneous Correlation (`table_cross_skill_matrix_v2.csv`)

Multiple-testing family: 26 estimable two-sided association tests across `1h` and `24h` (kept separate from upper-tail persistence).

- **Contemporaneous `A_clean` vs. `R` drops sharply once overlap is removed:**
  - `1h`: US `+0.216` (`p = 0.226`, `n = 33`), Non-US `+0.113` (`p = 0.348`, `n = 74`), GE `+0.219` (`p = 0.187`, `n = 38`).
  - `24h`: US `-0.127` (`p = 0.722`, `n = 10`), Non-US `+0.150` (`p = 0.223`, `n = 67`), GE `n = 0`.
  - This confirms that the `0.733–0.838` v1 correlation at `1h` was largely mechanical. However, weak cross-dimensional correlation under noisy transaction-price proxies does not prove two orthogonal skills.
- **Cross-dimensional out-of-sample predictions (`1h` & `24h`):** Only US `R -> Future A_clean (1h)` (`rho = +0.498`, nominal `p = 0.002`, Holm `p = 0.052`, `n = 40`) approaches significance; all other cross-dimensional cells have `perm_p_holm = 1.0`. All paired matched-sample differences `(A_clean->A_clean)-(R->A_clean)` and `(R->R)-(A_clean->R)` have 95% event-block CIs spanning zero.

## 5. Momentum-Adjusted Residual Persistence (`table_momentum_adjusted_v2.csv`)

Using a frozen OLS benchmark fit on **training executions only** (covarying `dir0 * prior_move_1h`, `p0`, `life`, `log_hours_to_res`, `log_recent_usdc_24h`, `volatility_24h`):

- **Non-US (`1h`):** `D_resid -> Future D_resid` persists strongly (`rho = +0.381`, CI `[+0.153, +0.446]`, `perm_p = 0.001`, Holm `p = 0.012`, `n = 93`), and `A_clean_resid` is `+0.254` (`perm_p = 0.028`, Holm `p = 0.280`, `n = 61`).
- **US (`1h` / `24h`):** `A_clean_resid` remains positive (`+0.292`, `perm_p = 0.005`, Holm `p = 0.055`, `n = 89` at `1h`; `+0.189`, `perm_p = 0.035`, Holm `p = 0.315`, `n = 101` at `24h`).
- **GE:** Null across all residual specifications.

## 6. Stage 3 Readiness Conclusion

- **Reactive specialization (`R`) cannot be established** from these data due to sparse coverage (`0–41` evaluated wallets at `24h`, `34–52` at `1h`) and null out-of-sample persistence after multiple-testing correction. Four-group trader profiles are not forced.
- **Continuous `D` and `A_clean` scores** (alongside Stage 1 `ROI_t`) are cleanly separated from `R`, retain meaningful sample sizes in US and Non-US, and are appropriate candidate features for **Stage 3** exploratory forecasting.
