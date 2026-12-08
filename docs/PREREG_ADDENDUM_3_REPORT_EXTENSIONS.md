# Pre-registration Addendum 3 — Report Extensions (B: adaptive detection, C: extended game, A: linkage)

**Committed:** 2026-12-08, before any primary experiment was run. Branch `report-extensions`.
Only non-outcome diagnostics were inspected before this commit: wallet first-trade month counts and
counts of wallets trading ≥3 markets within 60 days (legacy execution tables; no ROI, markout,
flag, or label information). Thresholds below are **prespecified practical design choices, not
established economic standards.** Primary hypotheses, thresholds, and decision rules will not be
changed after results are seen; anything added later is labeled exploratory.

## 0. Common definitions

- **Data:** corrected `phase1b.v1` tables rebuilt from local raw caches. Universe per sample =
  that sample's executions and positions only (Non-US: 197 markets; US: 134 markets), as in the
  presentation detector.
- **First trade** of a wallet = its earliest execution in the sample. **Window** = [first trade,
  first trade + 60 days].
- **Cohorts** (by first trade, UTC):

  | Sample | Validation (threshold calibration) | Test (all reported results) |
  |---|---|---|
  | **Non-US (primary)** | 2026-01-01 – 2026-02-28 | 2026-03-01 – 2026-07-29 |
  | **US (mandatory replication)** | 2026-03-01 – 2026-05-15 | 2026-05-16 – 2026-07-18 |

  Test end dates leave the full 60-day window inside the data (Non-US data end 2026-09-27,
  US 2026-09-16). Validation is used only to set flagging thresholds (flag counts, never
  performance), so its calendar overlap with the test period cannot leak outcome information.
- **Populations:** *active cohort* (primary) = cohort wallets with ≥3 distinct markets traded
  within their window (an evaluation-population filter applied identically to all detectors; it is
  not available to the detectors in real time). *All-wallet cohort* = all cohort wallets
  (secondary).
- **Evidence and availability (point-in-time):**
  - Economic: resolved, complete, positive-capital wallet-market positions
    (`prepare_eligible_positions`), available at `closed_ts` (fallback `resolution_ts`, never `end_ts`).
  - Directional: exposure-increasing executions' Stage 2 24h signed markout
    `A_24h = d·(p(t+24h) − p(t−))` (own trades excluded, Phase 1D primary tolerances, no outcome
    substitution). Available at `max(t + 24h, actual forward-price timestamp)`; because the forward
    price is the last trade at or before t+24h, this equals t+24h. Missing markouts = no evidence.
