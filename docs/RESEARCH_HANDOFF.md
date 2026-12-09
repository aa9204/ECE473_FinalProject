# Research handoff: ECE473 prediction-market project

> **Historical document (status handoff written before the report extensions (Dec 2026)).** For current results and status see the repository
> [`README.md`](../README.md) and the index in [`docs/README.md`](README.md).

**Prepared:** 2026-12-03
**Workspace:** `/Users/mckaylaashley/ECE final/ECE473_FinalProject`
**Current code commit:** `19d2b14` (`main`)
**Historical-results baseline:** `8d37564fb4c335ab5a41118f533d97305d52f191`

## Executive status

Use the main local repository as the Gemini workspace. It contains the latest
research code, documentation, tests, corrected Phases 1A–1E, and generated
results. The detached `copilot-prewarm-cuddly-adventure` worktree is at
`cd43619` and has no local datasets; `mckaylaash-curly-carnival` is an older
research worktree at `8d37564` with the full raw cache and legacy processed
tables. No code-branch merge was needed. To preserve data without copying
gigabytes, the main repository now links only missing paths to that older
worktree; existing files were not replaced and no dataset or worktree was
deleted.

Engineering Phases 1A–1E have completed. Research Stage 1 is substantially
complete. Stage 2 is the next proposed research stage; **this handoff does not
authorize starting Stage 2, recollecting data, rerunning completed phases, or
changing the preregistration**.

## Motivation, objectives, and preregistration

The project asks whether informational advantages in transparent prediction
markets can be identified, extracted, replicated, and sustained under
strategic interaction. The framework is: **(1) Identify** persistent
performance beyond luck; **(2) Differentiate** anticipatory from reactive
skill; **(3) Extract** systematic information in observable strategic behavior;
**(4) Replicate** it as executable policies; and **(5) Formalize** strategic
interaction as a game if time permits.

`PREREGISTRATION.md` and the existing reports remain authoritative for
hypotheses and scope. The historical analysis includes Q1 persistence, A1
entry timing, B position building/concentration, C24h informativeness, WP2
H2.1 maker adverse selection and H2.4 role-specific persistence, WP4 H4.1–H4.3
scheduled-event timing/information/trading response, and WP5 H5.1–H5.2 price
impact and market liquidity. The preregistered support rule requires the
predicted sign and one-sided `p < 0.05` in the primary specification, plus
the same sign in at least three of four robustness specifications; inference
clusters by event, with date-clustered standard errors also reported. The
main samples are
134 US primaries/CPI markets, 197 Non-US elections/central-bank markets, 120
US general-election House markets, and a recovered 22-market pre-period
sample. The non-US sample has the strongest established evidence; US primary
results do not establish persistence, and GE findings are sensitive to
betting-style/common-shock explanations.

Do not silently reclassify exploratory or corrected estimates as
preregistered. Do not modify the preregistration or revive deprecated tests
without explicit direction. In particular, do not unnecessarily revive the
Design 2 US pre-period analysis, A2 High × Late interaction, original C1h
behavioral hypothesis, original WP3 favorite-longshot-bias hypothesis, raw
maker-spread profitability tests, underpowered official-only event sensitivity,
or empty statewide subsample. New Stage 2 hypotheses and samples require a
separate, documented design. Persistent gross performance is not proof of
private information, causal expertise, or an informational advantage.

## Data construction and authoritative paths

The market metadata and saved samples are in `data/interim/`; the pre-period
market list is `data/interim/markets_pre.csv`. Its 22 trade caches are local
under `data/raw/trades/` and were checked for `.done`, taker/all JSONL
presence, parseability, and nonempty files in Phase 1C. The 451 US,
Non-US, and GE market caches (4.18 GB) are exposed at the same canonical
`data/raw/trades/` path through non-overwriting file symlinks to:

`/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival/data/raw/trades/`

The `.pages` subdirectory is linked to the source cache's `.pages`; the
compressed original cache is available as `data/raw/trades.zip`, linking to
`/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival/data/raw/trades.zip`.
The combined canonical cache therefore covers 451 main-sample and 22
pre-period markets. The 22 pre-period caches have no retained page
checkpoints, so final cache files were verified but independent pagination
completeness cannot be established.

Corrected Phase 1B data are native to this workspace and authoritative for
corrected analyses:

