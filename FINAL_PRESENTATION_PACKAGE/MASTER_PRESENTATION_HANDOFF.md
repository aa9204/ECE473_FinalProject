# Master Presentation Handoff — ECE473 Prediction-Market Research

**Prepared:** 2026-12-03  
**Purpose:** Self-contained, source-verified handoff package for generating the final ECE473 presentation without needing access to the full repository.  
**Central Research Question:** *Does transaction transparency make trading skill observable in decentralized prediction markets?*

> **Epistemic Hygiene Rule:** Throughout this package, **verified empirical findings** (corrected `phase1b.v1` / Phase 1E, Stage 2 `v2`, Stage 3 validation, and Non-US detector trade-off), **preliminary/exploratory findings**, **historical non-revalidated findings** (legacy `PREREGISTRATION.md` tables), **hypothetical/illustrative theoretical parameters** (Hide-or-Watch game), and **unimplemented/incomplete items** are strictly separated. Do not mix legacy and corrected specifications.

---

## 1. Package Contents & Directory Map

```text
FINAL_PRESENTATION_PACKAGE/
├── MASTER_PRESENTATION_HANDOFF.md          # This guide
├── 01_presentation_docs/                   # Presentation outline, Q&A defense, validation, preregistration
├── 02_stage_and_model_docs/                # Full technical reports for Phase 1E, Stage 2, Stage 3, Adversarial Game
├── 03_empirical_tables/                    # Aggregate CSV result tables (wallet addresses excluded)
│   ├── stage1_phase1e/
│   ├── stage2_v2/
│   ├── stage3/
│   ├── detector_tradeoff/
│   └── game_theory/
├── 04_figures/                             # Presentation-ready PNG and PDF figures
│   ├── final_game_figures/                 # 300-dpi PNG + PDF (4 finalized figures, 8 files)
│   ├── detector_tradeoff/                  # 3 PNG figures
│   ├── stage1_phase1e/                     # phase1e_persistence.png
│   └── stage3/                             # 3 PNG figures
└── 05_interactive_game/
    └── catch_me_if_you_can_v2.html         # Latest redesigned interactive game (anonymized wallet IDs)
```

---

## 2. Original Research Question & How Our Research Evolved

1. **Original Research Question (`README.md` / `PREREGISTRATION.md`):**  
   *Does historical wallet performance predict future performance beyond what can be explained by luck, market exposure, and persistent betting preferences?*  
   This was framed around a five-stage roadmap: **(1) Identify** persistent skill, **(2) Differentiate** anticipatory from reactive skill, **(3) Extract** predictive information in observable strategic behavior, **(4) Replicate** it as executable policies, and **(5) Formalize** strategic interaction as a game.
2. **Initial Empirical Phase & Preregistration (`PREREGISTRATION.md`):**  
   We collected Polymarket wallet-level trades across 451 main markets (`134` US primaries/CPI, `197` Non-US elections/central banks, `120` US general-election House races) plus `22` US pre-period markets. Early legacy analyses (`WP2–WP6`) found apparent persistence in Non-US markets, null persistence in US primaries, and mixed/style-driven patterns in GE.
3. **Engineering & Statistical Audit (`CODE_AUDIT.md`, Phases 1A–1E):**  
   An internal audit uncovered critical accounting and inference defects in the legacy pipeline (terminal inventory masking path shorts, reversal reductions counted as builds, unbounded stale markout references, `abs(rho)` signed p-value bug, and repeated-draw bootstrap collapsing). We rebuilt position accounting from raw caches into `phase1b.v1`, enforced strict point-in-time outcome availability (`closed_ts`, `resolution_ts` fallback, never `end_ts`), and re-estimated Stage 1 with finite-corrected permutations (`(1 + exceedances)/1001`) and event-block bootstraps.
4. **Exploratory Stage 2 & Stage 3 (`v2` & Stage 3 Validation):**  
   - **Stage 2 (`v2`):** Separated directional price-movement markouts into mutually exclusive contexts (`D`, `A_clean`, `R`) with zero execution overlap. US directional markouts (`D`) persisted even where gross `ROI_t` did not, while reactive specialization (`R`) proved too sparse to establish.
   - **Stage 3 (`3A`/`3B`):** Tested whether skill-linked execution behaviors predict future 1h/24h price moves out of sample. Confounding controls showed that apparent behavioral signatures were largely driven by wallet size/activity (`log_prior_usdc`), and skill-linked behaviors added zero incremental predictive value beyond aggregate order flow (whose 1h `Q5 - Q1` spread was `< 1 cent/share`). We **stopped before Stage 4** (no strategy backtesting).
