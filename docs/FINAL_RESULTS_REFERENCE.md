# Final Results Reference — ECE473 Prediction-Market Research

**Status:** Frozen research scope (post–Phase 1E, Stage 2 v2, Detector Trade-Off, and Hide-or-Watch Game).  
**Central Research Question:** *Does transaction transparency make trading skill observable in decentralized prediction markets?*

This document provides the consolidated, source-verified reference of all empirical and theoretical results for the final presentation. Original historical results are strictly separated from corrected/revalidated results, and specifications are never mixed across tables.

---

## 1. Corrected Stage 1 Economic Performance Persistence (Phase 1E)

### 1.1 Primary Corrected Persistence Results (`phase1b.v1` + `Phase 1C/1D/1E`)

- **Source:** [table_1e_stage1_persistence.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/phase1e/table_1e_stage1_persistence.csv), [PHASE_1E_RESULTS.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/PHASE_1E_RESULTS.md)
- **Methodology:** Corrected `phase1b.v1` complete positions with positive gross capital; strict point-in-time outcome availability (`closed_ts`, `resolution_ts` fallback, never `end_ts`); gross empirical-Bayes (`EB`) skill scores; 1,000 finite-corrected wallet-label permutations (`(1 + exceedances)/1001`, positive-tail); 500 `event_slug`-cluster bootstrap draws (retaining repeated draws) for 95% percentile CIs; clipped high-minus-low future gross-ROI tercile gaps.

| Cohort / Specification | Eligible Wallets | Eval Events | Spearman $\rho$ | 95% Event-Bootstrap CI | Perm. $p$ (1-sided) | Clipped High–Low ROI Gap (95% CI) | Status / Verdict |
|---|---:|---:|---:|---|---:|---:|---|
| **Non-US fixed resolution split** | 266 | 61 | **+0.427** | [+0.330, +0.504] | **0.001** | **+0.416** [+0.298, +0.520] | **Supported** (corrected fixed gross persistence) |
| **US Design 1 fixed resolution split** | 472 | 40 | -0.119 | [-0.197, +0.135] | 0.993 | +0.032 [-0.173, +0.165] | Not supported |
| **US Design 2 fixed pre-period** | 94 | 74 | +0.050 | [-0.097, +0.213] | 0.336 | -0.227 [-0.378, +0.191] | Not supported |
| **GE fixed pre-period EB (exploratory)** | 58 | 85 | +0.306 | [+0.077, +0.486] | 0.012 | +0.224 [+0.007, +0.439] | Exploratory positive (not preregistered GE Q1) |
| **US rolling gross EB** | 1,315 | 74 | -0.082 | [-0.106, +0.055] | 0.996 | -0.078 [-0.135, -0.001] | Not supported |
| **Non-US rolling gross EB** | 1,057 | 71 | +0.020 | [-0.031, +0.089] | 0.261 | +0.003 [-0.045, +0.075] | Weakens to near zero in rolling |
| **GE rolling gross EB** | 175 | 85 | +0.123 | [-0.011, +0.149] | 0.056 | -0.082 [-0.196, +0.006] | Inconclusive / not supported |
| **Entry-price-adjusted rolling EB** (US / Non-US / GE) | 1,266 / 710 / 132 | 73 / 50 / 85 | *Not estimable* | — | — | — | Prior variance $\hat{\tau}^2 = 0$ (55.024 < 55.809) |

- **Interpretation & Limitations:** Corrected evidence establishes persistent **gross economic performance** in the Non-US fixed-split cohort ($\rho = +0.427, p = 0.001$), but not in US Design 1, US Design 2, or rolling specifications. Gross ROI excludes unobserved fees, transfers, splits/merges, and rewards, and persistence does not prove private information (may reflect style, market selection, or correlated shocks). Event-block bootstrap and wallet-label permutations do not fully resolve crossed wallet/event dependence.

### 1.2 Historical vs. Corrected Comparison (Do Not Mix Specifications)