```text
data/processed/corrected/phase1b.v1/
  us/{fills,executions,positions,position_episodes}.csv.gz
  nonus/{fills,executions,positions,position_episodes}.csv.gz
  ge/{fills,executions,positions,position_episodes}.csv.gz
  pre/{fills,executions,positions,position_episodes}.csv.gz
```

This is 16 files (~242 MB). Every corrected table uses the
`phase1b.v1` schema in `src/position_accounting.py`. Historical processed
tables are separately accessible through symlinks at the original
`data/processed/` paths; the root `fills.csv.gz`, `executions.csv.gz`, and
`positions.csv.gz`, plus `ge/`, `nonus/`, and `rebuild_smoke/`, point to
`/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival/data/processed/`.
The historical archive is exposed as `data/processed.zip` and points to
`/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival/data/processed.zip`.
These legacy tables are not substitutes for corrected Phase 1B data. All
symlink targets are existing local paths; do not move, overwrite, or delete
them. They avoid another copy of multi-gigabyte raw data and legacy tables.
The links depend on the older worktree remaining at that path; if a future
workflow requires a self-contained copy, decide explicitly before copying.

## Environment and handoff verification

Select `.venv/bin/python` in VS Code. This local environment is Python 3.13.1
with the declared dependencies available (`pandas` 3.1.2, `numpy` 2.5.5,
`matplotlib` 3.11.2, `requests` 2.34.2, `PyYAML` 6.0.4, and `pytest` 9.2.0).
`requirements-lock.txt` records the full local freeze; `pip check` found no
broken requirements. `scipy`, `statsmodels`, and `seaborn` are not installed
or required by the current manifests.

Read-only checks for this handoff confirmed:

- The raw-cache validator found all files for the 134 US, 197 Non-US, 120 GE,
  and 22 pre-period markets through the canonical `data/raw/trades/` path.
- All 16 corrected gzip tables open and carry `schema_version=phase1b.v1`;
  table widths are 19 fills, 27 executions, 58 positions, and 16 episode
  columns.
- The Phase 1C rolling skill files, Phase 1D markout diagnostics, Phase 1E
  results, and all five supplementary robustness CSVs exist locally.
- No source, test, or configuration file contains an absolute path into an
  old worktree. Two historical phase reports record the former source path as
  provenance; these are not runtime path dependencies.
- No raw public price-history or order-book cache exists in either data
  worktree; Phase 1D markouts are transaction-price-based. Fee and external
  inventory activity also remain incomplete as described above.

The handoff did not rerun empirical analyses or the completed phase test
suites. It created no data copies and changed no historical result files.

Phase 1C outputs are under `output/phase1c/`, including fixed
`fixed_pre_skill.csv`, standard gross rolling skills, corrected
`*_rolling_skill_point_in_time_v2.csv`, `*_rolling_style_skill.csv`,
minimum-history and availability sensitivities, and accounting/coverage
diagnostics. All nine generated gross/PIT/style rolling CSVs are preserved
locally and ignored by Git. Phase 1D diagnostics are
`output/phase1d/phase1d_markout_diagnostics.{csv,md}`. Corrected Phase 1E
tables and inference are under `output/phase1e/`; supplementary estimator
robustness is in `output/phase1e/robustness/`. Original historical results
remain in the pre-existing `output/` root tables. Do not overwrite them.

## Completed engineering Phases 1A–1E

