# Extension A2 — Multimodal Wallet Linkage: Technical Summary (2026-12-09)

Branch `report-extensions` (not pushed). Preregistration:
`docs/PREREG_ADDENDUM_A2_MULTIMODAL_LINKAGE.md` (ccada55). It was committed before any A2 linkage
score and discloses the label counts seen beforehand. Data audit:
`docs/REPORT_EXTENSIONS_A2_DATA_AUDIT.md`. Extension A results are unchanged and serve as the
benchmark.

All numbers are aggregates. No wallet, signer, account or pair-level record appears in any
committed file; those live only in `data/a2_private/` (gitignored). CIs are 95%.

Verdict vocabulary: supported / rejected / inconclusive / underpowered (exploratory).

## 1. Data sources obtained

| Source | What | Coverage |
|---|---|---|
| Polygon RPC (drpc public) | Calldata of each wallet's first and last fill → Order structs (maker, signer, signatureType); deposit-wallet `owner()` at the fill block | 4,279/4,279 wallets, 17.6k calls, 0 errors |
| Polymarket Gamma `public-profile` | Structural fields only: account id, `createdAt` | 3,892 profiles; 384 not found; 3 errors |
| Alchemy `alchemy_getAssetTransfers` (free key, user-supplied) | F1: earliest 100 incoming stablecoin transfers per wallet (USDC.e, USDC, pUSD) | 4,276/4,279 wallets |
| Alchemy, same endpoint | F2: transfers a→b and b→a for every evaluated pair | 2,105 pairs, 5,060 calls, 0 errors |
| Polygon RPC | Settlement check: the `to` contract of each candidate funding/direct transfer | per hash, cached |

Universe: Non-US active-cohort wallets (validation + test), n = 4,279.

## 2. Unavailable, and why

- **Full transfer histories.** About 87% of transfers are trade settlement (exchange, CTF, wrapper);
  the median is about 1,000–1,500 per wallet and direction; 24% of pilot wallets passed 10k. More
  than 2 h at free-tier rates and dominated by noise, so targeted F1/F2 collection was used instead
  (decided before results).
- **Keyless historical logs.** drpc allows 100-block ranges, 1rpc 50; Blockscout is behind a
  Cloudflare challenge; other public RPCs need keys or are disabled.
- **Historical profile state.** Only the current state is served, so off-chain features are
  retrospective.
- **Native POL gas funding.** Smart wallets are relayer-paid, so the signal is low; skipped.
- **By design, never collected:** free-text or image profile fields, usernames, cross-site identity
  data.

## 3. Proxy-wallet architecture and control-label coverage

Verified from Polymarket's exchange source (v1 and v2 `Order`, `Signatures`, `PolyProxyLib`,
`PolySafeLib`) and docs. An order carries maker, signer and signatureType:

- **EOA:** signer = maker.
- **POLY_PROXY / POLY_GNOSIS_SAFE:** ECDSA(signer) **and** maker = CREATE2(factory, salt(signer)).
  A successful fill is contract-enforced evidence that the signer controlled the maker at that
  block.
- **POLY_1271 deposit wallet** (default from 2026-05-04): signer = maker. The controller is
  `owner()` at the fill block; session keys are delegated, not controllers.
- v1 orders also arrive through two operator fee-module wrappers, verified by their OrderFilled
  emitters.

| Wallet type | Wallets | Controller verified |
|---|---|---|
| Gnosis Safe | 2,085 | 2,085 |
| Polymarket Proxy | 1,489 | 1,489 |
| EOA | 353 | 353 |
| Deposit wallet | 352 | 352 (owner at block) |

- Controller changes between the first and last fill: 0. Inconsistent controllers: 0.
- A signer maps to at most one Proxy and one Safe (deterministic CREATE2), so shared control is
  architecturally rare.

## 4. Verified common-control relationships

- **5 pairs** (10 wallets; 5 of 4,274 controllers): 4 are an EOA trading directly and through its
  own Safe; 1 is a Safe and a Proxy with the same signer. 2 of the 5 are cross-cohort.
- No deposit-wallet owner controls another trading address in the universe.
- Gamma account ids: exactly 4 shared-account pairs, all among the 5 control pairs. The account id
  encodes the same relation, so it is **not independent evidence** (pre-declared in the prereg).

## 5. Sample sizes and coverage

- Funding: 4,133 wallets (96.6%) have at least one non-infrastructure, non-settlement funder,
  from 1,767 distinct funders. 39 funders reach the degree threshold (≥ 20 universe wallets) and
  are treated as infrastructure.
- Track 1A: 5 positives, 100 matched comparison pairs (cohort, activity tercile, first-fill time),
  5 controller groups, 5-fold grouped CV.
