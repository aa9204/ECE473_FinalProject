# Documentation index

Everything below is in this folder unless a path says otherwise. Start with the two results references:
[`FINAL_RESULTS_REFERENCE.md`](FINAL_RESULTS_REFERENCE.md) for the core analysis, and the extension summaries
for Extensions B, C, A and A2.

## Report support

| Report part | Canonical results document | Figure (`output/figures/report/`) |
|---|---|---|
| Statistical observability (economic and directional persistence, loss rates) | [`FINAL_RESULTS_REFERENCE.md`](FINAL_RESULTS_REFERENCE.md) §1–2; [`REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md`](REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §1 | `fig1_statistical_observability` |
| Prospective coverage and detection latency | [`FINAL_RESULTS_REFERENCE.md`](FINAL_RESULTS_REFERENCE.md) §3–4 | `fig2_prospective_coverage_latency` |
| Adaptive monitoring (Extension B) | [`REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md`](REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §2 | `fig3_adaptive_monitoring` |
| Original 2×2 Hide-or-Watch game | [`ADVERSARIAL_GAME_MODEL.md`](ADVERSARIAL_GAME_MODEL.md), [`ADVERSARIAL_GAME_RESULTS.md`](ADVERSARIAL_GAME_RESULTS.md) | `fig4_original_game` |
| Extended 3×4 game (Extension C) | [`REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md`](REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §3 | `fig5_extended_game` |
| Behavioral wallet linkage (Extension A) | [`REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md`](REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §4 | `fig6_behavioral_linkage` |
| Multimodal wallet linkage (Extension A2) | [`REPORT_EXTENSIONS_A2_TECHNICAL_SUMMARY.md`](REPORT_EXTENSIONS_A2_TECHNICAL_SUMMARY.md) | `fig7_multimodal_linkage` |

The report text itself is maintained outside this repository.

## Preregistration (chronological)

| Date | Commit | Document | Covers |
|---|---|---|---|
| 2026-11-10 | `5725815` | [`../PREREGISTRATION.md`](../PREREGISTRATION.md) | WP2–WP5 (maker/taker profits, calibration, event timing, price impact) |
| 2026-11-10 | `5a13646` | same file, Addendum 1 | Non-US sample |
| 2026-11-11 | `03d5c3b` | same file, Addendum 2 | WP6 general election, including the GE Q1 persistence rule |
| 2026-12-08 | `ccc8bbf` | [`PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md`](PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md) | Extensions B, C, A |
| 2026-12-08 | `ccada55` | [`PREREG_ADDENDUM_A2_MULTIMODAL_LINKAGE.md`](PREREG_ADDENDUM_A2_MULTIMODAL_LINKAGE.md) | Extension A2 (Track 1A declared exploratory in its §0) |

**Preregistered vs later analyses.** The Phase 1C–1E corrections, Stage 2, Stage 3, the detector trade-off and
the 2×2 game were run after the original preregistration and are labelled corrected, exploratory or
theoretical in their own documents. Within the extensions, the preregistered primary endpoints are the ones
named in Addendum 3 and A2; anything marked EXPLORATORY, supplementary or "deviation" in the technical
summaries and [`REPORT_EXTENSIONS_PROGRESS.md`](REPORT_EXTENSIONS_PROGRESS.md) was added afterwards.

## Results

- Core: [`FINAL_RESULTS_REFERENCE.md`](FINAL_RESULTS_REFERENCE.md) (consolidated), [`PHASE_1E_RESULTS.md`](PHASE_1E_RESULTS.md), [`PHASE_1E_ESTIMATOR_ROBUSTNESS.md`](PHASE_1E_ESTIMATOR_ROBUSTNESS.md), [`STAGE_2_RESULTS.md`](STAGE_2_RESULTS.md), [`STAGE_3_RESULTS.md`](STAGE_3_RESULTS.md), [`ADVERSARIAL_GAME_RESULTS.md`](ADVERSARIAL_GAME_RESULTS.md)
- Detector trade-off: [`ADVERSARIAL_DETECTOR_TRADEOFF.md`](ADVERSARIAL_DETECTOR_TRADEOFF.md) (partly superseded; see its banner)
- Extensions: [`REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md`](REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md), [`REPORT_EXTENSIONS_A2_TECHNICAL_SUMMARY.md`](REPORT_EXTENSIONS_A2_TECHNICAL_SUMMARY.md), [`REPORT_EXTENSIONS_PROGRESS.md`](REPORT_EXTENSIONS_PROGRESS.md) (run log and deviations)

## Methods, validation and audits

- Pipeline audits: [`CODE_AUDIT.md`](CODE_AUDIT.md), [`AUDIT_RESULTS.md`](AUDIT_RESULTS.md), [`PHASE_1A_RESULTS.md`](PHASE_1A_RESULTS.md), [`PHASE_1B_RESULTS.md`](PHASE_1B_RESULTS.md), [`PHASE_1BR_RESULTS.md`](PHASE_1BR_RESULTS.md), [`PHASE_1C_RESULTS.md`](PHASE_1C_RESULTS.md), [`PHASE_1D_RESULTS.md`](PHASE_1D_RESULTS.md), [`PHASE_1E_VALIDATION.md`](PHASE_1E_VALIDATION.md)
- Stage designs and validation: [`STAGE_2_METHODOLOGY.md`](STAGE_2_METHODOLOGY.md), [`STAGE_2_VALIDATION_V2.md`](STAGE_2_VALIDATION_V2.md), [`STAGE_3_PREFLIGHT.md`](STAGE_3_PREFLIGHT.md), [`STAGE_3_VALIDATION.md`](STAGE_3_VALIDATION.md)
- Game and detector: [`ADVERSARIAL_GAME_MODEL.md`](ADVERSARIAL_GAME_MODEL.md), [`ADVERSARIAL_PREFLIGHT.md`](ADVERSARIAL_PREFLIGHT.md)
- A2 data: [`REPORT_EXTENSIONS_A2_DATA_AUDIT.md`](REPORT_EXTENSIONS_A2_DATA_AUDIT.md)
- Data: [`../DATA_DICTIONARY.md`](../DATA_DICTIONARY.md)

## Historical

[`RESEARCH_HANDOFF.md`](RESEARCH_HANDOFF.md) and [`RESEARCH_ROADMAP.md`](RESEARCH_ROADMAP.md) (pre-extension status and plan).
Presentation-era documents and the original README are in [`../archive/`](../archive/README.md).