- **Source:** [table_1e_historical_comparison.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/phase1e/table_1e_historical_comparison.csv)
- **Methodology:** Side-by-side comparison of legacy `output/` baseline estimates (`8d37564`) against corrected Phase 1E estimates (`phase1b.v1`).

| Test | Original Historical Result | Corrected Phase 1E Result | Conclusion Change |
|---|---|---|---|
| **US Design 1 Q1** | Historical EB $\rho = -0.028$, gap $-0.017$ | Fixed $\rho = -0.119$, gap $+0.032$; Rolling $\rho = -0.082$ | No positive persistence (also fixed `abs(rho)` $p$-value bug: `0.001 -> 0.999`) |
| **US Design 2 Q1** | Raw `skill_t` $\rho = +0.130$, gap $-0.159$ | Fixed-pre EB $\rho = +0.050$, gap $-0.227$ | No positive persistence |
| **Non-US Q1** | Historical EB $\rho = +0.509$, gap $+0.398$ | Fixed $\rho = +0.427$, gap $+0.416$; Rolling $\rho = +0.020$ | Fixed remains positive; rolling weakens |
| **GE Q1** | Historical `skill_t` $\rho = +0.091$, gap $-0.009$ (score $\rho = +0.358$) | Rolling gross EB $\rho = +0.123$, gap $-0.082$ | No robust positive rolling evidence |

---

## 2. Stage 2 Directional vs. Economic Performance (`v2` Mutually Exclusive Contexts)

- **Source:** [table_coverage_v2.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage2/v2/table_coverage_v2.csv), [table_persistence_v2.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage2/v2/table_persistence_v2.csv), [table_momentum_adjusted_v2.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage2/v2/table_momentum_adjusted_v2.csv), [STAGE_2_VALIDATION_V2.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/STAGE_2_VALIDATION_V2.md)
- **Methodology:** Exploratory Stage 2 (`src/s36_stage2_v2.py`) partitioning exposure-increasing executions (`build_quantity > 0`, $< \text{resolution\_ts}$) into mutually exclusive contexts with **zero execution overlap**: `D` (all eligible directional), `A_clean` (non-reactive proxy: no 1h price-movement event in $[t-1\text{h}, t]$ and finite backward price coverage), and `R` (reactive: in $(t_{\text{event}}, t_{\text{event}}+1\text{h}]$, excluding event participants). Upper-tail permutation $p$-values are Holm-Bonferroni corrected across 17 estimable tests.

| Sample | Horizon | Dimension | Wallets | Spearman $\rho$ | 95% Event-Block CI | Nominal Perm. $p$ | Holm $p$ | High–Low Gap |
|---|---:|---|---:|---:|---|---:|---:|---:|
| **US** | 24h | `D -> Future D` | 286 | **+0.314** | [+0.128, +0.357] | 0.001 | **0.017** | +0.014 |
| **US** | 1h | `D -> Future D` | 249 | **+0.278** | [+0.123, +0.362] | 0.001 | **0.017** | +0.021 |
| **US** | 1h | `A_clean -> Future A_clean` | 89 | +0.299 | [+0.104, +0.334] | 0.004 | 0.060 | +0.018 |
| **US** | 24h | `A_clean -> Future A_clean` | 101 | +0.201 | [+0.052, +0.248] | 0.026 | 0.312 | +0.003 |
| **US** | 1h | `R -> Future R` | 37 | +0.336 | [+0.079, +0.488] | 0.028 | 0.312 | +0.037 |
| **Non-US** | 1h | `D -> Future D` | 144 | +0.202 | [+0.113, +0.289] | 0.013 | 0.182 | +0.008 |
| **Non-US** | 1h | `A_clean -> Future A_clean` | 61 | +0.261 | [+0.067, +0.394] | 0.019 | 0.247 | +0.009 |
| **Non-US** | 24h | `D -> Future D` | 157 | +0.155 | [-0.012, +0.209] | 0.026 | 0.312 | +0.018 |
| **Non-US** | 1h | `R -> Future R` | 52 | +0.125 | [-0.035, +0.294] | 0.195 | 1.000 | +0.007 |
| **GE** | 1h/24h | `D`, `A_clean`, `R` | 0–60 | -0.550 to +0.148 | Spans 0 | 0.244–0.951 | 1.000 | -0.130 to +0.060 |

