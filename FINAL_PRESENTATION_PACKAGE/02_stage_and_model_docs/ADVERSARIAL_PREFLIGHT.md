# Adversarial Preflight: Audit of Stage 1 Skill Detection and Wallet Case Studies

**Date:** 2026-12-03  
**Scope:** Exploratory audit of existing Stage 1 skill detection (`ROI_t` and rolling `eb_skill`) on the Non-US (+ Pre-period) cohort. Existing Stage 1–3 analyses and outputs are unmodified; no full game-theoretic model or copy-trading policy is implemented.

## 1. Audit of the Existing Stage 1 Detector

### 1.1 Exact `ROI_t` and Empirical-Bayes (`eb_skill`) Formulas

Two related historical skill estimators exist in the Stage 1 pipeline:

1. **Original Stage 1 `ROI_t` (`skill_t` in `src/s07_build_measures.py`, `src/s17_nonus.py`, `src/s34_phase1e_estimator_robustness.py`):**
   $$\text{ROI}_t(w, t) = \frac{\bar{r}_{w,t}}{s_{w,t} / \sqrt{n_{w,t}}}$$
   where $r_{w,m} = \text{gross\_pnl}_{w,m} / \text{gross\_capital}_{w,m}$ is the per-market gross position ROI for wallet $w$ in eligible market $m$ (one observation per `(wallet, condition_id)` with `complete == True` and `gross_capital > 0`), $n_{w,t}$ is the count of distinct resolved markets strictly before $t$, $\bar{r}_{w,t} = \frac{1}{n_{w,t}}\sum_{m} r_{w,m}$, and $s_{w,t}$ is the sample standard deviation (`ddof=1`).

2. **Corrected Phase 1C/1E Empirical-Bayes Score (`eb_skill` in `src/s31_dynamic_skill.py`):**
   $$\text{eb\_skill}_{w,t} = \hat{\mu}_t + \frac{\hat{\tau}_t^2}{\hat{\tau}_t^2 + s_{w,t}^2 / n_{w,t}}\left(\bar{r}_{w,t} - \hat{\mu}_t\right)$$
   where $\hat{\mu}_t$ is the unweighted cross-sectional mean of eligible wallet means in the prior pool at time $t$, and $\hat{\tau}_t^2 = \max\left(0, \text{Var}(\bar{r}_{\cdot, t}) - \text{Mean}(s_{\cdot,t}^2 / n_{\cdot,t})\right)$ is the estimated between-wallet prior variance.

### 1.2 Minimum Historical Market Requirements

- **Fixed estimation split** (`s07_build_measures.py`, `s17_nonus.py`, `s31_dynamic_skill.py::fixed_pre_skill`, `s34_phase1e_estimator_robustness.py`): requires **$n \ge 5$** distinct eligible resolved markets.
- **Rolling point-in-time** (`s31_dynamic_skill.py::rolling_skill_scores`, `s33_phase1e_results.py`, `s34_phase1e_estimator_robustness.py`): requires **$n \ge 3$** distinct eligible resolved markets.

### 1.3 Zero-Variance and Insufficient-History Handling

- **Insufficient history ($n < \text{min\_markets}$):** Excluded (`NaN` in rolling CSVs, dropped in fixed tables).
- **Zero-variance / near-zero variance ($s_{w,t} \le 10^{-12}$):**
  - Under **`ROI_t`**: `sd` is masked (`sd > 0` in `s07`; `sd > 1e-12` in `s34`), so `ROI_t` is **undefined (`NaN`)** and the wallet is dropped from scoring. (In the Phase 1E Non-US fixed comparison, 30 of 266 EB-eligible wallets had undefined `ROI_t`.)
  - Under **`eb_skill`**: `roi_variance` is clipped at `0.0`, giving `sampling_variance = 0.0`. Whenever $\hat{\tau}_t^2 > 0$, reliability $\hat{\tau}_t^2 / (\hat{\tau}_t^2 + 0) = 1.0$, so **zero-variance wallets receive zero shrinkage** (`eb_skill = raw_mean_roi`).

### 1.4 Outcome Availability Timing

