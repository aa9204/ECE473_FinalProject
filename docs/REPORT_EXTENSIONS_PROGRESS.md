# Report Extensions — Progress Log (resumable)

**Branch:** `report-extensions` (from `main` @ 8bc8fb7). Not pushed, not merged.
**Environment:** `.venv` (Python 3.13 from `/opt/miniconda3`, `pip install -r requirements-lock.txt`).
Run everything as `.venv/bin/python src/<script>.py` from repo root.

## Status

| Stage | Status | Outputs | Command |
|---|---|---|---|
| Env setup | done | `.venv/` | see above; `pytest tests` → 97 passed, 3 xfailed |
| Corrected data rebuild | running | `data/processed/corrected/phase1b.v1/{us,nonus,ge,pre}` | `cd src && ../.venv/bin/python s30_rebuild_positions.py --phase1b` (log: `output/report_extensions/logs/s30_phase1b.log`) |
| Baseline reproduction | pending | `output/report_extensions/repro/` | see Reproduction section |
| 54.9% baseline check | pending | `output/report_extensions/phase1/table_divergence_baseline.csv` | `src/ext_p1_divergence_baseline.py` |
| Fixed-split chronology check | pending | `output/report_extensions/phase1/` | |
| Preregistration | pending | `docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md` | |
| Extension B | pending | | |
| Extension C | pending | | |
| Extension A | pending | | |
| Figures / summary | pending | | |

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