5. **Prospective Detector Audit & Hide-or-Watch Game (Final Synthesis):**  
   Because Stage 1–3 showed that *some* persistent performance exists (especially Non-US gross ROI and US directional markouts), we asked whether a real-time observer can actually detect skilled wallets before they deploy capital. Auditing a strictly causal Non-US rolling detector (`53,136` wallets) revealed a severe coverage–latency blind spot (`4.40%` eligibility, `40.42` median days to eligibility, `52.3%` pre-eligibility BUY capital) and quantified mechanical identity-rotation counterfactuals. We formalized this tension as the **Hide-or-Watch** game and built an interactive demonstration/challenge game (`catch_me_if_you_can_v2.html`).

---

## 3. Final Research Contribution

We connect three verified/formalized components in a single audited pipeline on public Polymarket data:
1. **Corrected Empirical Identification (`phase1b.v1` / Phase 1E & Stage 2 `v2`):** Establishes persistent **gross economic performance** in Non-US fixed-split markets ($\rho = +0.427, p = 0.001$) and **directional markout persistence** in US markets (`D`, Holm $p = 0.017$), while showing that rolling economic persistence weakens and Stage 3 behavioral signals do not yield executable 1h/24h price forecasts.
2. **Prospective Detector Audit & Identity-Rotation Counterfactuals:** Quantifies the real-time observability gap (`4.40%` wallet eligibility at $k=3$ driving `63.86%` of executions; `40.42`-day median latency; `52.3%` pre-eligibility capital) and separates *pre-eligibility evasion* (`6.51` entered / `3.34` resolved total IDs) from *post-detection reputation reset* (`2.08` score-triggered IDs).
3. **Hide-or-Watch Game & Detector-Design Paradox:** Formalizes equilibrium concealment vs. monitoring and proves that in an interior mixed-strategy Nash equilibrium, incrementally improving fragmented detection ($d_K$) *increases* equilibrium concealment ($h^*$) via the observer's indifference condition until the detection gap closes ($d_1 - d_K \le c/L$). *(We do not claim theoretical novelty in the academic literature.)*

---

## 4. Professor & TA Feedback

- **Documented Written Feedback:** **None.** No written professor or TA feedback documents exist in the repository.
- **Anticipated Faculty / Committee Questions:** Detailed, source-grounded Q&A responses are included in `01_presentation_docs/FINAL_PRESENTATION_DEFENSE.md` (14 questions) and `01_presentation_docs/GAME_PRESENTATION_SUMMARY.md` (4 questions).

---

## 5. Exact Verified Numerical Results, Interpretation & Limitations

### 5.1 Corrected Stage 1 Economic Persistence (`03_empirical_tables/stage1_phase1e/table_1e_stage1_persistence.csv`)
*Status: **Verified** (`phase1b.v1`, strict PIT availability `closed_ts`/`resolution_ts`, 1,000 permutations, 500 event-block bootstraps).*

| Cohort / Specification | Wallets | Events | Spearman $\rho$ | 95% Event-Block CI | Perm. $p$ (1-sided) | Clipped High–Low ROI Gap (95% CI) | Verdict |
|---|---:|---:|---:|---|---:|---:|---|
| **Non-US fixed resolution split** | 266 | 61 | **+0.427** | [+0.330, +0.504] | **0.001** | **+0.416** [+0.298, +0.520] | **Supported** |
| **US Design 1 fixed resolution split** | 472 | 40 | -0.119 | [-0.197, +0.135] | 0.993 | +0.032 [-0.173, +0.165] | Not supported |
| **US Design 2 fixed pre-period** | 94 | 74 | +0.050 | [-0.097, +0.213] | 0.336 | -0.227 [-0.378, +0.191] | Not supported |
| **GE fixed pre-period EB (exploratory)** | 58 | 85 | +0.306 | [+0.077, +0.486] | 0.012 | +0.224 [+0.007, +0.439] | Exploratory positive |
| **US rolling gross EB** | 1,315 | 74 | -0.082 | [-0.106, +0.055] | 0.996 | -0.078 [-0.135, -0.001] | Not supported |
| **Non-US rolling gross EB** | 1,057 | 71 | +0.020 | [-0.031, +0.089] | 0.261 | +0.003 [-0.045, +0.075] | Near zero in rolling |
| **GE rolling gross EB** | 175 | 85 | +0.123 | [-0.011, +0.149] | 0.056 | -0.082 [-0.196, +0.006] | Inconclusive |
| **Entry-price-adjusted rolling EB** | 1,266 / 710 / 132 | 73 / 50 / 85 | *Not estimable* | — | — | — | $\hat{\tau}^2 = 0$ (55.024 < 55.809) |