- In `s31_dynamic_skill.py::outcome_available_ts`, `closed_ts` is preferred, `resolution_ts` is used only as fallback, and scheduled `end_ts` is **never** used.
- Eligibility enforces the **strict inequality** `outcome_available_ts < decision_ts`; same-timestamp resolutions are excluded.

### 1.5 Rankings, Thresholds, and Score Dynamics

- **Percentile vs. absolute thresholds:** Primary Stage 1 classifications (`s07`, `s17`, `s33`) use **percentile ranking (terciles)** via `pd.qcut(score.rank(method="first"), 3, labels=["low", "mid", "high"])` (top 33.3%), while `s17_nonus.py` also tests an **absolute threshold** (`skill_t >= 1.645` vs. `<= -1.645`) and `s34` inspects top-decile overlap (`>= 0.90` quantile).
- **Important gap:** The rolling detector (`s31_dynamic_skill.py` / `output/phase1c/non_us_rolling_skill_point_in_time_v2.csv`) has **no explicit high-skill threshold** and does **not** compute cross-sectional ranks. Accordingly, Section 4 below uses clearly labeled illustrative percentile thresholds of **80%, 90%, and 95%** (alongside `ROI_t >= 1.645`).
- **Score dynamics as markets resolve:**
  - `ROI_t` scales with $\sqrt{n}$ if mean and SD are stable; a single outlier loss inflates $s_{w,t}$ and collapses `ROI_t`, whereas repeated tiny-variance wins (e.g., buying near $0.999$) inflate `ROI_t` dramatically.
  - `eb_skill` shrinks toward $\hat{\mu}_t$ when $n$ is small or $s_{w,t}^2$ is large, moving toward $\bar{r}_{w,t}$ as $n$ grows; $\hat{\mu}_t$ and $\hat{\tau}_t^2$ step only when a prior-pool market resolves (12 distinct prior states in `non_us_rolling_skill_point_in_time_v2.csv`).

### 1.6 Sufficiency of Existing Rolling Outputs

