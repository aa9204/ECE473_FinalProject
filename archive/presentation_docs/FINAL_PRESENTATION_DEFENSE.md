# Final Presentation Defense Guide — Q&A Reference

Concise, source-grounded answers to expected faculty/committee questions.

---

### 1. What is our original contribution?
We connect three pieces in one unified, audited pipeline on public Polymarket data:
1. **Corrected empirical identification** (`phase1b.v1`, point-in-time availability, finite label permutations, event-block bootstraps) showing persistent gross economic performance in Non-US fixed-split markets ($\rho = +0.427, p = 0.001$) and directional markout persistence in US markets (`D`, Holm $p = 0.017$).
2. **Prospective detector audit** quantifying the coverage–latency blind spot (`4.40%` wallet eligibility at $k=3$, `40.42` median days to eligibility, `52.3%` pre-eligibility BUY capital) and separating *pre-eligibility evasion* (`6.51` entered / `3.34` resolved total IDs) from *post-detection reputation reset* (`2.08` score-triggered IDs).
3. **Hide-or-Watch game** formalizing how detector sensitivity $(d_1, d_K)$ interacts with equilibrium concealment and endogenous identity counts $K$. *(Note: We do not claim theoretical novelty in the academic literature.)*

### 2. Why does this matter for prediction markets?
Decentralized prediction markets rely on on-chain transparency. If skilled traders can be identified in real time, observers can copy-trade or front-run them, eroding alpha and altering liquidity provision. Conversely, if structural resolution delays and cheap address creation shield skilled flow (`52.3%` deployed pre-eligibility), public ledgers provide *ex-post* accountability rather than *ex-ante* price discovery from wallet tracking.

### 3. How does our work relate to traditional financial market theory?
In Glosten–Milgrom / Kyle-style microstructure models, order flow is anonymous or pooled through intermediaries, and informed traders trade off price impact against execution speed. On-chain prediction markets replace broker anonymity with **pseudonymous wallet transparency**: repeated trades from one address leak a track record, creating an endogenous trade-off between **reputation/tracking loss ($L$)** and **address-fragmentation cost ($c, \kappa$)**—analogous to inspection/auditing games in game theory.

### 4. Why use `ROI_t` to measure skill?
`ROI_t` (historical mean market ROI divided by its standard error) was the preregistered primary Q1 metric (`PREREGISTRATION.md`) because it penalizes high-variance luck. However, our Phase 1C/1E and Task 4 audits show its limitations: it is undefined at zero variance (`111` Non-US wallets), rewards low-variance near-certainty bets (`0.999` entry prices, `~0.1%` ROI), and does not dominate raw mean ROI or empirical-Bayes (`eb_skill`) out of sample (`PHASE_1E_ESTIMATOR_ROBUSTNESS.md`). We therefore report `ROI_t` alongside `eb_skill`, `raw_mean_roi`, and bounded directional markouts (`D`, `A_clean`).

### 5. Why are so few wallets eligible?
At $k = 3$ resolved markets in Non-US (`53,136` wallets):
- **88.28%** (`46,909` wallets) trade fewer than 3 markets in total (median `1.0` market, `\$26.88` BUY capital).
- **7.11%** (`3,776` wallets) trade $\ge 3$ markets without 3 resolving before their last trade (right-censored).
- **0.21%** (`111` wallets) have zero ROI variance.
Thus, low eligibility (`4.40%`) is overwhelmingly driven by **naturally sparse participation and resolution delays**, not necessarily deliberate hiding.

### 6. Does our detector identify skill or merely consistent performance?
It identifies **consistent historical gross performance**, not proven private information or causal expertise. As our Stage 1 and Task 4 audits show, high `ROI_t` can reflect betting style (e.g., buying `0.999` near-certainty contracts in the final `0.3%` of market life or near-resolution maker spread capture) rather than superior forecasting. Furthermore, gross ROI omits unobserved fees, transfers, splits/merges, and rewards.