- **Limitations:** Gross ROI excludes unobserved fees, external transfers, splits/merges, and liquidity rewards. Persistence does not prove private information (may reflect betting style or correlated shocks). Also, `table_1e_historical_comparison.csv` records that the legacy US rolling analytical p-value bug (`abs(rho)` giving `0.001`) was corrected to `0.999` (perm. `0.996`).

### 5.2 Corrected Stage 1 Secondary Tests (`table_1e_a1_b.csv`, `table_1e_c24h_markouts.csv`) & Estimator Robustness (`table_estimator_comparison.csv`)
*Status: **Verified** (supplementary / secondary).*
- **A1 Entry Timing (`high - low` entry life):** US `+0.042`, Non-US `+0.156`, GE `+0.412` (High-skill wallets enter *later* in market life, contradicting the original preregistered prediction `< 0`).
- **B Position Concentration (`build_hhi`):** US `+0.018`, Non-US `+0.037`, GE `+0.004` (higher concentration, contradicting `< 0`).
- **C24h Transaction-Price Markouts (`high - low`):** US `-0.033`, Non-US `-0.011`, GE `+0.012`.
- **Matched Estimator Robustness (`table_estimator_comparison.csv`):** On matched fixed samples, Non-US (`236` wallets) yields $\rho = +0.205$ (mean ROI), `+0.239` (`ROI_t`), `+0.221` (Gross EB); on matched rolling (`994` wallets), Non-US yields `+0.204` (mean), `+0.249` (`ROI_t`), `+0.018` (EB). No estimator universally dominates.

### 5.3 Stage 2 `v2` Directional vs. Economic Performance (`03_empirical_tables/stage2_v2/`)
*Status: **Verified Exploratory** (`src/s36_stage2_v2.py`, zero execution overlap between `A_clean` and `R`, Holm-Bonferroni corrected across 17 tests).*
- **US `D -> Future D`:** 24h $\rho = +0.314$ (CI `[+0.128, +0.357]`, nominal $p = 0.001$, **Holm $p = 0.017$**, $n = 286$); 1h $\rho = +0.278$ (CI `[+0.123, +0.362]`, nominal $p = 0.001$, **Holm $p = 0.017$**, $n = 249$).
- **Non-US Momentum-Adjusted `D_resid` (1h):** $\rho = +0.381$ (CI `[+0.153, +0.446]`, nominal $p = 0.001$, **Holm $p = 0.012$**, $n = 93$).
- **Reactive (`R`) Inconclusive:** Severe sparsity (`0–41` wallets at 24h, `34–52` at 1h); all post-Holm $p \ge 0.312$.
- **Limitations:** Transaction-price markout proxies (not midpoints/executable quotes); 100% of `R` markets also contain `A_clean` executions.

### 5.4 Stage 3A & 3B Behavioral Characterization & Predictability (`03_empirical_tables/stage3/`)
*Status: **Verified Exploratory** (`s41–s45` validation).*
- **Stage 3A (Behavioral Characterization):** Only `abs_exposure_before` in US (`p_holm = 0.00037`) and `prior_red_or_rev`, `log_time_since_prev_exec`, `exec_frag_1h` in GE survive Holm correction in training; **none** survive in Non-US. Under activity controls (`Spec3`), US `abs_exposure_before` collapses from `+0.00375` to `+0.00007` ($p = 0.885$); wallet prior USDC (`log_prior_usdc`, $\beta = +0.10$ to $+0.45$) drives accumulation patterns.
- **Stage 3B (Predictability):** `M2_flow` beats `M0` on relative rank correlation in US 1h ($\Delta\rho = +0.080$, CI `[+0.036, +0.114]`) and Non-US 1h ($\Delta\rho = +0.034$, CI `[+0.003, +0.069]`), **but** absolute $\rho$ CIs span zero (`+0.027` to `+0.037`), `M2_flow` *worsens* MAE vs. `M0` and `y_hat = 0`, `M2_all_beh - M2_flow` adds **zero** incremental value, and the 1h `Q5 - Q1` spread is `< 1 cent/share` (`0.00` cents median). **Conclusion:** Do not proceed to Stage 4 strategy backtesting.

