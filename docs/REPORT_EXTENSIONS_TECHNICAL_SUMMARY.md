# Report Extensions — Technical Summary (2026-12-08)

Branch `report-extensions` (not pushed). Preregistration: `docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md`
(commit ccc8bbf, made before any primary experiment). All CIs are 95%. "Event-block" = events
resampled with replacement. This file is a results record for the authors; it is not report prose.

Verdict vocabulary (prereg): **supported** / **rejected** / **inconclusive**. A non-significant
difference is never read as "no effect".

---

## 1. Baseline verification (Phase 1)

| Check | Result | Status |
|---|---|---|
| Detector trade-off tables (task 1–4, rotation detail) regenerated | max abs diff 0.0 on every table (4.40%, 58.0/40.7%, 40.42 d, 52.3%, 6.51/3.34/2.08 reproduce) | **exact** |
| Stage 2 v2 persistence (US, Non-US; 12 rows) | US 24h D→Future D ρ = 0.314, Holm p = 0.017 (286 wallets); all 12 rows max diff 0.0 (Holm uses committed GE p-values; GE not rebuilt) | **exact** |
| Non-US fixed-split ρ = 0.427 (s33) | ρ 0.4269 [0.330, 0.504], gap 0.416 [0.298, 0.520], 266 wallets, 61 events, perm p 0.001 | **exact** |

### 1a. Fixed-split chronology (Non-US, 8,206 evaluation positions of scored wallets)

| Quantity | Count |
|---|---|
| Entered **after** the wallet's latest training-outcome availability (used by s33) | **3,386** |
| Entered **at/before** it (excluded by s33) | **4,820** — confirmed |
| Of the 3,386: entered before the *last* training market's availability overall | 289 |

- The 0.427 estimate uses only the 3,386 point-in-time positions; the 4,820 are dropped, not used
  (Phase 0 audit correction confirmed).
- Contrast (not point-in-time): all 8,206 positions → ρ 0.348 [0.266, 0.415], 448 wallets.
- Residual cross-wallet look-ahead: the EB prior (μ, τ²) uses all training markets, so for the 289
  positions the population prior contains outcomes not yet available at entry. Wallet-level
  evidence is point-in-time; the population prior is not, for those 289 positions.
- Interpretation boundary: the fixed split measures **retrospective persistence** (rank stability
  of a score fixed at the split date) over positions entered after the wallet's own evidence was
  available. It is not a **prospective identification** test (no rolling flag, no flag-time
  information set). The prospective analogue is Extension B.

### 1b. The 54.9% "positive D, negative ROI" figure (contemporaneous, evaluation period)

Same definitions as s38 (eval-period mean 24h markout D, ≥3 eval markets, sd > 0; eval mean
unclipped gross ROI < 0). Wallet bootstrap and event-block bootstrap, 1,000 draws each.

| Sample | Share negative ROI: D > 0 | D ≤ 0 | all comparable | Diff (D>0 − D≤0) | wallet CI | event-block CI |
|---|---|---|---|---|---|---|
| US (40 events) | **54.9%** (n = 255) | 74.3% (n = 397) | 66.7% (n = 652) | −19.4 pp | [−26.7, −12.0] | [−30.5, +5.6] |
| Non-US (61 events) | 41.7% (n = 223) | 61.6% (n = 281) | 52.8% (n = 504) | −19.9 pp | [−27.8, −11.8] | [−30.0, −11.4] |

Robustness (Non-US): clipped [−1, 5] ROI −18.4 pp [−30.4, −11.1]; capital-pooled ROI −21.3 pp
[−31.0, −11.0] (event-block). US: clipped −18.5 pp; pooled −23.1 pp.

- 54.9% reproduces exactly but is **below** its own baseline (negative ROI is the majority outcome
  for all wallets). Positive directional performance is associated with a *lower* share of negative
  ROI; it does not mark an unusual divergence.
- US event-block CI spans 0; Non-US excludes 0.
- Both quantities are measured in the same period: contemporaneous association, not prediction.

---

## 2. Extension B — adaptive observer (directional → economic evidence)

