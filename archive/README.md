# Archive

Historical material kept for the record. Nothing here is needed to reproduce the
final results; the canonical documents are indexed in [`docs/README.md`](../docs/README.md).

## Moved here (submission cleanup, branch `submission-cleanup`)

| Original path | New location | Reason |
|---|---|---|
| `README.md` | [`README_original_research_plan.md`](README_original_research_plan.md) | Described the original five-stage research plan (including stages that were not carried out). Replaced by a results-oriented README. Content unchanged, so the README SHA-256 fingerprints recorded in `docs/PHASE_1A_RESULTS.md` and `docs/PHASE_1B_RESULTS.md` refer to this file. |
| `docs/FINAL_PRESENTATION_OUTLINE.md` | [`presentation_docs/`](presentation_docs/FINAL_PRESENTATION_OUTLINE.md) | Final-presentation material (Dec 3, 2026); superseded for the report by `docs/FINAL_RESULTS_REFERENCE.md` and the extension technical summaries. |
| `docs/FINAL_PRESENTATION_DEFENSE.md` | [`presentation_docs/`](presentation_docs/FINAL_PRESENTATION_DEFENSE.md) | Same. Answer 12 contained unedited draft reasoning and was repaired in a separate commit after the move. |
| `docs/FINAL_VALIDATION_CHECKLIST.md` | [`presentation_docs/`](presentation_docs/FINAL_VALIDATION_CHECKLIST.md) | Pre-presentation checklist. |
| `docs/GAME_PRESENTATION_SUMMARY.md` | [`presentation_docs/`](presentation_docs/GAME_PRESENTATION_SUMMARY.md) | Presentation summary of the 2×2 game; the model and results are in `docs/ADVERSARIAL_GAME_MODEL.md` and `docs/ADVERSARIAL_GAME_RESULTS.md`. |
| `FINAL_PRESENTATION_PACKAGE/MASTER_PRESENTATION_HANDOFF.md` | [`final_presentation_package/`](final_presentation_package/MASTER_PRESENTATION_HANDOFF.md) | The only file in the presentation package that was not a copy of a tracked file. |

## Deleted (with approval)

| Path | Reason |
|---|---|
| `FINAL_PRESENTATION_PACKAGE/` (67 files) | Every file was byte-identical (same git blob) to a tracked original under `docs/`, `output/`, or the repository root, which remain in place. |
| `FINAL_PRESENTATION_PACKAGE.zip` | Zip of the same folder. |

Both remain recoverable from history, e.g. `git show 4e4dc09:FINAL_PRESENTATION_PACKAGE.zip`.