| Phase | Work and confirmed corrections | Status / limits |
|---|---|---|
| 1A | Added read-only integrity inventory, baseline preservation, deterministic audit regressions, and corrected-output versioning foundation. Confirmed synthetic reproductions for terminal inventory masking path shorts (A01), reversal reductions counted as builds (A02), unstable raw ROI t-statistics (A04), unbounded stale markout matching (A05), omitted fees (A07), inconsistent builders (A08), timestamp availability gaps (A09), and duplicate/cache-integrity risks (A10). | 9 passed, 8 expected failures in the documented targeted tests; this phase did not reconstruct or re-estimate empirical results. Baseline result code/data commit is `8d37564…`. |
| 1B / 1B-R | Added shared versioned `phase1b.v1` fills/executions/positions/episodes and corrected token inventory paths, exposure-based position episodes, reversals, fee coverage, and build measures. Reconstructed US, Non-US, GE, and pre-period data from saved cache; restored the 22 missing pre-period caches through the previously authorized targeted recovery. | Reported corrected counts: US 506,581 fills / 492,231 executions / 67,054 positions; Non-US 869,130 / 833,126 / 104,975; GE 267,827 / 259,191 / 35,244; pre 75,473 / 73,090 / 8,529. Synthetic tests passed. No fees or external transfers/splits/merges/redemptions/rewards are fully covered; same-timestamp ordering is deterministic but not verified chain order. |
| 1C | Implemented fixed pre-period and rolling point-in-time gross empirical-Bayes scores, style-adjusted diagnostics, minimum-history/availability sensitivities, and eligibility coverage. Scores use only outcomes available strictly before a decision (`closed_ts`, `resolution_ts` fallback; never scheduled `end_ts`). | Synthetic tests passed (25 in the completed targeted suite). Rolling coverage and fixed-pre wallet overlap are limited. Entry-price-adjusted rolling EB has zero between-wallet prior variance and collapses to a constant score; it is non-estimable, not evidence of no skill. |
| 1D | Added versioned forward transaction-price markouts with recorded target/actual timestamps, 15-minute 1h and 2-hour 24h tolerances, missing/stale preservation, finite Monte Carlo p-values, and event-block bootstrap support. Fixed the signed positive-tail analytical p-value and repeated-event bootstrap multiplicity defects later confirmed in Phase 1E. | 48 passed, 3 expected failures in the documented focused suites. Markouts are transaction-price proxies, not midpoints/executable quotes; coverage is incomplete. |
| 1E | Re-estimated Stage 1 with corrected positions, point-in-time eligibility, finite wallet-label permutations, and event-block intervals; kept outputs separate from historical results. Added separate supplementary fixed/rolling estimator comparisons, matched comparisons, extreme-return and variance diagnostics. | 42 passed in the documented focused Phase 1B–1E suite; supplementary robustness tests also passed. No new data collection or Stage 2. Results and interpretations below are sample/specification-specific. |

Phase reports in `docs/PHASE_1A_RESULTS.md`, `PHASE_1BR_RESULTS.md`,
`PHASE_1B_RESULTS.md`, `PHASE_1C_RESULTS.md`, `PHASE_1D_RESULTS.md`,
`PHASE_1E_RESULTS.md`, `PHASE_1E_VALIDATION.md`, and
`PHASE_1E_ESTIMATOR_ROBUSTNESS.md` contain the full audit, methods, tests, and
limitations. Test counts above are transcribed from those completed reports;
the handoff did not rerun analyses or full suites.

## Estimator comparisons: targets and inference

These are **supplementary estimator comparisons**, not replacement
preregistered Q1 results. For the fixed comparison, markets are chronologically
split by resolution (50% training for US/GE; 40% for Non-US). Training requires
at least five distinct corrected, complete positions with positive gross
capital. Evaluation positions enter strictly after that wallet's latest
training outcome-availability time, and the future gross-ROI target requires
at least three eligible evaluation markets. The reported market/event counts
are the eligible evaluation universe, not necessarily markets contributed by
each wallet. Inference uses 1,000 finite-corrected wallet-label permutations
and 500 event-block percentile bootstrap draws; the bootstrap is not a
null-test p-value and does not fully handle crossed wallet/event dependence.
The economic target is **future gross ROI**, not net executable profits.

### Original mean-ROI t-statistic: full estimator-specific sample

The original score is historical mean ROI divided by its standard error; it
is undefined with fewer than two observations or near-zero historical
variance. Each row uses its full estimable wallet sample and the same
wallet-specific chronology rules above. The target is future gross ROI.

| Sample | Eligible wallets | Eval markets / events | Spearman rho (95% event-block CI) | Upper-tail permutation p | Future gross-ROI high–low (95% event-block CI) |
|---|---:|---:|---:|---:|---:|
| US primaries/CPI | 472 | 64 / 40 | -0.318 [-0.395, 0.249] | 1.000 | -0.127 [-0.513, 0.218] |
| Non-US | 236 | 118 / 61 | +0.239 [+0.101, +0.324] | 0.001 | +0.146 [+0.007, +0.280] |
| US general election | 15 | 41 / 27 | +0.300 [+0.070, +0.659] | 0.126 | +0.486 [+0.239, +0.821] |

GE has a larger observed t-statistic-based persistence estimate and economic
spread than Non-US, but only 15 eligible wallets versus 236. Its upper-tail
permutation result is not significant; the non-US evidence is statistically
stronger. Do not treat the larger GE point estimates as stronger evidence.