Design: 60-day window from first trade; thresholds calibrated on the validation cohort to a 10%
"ever flagged" rate (5%, 20% sensitivity); strict point-in-time (outcome at `closed_ts`, markout
at t + 24h). Reference labels: top decile of post-window ROI-t (econ_ref) / D-t (dir_ref), ≥3
future markets. Endpoint 1: ΔRMST (econ − comparator) among econ_ref positives ≥ 7 days with CI
lower bound > 0. Endpoint 2: post-flag clipped ROI difference, noninferiority margin 5 pp.

### Non-US (PRIMARY) — verdict: **rejected**

Test active cohort 2,343; econ_ref eligible 218 / positives 22; dir_ref eligible 127 / positives 13.
Thresholds (|t|): econ 3.005, dir 1.538, adaptive 3.411, combined 3.302; validation rate 10.02%.

| Comparison (10%) | ΔRMST days [CI] | Endpoint 1 | Δ post-flag ROI [CI] | NI 5 pp | NI 2.5 / 10 pp | Verdict |
|---|---|---|---|---|---|---|
| **Adaptive vs econ** | −0.0001 [−0.0003, 0.0] | failed | −0.024 [−0.064, 0.020] | not established | not est. / noninferior | **rejected** |
| Dir vs econ | −13.4 [−23.5, −5.1] | failed | −0.147 [−0.225, −0.043] | not established | inferior / not est. | rejected |
| Combined vs econ | −0.04 [−4.4, 4.3] | failed | −0.041 [−0.086, 0.010] | not established | — / noninferior | rejected |

Sensitivity: 5% — adaptive ΔRMST 0.0, Δ ROI +0.023 [−0.045, 0.105] (noninferior), rejected on
latency. 20% — adaptive ΔRMST −1.83 [−4.65, −0.00003], Δ ROI −0.106 [−0.149, −0.067] (inferior).

Descriptives (10%):
- Realized test flag rates: econ 10.8%, adaptive 10.5%, dir 7.3%, combined 10.2%. These are
  realized flag rates, not false-positive rates.
- Recall of econ_ref positives: econ 0.455, adaptive 0.455, dir 0.091. Recall of dir_ref
  positives: dir 0.308, econ 0.154.
- Post-flag clipped ROI:
  - econ −0.008 [−0.054, 0.033] (n = 484 positions, 88 wallets, 60 events)
  - adaptive −0.032 [−0.073, 0.007] (n = 636)
  - dir −0.155 [−0.212, −0.089] (n = 1,077)
- Excess over matched unflagged control: econ +0.103 [0.013, 0.178]; adaptive +0.078 [0.011,
  0.138]; dir −0.061 [−0.103, −0.018].
- Post-flag 24h markouts: CIs span 0 for all policies.
- Remaining BUY capital share after flag: econ 0.173, adaptive 0.202, dir 0.397.

Mechanism (descriptive): the adaptive threshold calibrated to 10% is high (3.41), so adaptive flags
almost always occur after the switch to economic evidence; directional evidence arrives earlier
(EXPLORATORY: median first eligibility 8.4 d dir vs 23.6 d econ) but is sparse (A_24h available
for 39.7% of Non-US executions; ever eligible 32% dir vs 77% econ) and weakly predictive of future
economic performance.

### US (mandatory replication) — verdict: **inconclusive (underpowered)**

Test active 1,529; econ_ref eligible 145 / positives 15 (< 20 prereg minimum); dir_ref positives 9.

| Comparison (10%) | ΔRMST days [CI] | Δ post-flag ROI [CI] | NI 5 pp |
|---|---|---|---|
| Adaptive vs econ | −0.002 [−0.006, 0.0] | +0.006 [−0.037, 0.044] | noninferior |
| Dir vs econ | −18.9 [−29.5, −8.9] | −0.001 [−0.181, 0.225] | not established |

- Calibration did not transfer: realized test flag rates were 28.8% econ / 28.5% adaptive /
  12.9% dir vs the 10% validation target. This is reported as a rate mismatch, not a false-positive
  rate.
- The noninferior label is overridden by the underpowered rule.

---

## 3. Extension C — 3 × 4 Hide-or-Watch game (Non-US, measured inputs)

Trader: Reveal / Hide-resolution / Hide-entered; Observer: Ignore / Econ / Dir / Adaptive.

**Solver:**
- Vertex enumeration (all extreme equilibria), validated in `tests/test_ext_game_solver.py`.
- Reproduces the committed 2×2 sweep and closed form.
- The restricted 3×4 game reproduces the 2×2.

Measured inputs, econ_ref positives (n = 22):

