# Adversarial Hide-or-Watch Game Model

**Research Question:** *Does transaction transparency make trading skill observable in decentralized prediction markets?*

This document specifies the formal game-theoretic model, analytical derivations, comparative statics, and endogenous identity-count extension implemented in [adversarial_game_model.py](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/src/adversarial_game_model.py).

---

## 1. Empirical Motivation & Methodological Audit

### 1.1 Non-US Rolling Detector Coverage & Latency

Completed Non-US rolling detector results (`53,136` observed wallets across `197` Non-US + `22` Pre-period markets) motivate the strategic tension:

- **Sparse eligibility vs. concentrated volume:** At minimum history $k = 3$, only **4.40%** (`2,340 / 53,136`) of wallets ever become eligible, yet those wallets account for **63.86%** of executions and **57.96%** of gross BUY capital. Point-in-time eligibility covers **44.44%** of executions and **40.74%** of gross BUY capital (with `4.40%` wallet coverage and `44.44%` PIT execution coverage recorded directly in [table_task2_policy_tradeoff.csv](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/output/adversarial/detector_tradeoff/table_task2_policy_tradeoff.csv), and ever-eligible / BUY-capital coverage from the completed Non-US rolling coverage summary).
- **Detection latency:** Among the **368** wallets eventually classified above contemporaneous `p90` `ROI_t` at $k = 3$, median eligibility latency is **40.42 days** (`table_task1_latency_summary.csv`), with **51.5%** of executions and **52.3%** of gross BUY capital committed *before* eligibility.
- **Speed–reliability trade-off:** Raising $k$ from `2` to `10` cuts wallet coverage from `6.21%` to `1.21%` and point-in-time execution coverage from `48.74%` to `25.24%`, roughly doubling median detection latency (`37.11` to `69.63` days for `ROI_t`) without an established corresponding improvement in out-of-sample predictive reliability (`OOS Spearman rho`: `0.140` at $k=2$ vs. `0.136` at $k=10$ for `ROI_t`).

### 1.2 Distinguishing Sparse Participation, Latency, and Concealment

Three distinct mechanisms produce ineligibility or delayed detection in transparent ledger data, and **ineligibility is not evidence of hidden skill**:

1. **Naturally sparse participation:** `46,909` wallets (`88.28%`) trade fewer than $k = 3$ markets in total (median `1.0` market, `$26.88` pre-eligibility BUY capital).
2. **Structural detection latency & right-censoring:** Even active wallets must wait for markets to resolve (`3,776` wallets, `7.11%`, trade $\ge 3$ markets without reaching 3 resolved markets before their last trade; detected wallets wait a median `40.42` days).
3. **Deliberate concealment (fragmentation / rotation):** A skilled trader can intentionally split positions across $K > 1$ addresses to stay below $k$ or reset reputation.

### 1.3 Audit of Mechanical Identity-Rotation Results (`Task 3`)

In [adversarial_detector_tradeoff.py](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/src/adversarial_detector_tradeoff.py) (`task3_rotation_benchmark`, lines `463–579`), the `368` wallets detected at $k = 3$ require mean identity counts of **6.51** (entered-market rotation), **3.34** (resolved-market rotation), and **2.08** (score-triggered rotation). Verification against the implementation reveals four critical caveats:

1. **Score-triggered rotation does NOT prevent initial detection:** `_simulate_score_triggered_rotation` rotates *only after* the current identity reaches `len(elig_rois) >= k` and crosses `ROI_t >= p90`. Thus, the trader is **detected first** and only resets reputation to prevent *subsequent* trades from being linked to the flagged address. By contrast, entered-market and resolved-market rotation prevent eligibility ($n < k$) and therefore prevent initial detection altogether.
2. **Counts represent total identities, not additional identities:** All three functions initialize `identities = 1` (or `ceil(n_mkts / (k - 1)) >= 1`). Thus `6.51`, `3.34`, and `2.08` are **total** identities $K$; additional identities created are $K - 1$ (`5.51`, `2.34`, `1.08`).
3. **Policies do not achieve comparable concealment objectives:** Comparing `2.08` directly to `6.51` or `3.34` conflates *post-detection reputation resetting* (allowing initial detection) with *pre-eligibility evasion* (zero detections).
4. **Point-in-time information:** Entered-market and resolved-market rotation use strictly causal trader-side information (`entry_ts` and `outcome_available_ts < entry_ts`). Score-triggered rotation uses `av < entry_ts` and contemporaneous state thresholds `p90_thresh_by_state[st]`, which is causal in timestamp order, **but** (a) requires the trader to observe the full cross-sectional `p90` threshold at `entry_ts`, and (b) evaluates on a retrospectively selected cohort (`status == "detected_p90"`).

