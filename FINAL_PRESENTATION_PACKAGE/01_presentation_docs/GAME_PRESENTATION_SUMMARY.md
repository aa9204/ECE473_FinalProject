# ECE473 Final Presentation Summary: Hide-or-Watch Game

## Central Research Contribution

In transparent decentralized prediction markets, public wallet histories make persistent trading skill statistically detectable in principle, yet **in practice only 4.40% of Non-US wallets ever reach minimum-history eligibility ($k=3$), and even eventually detected wallets commit 52.3% of their gross BUY capital during a median 40.42-day pre-eligibility window**. Formalizing this strategic tension as a simultaneous-move **Hide-or-Watch** game between an informed trader and a copy-trading/monitoring observer shows that **improving a skill detector does not necessarily deter identity concealment**: raising unfragmented detection ($d_1$), improving both $d_1$ and fragmented detection ($d_K$) equally, or even marginally improving $d_K$ inside the mixed-strategy equilibrium can *increase* equilibrium concealment probability ($h^*$) because the observer's indifference condition forces the trader to shift more weight onto fragmented identities.

---

## Proposed Presentation Slides (4 Slides)

### Slide 1: Empirical Motivation — Transparency Has a Coverage and Latency Blind Spot
- **Headline:** *Transaction Transparency Exposes Top Wallets — Only After Most Capital Is Already Deployed*
- **Figure:** [fig1_empirical_economic_coverage.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig1_empirical_economic_coverage.png)
- **Key Points:**
  - Across `53,136` Non-US wallets, only `4.40%` (`2,340`) ever reach $k = 3$ resolved markets, yet they account for `63.86%` of executions (`44.44%` point-in-time) and `57.96%` of gross BUY capital (`40.74%` point-in-time).
  - Among the `368` `p90` `ROI_t` wallets, median eligibility latency is `40.42` days, with `52.3%` of gross BUY capital committed *before* eligibility.
  - Raising $k$ from `2` to `10` cuts PIT execution coverage nearly in half (`48.74% -> 25.24%`) and doubles latency (`37.1 -> 69.6` days) without improving OOS Spearman $\rho$.
  - *Crucial distinction:* Ineligibility reflects sparse participation (`88.28%` trade $<3$ markets) and resolution latency (`7.11%` right-censored), not proof of deliberate hiding.

### Slide 2: The Hide-or-Watch Game — Equilibrium Structure
- **Headline:** *When Concealment Is Affordable and Monitoring Is Viable, Both Players Randomize*
- **Equations:**
  $$h^* = \frac{d_1 - w/G}{d_1 - d_K}, \qquad m^* = \frac{c/L}{d_1 - d_K}, \qquad U_T^* = E - \frac{c d_1}{d_1 - d_K}, \qquad U_O^* = 0$$
  *(Interior MSNE exists iff $0 < c/L < d_1 - d_K$ and $d_K < w/G < d_1$.)*
- **Figure:** [fig2_theoretical_equilibrium_regions.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig2_theoretical_equilibrium_regions.png)
- **Key Points:**
  - High monitoring cost ($w/G > d_1$) yields `(Reveal, Ignore)`; high concealment cost ($c/L > d_1 - d_K$) yields `(Reveal, Watch)`; low costs yield `(Hide, Watch)`.
  - In the interior MSNE, lower monitoring cost $w$ *increases* concealment $h^*$, while higher concealment cost $c$ forces *more* monitoring $m^*$.

### Slide 3: Most Interesting Theoretical Result — The Detector-Design Paradox
- **Headline:** *Better Detectors Can Unintentionally Increase Identity Concealment*
- **Equations:**
  $$\frac{\partial h^*}{\partial d_1} = \frac{w/G - d_K}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial h^*}{\partial d_K} = \frac{d_1 - w/G}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial h^*}{\partial \delta_{\text{uniform}}} = \frac{1}{d_1 - d_K} > 0$$
