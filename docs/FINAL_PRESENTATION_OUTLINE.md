# Final Presentation Outline — ECE473 Prediction-Market Research

**Central Research Question:** *Does transaction transparency make trading skill observable in decentralized prediction markets?*

**Narrative Arc:** Three connected components bridging empirical identification, prospective detection limits, and strategic interaction:
- **A. Empirical Identification:** Can persistent trading skill be identified from public transaction histories?
- **B. Detection Limitations & Concealment:** How do sparse histories, resolution delays, statistical uncertainty, and identity fragmentation limit prospective detection?
- **C. Strategic Interaction:** How does detector design affect equilibrium concealment and monitoring incentives?

---

## Slide 1: Title & Central Question
- **Exact Slide Title:** *Transaction Transparency and Trading Skill in Decentralized Prediction Markets*
- **Concise Slide Text:**
  - **Central Question:** Does public on-chain transaction transparency make trading skill observable?
  - **Dataset:** Polymarket wallet-level histories across 451 main markets (`134` US primaries/CPI, `197` Non-US, `120` GE) + `22` recovered pre-period markets (`phase1b.v1` corrected accounting).
  - **Three-Part Investigation:**
    1. *Empirical Identification:* Persistent economic & directional performance.
    2. *Detection Limits:* Coverage, resolution latency, statistical uncertainty, and identity rotation.
    3. *Strategic Interaction:* The Hide-or-Watch game and detector-design paradox.
- **Relevant Figures & Sources:** None (title slide); data scope in [RESEARCH_HANDOFF.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/RESEARCH_HANDOFF.md).
- **Main Takeaway:** Public ledgers record every fill, but observability of *skill* depends on market structure, resolution timing, and strategic behavior.
- **Suggested Verbal Transition:** *"To answer whether transparency makes skill observable, we first test whether persistent trading performance exists in public Polymarket histories."*

---

## Slide 2: Part A — Empirical Identification: Stage 1 Economic Persistence
- **Exact Slide Title:** *Part A: Persistent Gross Performance Exists in Non-US Markets, Not US Primaries*
- **Concise Slide Text:**
  - **Strict Point-in-Time Design:** Corrected `phase1b.v1` complete positions; `closed_ts` / `resolution_ts` availability (`end_ts` excluded); 1,000 finite-corrected label permutations & 500 `event_slug`-cluster bootstraps.
  - **Non-US Fixed Resolution Split (`266` wallets, `61` events):** $\rho = +0.427$, 95% CI $[+0.330, +0.504]$, perm. $p = 0.001$, clipped high–low ROI gap $+0.416$.
  - **US Design 1 Fixed (`472` wallets):** $\rho = -0.119$, $p = 0.993$ (no persistence; Design 2 fixed-pre $\rho = +0.050, p = 0.336$).
  - **Rolling Gross EB Weakens:** Non-US rolling $\rho = +0.020$ ($p = 0.261$); entry-price-adjusted rolling EB collapses ($\hat{\tau}^2 = 0$, not estimable).
- **Relevant Figures & Sources:** [phase1e_persistence.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/phase1e/phase1e_persistence.png); [table_1e_stage1_persistence.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/phase1e/table_1e_stage1_persistence.csv); [PHASE_1E_RESULTS.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/PHASE_1E_RESULTS.md).
- **Main Takeaway:** Persistent *gross economic performance* is established in fixed-split Non-US markets, but weakens in rolling point-in-time evaluation and does not prove private information.
- **Suggested Verbal Transition:** *"Economic ROI mixes betting style and hold-to-resolution payoffs—so next we isolate directional price-movement skill across anticipatory and reactive contexts."*

---