### 5.5 Detector Coverage, Latency & Identity Rotation (`03_empirical_tables/detector_tradeoff/`)
*Status: **Verified** (Non-US strictly causal rolling detector: `53,136` wallets, `197` Non-US + `22` Pre-period markets, `833,126` executions).*
- **Full-Cohort Partition at $k = 3$ (`ROI_t`):**
  - `never_eligible_lt3_markets_traded`: `46,909` (**88.28%**) — sparse participation (median `1.0` market, `\$26.88` BUY cap).
  - `never_eligible_right_censored_lt3_resolved`: `3,776` (**7.11%**).
  - `never_eligible_zero_variance`: `111` (`0.21%`).
  - `eligible_never_detected`: `1,972` (`3.71%`).
  - `detected_p90`: **368** (**0.69%**) — median **40.42 days** to eligibility (`0.00` days Elig $\to$ `p90`), **51.5%** of executions and **52.3%** of BUY capital deployed *before* eligibility; post-`p90` stability **81.8%**.
  - **Economic Concentration:** Ever-eligible wallets (`4.40%`) drive **63.86%** of executions (**44.44%** PIT) and **57.96%** of BUY capital (**40.74%** PIT).
- **Speed–Reliability Trade-Off (`table_task2_policy_tradeoff.csv`):** Raising $k = 2 \to 10$ for `ROI_t` cuts PIT execution coverage (`48.74% -> 25.24%`), raises `p90` latency (`37.11 -> 69.63` days, conditional on eventual detection), leaves OOS $\rho$ flat (`0.140 -> 0.136`), and raises `p90`–ordinary IQR ROI gap (`+0.062 -> +0.194`). *(Note: `FINAL_VALIDATION_CHECKLIST.md` documents a discrepancy where `ADVERSARIAL_DETECTOR_TRADEOFF.md` printed slightly different `p90 Mean Gross ROI` and `Hit Rate` numbers; use `table_task2_policy_tradeoff.csv` / `FINAL_RESULTS_REFERENCE.md` values: `0.0652–0.1663` ROI and `0.798–0.569` hit rate.)*
- **Identity-Rotation Counterfactuals at $k=3$ (`table_task3_rotation_summary.csv`, `368` detected wallets):**
  - **Entered-market rotation:** Mean **6.51** total IDs (median `4.0`, max `90`) $\to$ avoids eligibility.
  - **Resolved-market rotation:** Mean **3.34** total IDs (median `3.0`, max `13`) $\to$ avoids eligibility (**48.68%** reduction vs. entered-market).
  - **Score-triggered rotation:** Mean **2.08** total IDs (median `2.0`, max `7`) $\to$ **only resets reputation *after* detection**; does not prevent initial detection.
  - **Caveat:** Mechanical counterfactuals show feasibility on historical data, not proof of real-world sybil behavior.

---

## 6. Historical Findings Not Revalidated in Phase 1E

The following findings from `PREREGISTRATION.md` and legacy `output/` reports used pre-audit `data/processed/` tables and have **not** been revalidated under `phase1b.v1` / Phase 1E:
1. **Preregistered Heterogeneity (`H2`: economics markets, `H3`: low-liquidity tercile):** Reported in legacy `milestone2_results.md`, `design2_results.md`, and `extension_nonus.md`.
2. **Workpackage 2 (`H2.1–H2.4`):** Maker adverse selection (`H2.1`), 1h realized spread (`H2.2`), resolution maker profit (`H2.3`), and taker/maker role persistence (`H2.4a/b`) in legacy `output/wp2_*.md`.
3. **Workpackage 3 (`H3.1`):** Favorite-longshot bias in legacy `output/wp3_*.md` (deprecated in `GEMINI.md` / `RESEARCH_HANDOFF.md`).
4. **Workpackages 4, 5, 6 (`WP4–WP6`):** Legacy event-time, Kyle-lambda, and GE role-skill tables in `output/wp4_*.md`, `wp5_*.md`, `wp6_*.md`.
5. **Statistical Power / MDE Simulations (`output/power.md`):** Evaluated legacy `s11`/`s14`/`s17` specifications (MDE $\rho = 0.125$ in Non-US Q1), not Phase 1E `phase1b.v1` regressions.

---

## 7. Summary of Original Hypotheses (`PREREGISTRATION.md`) & Verdicts