- **Scores** (recomputed only when evidence arrives): ROI-t (k = 3 resolved markets; identical to
  the presentation's ROI_t) and D-t (t-statistic of market-level mean markouts, ≥3 markets).
- **Policies:** econ (ROI-t), dir (D-t), adaptive hard switch (D-t until ROI-t is eligible, then
  ROI-t; one threshold), combined (optional secondary: (ROI-t + D-t)/√2 when both eligible, else
  whichever is eligible). EB is **not** used (pre-existing τ² = 0 tie defect, documented).
- **Calibration:** absolute threshold per policy such that **10%** of the *validation active
  cohort* is ever flagged within the window (sensitivity: 5%, 20%). Sequential: the unit is
  "ever flagged in 60 days", not each scoring time. If a policy cannot reach the target (too few
  eligible wallets), its threshold is the minimum (flag every eligible wallet), the shortfall is
  reported, and comparisons involving it are labeled *rate-unmatched*. Realized test flagging rates
  are reported and are **flagging rates, not false-positive rates** (no verified ground truth).
- **Reference labels (not informed-trader ground truth):** computed only from activity **after**
  the window (entries/executions after first trade + 60 days, to data end), hence disjoint from all
  detector inputs. *Econ-ref* positive = top decile, among label-eligible test active wallets (≥3
  future resolved positions), of future ROI-t. *Dir-ref* positive = top decile, among label-eligible
  wallets (≥3 future markets with markouts), of future D-t. Attrition (wallets without enough future
  activity) is reported; labels exist only for wallets that keep trading (survivorship caveat).
- **Inference:** wallet bootstrap for latency/coverage quantities; event-block bootstrap
  (events resampled with replacement, positions/executions weighted by multiplicity) for
  post-flag performance. 1,000 draws, percentile 95% CIs, seed 20261208. Bootstrap means reported
  alongside CIs.

## 1. Baseline verification (descriptive, required)

1. 54.9% divergence: reproduce with s38's definitions; report negative-mean-ROI shares among all
   comparable wallets, positive-D, and non-positive-D wallets (US, Non-US; GE if available), their
   difference, with wallet and event-block CIs. Also clipped and pooled ROI. Contemporaneous
   (same evaluation period) — not prediction.
2. Fixed-split chronology: recount, for the Non-US fixed resolution split, evaluation positions
   entered at/before vs after the wallet's latest training-outcome availability.

## 2. Extension B — Adaptive detection

**H-B1 (primary, Non-US; replicated in US):** at matched 10% validation flagging rates, the adaptive
detector (i) detects econ-ref-positive wallets meaningfully earlier than the econ detector, and
(ii) preserves post-flag economic performance within a 5-percentage-point noninferiority margin.

- **Endpoint 1 (timely detection):** ΔRMST = RMST_econ − RMST_adaptive (days, 60-day horizon,
  never-flagged = 60) among **econ-ref-positive** test active wallets. Met iff ΔRMST ≥ 7 days **and**
  the 95% wallet-bootstrap CI lower bound > 0. Failed iff CI upper bound < 7.
  Otherwise inconclusive.
- **Endpoint 2 (economic noninferiority):** Δ = mean clipped [−1, 5] gross ROI of positions entered
  strictly after the flag by flagged test active wallets, adaptive − econ (position level, until data
  end). Noninferior iff the 95% event-block CI lower bound > −0.05. Inferior iff the CI upper bound
  < −0.05. Otherwise not established. Failure to find a significant deterioration is **not**
  noninferiority.
- **Decision rule:** *Supported* = Endpoint 1 met AND noninferior. *Rejected* = Endpoint 1 failed
  OR inferior. *Inconclusive* = all other combinations (including: latency met but noninferiority
  not established — reported as a trade-off). Fewer than 20 econ-ref-positive wallets or fewer than
  30 post-flag positions per policy ⇒ *inconclusive (underpowered)*. Margin sensitivities:
  2.5 and 10 pp (secondary, do not change the primary classification).
- **Secondary (reported for all policies, both samples, active and all-wallet cohorts):**
  realized flag rates; cumulative coverage at 7/14/30/60 days; RMST over the full cohort and among
  dir-ref positives; conditional median days-to-flag among flagged (supplementary only);
  earlier-*correct* detection = reference-positive share among flagged and recall of each
  reference label; BUY capital remaining after flag (share of wallet's observed BUY capital);
  post-flag mean clipped ROI, pooled ROI, and mean A_24h markout; **matched comparison** against
  unflagged active wallets' positions entered after the same elapsed time (control positions
  weighted by the share of flagged wallets already flagged at that elapsed day); **common-calendar
  comparison**: positions entered from 2026-08-01 (Non-US) / 2026-07-20 (US) to data end by wallets
  flagged before that date. Dir vs econ comparisons are reported with the same estimands.
- **Exploratory (timing, B6):** two only: relationship between position-level 24h markout sign and
  clipped ROI by (a) entry-price bucket (<0.2, 0.2–0.5, 0.5–0.8, ≥0.8) and (b) time remaining to
  resolution at entry (<1d, 1–7d, 7–30d, ≥30d), test cohorts. Holm across the 2 families.
- **Not computed:** executable copy-trading PnL. Post-flag ROI and markouts are predictive-performance
  measures on historical transaction prices, not realizable returns.

## 3. Extension C — 3×4 game

Trader: Reveal (one identity), Hide-resolution (resolution-aware rotation, k = 3), Hide-entered
(≤2 entered markets per identity). Observer: Ignore, Econ, Dir, Adaptive (the B policies with the
validation thresholds). Inputs from the Non-US test active cohort, econ-ref positives (primary;
dir-ref positives and all flagged-on-unfragmented wallets as sensitivities), fragmenting each
wallet's window positions while preserving all trades:

- d(a,j) = share of reference wallets with any identity flagged within the window (Ignore: 0).
- A(a,j) = mean share of the wallet's observed BUY capital executed after the first flag **by the
  flagged identity** (primary, conservative); by all of the wallet's identities (optimistic
  sensitivity). Undetected = 0.