## Slide 3: Part A — Directional vs. Economic Performance (Stage 2 v2)
- **Exact Slide Title:** *Part A: Directional Markout Persistence Diverges from Economic ROI*
- **Concise Slide Text:**
  - **Mutually Exclusive Contexts (`0` execution overlap):**
    - `D`: All eligible directional builds.
    - `A_clean`: Non-reactive proxy (no 1h price shock in $[t-1\text{h}, t]$, finite backward price coverage).
    - `R`: Reactive builds in $(t_{\text{event}}, t_{\text{event}}+1\text{h}]$ excluding event participants.
  - **US Directional Persistence (`D -> Future D`):** Significant at 24h ($\rho = +0.314$, Holm $p = 0.017$, $n=286$) and 1h ($\rho = +0.278$, Holm $p = 0.017$, $n=249$).
  - **Non-US Momentum-Adjusted (`1h`):** `D_resid` $\rho = +0.381$ (Holm $p = 0.012$, $n=93$).
  - **Reactive (`R`) Inconclusive:** Too sparse (`0–41` wallets at 24h; `34–52` at 1h); all post-Holm $p \ge 0.312$.
- **Relevant Figures & Sources:** [table_persistence_v2.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage2/v2/table_persistence_v2.csv); [table_momentum_adjusted_v2.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/stage2/v2/table_momentum_adjusted_v2.csv); [STAGE_2_VALIDATION_V2.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/STAGE_2_VALIDATION_V2.md).
- **Main Takeaway:** Directional markout persistence appears in US markets even where gross `ROI_t` does not persist, but data sparsity prevents separating reactive from anticipatory specialization.
- **Suggested Verbal Transition:** *"Knowing that persistent performance exists, we now ask: can a real-time observer actually detect these wallets before they deploy their capital?"*

---

## Slide 4: Part B — Detection Coverage & Latency Blind Spot
- **Exact Slide Title:** *Part B: Few Wallets Are Eligible, Yet They Drive Most Volume—With Long Latency*
- **Concise Slide Text:**
  - **Non-US Rolling Detector ($k = 3$, `53,136` wallets):**
    - Only **4.40%** (`2,340`) ever reach $k=3$ resolved markets, yet they drive **63.86%** of executions (**44.44%** point-in-time) and **57.96%** of BUY capital (**40.74%** PIT).
  - **Why Most Wallets Are Ineligible:** `88.28%` trade $<3$ markets; `7.11%` are right-censored ($\ge 3$ traded, $<3$ resolved). *Ineligibility is not proof of hiding.*
  - **Pre-Eligibility Deployment (`368` `p90` `ROI_t` wallets):** Median **40.42 days** to eligibility (`0.00` days from eligibility to `p90`); **52.3%** of BUY capital is deployed *before* eligibility.
  - **Speed–Reliability Trade-Off ($k=2 \to 10$):** Cuts PIT execution coverage (`48.74% -> 25.24%`), raises `p90` latency (`37.1 -> 69.6` days), leaves `ROI_t` OOS $\rho$ flat (`0.140 -> 0.136`) while raising `p90`–ordinary ROI gap (`+0.062 -> +0.194`).
- **Relevant Figures & Sources:** [fig1_empirical_economic_coverage_final.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures_final/fig1_empirical_economic_coverage_final.png); [table_task1_latency_summary.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task1_latency_summary.csv); [table_task2_policy_tradeoff.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task2_policy_tradeoff.csv).
- **Main Takeaway:** Structural resolution delays and sparse participation create a multi-week blind spot where over half of detected wallets' capital is already deployed.
- **Suggested Verbal Transition:** *"Beyond structural latency, what happens if a skilled trader actively rotates wallet addresses to exploit this minimum-history requirement?"*

---

