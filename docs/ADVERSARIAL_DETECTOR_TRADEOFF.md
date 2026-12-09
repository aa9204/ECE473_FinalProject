# Adversarial Detector Trade-Off: Latency, Policy Reliability, Identity Rotation, and Detector Disagreement

> **Partly superseded (submission cleanup, 2026-12-09).** In the §2 table, the `p90` Mean Gross ROI and `p90` Hit Rate
> columns do not match the committed table they describe (e.g. `roi_t`, k = 3: 0.089 / 0.894 here vs 0.065 / 0.765 in the CSV).
> Use the canonical CSVs — [`table_task1_latency_summary.csv`](../output/adversarial/detector_tradeoff/table_task1_latency_summary.csv),
> [`table_task2_policy_tradeoff.csv`](../output/adversarial/detector_tradeoff/table_task2_policy_tradeoff.csv),
> [`table_task3_rotation_summary.csv`](../output/adversarial/detector_tradeoff/table_task3_rotation_summary.csv) — and
> [`FINAL_RESULTS_REFERENCE.md`](FINAL_RESULTS_REFERENCE.md) §3–4, which match them. The tables reproduce exactly
> ([`table_repro_detector_comparison.csv`](../output/report_extensions/repro/table_repro_detector_comparison.csv)).
> The `eb_skill` k = 3 row is affected by the empirical-Bayes tie bug (see the README's Known issues).

**Date:** 2026-12-03  
**Sample:** Non-US cohort (197 Non-US markets, 833,126 executions, 53,136 wallets; Pre-period 22 markets included in rolling history and prior estimation, matching Phase 1C/1E). Existing Stage 1–3 analyses are unmodified.

---

## 1. Full-Cohort Detection Latency & Right-Censoring Audit (Task 1)

Using strictly point-in-time histories (`outcome_available_ts < decision_ts`, `closed_ts` preferred with `resolution_ts` fallback, never `end_ts`) and contemporaneous 90th-percentile (`p90`) `ROI_t` thresholds computed at each of the 199 unique market-resolution states, the 53,136 Non-US wallets partition into five mutually exclusive groups under `min_markets = 3`:

| Wallet Status | Wallets | Share | Median Total Execs / Mkts | Median Days to Elig (`n>=3`) | Median Pre-Elig Execs / Mkts | Median Pre-Elig BUY Cap (USDC) | Median Pre-Elig Share (Execs / Cap) | Median Days Elig → `p90` | Mean Post-`p90` Stability |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `never_eligible_lt3_markets_traded` | 46,909 | 88.28% | 2.0 / 1.0 | — | 2.0 / 1.0 | 26.88 | 100% / 100% | — | — |
| `never_eligible_right_censored_lt3_resolved` | 3,776 | 7.11% | 8.0 / 3.0 | — | 8.0 / 3.0 | 45.41 | 100% / 100% | — | — |
| `never_eligible_zero_variance` | 111 | 0.21% | 16.0 / 8.0 | — | 16.0 / 8.0 | 7.86 | 100% / 100% | — | — |
| `eligible_never_detected` | 1,972 | 3.71% | 36.0 / 7.0 | 45.70 | 19.0 / 4.0 | 143.63 | 61.1% / 60.0% | — | — |
| `detected_p90` | 368 | 0.69% | 19.0 / 7.0 | 40.42 | 8.0 / 4.0 | 69.49 | 51.5% / 52.3% | **0.00** | **81.8%** |

**Key findings:**
- **Minimum-history latency dominates across the entire cohort:** Among the 368 `detected_p90` wallets, median time from first trade to eligibility (`n >= 3`) is **40.42 days** (mean **60.85 days**), whereas median time from eligibility to `p90` detection is **0.00 days**. Over half of their observed executions (**51.5%**) and gross BUY capital (**52.3%**) occur *before* eligibility.
- **Right censoring & pre-sample left truncation:** Exactly **3,776 wallets** (7.11%) trade $\ge 3$ markets but never reach 3 resolved markets before their last observed execution (right-censored / concurrent resolution). In addition, observed histories are left-truncated to the 219 `Pre + Non-US` markets; any trading outside these markets prior to a wallet's first observed trade is unobserved.
- **Contemporaneous threshold verification:** All `p90` thresholds are computed strictly from wallets with `n_markets_pit >= k` at `outcome_available_ts < t`, verified by synthetic chronological tests in [test_adversarial_detector_tradeoff.py](../tests/test_adversarial_detector_tradeoff.py).

See [table_task1_latency_summary.csv](../output/adversarial/detector_tradeoff/table_task1_latency_summary.csv) and [Figure 1](../output/adversarial/detector_tradeoff/figures/fig1_detection_latency_and_pre_elig_activity.png).

---

## 2. Detection Speed–Reliability Trade-Off (Task 2)

We compare `ROI_t`, `eb_skill`, and `raw_mean_roi` across `min_markets` $k \in \{2, 3, 5, 10\}$ on both their **full policy-specific samples** and the **common eligible sample** ($n_{\text{pit}} \ge 10$ with finite `ROI_t`). Because true skill is unobservable, we report out-of-sample future-performance proxies (`gross_roi`, bounded `hit_rate`, and bounded `terminal_markout`) rather than labeling errors as true false positives.

| Scope | Estimator | `k` | Scored Wallets | Detected (`p90`) | Median Days to `p90` | Post-`p90` Stability | OOS Spearman $\rho$ (Gross ROI) | `p90` Mean Gross ROI | `p90` Hit Rate | `p90` − Ordinary IQR ROI Gap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full | `roi_t` | 2 | 3,299 | 479 | 37.11 | 77.7% | 0.140 | 0.088 | 0.892 | +0.062 |
| Full | `roi_t` | 3 | 2,340 | 368 | 45.17 | 81.8% | 0.138 | 0.089 | 0.894 | +0.065 |
| Full | `roi_t` | 5 | 1,378 | 206 | 56.78 | 82.8% | 0.134 | 0.141 | 0.878 | +0.109 |
| Full | `roi_t` | 10 | 644 | 83 | 69.63 | 81.2% | 0.136 | 0.168 | 0.867 | +0.194 |
| Full | `eb_skill` | 2 | 3,549 | 674 | 39.54 | 79.3% | 0.175 | 0.251 | 0.678 | +0.270 |
| Full | `eb_skill` | 3 | 2,227 | 1,740* | 89.00* | 99.2%* | 0.030* | 0.063* | 0.619* | +0.057* |
| Full | `eb_skill` | 5 | 1,331 | 245 | 82.73 | 74.7% | 0.178 | 0.451 | 0.680 | +0.452 |
| Full | `eb_skill` | 10 | 631 | 246 | 82.68 | 68.5% | 0.142 | 0.118 | 0.611 | +0.151 |
| Full | `raw_mean_roi` | 2 | 3,549 | 568 | 38.16 | 83.6% | 0.171 | 0.295 | 0.720 | +0.309 |
| Full | `raw_mean_roi` | 3 | 2,451 | 373 | 52.54 | 84.0% | 0.178 | 0.315 | 0.722 | +0.342 |
| Full | `raw_mean_roi` | 5 | 1,439 | 231 | 68.17 | 83.5% | **0.189** | 0.369 | 0.735 | +0.402 |
| Full | `raw_mean_roi` | 10 | 671 | 101 | 81.52 | 83.0% | 0.185 | 0.415 | 0.744 | **+0.488** |
| Common (`n>=10`) | `roi_t` | 10 | 644 | 83 | 69.63 | 81.2% | 0.136 | 0.168 | 0.867 | +0.194 |
| Common (`n>=10`) | `eb_skill` | 5 | 1,331 | 245 | 82.73 | 74.7% | **0.127** | 0.452 | 0.674 | **+0.502** |
| Common (`n>=10`) | `raw_mean_roi` | 10 | 671 | 101 | 81.52 | 83.0% | 0.117 | 0.422 | 0.749 | +0.488 |

*\*Note on `eb_skill` at `k = 3`:* During early timestamps when the Pre-period prior has zero estimated between-wallet variance ($\hat{\tau}_t^2 = 0$), `eb_skill` collapses to the constant prior mean $\hat{\mu}_t$ for all eligible wallets, causing `eb_skill >= p90` to flag **all** eligible wallets (`1,740` detected) and degrading OOS $\rho$ to `0.030`.

**Trade-off takeaways:**
- Raising $k$ from 2 to 10 roughly **doubles detection latency** (37.1 $\to$ 69.6 days for `ROI_t`; 38.2 $\to$ 81.5 days for `raw_mean_roi`) and cuts wallet coverage by **~80%** (3,299 $\to$ 644 for `ROI_t`), while increasing `ROI_t`'s `p90`–ordinary ROI gap from `+0.062` to `+0.194`.
- `ROI_t` selects wallets with **very high hit rates** (`0.867–0.894`) but **lower future gross ROI** (`0.088–0.168`) than `raw_mean_roi` (`0.295–0.415`, hit rate `0.720–0.744`) because `ROI_t` rewards low-variance near-certainty bets.

Full results are in [table_task2_policy_tradeoff.csv](../output/adversarial/detector_tradeoff/table_task2_policy_tradeoff.csv) and [Figure 2](../output/adversarial/detector_tradeoff/figures/fig2_speed_vs_oos_performance.png).

---

## 3. Mechanical Reputation-Resetting Benchmark (Task 3)

Across all **368 wallets** detected at $k=3$ (mean `12.56` markets traded), we simulate three chronological identity-rotation policies that preserve complete market-position histories, timestamps, prices, quantities, and aggregate gross PnL:
1. **Entered-market rotation (avoids eligibility):** Rotate after $k-1$ entered markets.
2. **Resolved-market rotation (avoids eligibility):** Rotate when $k-1$ markets have resolved before the next entry.
3. **Score-triggered rotation (avoids high-skill classification among eligible wallets):** Rotate only after reaching $n \ge k$ resolved markets *and* crossing contemporaneous `p90` `ROI_t`.

| `k` | Entered Rotation (Median / Mean / Max IDs) | Resolved Rotation (Median / Mean / Max IDs) | Score-Triggered Rotation (Median / Mean / Max IDs) |
|---:|---|---|---|
| 2 | 8.0 / 12.56 / 179 | 4.0 / 4.81 / 18 | 2.0 / 1.86 / 6 |
| 3 | 4.0 / 6.51 / 90 | 3.0 / 3.34 / 13 | 2.0 / 2.08 / 7 |
| 5 | 2.0 / 3.51 / 45 | 2.0 / 2.21 / 9 | 1.0 / 1.55 / 6 |
| 10 | 1.0 / 1.82 / 20 | 1.0 / 1.40 / 6 | 1.0 / 1.21 / 4 |

**Key distinction:** Avoiding *eligibility* via entered-market rotation is costly for high-frequency wallets (up to 90–179 identities at $k=2,3$), whereas **resolved-market rotation** exploits resolution delays to cut the worst-case burden by ~7× (max 13 at $k=3$). Avoiding *high-skill classification* (score-triggered) requires only **2.08 identities on average** at $k=3$. See [table_task3_rotation_summary.csv](../output/adversarial/detector_tradeoff/table_task3_rotation_summary.csv) and [Figure 3](../output/adversarial/detector_tradeoff/figures/fig3_identity_rotation_vs_min_history.png).

---

## 4. Investigation of Detector Disagreement (Task 4)

Inspecting the **5 high-`ROI_t` wallets not detected by `eb_skill` (even at `p80`)** from our preflight:

| Wallet | Hist Mkts | Hist Mean ROI | Hist SD ROI | Hist Capital (USDC) | Hist Gross PnL (USDC) | Median Entry Price | `p0 >= 0.95` or `<= 0.05` | Taker Share | Closed-Out Share | Median `entry_life` | Top-1 PnL Share | Fut Mkts / ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `0xc560..adba` | 7 | 0.0107 | 0.0008 | 55.34 | 0.60 | 0.963 | 70.6% | 0.0% | 100% | **0.973** | 0.216 | 2 / 0.0102 |
| `0x2c45..4790` | 15 | 0.0011 | 0.0003 | 2,096.83 | 2.42 | **0.999** | **100.0%** | 46.2% | 0% | **0.997** | 0.255 | 6 / 0.0016 |
| `0x01ed..ca5f` | 15 | 0.0011 | 0.0003 | 27,274.77 | 30.21 | **0.999** | **100.0%** | 70.2% | 0% | **0.997** | 0.385 | 1 / 0.0010 |
| `0xa739..e31a` | 6 | 0.0099 | 0.0026 | 60.36 | 0.65 | 0.973 | 77.3% | 0.0% | 100% | **0.962** | 0.515 | 2 / 0.0102 |
| `0xc41a..1ca0` | 5 | 0.3730 | 0.1022 | 24.99 | 9.32 | 0.703 | 0.0% | 0.0% | 20% | **0.934** | 0.264 | 0 / — |

**Observable mechanisms:**
1. **Near-resolution + near-certainty trading (Pairs 5 & 6, ~0.1% ROI):** Both `0x2c45..4790` and `0x01ed..ca5f` enter in the **final 0.3% of market life** (`median entry_life = 0.997`), exclusively buy (`100% BUY`) at **`0.998–0.999`** (`100%` of executions at `p0 >= 0.95` or `<= 0.05`), and **hold to resolution** (`0% closed_out`). Their ~0.1% ROI has near-zero SD (`0.0003`), inflating `ROI_t` above 13, whereas `eb_skill` shrinks their 0.1% mean ROI below `p80`.
2. **Near-resolution maker spread capture (Pairs 3 & 8, ~1.0% ROI):** `0xc560..adba` and `0xa739..e31a` are **100% makers** (`taker_share = 0.0%`) who **close out 100% of positions** prior to resolution in the final 3–4% of market life (`entry_life = 0.962–0.973`) at prices around `0.96–0.97`.
3. **Small-sample Pre-period shrinkage (Pair 9, `0xc41a..1ca0`):** Not a 0.1%-ROI strategy (`mean_roi = 0.373`), it traded 5 Pre-period markets as a 100% maker (`entry_life = 0.934`) and ceased Non-US trading before `eb_skill` overcame prior shrinkage.

See [table_task4_detector_disagreement.csv](../output/adversarial/detector_tradeoff/table_task4_detector_disagreement.csv).