- **Momentum-adjusted residuals (1h):** Non-US `D_resid -> Future D_resid` persists ($\rho = +0.381$, CI $[+0.153, +0.446]$, nominal $p = 0.001$, Holm $p = 0.012$, $n = 93$). US `A_clean_resid` is $+0.292$ at 1h (nominal $p = 0.005$, Holm $p = 0.055$, $n = 89$).
- **Interpretation & Limitations:** In contrast to economic `ROI_t` (where Non-US fixed persists and US does not), **directional markout persistence (`D`) is strongest in US** at 1h and 24h (`Holm p = 0.017`). Reactive specialization (`R`) cannot be established due to severe sparsity (`0–41` wallets at 24h, `34–52` at 1h) and null post-Holm results. Markouts rely on transaction-price proxies rather than order-book midpoints, and 100% of `R` markets also contain `A_clean` executions.

---

## 3. Detector Eligibility, Economic Coverage, and Detection Latency (Non-US)

- **Source:** [table_task1_latency_summary.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task1_latency_summary.csv), [table_task2_policy_tradeoff.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task2_policy_tradeoff.csv), [table_empirical_coverage_k3.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_empirical_coverage_k3.csv)
- **Methodology:** Strictly causal rolling Non-US detector (`53,136` wallets across `197` Non-US + `22` Pre-period markets; `833,126` executions) using `outcome_available_ts < decision_ts` and contemporaneous `p90` thresholds across 199 market-resolution states.

### 3.1 Full-Cohort Partition at $k = 3$ (`ROI_t`)

| Wallet Status | Wallets | Share | Median Days to Elig. | Median Pre-Elig Share (Execs / BUY Cap) | Key Takeaway |
|---|---:|---:|---:|---:|---|
| `never_eligible_lt3_markets_traded` | 46,909 | **88.28%** | — | 100% / 100% | Naturally sparse participation (median 1.0 market, \$26.88 BUY cap) |
| `never_eligible_right_censored_lt3_resolved` | 3,776 | **7.11%** | — | 100% / 100% | Traded $\ge 3$ markets without 3 resolving before last trade |
| `never_eligible_zero_variance` | 111 | 0.21% | — | 100% / 100% | Zero historical ROI variance (`ROI_t` undefined) |
| `eligible_never_detected` | 1,972 | 3.71% | 45.70 | 61.1% / 60.0% | Reaches $k=3$, never crosses contemporaneous `p90` |
| `detected_p90` | **368** | **0.69%** | **40.42** | **51.5% / 52.3%** | Median days Elig $\to$ `p90` = **0.00**; post-`p90` stability = **81.8%** |

- **Economic Concentration at $k=3$:** Ever-eligible wallets (`4.40%` = `2,340 / 53,136`) account for **63.86%** of executions and **57.96%** of gross BUY capital. Point-in-time eligibility covers **44.44%** of executions and **40.74%** of gross BUY capital.

### 3.2 Minimum-History Speed–Reliability Trade-Off (`full_policy_sample`, `table_task2_policy_tradeoff.csv`)

