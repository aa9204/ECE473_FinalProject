# GitHub Copilot Instructions — Empirical Scope & Deprecated Tests

When editing existing analysis scripts, generating summary tables, or building new extension scripts (`s29+`), **do not carry forward, re-run, or build new features around the deprecated/low-power tests listed below**. Focus all new modeling and reporting on the core active test suite.

---

## 1. Active Core Suite (KEEP & EXTEND)

Always prioritize these primary samples and empirical tests:
* **Primary Samples:**
  * **Non-US Elections & Central Banks (`n = 197` markets):** Highest statistical power for skill persistence and microstructure tests.
  * **Nov 2026 General Election (`n = 120` markets):** Well-powered testbed for public political markets.
  * **US Primaries & CPI Design 1 (`n = 134` markets, split-half):** Use for baseline timing/microstructure comparisons (noting style-confounded Q1 persistence).
* **Core Econometric Tests:**
  * **Q1 (Out-of-Sample Skill Persistence):** Spearman rank correlation ($\rho$) and High–Low tercile ROI gap (prefer Empirical Bayes / style-adjusted variants in `s29+`).
  * **Test A1 (Entry Timing):** Market-FE WLS of `entry_life` / `log_hours` on `High` skill.
  * **Test B (Order Splitting):** Market-FE WLS of position concentration (`build_hhi`) on `High` skill (controlling for `log_size` and `taker_share`).
  * **Test C — 24h Horizon (`C24h`):** Market-FE WLS of 24-hour standardized price markout ($z_{24h}$) on `High` skill.
  * **WP2 (`H2.1` & `H2.4`):** Maker 24-hour adverse selection ($AS_{24h}$) and out-of-sample role-specific skill persistence (maker vs. taker).
  * **WP4 (`H4.1`–`H4.3`, Full Sample):** Post-event move share ($S_{after}$), pre-event drift ($L$), and release-window volume jumps ($V$) using the full event sample.
  * **WP5 (`H5.1`–`H5.2`):** Kyle's $\lambda$ price impact and its variation across market lifetime.

---

## 2. Deprecated & Unnecessary Tests (SKIP WHEN EDITING)

Do **not** include the following tests in new scripts, extension pipelines, or summary outputs unless explicitly asked for legacy reproduction:

1. **Design 2 (Jan–Apr US Pre-Period Split, `s14`):**
   * *Reason:* Severely underpowered (`n = 22` markets, `146` wallets; MDE $\rho = 0.207$, ROI gap MDE $= 34.3\%$) and dominated by a single event (`tx-02-republican-primary-winner`).
2. **Test A2 (`High × Late` Interaction on $z_{res}$):**
   * *Reason:* Mechanical denominator blowup ($\sqrt{p_0(1-p_0)} \to 0$) right before resolution creates extreme variance (`MDE = 0.558` $z$-units) and single-race sensitivity. Redundant alongside **Test A1** (entry timing) and **Test C (`C24h`)** (directional markouts).
3. **Test C — 1-Hour Horizon (`C1h`):**
   * *Reason:* Dominated by short-term bid-ask bounce noise due to sparse trading intervals; consistently null across all samples. Use the **24-hour horizon (`C24h`)** exclusively.
4. **WP3 Calibration (`H3.1` Favorite-Longshot Bias):**
   * *Reason:* Already settled as a background check ($b \approx 1.0$ across samples; no significant bias). Do not re-test or expand.
5. **WP2 Raw Maker Spread Profitability (`H2.2` $RS_{1h}$ and `H2.3` $RS_{res}$):**
   * *Reason:* Raw fill realized spreads omit off-book Polymarket liquidity rewards and maker rebates (which exceed break-even thresholds by $>15\times$), making raw fill PnL tests incomplete on their own.
6. **WP4 Official-Only Release Sensitivity (`s24_wp4_sensitivity.py`):**
   * *Reason:* Filtering out elections leaves too few event clusters (`8` US events, `5` Non-US events) for reliable cluster-robust inference. Use the full WP4 event dataset.
7. **WP6 Subsample `H1` ("Statewide Races" in pre-registered `wp6_general.md`):**
   * *Reason:* Contains `0` markets / `0` observations due to the `"in 2026?"` query filter (and the post-hoc `--statewide` check already confirmed no change in conclusions).

---

## 3. Coding & Econometric Conventions for New Extensions (`s29+`)

* **Do not modify frozen pipeline outputs** from `s01`–`s28` unless fixing a verified bug; write new analyses as modular scripts starting at `s29_*.py`.
* **Inference Standard:** Maintain within-market fixed effects (`Market FE`) and two-way cluster-robust standard errors (`CR1`) clustered by **event/race** and **calendar date**.
* **Skill Metric Hygiene:** Avoid unregularized `mean_roi / se_roi` when ROI variance approaches zero; apply Empirical Bayes shrinkage or style-adjusted excess returns ($\text{ROI}_i - \mathbb{E}[\text{ROI} \mid p_{\text{paid}}]$).