---

## 2. Baseline Hide-or-Watch Game

### 2.1 Setup and Payoff Matrix

Consider a simultaneous-move, two-player game between a **Trader** ($T$) and an **Observer** ($O$):

- **Trader actions:** `Reveal` (1 identity, probability $1 - h$) or `Hide` ($K$ identities, probability $h$).
- **Observer actions:** `Watch` (probability $m$) or `Ignore` (probability $1 - m$).
- **Parameters:** $E \in \mathbb{R}$ (underlying economic edge), $L > 0$ (trader's economic loss conditional on detection), $G > 0$ (observer's economic gain conditional on detection), $c > 0$ (concealment cost), $w > 0$ (monitoring cost), and detection probabilities $1 \ge d_1 > d_K \ge 0$.

> **Modeling Assumption on $L$:** Why would detection impose an economic loss $L > 0$ on an informed trader? In transparent markets, once an observer identifies a skilled wallet, the observer can front-run, copy-trade, or crowd out the trader's future order flow, eroding execution prices and future alpha. **This is a theoretical modeling assumption; our empirical work has not established or estimated $L$, $G$, $c$, or $w$.**

| Trader \ Observer | Watch ($m$) | Ignore ($1 - m$) |
|---|---|---|
| **Reveal ($1 - h$)** | $E - L d_1,\; G d_1 - w$ | $E,\; 0$ |
| **Hide ($h$)** | $E - c - L d_K,\; G d_K - w$ | $E - c,\; 0$ |

### 2.2 Best-Response Functions

Given $m \in [0, 1]$, the Trader's expected payoff difference between `Hide` and `Reveal` is:
$$\Delta U_T(m) = U_T(\text{Hide}, m) - U_T(\text{Reveal}, m) = m L (d_1 - d_K) - c.$$
With $m^* \equiv \frac{c}{L(d_1 - d_K)}$:
$$BR_T(m) = \begin{cases} \{0\} \;(\text{Reveal}) & m < m^* \\ [0, 1] & m = m^* \\ \{1\} \;(\text{Hide}) & m > m^* \end{cases}$$

Given $h \in [0, 1]$, the Observer's expected payoff difference between `Watch` and `Ignore` is:
$$\Delta U_O(h) = U_O(h, \text{Watch}) - U_O(h, \text{Ignore}) = G\big(d_1 - h(d_1 - d_K)\big) - w.$$
With $h^* \equiv \frac{G d_1 - w}{G(d_1 - d_K)} = \frac{d_1 - w/G}{d_1 - d_K}$:
$$BR_O(h) = \begin{cases} \{1\} \;(\text{Watch}) & h < h^* \\ [0, 1] & h = h^* \\ \{0\} \;(\text{Ignore}) & h > h^* \end{cases}$$

### 2.3 Pure-Strategy Nash Equilibrium (PSNE) Regions

For positive costs ($c > 0, w > 0, L > 0, G > 0$) and $d_1 > d_K$:

1. **(Reveal, Ignore)** ($h = 0, m = 0$): $E \ge E - c$ always holds; $0 \ge G d_1 - w \iff \frac{w}{G} \ge d_1$.
2. **(Reveal, Watch)** ($h = 0, m = 1$): $\frac{c}{L} \ge d_1 - d_K$ and $\frac{w}{G} \le d_1$.
3. **(Hide, Watch)** ($h = 1, m = 1$): $\frac{c}{L} \le d_1 - d_K$ and $\frac{w}{G} \le d_K$.
4. **(Hide, Ignore)** ($h = 1, m = 0$): Requires $c \le 0$, which never holds when $c > 0$.

### 2.4 Interior Mixed-Strategy Nash Equilibrium (MSNE)

An interior MSNE $(h^*, m^*) \in (0, 1)^2$ exists **if and only if**:
$$0 < \frac{c}{L} < d_1 - d_K \qquad \text{and} \qquad d_K < \frac{w}{G} < d_1.$$
In this region, no PSNE exists and the unique Nash equilibrium mixing probabilities are:
$$h^* = \frac{d_1 - w/G}{d_1 - d_K} \in (0, 1), \qquad m^* = \frac{c/L}{d_1 - d_K} \in (0, 1).$$

