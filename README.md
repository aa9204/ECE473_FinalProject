# Does transaction transparency make trading skill observable in decentralized prediction markets?

COS/ECE 473 final project · Fall 2026 · **Authors:** _[TODO: author names as they appear on the report]_
**Final report:** _[TODO: link]_

We use public Polymarket wallet-level transaction data to ask whether trading skill can be measured
from a public ledger, how quickly a point-in-time observer could detect it, and how a strategic
trader can respond, for example by splitting activity across wallets.

## Headline results

All numbers come from committed tables; the [results map](#results-map) gives the sources.

1. **Economic persistence.** The Spearman ρ between training and future
   gross-ROI skill is **+0.427** [0.330, 0.504] for Non-US markets with a fixed split, **+0.020** with a
   rolling point-in-time score, and **−0.119** for US markets with a fixed split. Directional (24h markout)
   persistence in US markets is **ρ = +0.314** (Holm p = 0.017).
2. **Directional vs economic performance.** Among wallets with a positive directional score, **54.9%** (US)
   and **41.7%** (Non-US) have negative mean ROI over the same evaluation period. The comparable rates for
   wallets with a non-positive directional score are 74.3% and 61.6%.
3. **Prospective detection coverage and latency.** At k = 3 resolved markets, **4.4%** of 53,136 Non-US
   wallets ever become eligible. Those wallets hold 58.0% of BUY capital, but only **40.7%** of BUY capital
   is covered at the time it is deployed. Detected wallets take a median **40.4 days** to become eligible and
   **45.2 days** to be detected; **52.3%** of their BUY capital is placed before eligibility.
   Fragmentation counterfactuals need **6.51**, **3.34** or **2.08** identities on average (entered-market,
   resolved-market and score-triggered rotation).
4. **Adaptive monitoring (Extension B, Non-US; primary verdict: rejected).** The
   post-flag ROI difference is **−2.4 pp** [−6.4, 2.0] and timely detection does not improve. Directional
   flags have post-flag ROI of **−15.5%**.
5. **Wallet linkage (Extensions A and A2).** Behavioral linkage recovers **0.073** [−0.02, 0.17] of the
   detection lost to synthetic fragmentation (Extension A; rejected). In the multimodal study of 4,279
   wallets (Extension A2), perfect in-window evidence caps recovery at **0.255**. The calibrated OR rule's
   contamination-free recovery is **−0.297** [−0.540, −0.092] (H5 rejected), and the evidence-only rule
   reaches **0.205** [0.095, 0.338] (inconclusive). Only **5** verified shared-control pairs exist, so the
   real-wallet benchmark is exploratory.

## Results map

| Report part | Figure (`output/figures/report/`) | Scripts | Canonical outputs | Method / results doc |
|---|---|---|---|---|
| Statistical observability | `fig1_statistical_observability` | `s33_phase1e_results.py`, `s36_stage2_v2.py`, `ext_p1_divergence_baseline.py` | `output/phase1e/table_1e_stage1_persistence.csv`, `output/stage2/v2/table_persistence_v2.csv`, `output/report_extensions/phase1/table_divergence_baseline.csv` | [FINAL_RESULTS_REFERENCE](docs/FINAL_RESULTS_REFERENCE.md) §1–2, [Extensions summary](docs/REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §1 |
| Prospective coverage and latency | `fig2_prospective_coverage_latency` | `adversarial_detector_tradeoff.py` | `output/adversarial/detector_tradeoff/table_task{1_latency_summary,2_policy_tradeoff,3_rotation_summary}.csv`, `output/adversarial/game/table_empirical_coverage_k3.csv` | [FINAL_RESULTS_REFERENCE](docs/FINAL_RESULTS_REFERENCE.md) §3–4 |
| Adaptive monitoring (B) | `fig3_adaptive_monitoring` | `ext_b_adaptive_detection.py` | `output/report_extensions/b/` | [Extensions summary](docs/REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §2, [Addendum 3](docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md) |
| Original 2×2 game | `fig4_original_game` | `adversarial_game_model.py` | `output/adversarial/game/` | [Game model](docs/ADVERSARIAL_GAME_MODEL.md), [Game results](docs/ADVERSARIAL_GAME_RESULTS.md) |
| Extended 3×4 game (C) | `fig5_extended_game` | `ext_c_extended_game.py`, `ext_game_solver.py` | `output/report_extensions/c/` | [Extensions summary](docs/REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §3 |
| Behavioral linkage (A) | `fig6_behavioral_linkage` | `ext_a_linkage.py` | `output/report_extensions/a/` | [Extensions summary](docs/REPORT_EXTENSIONS_TECHNICAL_SUMMARY.md) §4 |
| Multimodal linkage (A2) | `fig7_multimodal_linkage` | `ext_a2_*.py` | `output/report_extensions/a2/` | [A2 summary](docs/REPORT_EXTENSIONS_A2_TECHNICAL_SUMMARY.md), [A2 addendum](docs/PREREG_ADDENDUM_A2_MULTIMODAL_LINKAGE.md) |

Figures are produced by `src/report_figures.py`. The full documentation index, including the
preregistration chronology, is [`docs/README.md`](docs/README.md).

## Interactive games

- 3×4 Hide-or-Watch (Extension C): <https://aa9204.github.io/catch-me-if-you-can-3x4/>. Source:
  `output/report_extensions/game/catch_me_if_you_can_3x4.html`, built by `src/ext_c_build_game_page.py`.
- Original 2×2 game: <https://mckaylaash.github.io/catch-me-if-you-can/>. Source:
  `output/adversarial/game/catch_me_if_you_can_v2.html`.

The games use illustrative and measured parameters. Their equilibria do not describe how actual
Polymarket traders behave.

## Repository structure

```text
README.md, REPRODUCE.md      start here
PREREGISTRATION.md           original preregistration (WP2–WP5, Addenda 1–2)
DATA_DICTIONARY.md, config.yaml, requirements*.txt, run_all.sh
docs/                        methods, results, audits, extension addenda (index: docs/README.md)
src/                         all analysis code (s01–s45 core pipeline, adversarial_*, ext_* extensions)
tests/                       pytest suite
data/interim/                committed market lists and audit tables (raw/processed data are not committed)
output/                      committed result tables and figures
  figures/report/            the seven report figures
  phase1e/, stage2/, stage3/, adversarial/, report_extensions/   canonical results by stage
  (top-level files)          milestone-era outputs, kept because the milestone reports cite them
sim/                         simulated-data smoke-test outputs
archive/                     superseded presentation material (manifest: archive/README.md)
```

## Data availability and privacy

- Inputs are public Polymarket and Polygon data. Raw (about 6 GB) and processed (about 0.5 GB) data
  are **not committed**. They are rebuilt by the collectors, which need network access; see
  [REPRODUCE.md](REPRODUCE.md).
- Some committed result tables contain public, pseudonymous Polymarket wallet addresses with per-wallet
  statistics (for example the detector latency table and the preflight case studies). These tables
  contain no ownership linkage, and we make no attempt to identify anyone.
- Extension A2 keeps every wallet-, signer-, account- and pair-level record in gitignored
  `data/a2_private/`. Only aggregate counts are committed. A2 needs an Alchemy API key, which is read from
  the environment and never committed.

## Known issues

- **Empirical-Bayes rolling-detector tie bug (pre-existing, not fixed).** When the prior variance
  τ² ≤ 0, every eligible wallet gets the same score and all of them tie at p90. For `eb_skill` at k = 3
  this flags 1,740 of 2,227 wallets (OOS ρ = 0.030). ROI-t, which is unaffected, is the economic
  detector used in the report.
- **Stale detector narrative.** In `docs/ADVERSARIAL_DETECTOR_TRADEOFF.md` §2, the p90 mean-ROI and
  hit-rate columns do not match the committed CSV. The CSVs and `FINAL_RESULTS_REFERENCE.md` are
  canonical, and the detector tables reproduce exactly.
- **Markout availability (verified).** Markouts become available at t + h
  (`src/stage2_skill.py`, `_target_ts`, used by Stage 2 v2; same rule in Extension B). The forward price
  is the last trade at or before t + h, so it is never used before t + h. Markouts are transaction-price
  proxies, not order-book midpoints.
- **Missing producer script.** `_rolling_skill_point_in_time_v2.csv` has no producer in the repository.
  It is the leakage-corrected `s31` output, checked by fingerprint (see
  `docs/REPORT_EXTENSIONS_PROGRESS.md`).
- **Expected test failures.** Three tests in `tests/test_phase1a_audit_regressions.py` are expected
  failures (xfail) for audit items A04, A09 and A10, which were never implemented.
- **Legacy results not revalidated.** WP2–WP5 heterogeneity results (H2, H3) predate the corrected
  `phase1b.v1` accounting and have not been revalidated (`FINAL_RESULTS_REFERENCE.md` §6).
- **Gross ROI only.** ROI excludes unobserved fees, transfers, splits/merges and rewards, and
  persistence does not establish private information.
- **Limits on ownership inference (A2).** Shared control is proven only for proxy/Safe/deposit-wallet
  signers at fill time. Different signers do not prove different owners, and synthetic linkage does not
  establish common ownership.