- **Figure:** [fig3_theoretical_detector_design.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig3_theoretical_detector_design.png)
- **Key Points:**
  - Improving $d_1$ alone strictly increases $h^*$ and expands the concealment-viable region.
  - Even improving $d_K$ (fragmented detection) *raises* $h^*$ inside the interior MSNE—to keep the observer indifferent, the trader must hide more often—until $d_K$ either hits $w/G$ (`Hide, Watch`) or closes the gap to $d_1 - d_K \le c/L$, where concealment collapses to `0`.

### Slide 4: Endogenous Identity Choice ($K \in \{1, 2, 4\}$) & Takeaways
- **Headline:** *Diminishing Detection Gains Bound Optimal Fragmentation*
- **Equations:**
  $$U_T(K, m) = E - \kappa(K - 1) - m L d_K \implies \text{add } K+1 \text{ iff } d_K - d_{K+1} > \frac{\kappa}{m L}$$
- **Figure:** [fig4_theoretical_optimal_k.png](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig4_theoretical_optimal_k.png)
- **Key Points:**
  - Optimal $K^*(m)$ is non-decreasing in monitoring $m$ and finite whenever $\kappa > 0$ (since $d_K \in [0, 1]$ implies $d_K - d_{K+1} \to 0$).
  - *Policy takeaway:* Raising $k$ hurts real-time coverage without solving concealment; effective monitoring must reduce the detection gap $d_1 - d_K$ below $c/L$ (e.g., via cross-wallet behavioral linkage) rather than relying solely on longer single-wallet histories.

---

## Assumptions and Limitations

1. **Hypothetical payoff parameters:** $E$, $L$, $G$, $c$, $w$, and $\kappa$ are not empirically identified; in particular, detection-induced alpha erosion $L > 0$ is a modeling assumption.
2. **Illustrative $K \in \{1, 2, 4\}$ detection schedule:** Because no synthetic $K \in \{1, 2, 4\}$ detection-power curves exist in the repository, $(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$ is explicitly an illustrative assumption.
3. **Static simultaneous-move abstraction:** The baseline game abstracts from dynamic learning, multi-market timing, and partial-history linkage.
4. **Empirical caveats:** `p90` is a relative rank threshold (not a calibrated 10% FPR); `phase1b.v1` accounting excludes unverified transfers/splits/merges/fees; and mechanical rotation (`6.51`, `3.34`, `2.08` total IDs) shows feasibility on historical data, not proof of real-world sybil behavior.

---

## Likely Professor Questions & Defensible Answers

1. **Q: Why does improving fragmented detection $d_K$ increase concealment $h^*$ in the mixed equilibrium? Isn't that backwards?**  
   **A:** In any simultaneous inspection game, player $A$'s mixing probability ($h^*$) is pinned down by player $B$'s indifference condition, not $A$'s own payoffs. Raising $d_K$ makes `Watch` more profitable against `Hide`; to restore Observer indifference ($G[(1-h^*)d_1 + h^*d_K] = w$), the Trader must shift *more* probability onto the lower-detection action `Hide`. Concealment only collapses to zero once $d_1 - d_K \le c/L$ so `Reveal` dominates `Hide`.

2. **Q: Did you actually find real Polymarket traders splitting wallets?**  
   **A:** No. Our empirical data show that `88.28%` of wallets trade fewer than 3 markets and `7.11%` are right-censored, and our Task 3 rotation benchmark is a *mechanical counterfactual* on the `368` detected wallets. Ineligibility is not evidence of hidden skill, and we do not claim historical wallets deliberately fragmented.

3. **Q: Why is `2.08` identities under score-triggered rotation so much lower than `6.51` under entered-market rotation?**  
   **A:** Because they solve different problems. Our code audit of `src/adversarial_detector_tradeoff.py` confirmed that score-triggered rotation rotates *after* a wallet becomes eligible and crosses `p90`, so it does **not** prevent initial detection—it only resets reputation *post-detection*. Entered- and resolved-market rotation prevent eligibility altogether.

4. **Q: What would it take to empirically estimate $d_1, d_K$, or $L$?**  
   **A:** $d_1$ and $d_K$ can be estimated in future work via controlled synthetic injection / wallet-splitting experiments at matched false-positive rates. Identifying $L$ and $w$ structurally would require measuring price-impact or copy-trading alpha decay following public wallet flagging, which is outside our current Stage 1–3 empirical scope.