### Matched fixed-sample comparison: mean ROI, original t-statistic, and EB

Each sample below uses the same wallet set across all three scores (US 472,
Non-US 236, GE 15). `rho / gap` reports the score's Spearman association with
future gross ROI and its future gross-ROI high-minus-low gap. Paired
event-block intervals for the EB-minus-benchmark rho difference use shared
bootstrap draws.

| Sample (wallets) | Historical mean ROI rho / gap | Original ROI t-stat rho / gap | Gross-ROI EB rho / gap | EB − mean rho (95% paired CI) | EB − t-stat rho (95% paired CI) |
|---|---|---|---|---|---|
| US (472) | -0.126 / +0.080 | -0.318 / -0.127 | -0.119 / +0.074 | +0.007 [-0.002, +0.014] | +0.199 [-0.143, +0.240] |
| Non-US (236) | +0.205 / +0.119 | +0.239 / +0.146 | +0.221 / +0.131 | +0.016 [-0.008, +0.045] | -0.019 [-0.039, +0.026] |
| GE (15) | +0.407 / +0.289 | +0.300 / +0.486 | +0.457 / +0.489 | +0.050 [+0.004, +0.103] | +0.157 [+0.009, +0.219] |

The matched Non-US EB correlation is +0.221, not the estimator-specific
full-sample +0.427 below: 30 wallets eligible for EB do not have an estimable
original t-statistic. This is a sample-composition difference. The GE matched
contrast is based on only 15 wallets and is not robust general evidence.

In the matched rolling comparison, the same past positions are evaluated at
each entry time; the final scored samples are US 1,241, Non-US 994, and GE 51.
Rolling rho for historical mean / original t-statistic / gross EB is
US `+0.078 / -0.017 / -0.107`, Non-US `+0.204 / +0.249 / +0.018`, and GE
`+0.070 / +0.058 / +0.192`. Paired EB-minus-mean rho differences are
US `-0.185 [-0.224, -0.046]`, Non-US `-0.185 [-0.274, -0.081]`, and GE
`+0.122 [-0.302, +0.253]`; EB-minus-t-statistic differences are
US `-0.090 [-0.318, +0.028]`, Non-US `-0.231 [-0.300, -0.131]`, and GE
`+0.134 [-0.191, +0.195]`. These are exploratory matched comparisons, not
evidence that any estimator universally dominates.

### Corrected Phase 1E Stage 1 results

This table is a distinct validated Phase 1E analysis using its fixed-split /
fixed-pre or rolling gross EB score as specified. Its high–low gaps are the
report's clipped gross-ROI comparisons; do not substitute the unclipped
supplementary robustness gaps above.

| Sample/specification | rho | 95% event-bootstrap CI | Positive-label permutation p | Clipped high–low gross-ROI gap (95% CI) | Wallets / events |
|---|---:|---:|---:|---:|---:|
| US fixed resolution split | -0.119 | [-0.197, +0.135] | 0.993 | +0.032 [-0.173, +0.165] | 472 / 40 |
| Non-US fixed resolution split | +0.427 | [+0.330, +0.504] | 0.001 | +0.416 [+0.298, +0.520] | 266 / 61 |
| US Design 2 fixed pre-period | +0.050 | [-0.097, +0.213] | 0.336 | -0.227 [-0.378, +0.191] | 94 / 74 |
| GE fixed-pre EB (exploratory) | +0.306 | [+0.077, +0.486] | 0.012 | +0.224 [+0.007, +0.439] | 58 / 85 |
| US rolling gross EB | -0.082 | [-0.106, +0.055] | 0.996 | -0.078 [-0.135, -0.001] | 1,315 / 74 |
| Non-US rolling gross EB | +0.020 | [-0.031, +0.089] | 0.261 | +0.003 [-0.045, +0.075] | 1,057 / 71 |
| GE rolling gross EB | +0.123 | [-0.011, +0.149] | 0.056 | -0.082 [-0.196, +0.006] | 175 / 85 |

The original US rolling analytical one-sided p-value was incorrectly computed
as 0.001 by taking `abs(rho)`; the corrected signed positive-tail value is
0.9985 (rounded to 0.999 in the main report), and the finite
wallet-label-permutation p-value is 0.996. The prior event bootstrap also
collapsed repeated event draws; the fixed helper retains multiplicity.
Neither correction changes the interpretation. The fixed Non-US result is
the clearest positive persistence signal. Rolling Non-US is near zero; US
fixed/rolling and Design 2 do not support positive persistence; GE rolling is
inconclusive. The positive GE fixed-pre result is exploratory and is not the
preregistered GE Q1.