## Slide 5: Part B — Identity-Rotation Counterfactuals (Corrected Interpretation)
- **Exact Slide Title:** *Part B: Resolution Delays Halve the Identity Cost of Avoiding Eligibility*
- **Concise Slide Text:**
  - **Mechanical Counterfactual (`368` `p90` Non-US wallets at $k=3$, mean `12.56` markets):**
    - **Entered-Market Rotation:** **6.51** total identities on average (max `90`) $\to$ *avoids eligibility*.
    - **Resolved-Market Rotation:** **3.34** total identities on average (max `13`) $\to$ *avoids eligibility*.
    - **Resolution-Delay Advantage:** Waiting for $k-1$ resolutions before rotating cuts mean identity requirements by **~48.7%**.
    - **Score-Triggered Rotation:** **2.08** total identities on average (max `7`), *but only resets reputation after detection*—it does **not** prevent initial detection.
  - **Caveat:** Shows mechanical feasibility on historical data, not proof of real-world sybil behavior.
- **Relevant Figures & Sources:** [fig3_identity_rotation_vs_min_history.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/figures/fig3_identity_rotation_vs_min_history.png); [table_task3_rotation_summary.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task3_rotation_summary.csv).
- **Main Takeaway:** Avoiding eligibility altogether requires `3.34–6.51` total identities on average (depending on resolution timing), whereas score-triggered rotation (`2.08`) solves a different problem: post-detection reputation reset.
- **Suggested Verbal Transition:** *"If identity fragmentation is feasible and monitoring is costly, how do traders and observers interact in equilibrium?"*

---

## Slide 6: Part C — The Hide-or-Watch Game: Equilibrium Structure
- **Exact Slide Title:** *Part C: Strategic Interaction in the Hide-or-Watch Game*
- **Concise Slide Text:**
  - **Simultaneous Game:** Trader chooses `Reveal` (1 ID, $1-h$) or `Hide` ($K$ IDs, $h$, cost $c$); Observer chooses `Watch` ($m$, cost $w$) or `Ignore` ($1-m$). Detection probabilities $1 \ge d_1 > d_K \ge 0$; detection imposes trader loss $L > 0$ and observer gain $G > 0$ (*hypothetical modeling parameters*).
  - **Pure Equilibria:** `(Reveal, Ignore)` if $w/G \ge d_1$; `(Reveal, Watch)` if $c/L \ge d_1 - d_K, w/G \le d_1$; `(Hide, Watch)` if $c/L \le d_1 - d_K, w/G \le d_K$.
  - **Interior MSNE** (unique iff $0 < c/L < d_1 - d_K$ and $d_K < w/G < d_1$):
    $$h^* = \frac{d_1 - w/G}{d_1 - d_K}, \qquad m^* = \frac{c/L}{d_1 - d_K}, \qquad U_T^* = E - \frac{c d_1}{d_1 - d_K}, \qquad U_O^* = 0.$$
- **Relevant Figures & Sources:** [fig2_theoretical_equilibrium_regions_final.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures_final/fig2_theoretical_equilibrium_regions_final.png); [ADVERSARIAL_GAME_MODEL.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/ADVERSARIAL_GAME_MODEL.md).
- **Main Takeaway:** When concealment is affordable and monitoring is viable, equilibrium requires randomization—and the Trader's hiding probability $h^*$ is pinned down by the *Observer's* indifference condition.
- **Suggested Verbal Transition:** *"This indifference structure produces our central theoretical result: improving a detector can backfire on equilibrium concealment."*

---

## Slide 7: Part C — The Detector-Design Paradox
- **Exact Slide Title:** *Part C: Improving Fragmented Detection Can Increase Concealment*
- **Concise Slide Text:**
  - **Interior MSNE Comparative Statics:**
    $$\frac{\partial h^*}{\partial d_1} = \frac{w/G - d_K}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial h^*}{\partial d_K} = \frac{d_1 - w/G}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial h^*}{\partial \delta_{\text{uniform}}} = \frac{1}{d_1 - d_K} > 0.$$
  - **Partial-Equilibrium vs. Equilibrium:** Holding $m$ fixed, higher $d_K$ reduces the benefit of hiding. In equilibrium, however, higher $d_K$ makes `Watch` more attractive against `Hide`; to keep the Observer indifferent, the Trader must shift *more* probability onto `Hide` ($h^* \uparrow$).
  - **Discontinuous Collapse:** Concealment rises with $d_K$ until $d_K = w/G$ (`(Hide, Watch)`, $h^*=1$) or $d_1 - d_K \le c/L$, where it collapses discontinuously to `0` (`(Reveal, Watch)`).