| Estimator | $k$ | Scored Wallets (Coverage) | PIT Exec Coverage | `p90` Detected | Median Days to `p90` | OOS Spearman $\rho$ (Gross ROI) | `p90` Mean Gross ROI | `p90` Hit Rate | `p90` − Ordinary IQR ROI Gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `roi_t` | 2 | 3,299 (6.21%) | 48.74% | 479 | 37.11 | 0.140 | 0.065 | 0.798 | +0.062 |
| `roi_t` | 3 | 2,340 (4.40%) | 44.44% | 368 | 45.17 | 0.138 | 0.065 | 0.765 | +0.065 |
| `roi_t` | 5 | 1,378 (2.59%) | 37.63% | 206 | 56.78 | 0.134 | 0.092 | 0.716 | +0.109 |
| `roi_t` | 10 | 644 (1.21%) | 25.24% | 83 | 69.63 | 0.136 | 0.166 | 0.569 | +0.194 |
| `raw_mean_roi` | 3 | 2,451 (4.61%) | 44.73% | 373 | 52.54 | 0.178 | 0.306 | 0.302 | +0.342 |
| `eb_skill` | 5 | 1,331 (2.50%) | 23.92% | 245 | 82.73 | 0.178 | 0.395 | 0.285 | +0.452 |

- **Note on `eb_skill` at $k=3$:** Collapses during early timestamps when $\hat{\tau}_t^2 = 0$, flagging `1,740` wallets and degrading OOS $\rho$ to `0.030`.
- **Note on Latency:** Detection latency (`37.11` to `69.63` days in `Task 2`; `40.42` days to eligibility in `Task 1`) is **conditional on eventual `p90` detection**, and the underlying eligible wallet samples shrink across $k$ (`3,299 -> 644`). Note also that `p90` is a relative top-decile rank threshold, not a calibrated 10% false-positive rate.

---

## 4. Identity-Rotation Counterfactuals (`Task 3`)

- **Source:** [table_task3_rotation_summary.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task3_rotation_summary.csv), [adversarial_detector_tradeoff.py](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/src/adversarial_detector_tradeoff.py)
- **Methodology:** Mechanical chronological counterfactual across the `368` Non-US wallets detected at $k = 3$ (mean `12.56` markets traded), preserving exact entry timestamps, prices, quantities, and aggregate gross PnL.

| $k$ | Entered-Market Rotation (Median / Mean / Max Total IDs) | Resolved-Market Rotation (Median / Mean / Max Total IDs) | Score-Triggered Rotation (Median / Mean / Max Total IDs) |
|---:|---|---|---|
| 2 | 8.0 / 12.56 / 179 | 4.0 / 4.81 / 18 | 2.0 / 1.86 / 6 |
| **3** | **4.0 / 6.51 / 90** | **3.0 / 3.34 / 13** | **2.0 / 2.08 / 7** |
| 5 | 2.0 / 3.51 / 45 | 2.0 / 2.21 / 9 | 1.0 / 1.55 / 6 |
| 10 | 1.0 / 1.82 / 20 | 1.0 / 1.40 / 6 | 1.0 / 1.21 / 4 |

- **Required Interpretation (At $k = 3$):**
  1. **Entered-market rotation requires `6.51` total identities on average** (additional identities $K - 1 = 5.51$; max `90`).
  2. **Resolved-market rotation requires `3.34` total identities on average** (additional identities $K - 1 = 2.34$; max `13`).
  3. **Both entered-market and resolved-market policies avoid eligibility ($n < k$) under the specified detector**, preventing initial detection altogether.
  4. **Accounting for resolution delays reduces the mean identity requirement by approximately `48.7%`** (`(6.508 - 3.340) / 6.508 = 48.68%`).
  5. **Score-triggered rotation requires `2.08` total identities on average, but only resets reputation *after* detection** (it rotates after reaching $n \ge k$ and crossing `p90` `ROI_t`).
  6. **These three policies do not achieve the same objective:** Comparing `2.08` directly to `6.51` or `3.34` conflates *post-detection reputation resetting* with *pre-eligibility evasion*. Furthermore, mechanical counterfactuals demonstrate feasibility on historical data, not proof of real-world sybil behavior.

---

## 5. Supplementary Estimator Robustness & Historical Power/MDE Results

### 5.1 Alternative-Estimator Robustness (Phase 1E Supplementary)