| Trader action (K̄ identities) | d: Econ | Dir | Adaptive | A_det: Econ | Dir | Adaptive |
|---|---|---|---|---|---|---|
| Reveal (1.00) | 0.455 | 0.091 | 0.455 | 0.332 | 0.049 | 0.332 |
| Hide-resolution (2.55) | 0.500 | 0.091 | 0.500 | 0.0024 | 0.0008 | 0.0031 |
| Hide-entered (5.50) | 0 | 0 | 0 | 0 | 0 | 0 |

- **Detection vs actionable detection.** Under hide-resolution, monitors still flag the abandoned
  identity once its positions resolve (d = 0.50). Almost none of the detected identity's future
  activity remains, though (A_det ≈ 0.002–0.003 vs 0.33 under Reveal). Detection-only payoffs
  therefore overstate what monitoring buys against resolution-aware rotation.
- A_all (optimistic: future activity of all identities) under hide-resolution: 0.32 econ.

Grid over κ/L ∈ [0, 0.3] × w/G ∈ [0, 1], 41 × 41 cells, G_dir = 1 (hypothetical parameters):

| Payoff spec | Unique-equilibrium cells | Observer support shares | Trader support shares | Max observability |
|---|---|---|---|---|
| Detection-only | 52.3% | Ignore 54.7%, Adaptive 31.4%, Ignore+Adaptive 13.9% | Reveal 82.9%, Reveal+Hide-entered 13.9%, Hide-entered 3.2% | 0.455 |
| Timing-adjusted (detected identity; primary) | 87.6% | Ignore 66.6%, Ignore+Adaptive 21.7%, Adaptive 11.7% | Reveal 74.2%, Reveal+Hide-resolution 21.7%, Hide-entered 2.4%, Hide-resolution 1.7% | 0.332 |
| Timing-adjusted (all identities; sensitivity) | 64.2% | Ignore 66.6%, Adaptive 26.4%, Ignore+Adaptive 7.0% | Reveal 90.1%, Reveal+Hide-entered 7.0%, Hide-entered 3.0% | 0.332 |

- **Nonuniqueness.** Econ and Adaptive columns are identical under detection-only (and nearly so
  under timing-adjusted). "Adaptive" in a support label means "Econ or Adaptive": Econ appears in
  some extreme equilibrium in 45.3% of detection-only cells. Dir is almost never in support (≤ 0.8%).
  This is the normal-form choice given measured inputs, not a claim that the evaluated adaptive
  policy (Extension B) outperforms Econ.
- **Which hiding action is used in mixed equilibria differs by payoff spec.** It is Hide-entered
  under detection-only and Hide-resolution under timing-adjusted. Timing makes the cheaper
  rotation sufficient.
- **Uncertainty.** 200 wallet-bootstrap draws of the inputs at 3 grid points
  (`table_c_uncertainty_propagation.csv`).
  - Supports are stable at low costs (κ/L = 0.02, w/G = 0.05): observer support same in 81–100% of
    draws, trader support same in 93–100%.
  - At κ/L = 0.10, w/G = 0.10 under detection-only they are not stable (48% / 48%).
  - Equilibrium observability CIs, e.g. timing-adjusted at (0.05, 0.20): [0.000, 0.079].
- **Comparative static** (timing-adjusted, 28 interior unique-equilibrium cells): raising detection
  of both hiding actions by 0.01 raises equilibrium hide probability in 100% of cells, with
  supports unchanged. In a mixed equilibrium the trader's mix is pinned down by the observer's
  indifference condition.
- G_dir = 0.5 sensitivity and other reference sets (dir_ref, any-flagged) are in
  `table_c_equilibrium_grid.csv`.

All payoff parameters are hypothetical; equilibria are conditional illustrations, not descriptions
of Polymarket behavior.

---

## 4. Extension A — behavioral linkage vs synthetic resolution-aware rotation (Non-US)

**Design:**
- Sources: active-cohort wallets with ≥ 2 resolution-aware identities. Train = 962 validation-cohort
  sources; test = 954 test-cohort sources. 2,363 unrotated background predecessors.
- Candidates: successors starting within (last entry, +7 d]. Point-in-time profiles.
- Threshold at the train-negative 99.9th percentile (FLR 0.1%).
- Greedy one-to-one chaining.