- **Relevant Figures & Sources:** [fig3_theoretical_detector_design_final.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures_final/fig3_theoretical_detector_design_final.png); [table_detector_design_sweeps.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_detector_design_sweeps.csv).
- **Main Takeaway:** Incremental improvements to fragmented detection raise equilibrium concealment unless they close the detection gap $d_1 - d_K$ below $c/L$.
- **Suggested Verbal Transition:** *"We next extend the model from a binary choice to an endogenous number of identities $K \in \{1, 2, 4\}$."*

---

## Slide 8: Part C — Endogenous Identity Count ($K \in \{1, 2, 4\}$)
- **Exact Slide Title:** *Part C: Diminishing Detection Gains Bound Optimal Fragmentation*
- **Concise Slide Text:**
  - **Model:** $U_T(K, m) = E - \kappa(K - 1) - m L d_K$ ($\kappa > 0$). Adding identity $K+1$ is profitable iff $d_K - d_{K+1} > \frac{\kappa}{m L}$.
  - **Analytical Properties:** $K^*(m)$ is non-decreasing in $m$ and finite whenever $\kappa > 0$ (since $d_K \in [0,1] \implies d_K - d_{K+1} \to 0$).
  - **Illustrative $3 \times 2$ Game** ($(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$, hypothetical):
    - Partitions into `Pure(K=1, Ignore)`, `Pure(K=1, Watch)`, `Pure(K=2, Watch)`, `Pure(K=4, Watch)`, `Mixed(K=1, K=2)`, and `Mixed(K=2, K=4)`.
    - Lowering $\kappa/L$ or $w/G$ shifts equilibrium $E[K^*]$ monotonically upward toward `4.0`.
- **Relevant Figures & Sources:** [fig4_theoretical_optimal_k_final.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures_final/fig4_theoretical_optimal_k_final.png); [table_endogenous_k_equilibria.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_endogenous_k_equilibria.csv).
- **Main Takeaway:** Optimal fragmentation is bounded by diminishing detection-reduction returns, creating clean pure and adjacent-pair mixed regimes.
- **Suggested Verbal Transition:** *"Let's bring together what we have established empirically, what remains hypothetical, and what this means for market transparency."*

---

## Slide 9: Synthesis, Limitations & Conclusion
- **Exact Slide Title:** *Conclusion: Transparency Makes Skill Partially Observable—Not Self-Revealing*
- **Concise Slide Text:**
  - **Empirically Established:**
    - Persistent gross performance in Non-US fixed-split markets ($\rho = +0.427, p = 0.001$); directional markout persistence in US (`D`, Holm $p = 0.017$).
    - Severe coverage/latency gap (`4.40%` wallet eligibility, `40.42–45.17` day latency, `52.3%` pre-eligibility capital) and mechanical rotation feasibility (`3.34–6.51` total IDs to avoid eligibility).
  - **Hypothetical / Not Empirically Identified:**
    - Game payoffs $(E, L, G, c, w, \kappa)$, $(d_1, d_2, d_4)$ schedule, and real-world sybil intent.
  - **Key Implication:** Raising minimum-history $k$ hurts real-time coverage without solving fragmentation; effective monitoring requires closing the detection gap $d_1 - d_K \le c/L$ (e.g., cross-wallet linkage).
- **Relevant Figures & Sources:** [FINAL_RESULTS_REFERENCE.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/FINAL_RESULTS_REFERENCE.md).
- **Main Takeaway:** Public transaction transparency reveals persistent performance in specific cohorts, but structural latency and strategic incentives limit real-time observability.
- **Suggested Verbal Transition:** *"Thank you—we are happy to take questions on the empirical identification, detector audit, or game-theoretic model."*