- **Source:** [table_estimator_comparison.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/phase1e/robustness/table_estimator_comparison.csv), [PHASE_1E_ESTIMATOR_ROBUSTNESS.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/PHASE_1E_ESTIMATOR_ROBUSTNESS.md)
- **Matched Fixed-Sample Comparison** (same wallet set across estimators: US `472`, Non-US `236`, GE `15`; unclipped future gross-ROI gaps):
  - **Non-US (`236` wallets):** Historical mean ROI $\rho = +0.205$ (gap $+0.119$), Original `ROI_t` $\rho = +0.239$ (gap $+0.146$, perm. $p = 0.001$), Gross-ROI EB $\rho = +0.221$ (gap $+0.131$, perm. $p = 0.001$). Paired EB-minus-t-stat $\rho$ difference: `-0.019 [-0.039, +0.026]`.
  - **US (`472` wallets):** Historical mean $\rho = -0.126$, Original `ROI_t` $\rho = -0.318$, Gross-ROI EB $\rho = -0.119$.
  - **GE (`15` wallets):** Historical mean $\rho = +0.407$, Original `ROI_t` $\rho = +0.300$ (perm. $p = 0.126$), Gross-ROI EB $\rho = +0.457$ (perm. $p = 0.036$). Underpowered (`15` wallets).
- **Matched Rolling Comparison** (US `1,241`, Non-US `994`, GE `51`): Rolling Non-US $\rho$ is `+0.204` (mean), `+0.249` (`ROI_t`), and `+0.018` (Gross EB; paired EB-minus-t-stat `-0.231 [-0.300, -0.131]`). No estimator has a universal out-of-sample advantage.

### 5.2 Statistical Power / MDE Simulations (Historical Legacy Specifications)

- **Source:** [power.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/power.md)
- **Findings:** Across Designs 1, 2, and the Non-US Extension A (1,000 wild-cluster bootstrap simulations at 80% target power, one-sided $\alpha = 0.05$), simulated detection at the MDE ranged **77%–82%** (Designs 1 & 2) and **76%–81%** (Non-US). For Non-US Q1 Spearman persistence, MDE was $\rho = 0.125$ (observed legacy $\rho = 0.417$, `3.35x` MDE).
- **Important Caveats:** (1) `power.md` evaluates **historical/legacy** specifications (`s11`, `s14`, `s17`), not revalidated `phase1b.v1` Phase 1E regressions. (2) **No synthetic detection-power curves for $K \in \{1, 2, 4\}$ at matched false-positive rates exist in this repository.**

---

## 6. Historical H2 and H3 Findings (Not Revalidated in Phase 1E)

The following historical findings from `PREREGISTRATION.md` and legacy `output/` reports used pre-audit `data/processed/` tables and have **not** been revalidated under `phase1b.v1` / Phase 1E:

1. **Preregistered Heterogeneity Sub-Hypotheses (`H2: economics markets`, `H3: low-liquidity tercile`):** Reported in [milestone2_results.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/milestone2_results.md), [design2_results.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/design2_results.md), and [extension_nonus.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/extension_nonus.md) (e.g., `H2` economics markets had small cells of 8–21 markets; `H3` low-liquidity tercile had legacy A1/B/C contrasts). Not revalidated.
2. **Workpackage 2 (`H2.1–H2.4`):** Maker adverse selection (`H2.1`), 1h realized spread (`H2.2`), resolution maker profit (`H2.3`), and taker/maker role persistence (`H2.4a/b`) in `output/wp2_*.md` / `src/s18_wp2_makers.py`. Not revalidated.
3. **Workpackage 3 (`H3.1`):** Favorite-longshot bias in `output/wp3_*.md` / `src/s19_wp3_calibration.py` (deprecated in `GEMINI.md` and `RESEARCH_HANDOFF.md`). Not revalidated.

---

## 7. Theoretical Hide-or-Watch Game Results