The entry-price-adjusted rolling EB score is non-estimable: in the corrected
pre-period data its observed between-wallet variance (55.024) is below mean
sampling variance (55.809), so the estimated prior variance is zero and all
scores collapse to the prior mean. Do not force a positive prior variance or
manufacture ranks.

## Interpretations and limitations

The fixed Non-US results support persistent **gross economic performance**
under the reported corrected specification, not private information. The
Non-US matched-sample estimator comparisons show similar fixed out-of-sample
rank correlations for historical mean, original t-statistic, and EB; rolling
results are substantially weaker for EB than for the mean and t-statistic.
No estimator has a consistent broad out-of-sample advantage. US primary,
US Design 2, and GE rolling evidence do not establish robust persistence.
GE's larger original-t-stat point estimates are based on very few wallets
and are statistically uncertain.

Other limitations that constrain inference and future research:

- Accounting follows observed trades. Transfers, splits/merges, redemptions,
  wallet rewards, fees, and opening inventory are not comprehensively observed;
  no missing fee is treated as zero. Gross ROI is not verified net profit.
- Same-timestamp transaction ordering is deterministic but not established as
  actual chain order. Execution groups do not identify orders.
- `closed_ts` / `resolution_ts` are availability proxies, not external public
  publication or ingestion timestamps. Pre-period cache pagination records
  are incomplete.
- Event-block bootstrap and wallet-label permutation do not fully address
  crossed wallet/event dependence or exchangeability. Related contracts and
  repeated wallet histories matter.
- No retained order-book or public price-history cache supports midpoint or
  execution claims. Phase 1D markouts use matched transaction prices, with
  incomplete coverage and explicit age tolerances.
- Wallet selection/survivorship and complete-set/rare-return sensitivity remain
  relevant. Estimator robustness is exploratory and sample-dependent.

## Proposed Stage 2 direction (not started)

Use external timestamped event data to define information shocks independently
of prediction-market reactions and eventual outcomes where possible. For
sports, source play-by-play or comparable timestamped event records. Include
failed comeback attempts and comparable non-shock observations; do not select
events by eventual winner. Define information available before the shock,
immediately after it, and only retrospectively. Then construct distinct
anticipatory and reactive outcomes and skill measures, using point-in-time
wallet skill and event-blocked held-out evaluation. Do not reuse stale
transaction-price matches as executable fills or claim pre-event profitability
proves private information. Specify hypotheses, samples, timing, and inference
before examining Stage 2 outcomes.

## Read before any new implementation

1. `GEMINI.md` and this handoff.
2. `README.md`, `PREREGISTRATION.md`, and `DATA_DICTIONARY.md`.
3. `docs/CODE_AUDIT.md`, `docs/AUDIT_RESULTS.md`, and
   `docs/RESEARCH_ROADMAP.md`.
4. The phase reports relevant to the proposed change, especially
   `docs/PHASE_1C_RESULTS.md`, `docs/PHASE_1D_RESULTS.md`,
   `docs/PHASE_1E_RESULTS.md`, `docs/PHASE_1E_VALIDATION.md`, and
   `docs/PHASE_1E_ESTIMATOR_ROBUSTNESS.md`.
5. The corresponding source/tests; do not infer behavior only from prose.

## Gemini Code Assist in VS Code

Google documents that VS Code Agent Mode uses Gemini CLI and accepts Markdown
context files. Gemini CLI documents root `GEMINI.md` as its default project
context file, so no separate VS Code-only instruction convention is required.
See the official [Agent Mode documentation](https://docs.cloud.google.com/gemini/docs/codeassist/agent-mode)
and [Gemini CLI context-file documentation](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md).
In VS Code, open this folder, select `.venv/bin/python`, open Gemini Code Assist
Agent Mode, and confirm the project context is present in its context drawer.

## Exact initial Gemini prompt

```text
Read GEMINI.md and docs/RESEARCH_HANDOFF.md, then read the required repository
documentation listed there. Confirm which datasets, corrected outputs,
implementations, and Stage 1 conclusions are authoritative. Do not modify
files, run analyses, recollect data, or begin Stage 2. Report only your
understanding of the handoff and any missing or inaccessible inputs.
```