- Track 1B: 1,000 top behavioral-similarity pairs (from 200k random pairs) and 1,000 matched
  random pairs. Financial missingness 0.2%; off-chain missingness 22.1% / 17.2%.
- Track 2: the Extension A test benchmark.
  - 7.40M candidate pairs, 605 true in-window links (of 3,450 true consecutive pairs).
  - 135 positive sources.
  - Fast downstream reimplementation reproduces Extension A exactly: 0.593 / 1.000 / 0.622, and
    0.444 contamination-free.

## 6. Findings

### Track 1A — recovering verified shared control (real wallets; exploratory, n = 5)

Threshold: 0.1% comparison-pair flag rate. This is **not** a false-link rate, because comparison
pairs are unlabeled.

| Method | Positives recovered | Comparison pairs flagged |
|---|---|---|
| Behavioral (logistic) | 0/5 (0.0) | 1/100 |
| Behavioral (simple) | 1/5 (0.2 [0.0, 0.6]) | 1/100 |
| Financial (logistic) | 4/5 (0.8 [0.4, 1.0]) | 1/100 |
| Financial rule (direct transfer OR shared funder) | 4/5 | 0/100 |
| Behavioral + financial | 4/5 | 1/100 |
| All incl. off-chain (retrospective) | 4/5 | 2/100 |
| Account-id rule (retrospective; dependent) | 4/5 | 0/100 |

- **Evidence composition:** all 4 financial hits are direct non-settlement transfers between the
  two wallets. 0/5 positives and 0/100 comparisons share a low-degree first funder.
- **Infrastructure-threshold sensitivity** (5 / 20 / 100) and the retrospective
  (all-transfers) variant: unchanged (rule 0.8 vs 0.0).
- **Interpretation:** these positives are mostly an EOA funding its own Safe. The direct transfer
  is a mechanical consequence of the control relationship, so the 4/5 shows the evidence is
  *present* for this architectural case. It does not show that financial evidence finds disguised
  common ownership.

### Track 1B — association among real wallets (no labels)

| Evidence | High behavioral similarity (n = 1,000) | Matched random (n = 1,000) |
|---|---|---|
| Direct non-settlement transfer | 0.2% (2) | 0.0% |
| Shared first low-degree funder | 0.1% (1) | 0.0% |
| Either | 0.3% (3) | 0.0% |
| Shared account id (retrospective) | 0.0% | 0.0% |

Financial relationships are associated with behavioral similarity, but they are extremely sparse:
3 in 1,000 even among the most similar pairs. These are associations, not ownership.

### Track 2 — synthetic benchmark with simulated evidence (conditional)

**Blocking ceiling:** perfect evidence on every true in-window link, with no false links, raises
recall from 0.593 to 0.696 against an oracle of 1.000. That is a recovery of **0.255**. Only 1,249
of 3,450 true consecutive links (36%) start within the 7-day candidate window.

**Grid** (168 cells × 20 replications):
- **Primary rule (evidence OR behavioral logistic):** contamination-free recovery ≤ −0.28 in every
  cell. The logistic's about 4,672 false links remain.
- **Secondary rule (evidence only):** contamination-free recovery is ≥ 0.25 with CI > 0 in **1/84
  cells** (p_true = 1, p_bg = 1e-6, no missingness: 0.252 [0.132, 0.375]). With p_bg ≥ 1e-4
  it is at most +0.01 (one cell; all others negative), and −0.6 to −1.05 at p_bg = 1e-3.

**Calibrated point** (from Track 1A and F1): p_true = 0.8, p_bg = 0/100, missingness = 0.034.

| Rule | Recall | Contamination-free recall | Recovery | Contamination-free recovery | Spurious skill flags |
|---|---|---|---|---|---|
| Evidence OR behavioral (primary) | 0.679 | 0.471 | 0.212 [0.088, 0.333] | **−0.297 [−0.540, −0.092]** | 15.0 per replication |
| Evidence only (secondary) | 0.676 | 0.676 | 0.205 [0.095, 0.338] | 0.205 [0.095, 0.338] | 0 |

Calibration caveats:
- p_true comes from 5 control pairs of an architectural type.
- p_bg = 0/100 only bounds the false-evidence rate below about 3% (rule of three); the 1,000
  random pairs of Track 1B bound it below about 0.3%. Both bounds lie inside the region where the
  grid shows contamination-free recovery turning negative (p_bg ≥ 1e-4). The data cannot certify
  the low false-evidence rate that a gain would require.

## 7. Hypotheses