| Pairwise (test) | Candidates | True links | AP | Realized FLR | Pair recall | Pair precision |
|---|---|---|---|---|---|---|
| Simple similarity | 7,395,693 | 605 | 3.2e-4 | 0.027% | 0.000 | 0.000 |
| Logistic (primary) | 7,395,693 | 605 | 1.3e-3 | 0.063% | 0.018 | 0.002 |
| Activity-only (leakage check) | 7,395,693 | 605 | 6.4e-4 | 0.081% | 0.002 | 0.000 |

Base rate 8.2e-5. Blocking ceiling: only 1,249 of 3,450 true consecutive pairs (36%) start within
the 7-day window.

**Downstream recall** of econ-detector positives (n = 135 test sources flagged on unfragmented
histories, so unfragmented recall = 1 by construction):

| Linkage | Recall | Recall w/o false-owner chains | Sources flagged via false-link chains | Spurious flags (non-positive sources) |
|---|---|---|---|---|
| None (fragmented) | 0.593 | 0.593 | 0 | 0 |
| Simple | 0.659 | 0.422 | 63 | 20 |
| Logistic | 0.622 | 0.444 | 54 | 18 |
| Oracle | 1.000 | 1.000 | 0 | 0 |

**Recovery** = (R_est − R_frag) / (R_oracle − R_frag), source bootstrap:
- Logistic (PRIMARY): **0.073 [−0.02, 0.17] → rejected** (CI upper < 0.25; FLR target met).
- Simple: 0.164 [0.00, 0.33] → inconclusive.

False merges: chains with > 1 owner were 670 (simple) and 977 (logistic) across 954 test sources.
Nearly all estimated links are false, and the apparent recall gain is produced by merging other
wallets' histories. Counting only chains with no foreign history, recall falls below the
no-linkage level. Synthetic linkage results say nothing about real-world common ownership.

---

## 5. Limitations and deviations

- **US calibration did not generalize** (≈ 29% realized vs 10% target), and US B is underpowered
  (15 < 20 econ_ref positives).
- **Markout sparsity:** A_24h is available for 29.8% (US) and 39.7% (Non-US) of executions, which
  limits directional evidence.
- **Reference labels** need ≥ 3 post-window markets. This creates attrition and survivorship
  (`table_b_reference_attrition_*.csv`). Labels are statistical, not verified informed-trader
  labels.
- **EB rolling-detector tie bug** (pre-existing; all wallets tie when τ² ≤ 0): documented, not
  fixed. ROI-t is the economic detector.
- **GE** corrected tables were not rebuilt. GE appears only through committed p-values in the Holm
  family.
- **Cuts and narrowed scope:**
  - C was run on Non-US only (prereg primary). The US C replication was not run.
  - A balanced random fragmentation was cut (co-temporal identities need a different candidate
    design).
  - Financial / off-chain linkage, real-world association tests and graph models were cut.
  - The earlier linkage experiment was not found (pending McKayla).
  - B6 timing is descriptive only (no Holm-tested hypothesis).
- **Post-prereg reporting additions** (no endpoint or threshold changes):
  - `rate_unmatched` 1/n tolerance.
  - EXPLORATORY eligibility-timing metrics in B.
  - A: recall without false-owner chains.
  - A: fixed a crash (`recall_under` id-map type) before any A result existed.
- **No executable copy-trading PnL.** ROI is a predictive measure.

## 6. Reproduce

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements-lock.txt
cd src && for s in US Non-US Pre; do ../.venv/bin/python ext_rebuild_one.py $s & done; wait; cd ..
.venv/bin/python src/ext_evidence.py US Non-US
.venv/bin/python src/ext_p1_repro_detector.py
.venv/bin/python src/ext_p1_repro_stage2.py
.venv/bin/python src/ext_p1_chronology.py
.venv/bin/python src/ext_p1_divergence_baseline.py US Non-US
.venv/bin/python src/ext_b_adaptive_detection.py Non-US US
.venv/bin/python src/ext_c_extended_game.py Non-US
.venv/bin/python src/ext_a_linkage.py
.venv/bin/python src/ext_figures.py
.venv/bin/python -m pytest tests/test_ext_*.py
```

**Outputs:**
- Tables: `output/report_extensions/{phase1,repro,b,c,a}/`
- Figures: `output/report_extensions/figures/fig{1,2,3}_*.{png,pdf}`
- Logs: `output/report_extensions/logs/`
