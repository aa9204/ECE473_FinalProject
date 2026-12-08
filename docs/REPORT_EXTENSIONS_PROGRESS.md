# Report Extensions — Progress Log (resumable)

**Branch:** `report-extensions` (from `main` @ 8bc8fb7). Not pushed, not merged.
**Environment:** `.venv` (Python 3.13 from `/opt/miniconda3`, `pip install -r requirements-lock.txt`).
Run everything as `.venv/bin/python src/<script>.py` from repo root.

## Status (updated 2026-12-08)

| Stage | Status | Outputs | Command |
|---|---|---|---|
| Env setup | done | `.venv/` | `pytest tests` → 97 passed, 3 xfailed; ext tests 20 passed |
| Corrected data rebuild | done (US 911 s, Non-US 1705 s, Pre 79 s; GE not rebuilt) | `data/processed/corrected/phase1b.v1/{us,nonus,pre}` | `cd src && ../.venv/bin/python ext_rebuild_one.py {US,Non-US,Pre}` |
| Evidence cache | done | `output/report_extensions/cache/` (gitignored) | `.venv/bin/python src/ext_evidence.py US Non-US` |
| Repro: detector tradeoff tables | done, exact (max diff 0) — commit a9fcf1e | `output/report_extensions/repro/` | `src/ext_p1_repro_detector.py` |
| 54.9% baseline check | done (US, Non-US) — a9fcf1e | `phase1/table_divergence_baseline.csv` | `src/ext_p1_divergence_baseline.py US Non-US` |
| Fixed-split chronology | done; 4,820 / 3,386 confirmed; rho 0.427 exact — a9fcf1e | `phase1/table_fixed_split_chronology.csv`, `table_repro_nonus_fixed_split.csv` | `src/ext_p1_chronology.py` |
| Repro: Stage 2 v2 persistence | done, exact (12 rows; US rho 0.314, Holm 0.017) | `repro/table_repro_stage2_persistence.csv` | `src/ext_p1_repro_stage2.py` |
| Preregistration | committed ccc8bbf | `docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md` | |
| Extension B | done — 4609ad0. Non-US primary: **rejected** (latency failed). US: inconclusive (underpowered, 15 < 20 positives) | `output/report_extensions/b/` | `src/ext_b_adaptive_detection.py Non-US US` |
| Extension C | done (Non-US only; US C replication not run) | `output/report_extensions/c/` | `src/ext_c_extended_game.py` |
| Extension A | done. Primary logit recovery 0.073 [-0.02, 0.17] → **rejected**; simple 0.164 [0.00, 0.33] inconclusive | `output/report_extensions/a/` | `src/ext_a_linkage.py` |
| Figures | done, visually checked | `output/report_extensions/figures/` | `src/ext_figures.py` |
| Technical summary | done | `docs/REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md` | |

## Methodological decisions (chronological)

1. Phase 0 audit correction: `s33.fixed_split_q1` **excludes** evaluation positions entered at or
   before the wallet's latest training-outcome availability. The 0.427 Non-US result uses only the
   3,386 positions entered after availability; the 4,820 earlier positions are dropped, not used.
   (To be independently re-verified after rebuild.)
2. Markout availability: `stage2_prices` matches the forward price as the last trade at or before
   `t+h` (within tolerance, before resolution). That value is only confirmed as "the price at t+h"
   at time `t+h`, so availability = `t+h` (≥ actual observed trade time `p_fwd_{h}h_actual_ts`).
   New detectors use availability = `max(t+h, p_fwd_actual_ts)` = `t+h` and record both.
3. `_rolling_skill_point_in_time_v2.csv` has no producer script in the repo; per
   `docs/PHASE_1C_RESULTS.md` it is the leakage-corrected output of current `s31`
   (`*_rolling_skill.csv`). Reproduction copies s31 output to that name and checks the documented
   fingerprint (Non-US: 684,305 rows; 53,136 wallets; 194,109 scored rows over 2,227 wallets).
4. EB rolling detector tie bug (pre-existing): when τ² ≤ 0 all eligible wallets get score μ and tie
   at p90 → all flagged (eb_skill k=3: 1,740/2,227). Documented only; ROI-t is the economic detector.

5. Extension A deviation from prereg: balanced random fragmentation (secondary) is cut — its
   identities overlap in time, so the sequential candidate design does not apply; a separate
   co-temporal candidate design would be needed (time). Documented as a limitation.
6. Exploratory timing (B6): reported descriptively with event-level summaries; no Holm-corrected
   hypothesis test was run (deviation; descriptive only).

7. Post-prereg deviations (reporting only, no endpoint/threshold change): `rate_unmatched` flag
   uses a 1/n tolerance (it was always True from rounding); EXPLORATORY eligibility-timing metrics
   (ever-eligible share, median days to first eligibility) were added to B after the primary run
   design and are labeled exploratory.
8. Detector repro: `table_task1_wallet_latency.csv` (8.8 MB) is byte-identical to the committed
   original, so it was not re-committed.

9. Extension A: `recall_under` crashed on dict id-maps (fixed before any A result existed). A
   supplementary "recall without false-owner chains" was added after seeing that most links are
   false merges (reporting only; preregistered recovery endpoint unchanged).
10. Extension C run for Non-US only (prereg primary); outputs use fixed filenames, so a US run
    would need a separate output dir.

## Remaining (needs the user)

- Review results and verdicts; decide whether to run US C replication.
- McKayla: earlier linkage experiment (A treated as new work).
- Push/merge only with approval. Intro/findings/conclusion are student-written.

## Cuts (and why)

- Financial (funding/transfer) linkage: no data in repo; collection out of timebox; unusable in a
  synthetic benchmark. Off-chain metadata (`name`/`pseudonym`/`bio` in raw trades): privacy risk,
  no linkage value. Real-world association tests: out of timebox. Niusha suggested on/off-chain
  evidence explicitly — this is a stated limitation.
- Earlier linkage experiment: not found anywhere in repo/history (pending McKayla). Extension A is new work.

## Known issues / blockers

- System python 3.9 incompatible with lockfile → solved by `.venv` (3.13).
- Corrected data missing on this machine → rebuilt from complete raw caches (473/473 markets).