| Hypothesis | Original Prediction | Status / Verdict | Evidence Source |
|---|---|---|---|
| **Q1 (Non-US)** | Persistent skill ($\rho > 0$, $p < 0.05$, High–Low $> 0$) | **Supported (Fixed)** / Weakens in Rolling | `table_1e_stage1_persistence.csv` ($\rho = +0.427, p = 0.001$ fixed; $+0.020$ rolling) |
| **Q1 (US Design 1 & 2)** | Persistent skill ($\rho > 0$) | **Not Supported** | `table_1e_stage1_persistence.csv` ($\rho = -0.119, p = 0.993$ D1; $+0.050$ D2) |
| **Q1 (GE Addendum 2)** | Skill does *not* persist from May–Sep US into GE | **Inconclusive / Not Supported** (rolling) | `table_1e_stage1_persistence.csv` (rolling $\rho = +0.123, p = 0.056$; fixed-pre exploratory $+0.306$) |
| **A1 (Entry Timing)** | High-skill wallets enter *earlier* (`high - low < 0`) | **Contradicted** (enter *later*) | `table_1e_a1_b.csv` (US `+0.042`, Non-US `+0.156`, GE `+0.412`) |
| **A2 (High × Late)** | Late trades by skilled wallets are more informative | **Deprecated / Not Revived** | `RESEARCH_HANDOFF.md` / `GEMINI.md` |
| **B (Position Concentration)** | High-skill wallets split more (`build_hhi` `high - low < 0`) | **Contradicted** (higher HHI) | `table_1e_a1_b.csv` (US `+0.018`, Non-US `+0.037`, GE `+0.004`) |
| **C24h / C1h (Informativeness)** | High-skill trades predict 24h/1h price moves | **Fails to Establish** (gross `ROI_t`); *Supported* for US directional `D` in Stage 2 `v2` | `table_1e_c24h_markouts.csv` (US `-0.033`, Non-US `-0.011`); `table_persistence_v2.csv` |
| **H2 / H3 (Heterogeneity)** | Stronger in economics / low-liquidity markets | **Not Revalidated** | Legacy `output/` only |
| **WP2 (`H2.1–H2.4`)** | Maker adverse selection, spreads, role skill | **Not Revalidated** | Legacy `output/wp2_*.md` only |
| **WP3 (`H3.1` FLB)** | Favorite-longshot bias ($b - 1 > 0$) | **Deprecated / Not Revalidated** | Legacy `output/wp3_*.md` only |
| **WP4–WP5** | Event-time & Kyle-lambda microstructure | **Not Revalidated** | Legacy `output/wp4_*.md`, `wp5_*.md` only |

---

## 8. Hypothetical Theoretical Parameters (`03_empirical_tables/game_theory/`)