- **Source:** [adversarial_game_model.py](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/src/adversarial_game_model.py), [ADVERSARIAL_GAME_MODEL.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/ADVERSARIAL_GAME_MODEL.md), [table_detector_design_sweeps.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_detector_design_sweeps.csv), [table_endogenous_k_equilibria.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_endogenous_k_equilibria.csv)
- **Epistemic Status:** **All payoff parameters $(E, L, G, c, w, \kappa)$ and the $K \in \{1, 2, 4\}$ detection schedule $(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$ are hypothetical modeling assumptions**, not empirical estimates.

### 7.1 Baseline $2 \times 2$ Equilibria ($c, w, L, G > 0$, $1 \ge d_1 > d_K \ge 0$)

- **PSNE Regions:**
  - `(Reveal, Ignore)` ($h^*=0, m^*=0$): $w/G \ge d_1$; payoffs $(E, 0)$.
  - `(Reveal, Watch)` ($h^*=0, m^*=1$): $c/L \ge d_1 - d_K$ and $w/G \le d_1$; payoffs $(E - L d_1, G d_1 - w)$.
  - `(Hide, Watch)` ($h^*=1, m^*=1$): $c/L \le d_1 - d_K$ and $w/G \le d_K$; payoffs $(E - c - L d_K, G d_K - w)$.
  - `(Hide, Ignore)`: never a NE for $c > 0$.
- **Interior MSNE:** Unique NE iff $0 < c/L < d_1 - d_K$ and $d_K < w/G < d_1$:
  $$h^* = \frac{d_1 - w/G}{d_1 - d_K}, \qquad m^* = \frac{c/L}{d_1 - d_K}, \qquad U_T^* = E - \frac{c d_1}{d_1 - d_K}, \qquad U_O^* = 0.$$
- **Boundary Multiplicity:** On $w/G = d_1$, $\{(0, m) : m \in [0, \min(1, m^*)]\}$; on $w/G = d_K$ ($c/L < d_1 - d_K$), $\{(1, m) : m \in [m^*, 1]\}$; on $c/L = d_1 - d_K$, $\{(h, 1) : h \in [0, 1]\}$ for $w/G \le d_K$ and $\{(h, 1) : h \in [0, h^*]\}$ for $d_K < w/G < d_1$.

### 7.2 Central Theoretical Result (Detector-Design Paradox)

In the interior MSNE:
$$\frac{\partial h^*}{\partial d_1} = \frac{w/G - d_K}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial h^*}{\partial d_K} = \frac{d_1 - w/G}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial h^*}{\partial \delta_{\text{uniform}}} = \frac{1}{d_1 - d_K} > 0.$$

- **Mechanism:** Holding $m$ fixed (partial equilibrium), raising $d_K$ reduces the Trader's benefit of hiding ($m L (d_1 - d_K) - c$). In Nash equilibrium, however, $h^*$ is pinned down by the **Observer's indifference condition** ($G[(1-h^*)d_1 + h^* d_K] = w$). Raising $d_K$ makes `Watch` more profitable against `Hide`; to restore Observer indifference, the Trader must shift *more* probability onto `Hide` ($h^* \uparrow$) until either $d_K$ reaches $w/G$ (`(Hide, Watch)`, $h^* = 1$) or $d_1 - d_K$ falls to $c/L$, where concealment collapses discontinuously to `(Reveal, Watch)` ($h^* = 0$).

### 7.3 Endogenous Identity Count ($K \in \{1, 2, 4\}$)

- Trader payoff: $U_T(K, m) = E - \kappa(K - 1) - m L d_K$. Moving $K \to K+1$ is profitable iff $d_K - d_{K+1} > \frac{\kappa}{m L}$. Since $d_K \in [0, 1]$ is non-increasing, $K^*(m)$ is finite and non-decreasing in $m$.
- Across the `1,365`-point grid under $(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$, all `6` equilibrium regimes appear (`Pure_K1_Ignore`: 195, `Pure_K1_Watch`: 180, `Pure_K2_Watch`: 374, `Pure_K4_Watch`: 77, `Mixed_K1_K2`: 440, `Mixed_K2_K4`: 99), with `n_equilibria = 2` on regime boundaries.