- c(a) = κ·(K̄_a − 1), K̄_a = mean identity count under a (window positions); κ, L, G, w
  hypothetical. U_T = E − c(a) − L·x(a,j); U_O = G_j·x(a,j) − w_j, x ∈ {d, A}. Baseline
  G_j = G, w_j = w for all monitoring policies; sensitivity G_dir = 0.5·G.
- Solved with `ext_game_solver.solve` (vertex enumeration; all extreme equilibria; verified best
  responses). Validated by reproducing the original 2×2 game. Compact grid: κ/L ∈ [0, 0.3],
  w/G ∈ [0, 1] (41×41), both payoff specifications. Uncertainty: 200 wallet-bootstrap draws of the
  (d, A) matrices at 3 representative parameter points; report share of draws with the same
  equilibrium regime. Questions: does dir/adaptive monitoring change the trader's preferred hiding
  method, its cost, and equilibrium observability; does ∂h*/∂d_K > 0 survive.
- The empirically evaluated adaptive policy is a monitoring rule; the game is a normal-form choice
  among such rules, not a dynamic game. Equilibria are conditional illustrations, not descriptions of
  Polymarket behavior.

## 4. Extension A — Behavioral linkage (lean, ~2h)

**H-A1:** at a false-link rate ≤ 0.1% (fraction of candidate negative pairs linked, calibrated on
the training split), behavioral linkage restores ≥ 25% of the econ-detector recall lost to
resolution-aware rotation.

- **Sources:** Non-US active wallets with ≥2 identities under resolution-aware rotation (window
  positions). **Train** = validation cohort sources; **test** = test cohort sources (disjoint
  source wallets, chronological). Balanced random fragmentation (same identity count) = secondary.
- **Candidates:** for identity i, every identity or background wallet j (all other sample wallets,
  unfragmented) whose first entry is in (last entry of i, last entry of i + 7 days]. Positives =
  consecutive fragments of the same source; all other candidates are negatives (temporally matched
  by construction; realistic imbalance). Linkage decision time = j's first entry + 7 days; features
  use only executions up to that time.
- **Features (pairwise similarity only; no identifiers, no single-identity activity levels):**
  event-overlap Jaccard, inverse-popularity-weighted event overlap, |Δ median log trade size|,
  |Δ median BUY price|, hour-of-day cosine, |Δ taker share|, log handoff gap.
  Leakage diagnostic: an "activity-only" logistic model using only j's own activity counts must not
  beat the similarity model; reported.
- **Methods:** no linkage; simple similarity (mean of feature percentile ranks); L2 logistic
  regression (numpy IRLS, trained on train sources); oracle (true chains).
- **Merging:** each i links to its highest-scoring candidate above threshold; each j accepts at
  most one predecessor (greedy by score) → chains; no other transitivity.
- **Downstream:** econ (ROI-t) detector, validation threshold, on merged identities.
  Primary positives = test sources flagged within the window on their unfragmented history.
  Recall_x = share of positives with any flagged merged identity containing one of their
  fragments within the window. Recovery = (R_est − R_frag)/(R_oracle − R_frag); undefined if the
  denominator ≤ 0. Supported iff realized test FLR ≤ 0.1% and recovery ≥ 0.25 with source-bootstrap
  95% CI lower bound > 0; rejected iff recovery CI upper bound < 0.25; otherwise inconclusive.
  Report PR curve/AUC, candidate-pool sizes, realized precision, false merges per source, and
  spurious flags (flagged merged identities containing false links / background wallets newly
  flagged after merging).
- **Cut:** financial/funding linkage, off-chain metadata, real-world association tests, graph
  models (documented limitation; Niusha suggested on/off-chain evidence).

## 5. Leakage controls (all extensions)

Point-in-time evidence only (unit-tested: perturbing future evidence leaves past scores
unchanged); validation-only threshold calibration; reference labels from post-window activity
only; source-wallet-disjoint, chronological linkage splits; no wallet/transaction identifiers as
features; negatives temporally matched by candidate construction.