| Id | Hypothesis | Result | Verdict |
|---|---|---|---|
| H1 | Verified control labels at a usable rate | 5 pairs (< 30) | **rejected** as a confirmatory label source. Labels exist but are architecturally rare. |
| H2 | Financial improves on behavioral (E1: A4 − A1) | +0.8 [0.4, 1.0] | **underpowered (exploratory)** |
| H3 | Off-chain adds information (E3: A5 − A4, retrospective) | 0.0 [0.0, 0.0] | **underpowered (exploratory)**; account id is not independent |
| H4 | Combined improves on behavioral (E4) | +0.8 [0.4, 1.0] | **underpowered (exploratory)** |
| H5 | Contamination-free detection recovery ≥ 0.25 at the calibrated point (primary rule) | −0.297 [−0.540, −0.092] | **rejected**. Secondary evidence-only rule: 0.205 [0.095, 0.338], inconclusive and below target. |
| H6 | Difficulty decomposition | see §8 | descriptive |

## 8. Does more evidence improve contamination-free detection? Where the difficulty comes from

- **Estimator choice is not the bottleneck.** Combining evidence with the behavioral logistic
  inherits its false merges, so contamination-free recovery is negative everywhere.
- **Candidate generation (blocking) caps any method** at 0.255 recovery in this design. The 25%
  target is reachable only with perfect, noise-free evidence.
- **Background false-evidence rate** is decisive. Evidence helps only if fewer than about 1 in
  100,000 unrelated candidate pairs carry it, a rate our real-wallet data cannot verify.
- **Sparsity:** real financial links occur in 0.3% of the most similar pairs.
- **Imbalance:** 7.40M test candidates for 605 true links (base rate 8.2e-5).
- **Label uncertainty:** only 5 verified control pairs, all architectural.

## 9. What can and cannot be inferred about ownership

**Can:**
- Contract-enforced *control* of each trading address at fill time.
- That 5 pairs share a controller.
- That financial links are rare and concentrated among behaviorally similar pairs.

**Cannot:**
- **Shared control ≠ common individual ownership** (shared or custodial keys, automation).
- **Different controllers ≠ different owners**: one person may hold many keys, which is exactly the
  concealment case. It is invisible to control labels.
- **Financial association ≠ control or ownership.**
- **Synthetic results** are conditional on the simulated evidence model and the Extension A
  fragmentation design.
- No real-world identity was sought or inferred.

## 10. How this addresses the feedback

The TA suggested linking wallets of the same trader with on-chain and off-chain data.

- **On-chain:** we recovered verifiable wallet control for all 4,279 wallets. We collected funding
  and direct-transfer evidence with settlement and infrastructure filtering.
- **Off-chain:** we used the official public-profile API's structural fields only.
- **Evaluation:** each modality was tested against verified control, against matched comparisons,
  and in a controlled downstream-detection benchmark.

The answer is conditional and mostly negative:
- On-chain evidence does mark the few architectural shared-control pairs.
- Real-world financial links are too sparse to reconstruct fragmented histories.
- Under synthetic fragmentation, extra evidence improves contamination-free detection only if it
  is near-perfect and near-noise-free, and even then the candidate design caps recovery at about
  0.25.

## 11. Reproduce

```bash
# key: data/a2_private/api_keys.env (gitignored) with ALCHEMY_API_KEY=...
.venv/bin/python src/ext_a2_collect.py pilot 100
.venv/bin/python src/ext_a2_collect.py collect
.venv/bin/python src/ext_a2_control.py full
.venv/bin/python src/ext_a2_financial.py funding
.venv/bin/python src/ext_a2_track1.py prepare
.venv/bin/python src/ext_a2_financial.py pairs
.venv/bin/python src/ext_a2_track1.py analyze
.venv/bin/python src/ext_a_linkage.py            # writes the private Track 2 benchmark
.venv/bin/python src/ext_a2_track2.py ceiling
.venv/bin/python src/ext_a2_track2.py grid
.venv/bin/python src/ext_a2_track2.py calibrated
.venv/bin/python src/ext_a2_figure.py
.venv/bin/python -m pytest tests/test_ext_a2_*.py
```

All collectors are cached and resumable. Do not run funding and pair queries concurrently (free-tier
rate limits).

**Deviations and notes:**
- Prereg §0 disclosure: Track 1A became exploratory and the account id was demoted to an agreement
  check.
- The Track 2 grid was also run for the secondary evidence-only rule.
- The blocking-ceiling run was added for H6.
- The Track 1 analysis took about 19 h of wall time because of public-RPC throttling of settlement
  lookups.
- A cache-write race was fixed (atomic writes) before results.
- The optional game extension (§8 of the request) was not run: there is no valid real-wallet
  linkage estimate to feed it.
