# Detector trade-off figures (presentation era)

These figures were produced for the final presentation. Their plotted values agree with the committed
tables in [`..`](..) (`table_task1_latency_summary.csv`, `table_task2_policy_tradeoff.csv`,
`table_task3_rotation_summary.csv`), which are canonical. Two caveats:

- `fig2`: the `eb_skill` k = 3 point (ρ = 0.030 at 89 days) is an artefact of the empirical-Bayes tie bug
  (all eligible wallets tie when τ² ≤ 0); see the repository README, Known issues.
- The accompanying narrative in `docs/ADVERSARIAL_DETECTOR_TRADEOFF.md` §2 has stale ROI and hit-rate
  columns; use the CSVs.

The report's coverage-and-latency figure is `output/figures/report/fig2_prospective_coverage_latency.*`.
