# Report Extensions — Progress Log (resumable)

**Branch:** `report-extensions` (from `main` @ 8bc8fb7). Not pushed, not merged.
**Environment:** `.venv` (Python 3.13 from `/opt/miniconda3`, `pip install -r requirements-lock.txt`).
Run everything as `.venv/bin/python src/<script>.py` from repo root.

## Status

| Stage | Status | Outputs | Command |
|---|---|---|---|
| Env setup | done | `.venv/` | see above; `pytest tests` → 97 passed, 3 xfailed |
| Corrected data rebuild | running (Pre done, 79 s) | `data/processed/corrected/phase1b.v1/{us,nonus,pre}` | parallel per sample: `cd src && ../.venv/bin/python ext_rebuild_one.py {US,Non-US,Pre}` (logs `output/report_extensions/logs/rebuild_*.log`). GE not rebuilt (not needed). Sequential `s30 --phase1b` was too slow (~1 h single-threaded). |
| Evidence cache | queued after rebuild | `output/report_extensions/cache/<sample>_{priced,econ,execs}.csv.gz` | `.venv/bin/python src/ext_evidence.py US Non-US` |
| Baseline reproduction | pending | `output/report_extensions/repro/` | see Reproduction section |
| 54.9% baseline check | pending | `output/report_extensions/phase1/table_divergence_baseline.csv` | `src/ext_p1_divergence_baseline.py` |
| Fixed-split chronology check | pending | `output/report_extensions/phase1/` | |
| Preregistration | **committed** ccc8bbf | `docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md` | |
| Tooling + tests | committed a34d1a2, f5d3fa9 | `src/ext_*.py`, `tests/test_ext_*.py` (20 tests pass) | `.venv/bin/python -m pytest tests/test_ext_*.py` |
| Extension B | script ready | `output/report_extensions/b/` | `src/ext_b_adaptive_detection.py Non-US US` (needs evidence cache) |
| Extension C | script ready | `output/report_extensions/c/` | `src/ext_c_extended_game.py` (needs B caches) |
| Extension A | script ready | `output/report_extensions/a/` | `src/ext_a_linkage.py` (needs B caches) |
| Figures / summary | script ready | `output/report_extensions/figures/` | `src/ext_figures.py` |
| Repro: Non-US fixed split + chronology | script ready | `output/report_extensions/phase1/` | `src/ext_p1_chronology.py` |
| Repro: Stage 2 v2 persistence | script ready | `output/report_extensions/repro/` | `src/ext_p1_repro_stage2.py` |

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

## Cuts (and why)

- Financial (funding/transfer) linkage: no data in repo; collection out of timebox; unusable in a
  synthetic benchmark. Off-chain metadata (`name`/`pseudonym`/`bio` in raw trades): privacy risk,
  no linkage value. Real-world association tests: out of timebox. Niusha suggested on/off-chain
  evidence explicitly — this is a stated limitation.
- Earlier linkage experiment: not found anywhere in repo/history (pending McKayla). Extension A is new work.

## Known issues / blockers

- System python 3.9 incompatible with lockfile → solved by `.venv` (3.13).
- Corrected data missing on this machine → rebuilt from complete raw caches (473/473 markets).

## Remaining tasks

See Status table.