### 7. Why is `p90` not a statistical significance threshold?
Contemporaneous `p90` is a **relative cross-sectional rank cutoff** (top 10% of currently eligible wallets' `ROI_t` at timestamp $t$), **not** a calibrated $p$-value or 10% false-positive rate under a null of zero skill. Because true skill is unobservable in field data, we evaluate `p90`-flagged wallets using out-of-sample future gross ROI and hit rates rather than claiming a calibrated FPR.

### 8. Why would traders want to conceal their skill?
In our model, detection imposes an economic loss $L > 0$ because copy-traders, front-runners, or competing liquidity takers can crowd out the skilled trader's future order flow and erode execution prices. **Crucially, $L > 0$ is a theoretical modeling assumption**—our empirical work has not measured post-detection alpha decay or price impact.

### 9. Have we established that actual traders conceal their identities?
**No.** Ineligibility (`88.28%` $<3$ markets, `7.11%` right-censored) is not evidence of hidden skill, and our Task 3 identity-rotation benchmark (`6.51`, `3.34`, `2.08` total IDs) is a **mechanical counterfactual** applied to the `368` detected wallets to measure feasibility, not proof that real Polymarket traders split wallets.

### 10. Why does improving detection sometimes increase equilibrium concealment?
In the interior MSNE ($0 < c/L < d_1 - d_K$ and $d_K < w/G < d_1$), the Trader's hiding probability $h^*$ is pinned down by the **Observer's indifference condition**, not the Trader's own payoff:
$$\Delta U_O(h^*) = G\big[(1 - h^*) d_1 + h^* d_K\big] - w = 0 \implies h^* = \frac{d_1 - w/G}{d_1 - d_K}.$$
Differentiating with respect to $d_K$ gives:
$$\frac{\partial h^*}{\partial d_K} = \frac{d_1 - w/G}{(d_1 - d_K)^2} > 0.$$
- **Partial-equilibrium intuition (holding $m$ fixed):** Raising $d_K$ lowers $\Delta U_T(m) = m L (d_1 - d_K) - c$, making `Hide` less attractive.
- **Equilibrium strategic response:** Raising $d_K$ makes `Watch` more profitable when the Trader hides. To keep the Observer indifferent between `Watch` and `Ignore`, the Trader *must* shift more probability onto the lower-detection action `Hide` ($h^* \uparrow$). Concealment only collapses to zero once $d_1 - d_K \le c/L$, where `Reveal` dominates `Hide`.

### 11. What assumptions drive this result?
1. **Simultaneous moves without commitment:** Neither player commits before the other acts.
2. **Binary `Hide`/`Reveal` in the baseline** (with $d_1 > d_K$ and $c, w, L, G > 0$) and **interior cost parameters** ($0 < c/L < d_1 - d_K$, $d_K < w/G < d_1$).
3. **Observer indifference pins down $h^*$:** Any interior mixed equilibrium in a $2 \times 2$ inspection game has this cross-player indifference property.
4. **Exogenous detection loss $L > 0$** and **costly concealment $c > 0$**.

### 12. How would the result change if observers could commit to a monitoring policy?
In a **Stackelberg (leader–follower) game** where the Observer commits to a monitoring probability $m$ *before* the Trader chooses $h$, the Observer would no longer need to be kept indifferent. The Observer could commit to $m = m^* + \varepsilon = \frac{c}{L(d_1 - d_K)} + \varepsilon$ (just above the Trader's indifference threshold) if $G d_1 - w > 0$ and $m^* < 1$, inducing the Trader to play **`Reveal` ($h = 0$) with probability 1**—eliminating the perverse $\partial h^*/\partial d_K > 0$ effect, provided the Observer's net payoff $m^* (G d_1 - w) > 0$ (Wait: $U_O(0, m) = m(G d_1 - w)$, so if $G d_1 - w > 0$, the Observer would commit to $m = 1$? No—at $m = 1$, if $c/L < d_1 - d_K$, the Trader best-responds with `Hide` ($h=1$), giving Observer $G d_K - w < 0$! Instead, committing to $m = m^* - \varepsilon$ induces `Reveal` ($h=0$) and yields $U_O = m^* (G d_1 - w) > 0$!). Thus, under Stackelberg commitment, the Observer induces `Reveal` ($h=0$) by committing just below $m^*$, and raising $d_K$ *increases* $m^*$ (letting the Observer watch more often while keeping $h=0$) until $d_1 - d_K \le c/L$.

### 13. What is empirically estimated versus hypothetical?
- **Empirically estimated:** Stage 1 persistence (`table_1e_stage1_persistence.csv`), Stage 2 v2 directional persistence (`table_persistence_v2.csv`), Non-US detector coverage & latency (`table_task1_latency_summary.csv`, `table_task2_policy_tradeoff.csv`), and mechanical rotation counts (`table_task3_rotation_summary.csv`).
- **Hypothetical / Modeling Inputs:** Payoff parameters $(E, L, G, c, w, \kappa)$, baseline $(d_1, d_K) = (0.75, 0.25)$, sweeps $(c/L = 0.20, w/G = 0.50)$, and the $K \in \{1, 2, 4\}$ schedule $(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$. No synthetic detection-power curves for $K \in \{1, 2, 4\}$ exist in the repository.

### 14. What would we investigate next?
1. **Empirical detection-power curves** $(d_1, d_K)$ via controlled synthetic wallet-splitting at matched false-positive rates.
2. **Cross-wallet behavioral linkage** (timing, market overlap, sizing) to test whether $d_1 - d_K$ can be compressed below $c/L$.
3. **External timestamped information shocks** (e.g., play-by-play or scheduled macro releases) to separate anticipatory from reactive skill without relying on endogenous price-jump triggers.
