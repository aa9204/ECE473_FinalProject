# Stage 2 Results: Anticipatory vs. Reactive Trading Skill

**Runner:** `src/s35_stage2_analysis.py`
**Tables:** `output/stage2/table_{coverage,skill_persistence,cross_skill_matrix,wallet_profiles,robustness}.csv`
**Label:** All Stage 2 hypotheses (`H2a`, `H2b`, `H2c`) and 2×2 wallet profiles are **exploratory** analyses.

---

## 1. Coverage & Diagnostics (`table_coverage.csv`)

| Sample | Executions | Exp-Inc Execs | Markets / Events | `p_pre` Match | `A_1h` Match | `A_24h` Match | `theta_1h` (p90) | Events (1h) | Reactive Responses | Momentum Share | Delay p50 (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| US | 492,231 | 332,968 | 134 / 74 | 60.0% | 32.1% | 29.8% | 0.080 | 493 | 32,141 | 49.7% | 1,467 |
| Non-US | 833,126 | 590,499 | 197 / 99 | 59.0% | 38.0% | 39.7% | 0.036 | 2,349 | 66,100 | 48.1% | 1,664 |
| GE | 259,191 | 162,704 | 120 / 85 | 52.8% | 22.5% | 17.0% | 0.170 | 200 | 16,074 | 49.5% | 1,562 |

- **Own-execution exclusion:** 100% of evaluated executions had the wallet's own `tx_hash` (maker and taker sides) excluded from reference-price matching. Zero-variance exclusions were `0` across all samples.
- **Wallet eligibility (24h, `min_n = 5`):**
  - **US:** `510` anticipatory-eligible (`7,090` excluded for `< 5` markets), `10` reactive-eligible (`495` excluded), `10` jointly eligible. Strict PIT chronology reduced evaluation executions from `174,175` to `61,890` (anticipatory) and `24,830` to `1,775` (reactive).
  - **Non-US:** `366` anticipatory-eligible (`10,660` excluded), `81` reactive-eligible (`2,405` excluded), `81` jointly eligible.
  - **GE:** `158` anticipatory-eligible (`753` excluded), **`0` reactive-eligible at 24h** (`9` excluded for `< 5` markets; `0` evaluation reactive executions survived strict PIT chronology at 24h). GE's reactive bottleneck stems from sparse 24h intramarket price matching (`17.0%`), a high training `theta_1h` (`0.170`), and late market concentration. At `h = 1h`, GE retains `60` anticipatory and `34` reactive wallets out of sample.

## 2. Persistence & Cross-Dimensional Tests (`table_skill_persistence.csv`, `table_cross_skill_matrix.csv`)

### Within-Dimension & Contemporaneous Results (Exploratory)

| Sample | Horizon | Hypothesis | Wallets | Spearman `rho` | 95% Event-Block CI | Finite Perm `p` | High–Low Gap |
|---|---:|---|---:|---:|---:|---:|---:|
| US | 24h | H2a (A persistence) | 286 | +0.314 | [+0.128, +0.357] | 0.001 | +0.014 |
| US | 24h | H2b (R persistence) | 5 | -0.100 | [-0.800, +0.700] | 0.596 | +0.010 |
| US | 1h | H2a (A persistence) | 249 | +0.278 | [+0.123, +0.362] | 0.001 | +0.021 |
| US | 1h | H2b (R persistence) | 37 | +0.336 | [+0.079, +0.488] | 0.028 | +0.037 |
| Non-US | 24h | H2a (A persistence) | 157 | +0.155 | [-0.012, +0.209] | 0.026 | +0.018 |
| Non-US | 24h | H2b (R persistence) | 41 | -0.022 | [-0.283, +0.164] | 0.539 | -0.020 |
| Non-US | 1h | H2a (A persistence) | 144 | +0.202 | [+0.113, +0.289] | 0.013 | +0.008 |
| Non-US | 1h | H2b (R persistence) | 52 | +0.125 | [-0.035, +0.294] | 0.195 | +0.007 |
| GE | 24h | H2a (A persistence) | 40 | -0.044 | [-0.341, +0.303] | 0.589 | +0.060 |
| GE | 1h | H2a (A persistence) | 60 | -0.040 | [-0.208, +0.253] | 0.622 | -0.026 |
| GE | 1h | H2b (R persistence) | 34 | -0.011 | [-0.295, +0.307] | 0.523 | +0.008 |

- **Contemporaneous training correlation (`H2c_contemp_A_vs_R`):** Strongly positive at `1h` across all samples (`US +0.838`, `Non-US +0.733`, `GE +0.773`, all `p = 0.001`) and at `24h` in Non-US (`+0.399`, `p = 0.001`, `n = 81`), reflecting shared market-level exposure.
- **3×2 Out-of-Sample Matrix (24h):**
  - **US:** `S_A -> Future A` (`+0.314`, `p = 0.001`, `n = 286`) outperforms `S_R -> Future A` (`-0.467`, `n = 9`; paired bootstrap diff `+0.867`, CI `[+0.383, +1.167]`). Stage 1 `ROI_t -> Future A` is `+0.138` (`p = 0.009`, `n = 358`).
  - **Non-US:** Both `S_A` (`+0.155`, `p = 0.059` two-sided, `n = 157`) and `ROI_t` (`+0.181`, `p = 0.008`, `n = 185`) positively predict `Future A` (paired `(A->A)-(R->A)` diff `+0.275`, CI `[-0.085, +0.394]`, `n = 50`). Neither `S_A` (`+0.179`), `S_R` (`-0.022`), nor `ROI_t` (`-0.050`) significantly predicts `Future R`.
  - **GE:** `S_A -> Future R` is negative (`-0.511`, `n = 20`); `ROI_t -> Future A` is `-0.333` (`n = 8`).

## 3. Wallet Profiles & Robustness (`table_wallet_profiles.csv`, `table_robustness.csv`)

- **Non-US 2×2 Profiles (`n = 81`):** `High-A / High-R` (26 wallets, 32.1%) and `High-A / Low-R` (15 wallets, 18.5%) both earn positive `mean_future_A` (`+0.0049` and `+0.0028`), while `Low-A / High-R` (15 wallets, 18.5%) and `Low-A / Low-R` (25 wallets, 30.9%) earn negative `mean_future_A` (`-0.0158` and `-0.0180`). `High-A / Low-R` has the highest `mean_eval_roi` (`+0.147`).
- **Trend-control regression:** Market-FE regression of `A_24h` on aligned `prior_move_1h` yields negative/null coefficients in US (`-0.136`, `t = -1.96`) and Non-US (`-0.053`, `t = -0.39`), indicating `A_24h` is not mechanically driven by short-horizon momentum.
- **Robustness:** US `H2a` persists under `min_n = 3` (`+0.199`, `p = 0.001`), execution-price markout (`+0.287`, `p = 0.001`), and `30m/4h` tolerances (`+0.240`, `p = 0.001`). Non-US `H2a` persists under `min_n = 3` (`+0.146`, `p = 0.019`) but attenuates under `30m/4h` tolerances (`-0.008`).

## 4. Limitations

1. All price proxies are transaction-based, not order-book midpoints or executable quotes.
2. Small reactive sample sizes at 24h (`n = 5` US, `n = 41` Non-US, `n = 0` GE) limit statistical power for `H2b` and paired cross-skill comparisons.
3. Market-level `M(m, t, L)` events proxy information arrival via price jumps without external news timestamps.
