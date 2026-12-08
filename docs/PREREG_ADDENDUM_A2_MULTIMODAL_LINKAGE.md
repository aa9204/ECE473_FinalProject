# Preregistration Addendum A2 — Multimodal (behavioral, on-chain, off-chain) wallet linkage

Status: written and committed **before** any A2 linkage score, enrichment, recall or recovery was
computed. At commit time the only A2 quantities seen were the feasibility figures in
`docs/REPORT_EXTENSIONS_A2_DATA_AUDIT.md`: pilot decoding/coverage, transfer composition, and the
*count* of verified shared-control pairs (label availability). Extension A's preregistration,
thresholds and results (`docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md`, `output/report_extensions/a/`)
are unchanged and serve as the historical benchmark.

Motivation: TA feedback — explore linking wallets of the same trader with on-chain and off-chain
data. Extension A found behavioral linkage recovery of 0.073 [−0.02, 0.17] (rejected), pair
precision about 0.2%, and contamination-free recall below the no-linkage level.

## 0. Information seen before this commit (disclosure)

From the full control collection (`a2_control_summary.json`):
- 4,279/4,279 wallets have a verified controller; 0 inconsistent; 0 controller changes.
- **5 verified shared-control pairs** (10 wallets): 4 are EOA + Safe signed by the same EOA, and
  1 is Safe + Proxy with the same signer. 2 of the 5 pairs are cross-cohort.
- Gamma account ids: 4 shared-account pairs, all 4 among the 5 control pairs.

Decisions taken **because of these counts, before any score was computed**:
1. Track 1A is exploratory under the power rule (5 < 30). It is reported with estimates and
   cluster CIs only; the H2–H4 verdicts are "underpowered (exploratory)".
2. The shared account id coincides with the control relation (Polymarket accounts are keyed to
   the signer), so it is **not independent evidence**. A3/A5 are reported as an agreement /
   dependence check, not as independent predictors of control. `neg_log_created_gap` stays as
   an A3 feature (also flagged retrospective).
3. Track 1B (association) and Track 2 (synthetic, calibrated from Track 1A and F1 rates) become
   the main empirical and conditional evidence. The Track 2 calibrated point uses p_true from
   only 5 positives, so the full sensitivity surface is the primary Track 2 output and the
   calibrated-point verdict is reported with that caveat.

## 1. Data, universe, temporal availability

- **Universe U:** Non-US active-cohort wallets (validation + test), n = 4,279 (Extension B/A definition).
- **On-chain control** (ext_a2_collect.py; drpc public RPC):
  - For each wallet, its first and last fill transaction.
  - Order structs are decoded from calldata, giving signer and signature type.
  - Deposit-wallet `owner()` is read at the fill block.
  - Availability: the fill block time (historical).
- **Financial** (ext_a2_financial.py; Alchemy):
  - F1: earliest 100 incoming stablecoin transfers per wallet (USDC.e, USDC, pUSD).
  - F2: pair-directed transfers a→b and b→a for evaluated pairs.
  - Availability: block timestamp of each transfer.
- **Off-chain structural** (Gamma public-profile):
  - `users[].id` (account id) and `createdAt`.
  - Current-state only, so **retrospective**; never used in a prospective claim.
  - Free text and images are never collected.
- **Behavioral:** Extension A profile features (`profiles`, `pair_features`) on each wallet's
  executions up to the pair evaluation time T_pair = max(first fill of a, first fill of b) + 7 days.

**Point-in-time rule for financial features:** only transfers with timestamp ≤ T_pair are used
(prospective). A secondary *retrospective* variant uses all collected transfers and is labeled as
such.

## 2. Track 1A — verified common-control benchmark (real wallets)

### Reference pairs

- **Positive:** an unordered pair of distinct wallets in U whose verified controller is the same
  address. Controllers:
  - Proxy/Safe: the order signer, contract-enforced.
  - EOA: the address itself.
  - Deposit wallet: `owner()` at the fill block.

  Wallets whose controller is unrecovered or inconsistent across fills are excluded from positives.
- **Comparison (unlabeled, NOT verified negatives):** for each positive pair (a, b), 10 pairs
  (a, b′) and 10 pairs (b, a′), where b′ / a′ are drawn from U:
  - same cohort as the replaced member;
  - same activity tercile (`n_markets_window`);
  - nearest first-fill time (±14 days, widening if needed).

  Wallets sharing a controller with the anchor are excluded. Seed 20261208.

### Predictor sets

Exclusions (never predictors): controller, signer, signature type, deposit-wallet flag, owner, and
any function of them.

| Set | Features |
|---|---|
| A0 | none |
| A1 behavioral | the 7 Extension A pairwise features (`jaccard`, `idf_overlap`, `neg_d_logsize`, `neg_d_price`, `hour_cos`, `neg_d_taker`, `neg_log_gap` with gap clipped at 0) |
| A2 financial | `direct_transfer` (any non-settlement transfer a↔b ≤ T_pair); `n_direct`; `shared_funder` (same first non-infrastructure funder); `inv_degree_funder_overlap` (Σ over shared funders in F1 of 1/deg); `neg_log_funding_gap` (first-funding time difference) |
| A3 off-chain (retrospective) | `shared_account_id`; `neg_log_created_gap` |
| A4 | A1 + A2 |
| A5 | A1 + A2 + A3 |

**Settlement exclusion:** a transfer is settlement if its transaction's `to` is a Polymarket exchange,
fee-module wrapper, CTF, NegRisk adapter or pUSD contract (looked up per hash), or the hash is a
known fill. Only non-settlement transfers count as financial evidence.

**Infrastructure filter** (fixed before results): a counterparty is infrastructure if it is a known
Polymarket contract or it funds ≥ 20 wallets of U in F1 ("high-degree"). Sensitivity thresholds:
5 and 100.

