# Reproducing the results

The steps are grouped by what they need. Only **Tier 0** runs from the repository alone. Every
later tier needs data that is not committed.

| Tier | Needs | Reproduces |
|---|---|---|
| 0 | This repository | Tests, all report figures, the 2×2 and 3×4 game outputs and pages |
| 1 | Corrected `phase1b.v1` processed data (rebuilt from the local raw trade cache) | Stage 1 (Phase 1E), Stage 2 v2, Stage 3, detector trade-off, Extensions B, C, A and the Phase 1 baseline checks |
| 2 | Network access to the Polymarket and Polygon APIs | The raw trade, market and price caches that Tier 1 starts from |
| 3 | An Alchemy API key, network access and the private A2 intermediates | Extension A2 |

Runtimes marked *measured* come from this project's run logs on an Apple-silicon laptop. Runtimes
marked *estimated* are rough.

## Environment

Verified with **Python 3.13.11**.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt     # exact pinned versions (requirements.txt has the unpinned list)
```

All commands below run from the repository root with `.venv/bin/python`.

## Tier 0 — from committed files only (seconds each, measured)

```bash
.venv/bin/python -m pytest -q tests                   # expected: 132 passed, 3 xfailed
.venv/bin/python src/adversarial_game_model.py         # 2×2 game tables and figures (output/adversarial/game/)
.venv/bin/python src/finalize_game_figures.py          # 2×2 presentation figures (figures_final/)
.venv/bin/python src/adversarial_detector_tradeoff_plots.py   # detector trade-off figures (from committed tables)
.venv/bin/python src/ext_c_build_game_page.py          # 3×4 game page (output/report_extensions/game/)
.venv/bin/python src/ext_figures.py                    # Extension B, C, A figures
.venv/bin/python src/ext_a2_figure.py                  # Extension A2 figure
.venv/bin/python src/report_figures.py                 # the seven report figures -> output/figures/report/
```

All of these reproduce the committed CSV, PNG and HTML outputs byte for byte. Regenerated PDFs differ
only in their embedded creation timestamp, except the three new report figures (1, 2, 4), which are
written without one. Run `report_figures.py` last, because it copies Figures 3, 5, 6 and 7 from the
extension figures.

The three expected failures are in `tests/test_phase1a_audit_regressions.py`. They mark audit items
A04, A09 and A10, which were never implemented. Any other failure is a real failure.

## Tier 2 — collect raw data (network; hours, estimated)

`run_all.sh` collects markets, trades and prices, then runs the milestone-era pipeline (s05–s28).
It writes to the gitignored `data/raw/` and `data/processed/`, which take about 6.5 GB.

```bash
./run_all.sh           # real data
./run_all.sh sim       # offline smoke test on simulated data (writes to sim/)
```

Polymarket's public API serves only current order books, and `s15_onchain_verify.py` needs a
Polygon RPC endpoint. A recollection today may differ from the cached data the results were built
from, because markets, trades and API behavior can change.

## Tier 1 — corrected analyses from the raw cache

### 1. Rebuild the corrected `phase1b.v1` tables (measured: 1.3 min Pre, 15 min US, 28 min Non-US, run in parallel)

```bash
cd src && for s in US Non-US Pre; do ../.venv/bin/python ext_rebuild_one.py $s & done; wait; cd ..
# equivalent, sequential: .venv/bin/python src/s30_rebuild_positions.py --phase1b
```

The rebuild refuses to fetch anything; it needs `data/raw/trades/` from Tier 2.

### 2. Core analyses (estimated: minutes to about an hour each)

Run these in order. Each script documents its own inputs and outputs.

```bash
.venv/bin/python src/s31_dynamic_skill.py                 # point-in-time skill scores (Phase 1C)
.venv/bin/python src/s32_phase1d_diagnostics.py           # Phase 1D markout diagnostics
.venv/bin/python src/s33_phase1e_results.py               # Stage 1 persistence: output/phase1e/
.venv/bin/python src/s34_phase1e_estimator_robustness.py  # estimator robustness: output/phase1e/robustness/
.venv/bin/python src/s36_stage2_v2.py                     # Stage 2 v2: output/stage2/v2/
.venv/bin/python src/s41_stage3a_characterization.py      # Stage 3 (s41–s45): output/stage3/
.venv/bin/python src/s42_stage3b_predictability.py
.venv/bin/python src/s43_stage3a_validation.py
.venv/bin/python src/s44_stage3b_validation.py
.venv/bin/python src/s45_stage3_validation_plots.py
.venv/bin/python src/adversarial_preflight.py             # output/adversarial/preflight/
.venv/bin/python src/adversarial_detector_tradeoff.py     # output/adversarial/detector_tradeoff/
```

`adversarial_preflight.py` and `adversarial_detector_tradeoff.py` read
`non_us_rolling_skill_point_in_time_v2.csv`, which has no producer script in the repository. It is
the leakage-corrected `s31` output saved under that name (fingerprint: 684,305 rows; 53,136 wallets).
`ext_p1_repro_detector.py` handles this and checks the fingerprint. See
`docs/REPORT_EXTENSIONS_PROGRESS.md`.

### 3. Phase 1 baseline checks and Extensions B, C, A (measured: under 10 min each, after the rebuild)

```bash
.venv/bin/python src/ext_evidence.py US Non-US            # point-in-time evidence caches (gitignored)
.venv/bin/python src/ext_p1_repro_detector.py             # detector tables: exact match expected
.venv/bin/python src/ext_p1_repro_stage2.py               # Stage 2 v2 rho = 0.314: exact match expected
.venv/bin/python src/ext_p1_chronology.py                 # 4,820 / 3,386 split of the 0.427 result
.venv/bin/python src/ext_p1_divergence_baseline.py US Non-US
.venv/bin/python src/ext_b_adaptive_detection.py Non-US US
.venv/bin/python src/ext_c_extended_game.py Non-US
.venv/bin/python src/ext_a_linkage.py                     # also writes data/a2_private/a_benchmark.pkl for A2 Track 2
```

The reproduction scripts write to `output/report_extensions/repro/` and never overwrite the
committed tables. Reruns of `ext_a_linkage.py` have matched the committed outputs to within 1e-16
(floating-point noise).

Then rerun the Tier 0 figure commands.

## Tier 3 — Extension A2 (needs an API key; about a day of wall time, measured)

### API key

A2 uses a free Alchemy key for Polygon token-transfer history. Provide it in **one** of these ways:

```bash
# Option 1: in the shell that runs the scripts (do not put this line in a tracked file)
read -s ALCHEMY_API_KEY && export ALCHEMY_API_KEY

