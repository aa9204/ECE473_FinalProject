# Adversarial Hide-or-Watch Game: Numerical & Theoretical Results

**Date:** 2026-12-03  
**Script:** [adversarial_game_model.py](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/src/adversarial_game_model.py)  
**Tests:** [test_adversarial_game_model.py](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/tests/test_adversarial_game_model.py) (`8 passed`)  
**Outputs:** [output/adversarial/game/](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/)

---

## 1. Summary of Empirical Motivation (Non-US Rolling Detector)

From [table_empirical_coverage_k3.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_empirical_coverage_k3.csv), [table_task2_policy_tradeoff.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task2_policy_tradeoff.csv), and [table_task1_latency_summary.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task1_latency_summary.csv):

- **Cohort size:** `53,136` observed Non-US wallets (`197` Non-US + `22` Pre-period markets).
- **Eligibility vs. economic concentration ($k = 3$):** `4.40%` (`2,340`) of wallets ever become eligible, accounting for `63.86%` of executions and `57.96%` of gross BUY capital; point-in-time eligibility covers `44.44%` of executions and `40.74%` of gross BUY capital.
- **Latency before detection:** Among the `368` wallets eventually classified above `p90` `ROI_t`, median eligibility latency is `40.42` days, with `51.5%` of executions and `52.3%` of gross BUY capital committed *before* eligibility.
- **Minimum-history trade-off ($k = 2 \to 10$):** Wallet coverage drops from `6.21%` to `1.21%` and point-in-time execution coverage drops from `48.74%` to `25.24%` (`ROI_t`), while median detection latency nearly doubles (`37.11` to `69.63` days) without an established improvement in OOS Spearman $\rho$ (`0.140` at $k=2$ vs. `0.136` at $k=10$).
- **Mechanical rotation audit (`Task 3`):** Mean total identities at $k = 3$ are `6.51` (entered-market), `3.34` (resolved-market), and `2.08` (score-triggered). As documented in [ADVERSARIAL_GAME_MODEL.md](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/docs/ADVERSARIAL_GAME_MODEL.md), score-triggered rotation does **not** prevent initial detection (it rotates *after* crossing `p90`), and all counts are **total** identities $K$ rather than additional identities $K - 1$.

See [Figure 1 (Empirical Economic Coverage)](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig1_empirical_economic_coverage.png).

---

## 2. Baseline Hide-or-Watch Equilibrium & Detector Design Sweeps

### 2.1 Equilibrium Regions

Under $d_1 = 0.75,\; d_K = 0.25$ (illustrative baseline), the $(c/L, w/G)$ plane partitions cleanly into:
- **(Reveal, Ignore):** $w/G > 0.75$ ($h^* = 0, m^* = 0$).
- **(Reveal, Watch):** $w/G < 0.75$ and $c/L > 0.50$ ($h^* = 0, m^* = 1$).
- **(Hide, Watch):** $w/G < 0.25$ and $c/L < 0.50$ ($h^* = 1, m^* = 1$).
- **Interior MSNE:** $0 < c/L < 0.50$ and $0.25 < w/G < 0.75$, with $h^* = \frac{0.75 - w/G}{0.50}$ and $m^* = \frac{c/L}{0.50}$.

See [Figure 2 (Theoretical Equilibrium Regions)](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig2_theoretical_equilibrium_regions.png).

### 2.2 Detector Design Sweeps

Using [table_detector_design_sweeps.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_detector_design_sweeps.csv) at hypothetical parameters $c/L = 0.20,\; w/G = 0.50$:

1. **Improving $d_1$ alone ($d_K = 0.25$ fixed):** For $d_1 < 0.50$, equilibrium is `(Reveal, Ignore)` ($h^* = 0$). Once $d_1 > 0.50$, the game enters the interior MSNE and $h^*$ increases monotonically with $d_1$ (from `0.00` at $d_1 = 0.50$ to `0.643` at $d_1 = 0.95$), while $m^*$ falls (from `0.400` at $d_1 = 0.75$ to `0.286` at $d_1 = 0.95$).
2. **Improving $d_K$ alone ($d_1 = 0.75$ fixed):** Starting from $d_K = 0.00$ ($h^* = 0.333$), raising $d_K$ **increases** $h^*$ inside the interior MSNE up to $h^* = 1.00$ at $d_K = w/G = 0.50$ (entering `(Hide, Watch)`). Only when $d_K$ reaches $d_1 - c/L = 0.55$ does concealment collapse discontinuously to `0` (`(Reveal, Watch)`).
3. **Uniform shift ($d_1 + \delta,\; d_K + \delta$ from $(0.45, 0.15)$):** $h^*$ rises linearly from `0.00` (for $\delta \le 0.05$, `(Reveal, Ignore)`) through the interior MSNE ($\partial h^*/\partial \delta = 1/0.30 = 3.333$) until $\delta = 0.35$ (`(Hide, Watch)`, $h^* = 1.00$).

See [Figure 3 (Theoretical Detector Design)](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig3_theoretical_detector_design.png).

---

## 3. Endogenous Identity Choice Extension ($K \in \{1, 2, 4\}$)

Under the **illustrative** diminishing-reduction schedule $(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$ (hypothetical modeling assumption; no synthetic $K \in \{1, 2, 4\}$ power table exists in this repository), [table_endogenous_k_equilibria.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/table_endogenous_k_equilibria.csv) solves the $3 \times 2$ simultaneous game across $\kappa/L \in [0.02, 0.40]$ and $w/G \in [0.05, 0.90]$ (`1,365` parameter grid points; all best-response gaps $< 10^{-9}$):

- **High monitoring cost ($w/G > 0.80$):** Unique equilibrium is `(K = 1, Ignore)` ($E[K^*] = 1.0$).
- **High identity cost ($\kappa/L > 0.35$) with $w/G < 0.80$:** Unique equilibrium is `(K = 1, Watch)`.
- **Intermediate costs:** Mixed equilibria emerge between adjacent identity counts—`Mixed(K=1, K=2)` when $w/G \in (0.45, 0.80)$ and $\kappa/L < 0.35$, and `Mixed(K=2, K=4)` when $w/G \in (0.20, 0.45)$ and $\kappa/L < 0.125$—with $E[K^*]$ increasing monotonically as $\kappa/L$ or $w/G$ falls.
- **Low costs ($w/G < 0.20, \kappa/L < 0.125$):** Pure `(K = 4, Watch)` ($E[K^*] = 4.0$).

See [Figure 4 (Theoretical Optimal Identity Choice)](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/game/figures/fig4_theoretical_optimal_k.png).

---

## 4. Connection to Detection Experiments & Epistemic Boundaries

- **What is empirically grounded:** Wallet coverage (`4.40%`), point-in-time execution coverage (`44.44%`), detection latency (`40.42` median days; `52.3%` pre-eligibility BUY capital), speed–reliability trade-offs across $k \in \{2, 3, 5, 10\}$, and mechanical rotation identity counts (`6.51`, `3.34`, `2.08` total IDs with the `Task 3` caveats).
- **What is missing / hypothetical:** No synthetic detection-power curves for $K \in \{1, 2, 4\}$ at matched false-positive rates exist in the repository. Payoff parameters $(E, L, G, c, w, \kappa)$ and the $(d_1, d_2, d_4)$ schedule are hypothetical. We do not treat `p90` as a calibrated 10% FPR, AUROC as detection probability, or historical relabeling as proof of deliberate evasion by real Polymarket wallets.