### 2.5 Expected Equilibrium Payoffs

- **(Reveal, Ignore):** $U_T^* = E,\; U_O^* = 0$.
- **(Reveal, Watch):** $U_T^* = E - L d_1,\; U_O^* = G d_1 - w$.
- **(Hide, Watch):** $U_T^* = E - c - L d_K,\; U_O^* = G d_K - w$.
- **Interior MSNE:**
  $$U_T^* = E - m^* L d_1 = E - \frac{c d_1}{d_1 - d_K}, \qquad U_O^* = 0.$$
  Note that in the interior MSNE, the Trader's expected payoff loss $\frac{c d_1}{d_1 - d_K}$ exceeds the concealment cost $c$ whenever $d_K > 0$, and the Observer's expected net gain is driven to zero.

### 2.6 Boundary Cases

- **$d_1 = d_K = d$ (ineffective concealment) with $c > 0$:** `Reveal` strictly dominates `Hide` ($h^* = 0$). Equilibrium is `(Reveal, Watch)` if $w/G < d$, `(Reveal, Ignore)` if $w/G > d$, and $\{(0, m) : m \in [0, 1]\}$ if $w/G = d$.
- **$c = 0$ (zero concealment cost) with $d_1 > d_K$:** `Hide` strictly dominates `Reveal` whenever $m > 0$. For $w/G < d_K$, unique NE is `(Hide, Watch)`. For $d_K < w/G < d_1$, there is a continuum of semi-mixed NE $\{(h, 0) : h \in [h^*, 1]\}$ with payoffs $(E, 0)$. For $w/G > d_1$, any $(h, 0)$ with $h \in [0, 1]$ is a NE.
- **Threshold lines ($c > 0, d_1 > d_K$):** On $c/L = d_1 - d_K$ ($w/G < d_K$), $\{(h, 1) : h \in [0, 1]\}$ are NE; on $w/G = d_1$, $\{(0, m) : m \in [0, \min(1, m^*)]\}$ are NE; on $w/G = d_K$ ($c/L < d_1 - d_K$), $\{(1, m) : m \in [m^*, 1]\}$ are NE.

### 2.7 Comparative Statics (Interior MSNE)

| Parameter | $\partial h^* / \partial \theta$ | $\partial m^* / \partial \theta$ | $\partial U_T^* / \partial \theta$ | Economic Intuition |
|---|---:|---:|---:|---|
| $c$ (concealment cost) | $0$ | $+\frac{1}{L(d_1 - d_K)} > 0$ | $-\frac{d_1}{d_1 - d_K} < 0$ | Higher $c$ requires more watching to keep Trader indifferent. |
| $L$ (detection loss) | $0$ | $-\frac{c}{L^2(d_1 - d_K)} < 0$ | $0$ | Higher penalty $L$ deters with less monitoring; $m^* L$ is invariant. |
| $w$ (monitoring cost) | $-\frac{1}{G(d_1 - d_K)} < 0$ | $0$ | $0$ | Lower $w$ makes Watching cheaper, forcing Trader to Hide more. |
| $G$ (observer gain) | $+\frac{w}{G^2(d_1 - d_K)} > 0$ | $0$ | $0$ | Higher $G$ raises Observer's incentive to Watch, increasing $h^*$. |

---

## 3. Detector Design & Concealment Incentives

In the interior MSNE, differentiating $h^*$, $m^*$, and $U_T^*$ with respect to $(d_1, d_K)$ yields:

1. **Improving unfragmented detection ($d_1 \uparrow$, fixed $d_K$):**
   $$\frac{\partial h^*}{\partial d_1} = \frac{w/G - d_K}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial m^*}{\partial d_1} = -\frac{c}{L(d_1 - d_K)^2} < 0, \qquad \frac{\partial U_T^*}{\partial d_1} = \frac{c d_K}{(d_1 - d_K)^2} \ge 0.$$
   *Result:* Unambiguously **increases** equilibrium concealment $h^*$ and expands both the `MSNE` ($w/G < d_1$) and `Hide`-viable ($c/L < d_1 - d_K$) regions.

