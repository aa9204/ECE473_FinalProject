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

## Extension A2 — multimodal linkage (started 2026-12-08 ~19:40 UTC)

| Stage | Status | Outputs | Command |
|---|---|---|---|
| Interactive 3×4 game page | done — 2e411c0 | `output/report_extensions/game/catch_me_if_you_can_3x4.html` | `src/ext_c_build_game_page.py` |
| gitignore for private linkage data | done — before collection | `data/a2_private/` | |
| Phase 0 audit | done — d6951e1 | `docs/REPORT_EXTENSIONS_A2_DATA_AUDIT.md` | |
| Control + profile collection (4,279 wallets) | done (53 min, drpc + gamma) | `a2_full_manifest.json`, `a2_control_summary.json` | `src/ext_a2_collect.py collect`; `src/ext_a2_control.py full` |
| Preregistration A2 | committed ccada55 (before any score; discloses 5 control pairs) | `docs/PREREG_ADDENDUM_A2_MULTIMODAL_LINKAGE.md` | |
| Funding (F1) collection | done: 4,276/4,279 | `data/a2_private/funding/` | `src/ext_a2_financial.py funding` |
| Pair-directed transfers (F2), 2,105 pairs | done: 0 errors | `data/a2_private/pairs/` | `src/ext_a2_track1.py prepare`; `src/ext_a2_financial.py pairs` |
| Track 1 analysis | done — 1c6c4ab (about 19 h wall time: RPC throttling) | `table_a2_track1*` | `src/ext_a2_track1.py analyze` |
| Track 2 grid (both rules, 20 reps) + blocking ceiling | done — 96686d4, b08e1f3 | `table_a2_track2_grid.csv` | `src/ext_a2_track2.py grid` |
| Track 2 calibrated point | done — H5 rejected | `table_a2_track2_calibrated.csv` | `src/ext_a2_track2.py calibrated` |
| Tests | 15 pass (`test_ext_a2_collect.py`, `test_ext_a2_track.py`) | | `.venv/bin/python -m pytest tests/test_ext_a2_*.py` |

A2 decisions / issues:
1. Polymarket order architecture verified from source; v1 orders also arrive through two fee-module
   wrappers (verified by OrderFilled emitters) — registered as v1-layout carriers.
2. Only 5 verified shared-control pairs (4 EOA+own Safe, 1 Safe+Proxy) → Track 1A exploratory
   (prereg power rule 30). Gamma account id coincides with control (4/4) → agreement check only.
3. Keyless log/transfer sources are unusable (100/50-block caps, Cloudflare, keys) → Alchemy key
   from user, read from `data/a2_private/api_keys.env` (gitignored), never printed.
4. Full transfer histories are dominated by settlement (about 87% exchange/CTF/wrapper; 24% of
   wallets past 10k) → targeted F1 funding + F2 pair-directed queries (decided before results).
5. Throughput: drpc throttled late (320 → 8 wallets/min); Alchemy runs stalled in 64 s exponential
   backoff → capped at 8 s and restarted (cache resumes). Running funding + pairs concurrently
   triggers 429s again.
6. Extension A rerun with the Track 2 hook: outputs identical up to 1e-16 float noise; committed A
   outputs restored with `git checkout` (A untouched). One earlier rerun stalled at 100% CPU for
   30 min and was killed; it was not reproducible.
7. Track 2 grid runs for both the primary (evidence OR logistic) and secondary (evidence-only) rules.

| Figure 4 + A2 technical summary | done | `figures/fig4_a2_multimodal_linkage.*`, `docs/REPORT_EXTENSIONS_A2_TECHNICAL_SUMMARY.md` | `src/ext_a2_figure.py` |

8. Track 1 analysis crashed once on a cache-write race (two threads, same tx hash) → atomic writes plus
   deduplicated lookups; rerun before any result was seen.
9. Optional game extension not run: no valid real-wallet linkage estimate to feed it.

Resume: rerun the same commands; all collectors are cached and resumable.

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