# Option 2: a gitignored file, read by src/ext_a2_financial.py
mkdir -p data/a2_private && printf 'ALCHEMY_API_KEY=%s\n' "<your key>" > data/a2_private/api_keys.env
```

`data/a2_private/` is gitignored. The scripts never print or log the key. Never commit it, and check
with `git status` before any commit.

### Commands

```bash
.venv/bin/python src/ext_a2_collect.py pilot 100      # ~1 min (measured)
.venv/bin/python src/ext_a2_collect.py collect        # 53 min (measured; public Polygon RPC + Gamma profiles)
.venv/bin/python src/ext_a2_control.py full
.venv/bin/python src/ext_a2_financial.py funding      # ~1 h (measured)
.venv/bin/python src/ext_a2_track1.py prepare
.venv/bin/python src/ext_a2_financial.py pairs        # ~30 min (measured); do not run concurrently with funding
.venv/bin/python src/ext_a2_track1.py analyze         # ~19 h (measured; dominated by public-RPC throttling)
.venv/bin/python src/ext_a2_track2.py ceiling         # needs data/a2_private/a_benchmark.pkl from ext_a_linkage.py
.venv/bin/python src/ext_a2_track2.py grid            # ~18 min (measured)
.venv/bin/python src/ext_a2_track2.py calibrated
.venv/bin/python src/ext_a2_figure.py
```

Every collector caches its responses and can resume. All wallet-, signer-, account- and pair-level
intermediates go to `data/a2_private/` and are never committed. Because public RPC and profile
endpoints change, a fresh collection may not match the committed aggregates exactly.

## What cannot be reproduced independently

- **Without the raw cache (Tier 2),** no estimate can be recomputed. Only the figures, games and tests
  (Tier 0) run from the repository alone.
- **A2 depends on time-varying external services.** The A2 aggregates were built from on-chain and
  profile data collected on 2026-12-08 and 2026-12-09. The private intermediates are not distributed,
  for privacy reasons.
- **Milestone-era outputs** (top-level `output/`) use the pre-audit pipeline. They are kept for the
  record and are not inputs to the report results; see `docs/FINAL_RESULTS_REFERENCE.md` §6.