2. **Improving fragmented detection ($d_K \uparrow$, fixed $d_1$):**
   $$\frac{\partial h^*}{\partial d_K} = \frac{d_1 - w/G}{(d_1 - d_K)^2} > 0, \qquad \frac{\partial m^*}{\partial d_K} = \frac{c}{L(d_1 - d_K)^2} > 0, \qquad \frac{\partial U_T^*}{\partial d_K} = -\frac{c d_1}{(d_1 - d_K)^2} < 0.$$
   *Counterintuitive result:* Inside the interior MSNE, improving $d_K$ **increases** $h^*$! Because $h^*$ is pinned down by Observer indifference, making `Watch` more profitable against `Hide` forces the Trader to shift *more* probability onto `Hide` until either $d_K$ reaches $w/G$ (jumping to pure `(Hide, Watch)`, $h^*=1$) or $d_1 - d_K$ falls below $c/L$ (collapsing discontinuously to `(Reveal, Watch)`, $h^*=0$).

3. **Equal improvement ($d_1 + \delta,\; d_K + \delta$):**
   $$\frac{\partial h^*}{\partial \delta} = \frac{1}{d_1 - d_K} > 0, \qquad \frac{\partial m^*}{\partial \delta} = 0, \qquad \frac{\partial U_T^*}{\partial \delta} = -\frac{c}{d_1 - d_K} < 0.$$
   *Result:* Never reduces concealment anywhere and strictly increases $h^*$ in the MSNE while shifting both horizontal boundaries upward by $\delta$.

4. **Reducing the detection gap ($\Delta d = d_1 - d_K \downarrow$):**
   - If reduced via $d_K \uparrow$, concealment *rises* inside the MSNE and only collapses to $0$ once $d_1 - d_K \le c/L$.
   - If reduced via mean-preserving compression ($d_1 - \epsilon, d_K + \epsilon$, holding $\bar{d} = \frac{d_1 + d_K}{2}$ fixed), $\frac{dh^*}{d\epsilon} = \frac{2(\bar{d} - w/G)}{(\Delta d - 2\epsilon)^2}$, which **increases** $h^*$ whenever $w/G < \bar{d}$ and **decreases** $h^*$ only when $w/G > \bar{d}$ (until $d_1 - d_K \le c/L$).

---

## 4. Endogenous Identity Choice Extension ($K \in \mathbb{Z}_+$)

Allow the Trader to choose integer $K \ge 1$ with linear concealment cost $c(K) = \kappa(K - 1)$ ($\kappa > 0$):
$$U_T(K, m) = E - \kappa(K - 1) - m L d_K, \qquad U_O(K, \text{Watch}) = G d_K - w.$$

### Analytical Properties

- **Optimality of $K = 1$:** Maintaining one identity is optimal iff $m \le \min_{K \ge 2} \frac{\kappa(K - 1)}{L(d_1 - d_K)}$. Under diminishing marginal reductions ($d_1 - d_2 \ge d_2 - d_3 \ge \dots$), this simplifies to $m \le \frac{\kappa}{L(d_1 - d_2)}$.
- **Marginal identity condition:** Moving from $K$ to $K + 1$ is strictly profitable iff $d_K - d_{K+1} > \frac{\kappa}{m L}$.
- **Finite optimal $K^*$:** Because $d_K \in [0, 1]$ is bounded below and non-increasing, $\lim_{K \to \infty}(d_K - d_{K+1}) = 0 < \frac{\kappa}{m L}$ for any $\kappa > 0$. Moreover, any $K > 1 + \lfloor m L d_1 / \kappa \rfloor$ is strictly dominated by $K = 1$.
- **Monotonicity:** $U_T(K, m)$ has increasing differences in $(K, m)$ (since $d_K$ is decreasing in $K$), so $K^*(m)$ is non-decreasing in $m$ and $L$, and non-increasing in $\kappa$.

### Finite-Action Game ($K \in \{1, 2, 4\}$)

Because no pre-existing synthetic detection-power table for $K \in \{1, 2, 4\}$ exists in this repository, we solve the $3 \times 2$ simultaneous game numerically under an **explicitly illustrative** diminishing-reduction schedule $(d_1, d_2, d_4) = (0.80, 0.45, 0.20)$ (modeling assumption, not an empirical or synthetic estimate). All computed equilibria are verified against exact best-response conditions in [test_adversarial_game_model.py](file:///Users/mckaylaashley/ECE%20final/ECE473_FinalProject/tests/test_adversarial_game_model.py).