`output/phase1c/non_us_rolling_skill_point_in_time_v2.csv` (684,305 rows; 53,136 wallets; 194,109 scored rows across 2,227 wallets) is **not sufficient by itself** to reconstruct the detector's decisions over time because it omits:
1. `ROI_t` and `roi_variance` / `sampling_variance`,
2. Trade/execution context (`condition_id`, `role`, `position_action`, `usdc`, `price`, `exposure_after`, `position_episode_id`),
3. Cross-sectional ranks/percentiles at each timestamp `t` (rows exist only at each wallet's own fill timestamps, not across the full cross-section at `t`), and
4. Score updates at market-resolution timestamps when the wallet did not trade.

Our reconstruction in `src/adversarial_preflight.py` resolves these gaps using `phase1b.v1` `executions.csv.gz` and `positions.csv.gz`, matching `non_us_rolling_skill_point_in_time_v2.csv` on all 733 overlapping scored rows to within $2.78 \times 10^{-17}$ (`n_markets` difference `0`).

---

## 2. Wallet Case-Study Selection

- **Sample & Cutoff:** Non-US + Pre-period universe (`Pre` 22 markets + `Non-US` 197 markets, matching `s31_dynamic_skill.py`), with historical cutoff at the **40% Non-US outcome-availability quantile** (`cutoff_ts = 1776055641.8`, **2026-04-13 04:47:22 UTC**; 79 Non-US + 22 Pre-period markets resolved strictly before cutoff).
- **Eligibility & Selection:** Strictly using positions with `outcome_available_ts < cutoff_ts`, `complete == True`, `gross_capital > 0`, `n_hist_markets >= 5`, and finite `ROI_t` ($N = 965$ eligible wallets, `ROI_t` IQR `[-1.318, 1.103]`):
  - **10 High-`ROI_t` wallets:** Top 10 by `ROI_t` at `cutoff_ts` (no future profitability or future activity filtering).
  - **10 Matched ordinary wallets:** 1-to-1 nearest neighbors without replacement from the `ROI_t` IQR `[-1.318, 1.103]`, minimizing Euclidean distance on standardized `(log1p(n_hist_markets), log1p(hist_n_exec), log1p(hist_capital))`.
- **Selection Limitations:**
  1. `ROI_t` favors near-certainty / bond-like positions (`hist_mean_roi` as low as `0.0010` with tiny variance), whereas `eb_skill` penalizes low mean ROI.
  2. Four of the top 10 wallets (`pair_id` 1, 2, 9, 10) have `0` post-cutoff Non-US markets, limiting post-cutoff observation for those four but directly illustrating short-lived/non-recurring wallet lifecycles.
  3. All accounting is **observed-trade-history only** (`accounting_complete = 0` across `phase1b.v1` because external transfers, splits, merges, redemptions, and rewards are not verified; missing fees are not zero).

Full selection details are in [table_wallet_selection.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/table_wallet_selection.csv).

---

## 3. Reconstructed Timelines & Detection Vulnerability

Execution-level timelines (1,281 executions across the 20 wallets) are saved in [table_wallet_case_studies.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/table_wallet_case_studies.csv), and wallet-level detection metrics are in [table_detection_timeline.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/table_detection_timeline.csv).

### 3.1 Summary of High-`ROI_t` Wallets (Illustrative 90th Percentile `ROI_t` Threshold)

| Pair | Wallet | Hist Mkts | Fut Mkts | Hist `ROI_t` | Mean ROI | Days to `n>=3` | Days to `p90` | Pre-`p90` Execs / Mkts | Pre-`p90` Buy Cap (USDC) | Post-`p90` Stability | Top-1 PnL Share | LOO Max `ROI_t` Drop | Largest Mkt Before `p90`? |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | `0x31a8..0936` | 5 | 0 | 73.32 | 0.0010 | 8.89 | 8.89 | 12 / 5 | 808.28 | 100% | 0.411 | 14.46 | Yes |
| 2 | `0xa870..2cd1` | 8 | 0 | 42.72 | 0.3030 | 36.12 | 36.12 | 9 / 4 | 110.76 | 100% | 0.229 | 5.51 | Yes |
| 3 | `0xc560..adba` | 7 | 2 | 34.68 | 0.0107 | 37.77 | 37.77 | 16 / 4 | 33.36 | 100% | 0.216 | 5.38 | Yes |
| 4 | `0xd25b..9f3d` | 6 | 26 | 27.97 | 0.0010 | 3.17 | 3.26 | 37 / 15 | 37,824.55 | 100% | 0.303 | 4.50 | No |
| 5 | `0x2c45..4790` | 15 | 6 | 15.26 | 0.0011 | 86.66 | 86.66 | 20 / 9 | 1,572.48 | 100% | 0.255 | 0.95 | Yes |
| 6 | `0x01ed..ca5f` | 15 | 1 | 13.59 | 0.0011 | 26.30 | 26.30 | 29 / 7 | 7,820.61 | 100% | 0.385 | 0.87 | No |
| 7 | `0x1b0d..b018` | 5 | 3 | 11.12 | 0.0117 | 25.73 | 25.73 | 4 / 4 | 229.38 | 100% | 0.316 | 2.24 | Yes |
| 8 | `0xa739..e31a` | 6 | 2 | 9.14 | 0.0099 | 37.72 | 37.72 | 16 / 4 | 42.32 | 100% | 0.515 | 1.72 | Yes |
| 9 | `0xc41a..1ca0` | 5 | 0 | 8.16 | 0.3730 | 15.77 | 15.77 | 3 / 3 | 14.99 | 100% | 0.264 | 1.88 | Yes |
| 10 | `0x465a..ca63` | 7 | 0 | 7.99 | 0.0011 | 49.83 | 49.83 | 3 / 3 | 1,151.25 | 100% | 0.543 | 1.00 | Yes |

### 3.2 Key Empirical Vulnerabilities

1. **Detection latency is almost entirely driven by minimum-history eligibility (`n >= 3`), not score accumulation:** Nine of 10 high-`ROI_t` wallets cross `p90` at the **exact timestamp** they first become eligible (`n >= 3`), and the 10th (`0xd25b..9f3d`) crosses 2.1 hours later. Eligibility latency ranges from **3.17 to 86.66 days** (median 31.0 days).
2. **Substantial pre-detection activity and capital:** Before `p90` detection, high-`ROI_t` wallets complete **3 to 37 executions** across **3 to 15 markets**, committing **$14.99 to $37,824.55** in gross BUY capital. For **8 of 10** wallets, their **single largest-capital market** is entered *before* `p90` detection.
3. **High post-detection stability:** Once detected at `p90`, all 10 high-`ROI_t` wallets remain above `p90` for **100%** of subsequent eligible executions (`0` exits below `p90`). None of the 10 matched ordinary wallets ever cross `p90` (or `p80`).
4. **Sharp divergence between `ROI_t` and `eb_skill`:** Five of the 10 high-`ROI_t` wallets (Pairs 3, 5, 6, 8, 9) are **never detected by `eb_skill` even at `p80`** because `ROI_t` rewards tiny-variance, 0.1%-ROI strategies whereas `eb_skill` shrinks toward the prior mean.
5. **Insufficient history vs. genuinely low skill:** Matched ordinary wallets become eligible on comparable timescales (2.37 to 79.30 days) and remain stably in the ~40th–75th percentiles (`ROI_t` in `[-1.22, +0.90]`), clearly distinct from pre-eligibility `insufficient_history` rows.

---

## 4. Visualizations

- [Figure 1: Point-in-Time ROI_t Percentile Timelines](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/figures/fig1_skill_score_timelines.png)
- [Figure 2: Cumulative Gross PnL Timelines](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/figures/fig2_cumulative_gross_pnl.png)
- [Figure 3: Historical Resolved-Market Counts Over Time](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/figures/fig3_historical_resolved_markets.png)
- [Figure 4: Position Accumulation Episodes (Reconstructed Exposure & Observed Transaction Prices)](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/figures/fig4_position_accumulation_episodes.png) — *Note: plotted prices are observed fill prices `p0`, not executable bid-ask quotes.*
- [Figure 5: Detection Latency and Pre-Detection Capital Commitment](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/preflight/figures/fig5_detection_latency_summary.png)

---

## 5. Questions for Manual Investigation

1. **Which decisions contribute most to a wallet's reputation?**  
   In `ROI_t`, reputation is disproportionately driven by *low-variance* sequences of small positive returns (e.g., Pairs 1, 4, 5, 6, 10 with `mean_roi ~ 0.001`) or single-market PnL concentration (`top1_market_pnl_share` up to `0.543`; leave-one-out `ROI_t` drops up to `14.46`). Inspect `table_wallet_case_studies.csv` to see whether high `ROI_t` reflects genuine directional forecasting or near-certainty liquidity harvesting.
2. **Could entire market positions be assigned to separate wallets without changing underlying trades?**  
   Yes, in principle: because `ROI_t` and `eb_skill` aggregate strictly by `wallet` with a minimum of `3` (rolling) or `5` (fixed) resolved markets, splitting positions across wallets so each wallet stays below `n < 3` (or `n < 5`) leaves every sub-wallet in `insufficient_history` without altering any market-level execution.
3. **Would periodic identity rotation defeat the detector?**  
   Our latency data show that if a wallet rotates identities every 1–2 resolved markets (or within the observed 3–87 day pre-eligibility window), it never triggers `n >= 3` eligibility. Even among top historical wallets, 4 of 10 have zero post-cutoff Non-US markets.
4. **Does the detector primarily fail because of minimum-history requirements or because of changes in estimated performance?**  
   Primarily **minimum-history requirements** (and resolution-delay blind spots): 9/10 high-`ROI_t` wallets are flagged immediately upon reaching `n = 3`, and once flagged, 10/10 stay above `p90` for 100% of subsequent trades. The blind spot is the `3` to `37` executions (and up to `$37.8k` capital) occurring *before* `n = 3` resolves.
5. **What alternative information could an observer use?**  
   Observers are not limited to resolved-market wallet averages: execution-level timing (`entry_life`), order-splitting/accumulation signatures (`build_hhi`, `n_build_exec`, episode structure), taker-vs-maker role, entry-price regimes, cross-wallet behavioral clustering (identical timing/market-selection fingerprints), and forward transaction-price markouts (`1h`/`24h`) all provide signals before markets resolve.