**All game-theoretic payoff parameters and detection-power schedules are hypothetical modeling assumptions, not empirical estimates:**
- **Baseline $2 \times 2$ Game (`ADVERSARIAL_GAME_MODEL.md`):** $E, L > 0, G > 0, c > 0, w > 0$, baseline $(d_1, d_K) = (0.75, 0.25)$, and sweep defaults $(c/L = 0.20, w/G = 0.50)$ in `table_detector_design_sweeps.csv`.
- **Endogenous $K \in \{1, 2, 4\}$ Extension:** Linear cost $\kappa > 0$ and schedule $(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$ in `table_endogenous_k_equilibria.csv` (`1,365`-point grid). **No synthetic detection-power curves for $K \in \{1, 2, 4\}$ at matched false-positive rates exist in the repository.**
- **Verified Mathematical Note:** All equilibria pass `br_gap < 1e-9` and `pytest tests/test_adversarial_game_model.py` (`8 passed`). Boundary multiplicity (`n_equilibria = 2`) and the `Pure_K2_Watch` regime (`374 / 1,365` grid points) are documented in `FINAL_RESULTS_REFERENCE.md` and `FINAL_VALIDATION_CHECKLIST.md`.

---

## 9. Figure-to-Result Mapping (`04_figures/`)

| Figure File | Corresponding Result / Table | Presentation Role |
|---|---|---|
| `final_game_figures/fig1_empirical_economic_coverage_final.{png,pdf}` | `table_task1_latency_summary.csv`, `table_task2_policy_tradeoff.csv`, `table_empirical_coverage_k3.csv` | Slide 4: Coverage, conditional latency & $k$ trade-off |
| `final_game_figures/fig2_theoretical_equilibrium_regions_final.{png,pdf}` | `ADVERSARIAL_GAME_MODEL.md` Section 2 | Slide 6: Hide-or-Watch $2 \times 2$ equilibrium regions |
| `final_game_figures/fig3_theoretical_detector_design_final.{png,pdf}` | `table_detector_design_sweeps.csv` | Slide 7: Detector-design paradox ($\partial h^*/\partial d_K > 0$) |
| `final_game_figures/fig4_theoretical_optimal_k_final.{png,pdf}` | `table_endogenous_k_equilibria.csv` | Slide 8: Endogenous $K \in \{1, 2, 4\}$ regimes |
| `stage1_phase1e/phase1e_persistence.png` | `table_1e_stage1_persistence.csv` | Slide 2: Corrected Stage 1 persistence |
| `detector_tradeoff/fig1_detection_latency_and_pre_elig_activity.png` | `table_task1_latency_summary.csv` | Supplementary: Pre-eligibility activity & latency |
| `detector_tradeoff/fig2_speed_vs_oos_performance.png` | `table_task2_policy_tradeoff.csv` | Supplementary: Speed vs. OOS performance |
| `detector_tradeoff/fig3_identity_rotation_vs_min_history.png` | `table_task3_rotation_summary.csv` | Slide 5: Identity-rotation counterfactuals |
| `stage3/fig_stage3_results.png` | `table_stage3a_behavioral_characterization.csv`, `table_stage3b_predictability.csv` | Supplementary: Stage 3A/3B overview |
| `stage3/fig_stage3_validation.png` | `table_stage3b_predictive_performance.csv`, `table_stage3b_incremental_inference.csv` | Supplementary: Stage 3B CIs & incremental inference |
| `stage3/fig_stage3_validation_diagnostics.png` | `table_stage3a_confounding_controls.csv`, `table_stage3b_signal_quantiles.csv` | Supplementary: Activity confounding & `<1¢` spread |

---

## 10. Relevant Academic References & Citations

From `PREREGISTRATION.md` and `STAGE_3_RESULTS.md` / `STAGE_3_VALIDATION.md`:
1. **Glosten, L. R., & Milgrom, P. R. (1985).** Bid, ask and transaction prices in a specialist market with heterogeneously informed traders. *Journal of Financial Economics*, 14(1).
2. **Kyle, A. S. (1985).** Continuous auctions and insider trading. *Econometrica*, 53(6).
3. **Holden, C. W., & Subrahmanyam, A. (1992).** Long-lived private information and imperfect competition. *Journal of Finance*, 47(1).
4. **Chen, Y., Dimitrov, S., Sami, R., Reeves, D. M., Pennock, D. M., Hanson, R. D., Fortnow, L., & Gonen, R. (2010).** Gaming prediction markets: Equilibrium strategies with a market maker. *Algorithmica*, 58(4).
5. **Cameron, A. C., Gelbach, J. B., & Miller, D. L. (2011).** Robust inference with multiway clustering. *Journal of Business & Economic Statistics*, 29(2), 238–249. *(Used for Stage 3 two-way `(wallet, event_slug)` cluster-robust SEs.)*
6. **Nechepurenko (2026)**, as cited in the original ECE473 project proposal (`PREREGISTRATION.md`).

---

## 11. Remaining Blockers, Missing Items & Scientific Concerns

1. **Missing Game Screenshots:** Automated browser screenshots of `05_interactive_game/catch_me_if_you_can_v2.html` in Demonstration and Blind Challenge modes could not be captured because Chrome DevTools remote debugging (`DevToolsActivePort`) was not active on the host machine. Open `catch_me_if_you_can_v2.html` locally in any browser to capture screenshots of both modes if needed for slides.
2. **Adversarial Tournament Results:** Not completed / not present in the repository.
3. **Public Game URL:** Not deployed publicly (only the standalone local HTML file `catch_me_if_you_can_v2.html` exists).
4. **Scientific & Data Limitations:**
   - Unobserved fees, off-book maker rewards, external transfers, splits/merges, and redemptions (gross ROI $\ne$ net profit).
   - Transaction-price markouts are noisy proxies rather than order-book midpoints or executable quotes.
   - `p90` is a relative top-decile rank cutoff, not a calibrated 10% false-positive rate.
   - Stage 2 `R` (reactive) sparsity (`0–52` wallets) prevents separating anticipatory from reactive specialization.
   - Stage 4 (strategy replication) and empirical estimation of $L$ and $(d_1, d_K)$ remain unimplemented future work.