### Methods

- Interpretable rules: A2-rule = `direct_transfer OR shared_funder`; A3-rule = `shared_account_id`.
- Behavioral simple similarity: as in Extension A, percentile ranks referenced to training-fold
  comparison pairs.
- L2 logistic (λ = 1, IRLS) for A1, A4, A5, positive vs comparison.
- Missing features are imputed with the training-fold comparison median, plus a missingness
  indicator per modality.

### Splits

5-fold grouped cross-validation. Each controller group and all comparison pairs anchored on it stay
in one fold. Fold assignment is a seeded permutation of controller groups. Thresholds and models are
fit on 4 folds and applied to the held-out fold.

### Calibration

Threshold = 99.9th percentile of training-fold **comparison-pair** scores. This gives a 0.1%
*comparison-pair flag rate*. It is **not** a false-link rate, because comparison pairs are unlabeled.

### Endpoints (Track 1A)

- **E1 (primary):** verified-positive recall at the 0.1% comparison flag rate, A4 minus A1. The CI
  comes from a cluster bootstrap over controller groups (1,000 draws).
  - Supported: CI lower bound > 0.
  - Rejected: CI upper bound < 0.05.
  - Otherwise: inconclusive.
- **E2:** A2-rule enrichment, P(evidence | positive) / P(evidence | comparison), with cluster-bootstrap CI.
- **E3:** A5 minus A4 recall (retrospective).
- **E4:** A5 minus A1 recall.
- **Power rule:** if fewer than 30 positive pairs exist, Track 1A is exploratory (estimates and CIs
  only, verdict "underpowered").

## 3. Track 1B — real-wallet association (no labels)

- **Pairs:** 1,000 high-behavioral-similarity pairs (top A1-simple scores among 200,000 random
  cross-wallet pairs of U, excluding verified-control pairs) and 1,000 matched random pairs (same
  matching as §2).
- **Report:** evidence coverage, frequency of direct non-settlement transfers and shared
  low-degree funders, agreement between modalities, enrichment (high-similarity vs matched), and
  sensitivity to the infrastructure threshold.
- These are associations only, not ownership.

## 4. Track 2 — controlled synthetic benchmark (conditional)

Uses the Extension A test benchmark unchanged:
- resolution-aware rotation;
- the 7.40M test candidate pairs;
- 605 true consecutive links;
- the econ detector at the Extension B 10% threshold;
- 135 positive sources.

**Simulated evidence** (clearly labeled):
- Each true consecutive fragment pair carries a financial link with probability `p_true`.
- Each false candidate pair carries one with probability `p_bg`.
- Evidence is unobservable with probability `m` (missingness) independently per pair.

**Linking rule:** link (i, j) if `evidence` OR the Extension A logistic score ≥ its preregistered
threshold. Evidence-only linking is a secondary rule. Greedy one-to-one chaining as in Extension A.

**Grid:**

| Parameter | Values |
|---|---|
| p_true | 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0 |
| p_bg | 1e-6, 1e-5, 1e-4, 1e-3 |
| m | 0, 0.3, 0.6 |

Each grid cell uses 20 replications (seeded).

**Calibrated point:**
- p_true = the Track 1A A2-rule evidence rate among verified-control positives.
- p_bg = the per-pair A2-rule evidence rate among Track 1A comparison pairs.
- m = the share of U lacking any F1 funding record.

The calibration takes verified *control* pairs as a proxy for fragments of one trader. This is an
assumption and is stated as such.

**Endpoints (Track 2):** fragmented recall, linked recall, contamination-free recall, oracle recall;
recovery = (R_est − R_frag)/(R_oracle − R_frag) (undefined if the denominator ≤ 0); and
**contamination-free recovery** = (R_cf − R_frag)/(R_oracle − R_frag). Also spurious skill
classifications from incorrect merges.

**H5 (calibrated point):**
- Supported if contamination-free recovery ≥ 0.25 with replication-and-source bootstrap CI lower
  bound > 0.
- Rejected if the CI upper bound < 0.25.
- Otherwise inconclusive.

The surface is reported as a sensitivity analysis: the region where contamination-free recovery
is ≥ 0.25.

## 5. Hypotheses

| Id | Hypothesis | Test |
|---|---|---|
| H1 | Verified shared-control relationships exist in U at a usable rate | descriptive; ≥ 30 pairs → Track 1A confirmatory |
| H2 | Financial evidence improves on behavioral linkage | E1 (A4 − A1) |
| H3 | Structural off-chain metadata adds information | E3 (retrospective) |
| H4 | Combining all evidence improves on behavioral alone | E4 |
| H5 | Gains translate into contamination-free detection recovery | Track 2 at the calibrated point |
| H6 | Difficulty decomposition (sparsity, imbalance, label uncertainty) | descriptive |

## 6. Leakage controls and privacy

- Control relationships define labels only. No controller- or signature-derived predictor is used.
- Point-in-time cutoff T_pair for behavioral and financial features.
- Off-chain features are flagged retrospective.
- Grouped splits keep a controller group and its anchored comparison pairs together.
- Thresholds are fit on training folds only.
- Pair-level, address-level, controller and raw-profile data stay in `data/a2_private/`
  (gitignored). Outputs and documents contain aggregates only. Staged files are checked before
  every commit.

## 7. Interpretation limits

- Shared control ≠ common individual ownership (shared or custodial keys, automation).
- Different controllers ≠ different owners (one person can hold several keys).
- Financial association ≠ control.
- Verified-control pairs are an architectural phenomenon (for example an EOA trading directly and
  through its own wallet, or migration to a deposit wallet). They are not demonstrated
  concealment.
- Synthetic evidence results are conditional on the simulation assumptions.
