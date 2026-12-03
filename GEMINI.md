# Gemini project instructions: ECE473 prediction-market research

## Start here and current status

This repository studies trading performance and information in public
Polymarket wallet-level transaction data. Read `docs/RESEARCH_HANDOFF.md`
first for the authoritative current status, data locations, completed work,
results, and next-stage boundary. Before substantive research/code changes,
also read `README.md`, `PREREGISTRATION.md`, `DATA_DICTIONARY.md`,
`docs/CODE_AUDIT.md`, `docs/AUDIT_RESULTS.md`, `docs/RESEARCH_ROADMAP.md`,
and the relevant `docs/PHASE_1*_RESULTS.md` reports.

Engineering Phases 1A–1E are complete; Research Stage 1 is substantially
complete. Stage 2 (anticipatory versus reactive skill) is next, but **do not
start Stage 2 or run a completed phase during this handoff**. Wait for a
separate user request after the handoff. The current checked-out workspace is
the repository root on `main` at `19d2b14`; do not change branches to reconcile
older worktrees.

The five research stages are:

1. **Identify** persistent trading performance beyond luck and betting style.
2. **Differentiate** anticipatory from reactive skill.
3. **Extract** predictive information in observable strategic trading behavior.
4. **Replicate** those behaviors as executable policies using observable data.
5. **Formalize** strategic interactions as a game, if time permits.

## Workspace, data, and authoritative paths

Open the repository root folder. Use the existing environment at
`.venv/bin/python` (VS Code: **Python: Select Interpreter** and choose
`${workspaceFolder}/.venv/bin/python`). Dependencies are in
`requirements.txt`; the reproducible local freeze is `requirements-lock.txt`.
The current Python is 3.13.1. Do not install extra packages unless a required
dependency is missing.

- `data/interim/markets.csv`, `markets_nonus.csv`, `markets_ge.csv`, and
  `markets_pre.csv` are the saved US, Non-US, General Election, and recovered
  pre-period market lists. Other saved market metadata and `event_times.csv`
  are also under `data/interim/`.
- `data/raw/trades/` is the canonical trade-cache path used by existing
  scripts. It contains the local 22-market pre-period cache plus symlinks to
  the 451-market cached US/Non-US/GE trades in
  `/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival/data/raw/trades/`.
  Its `.pages` directory is linked to that same source. The raw archive is
  available at `data/raw/trades.zip` and points to
  `/Users/mckaylaashley/copilot-worktrees/ECE473_FinalProject/mckaylaash-curly-carnival/data/raw/trades.zip`.
  Preserve the 22 local pre-period cache files and all linked source files;
  never recollect, move, replace, or delete them.
- Corrected Phase 1B position accounting is authoritative for corrected
  analyses at `data/processed/corrected/phase1b.v1/{us,nonus,ge,pre}/`.
  Each sample has `fills.csv.gz`, `executions.csv.gz`, `positions.csv.gz`,
  and `position_episodes.csv.gz`. The manifest and schema version are in
  `src/position_accounting.py`; the data dictionary documents the fields.
- Legacy processed tables are separate and remain accessible at their
  historical `data/processed/` paths through symlinks to the older research
  worktree. `data/processed.zip` links to its preserved archive. Do not use
  legacy tables as corrected replacements.
- Validated Phase 1C/1D/1E outputs live under `output/phase1c/`,
  `output/phase1d/`, and `output/phase1e/`. Supplementary robustness tables
  are under `output/phase1e/robustness/`. Historical results remain in the
  original `output/` paths. Never overwrite either set.

The raw, processed, archive, and large generated-data paths are excluded from
Git. In particular, keep the local rolling-skill CSVs under `output/phase1c/`
untracked and intact. Check `git status --ignored` and `git check-ignore` before
changing ignore rules or staging anything. The links into the older worktree
are deliberate, absolute local paths; document any change to their targets.

## Research and statistical standards

- Treat `PREREGISTRATION.md` as immutable. Keep preregistered findings,
  exploratory analyses, post hoc diagnostics, corrected results, simulations,
  and proposed hypotheses clearly distinguished. Do not revive deprecated
  tests without explicit authorization.
- Preserve the preregistered support rule: predicted sign and one-sided
  `p < 0.05` in the primary specification plus the same sign in at least
  three of four robustness specifications; cluster by event and report
  date-clustered standard errors alongside. Do not unnecessarily revive the
  Design 2 US pre-period test, A2 High × Late, original C1h behavior,
  original WP3 favorite-longshot-bias hypothesis, raw maker-spread
  profitability, underpowered official-only event sensitivity, or empty
  statewide subsample.
- Preserve historical outputs and configurations; write corrections to
  versioned or otherwise separate paths. Keep the original ROI
  t-statistic for comparison, but do not use unregularized mean ROI divided
  by its standard error as the sole skill estimate.
- For any decision at time `t`, use only data available by `t`: wallet skill
  must exclude unresolved outcomes; joins must be backward-looking; model and
  normalization parameters must be training-only. `closed_ts` is the
  documented outcome-availability proxy, with `resolution_ts` as fallback;
  do not substitute scheduled `end_ts`.
- Prefer shrinkage, style-adjusted or category-specific estimates, and
  point-in-time scores. Report eligibility, missingness, effective samples,
  and event counts. Evaluate skill out of sample and control for betting
  style, correlated events, liquidity, sample selection, and survivorship
  where the design permits. Economic persistence alone is not evidence of
  private information or causal expertise.
- Preserve existing fixed effects and event/date clustering conventions.
  New predictive designs need chronological splits, event grouping, and
  held-out events. Use event-block uncertainty where appropriate and describe
  its limits for crossed wallet/event dependence. Report effect sizes and
  uncertainty; correct exploratory multiple testing.
- Monte Carlo permutation p-values use
  `(1 + exceedances) / (B + 1)`, never zero. Keep bootstrap uncertainty
  intervals distinct from null-test p-values.
- Distinguish fills, transactions, executions, orders, episodes, inventory,
  and complete sets. Transaction-grouped executions do not prove order
  splitting. Do not infer missing transfers, splits, merges, fees, rewards,
  or redemption activity; missing fees are not zero. Distinguish gross returns
  from net executable profit.
- Historical trade prices do not establish hypothetical execution. Do not
  describe transaction-price markouts as midpoint or executable-quote
  markouts. Disclose missing order-book, price-history, and fee coverage.
- Identify information shocks independently of market price response and
  eventual outcome where possible. Separate pre-shock information, immediate
  reaction, later response, and retrospective information. Do not treat
  profitable pre-event trades as proof of private information.
- Start future forecasting with interpretable baselines, including raw and
  recalibrated market probabilities and ordinary order flow. Isolate
  incremental wallet-skill information and test only on chronologically
  held-out events. For imitation, distinguish copying current trades from
  learning an independent policy and do not treat every absence of a trade as
  an intentional wait.
- A game-theory or simulation result is not an equilibrium claim without
  player/information/action/payoff/timing definitions and appropriate
  deviation, convergence, and belief-consistency checks.

## Corrected implementations and completed work

- Phase 1A: audit inventory and deterministic regression foundations.
- Phase 1B / 1B-R: shared, versioned `phase1b.v1` accounting; corrected token
  inventory paths and directional position episodes; recovered and
  reconstructed the 22-market pre-period sample.
- Phase 1C: fixed and rolling empirical-Bayes skill estimates, strict
  point-in-time availability, style-adjusted diagnostics, and coverage audits.
- Phase 1D: versioned transaction-price markouts with explicit matching
  tolerances and finite-simulation inference.
- Phase 1E: corrected Stage 1 persistence analyses, validation, and separate
  supplementary estimator robustness.

Use the corresponding phase report as the record of exact methods, tests,
results, and limitations. Current corrected entry points include
`src/position_accounting.py`, `src/s31_dynamic_skill.py`,
`src/markout_inference.py`, `src/s33_phase1e_results.py`, and
`src/s34_phase1e_estimator_robustness.py`. Historical builders and their
default output paths remain available for historical reproduction; corrected
analyses must opt into the documented corrected/versioned paths.

## Testing, validation, and Git/data protection

- Before code changes, inspect the relevant implementation, tests, and phase
  report. Add deterministic synthetic regression tests for new behavior.
- Run the smallest relevant test set with `.venv/bin/python -m pytest ...`.
  Do not run `run_all.sh`, collectors, full rebuilds, data downloads, or
  completed research analyses merely to inspect the handoff.
- Validate schemas, join cardinality, time units/time zones, token IDs as
  strings, random seeds, and exclusions. Do not silently drop missing data.
- Do not collect/recollect market data, overwrite/delete historical results,
  delete data/worktrees, modify preregistration, rewrite Git history, commit
  large datasets, push, or commit unless the user specifically authorizes it.
  Do not switch branches or reconcile code branches as part of routine
  research.
- Follow repository conventions, avoid duplicate accounting/feature logic,
  and inspect existing numbered scripts before adding any. Multiple `s29`
  scripts and `s30_rebuild_positions.py` already exist.
- For substantive changes, report what changed and why, affected files,
  whether a defect was confirmed, exact tests and outcomes, empirical results
  changed (if any), and remaining limitations. Never claim an analysis was
  run or a result verified without evidence.

## Gemini Code Assist in VS Code

Google's Agent Mode documentation says the VS Code agent uses Gemini CLI and
accepts Markdown context files. Gemini CLI's documented default project
context filename is `GEMINI.md`; therefore this root file is the workspace
instruction source for both. No separate VS Code-only project-instructions
file is needed. If instructions do not appear in Agent Mode, inspect the
context drawer and explicitly open this file before proceeding.

- Agent Mode documentation:
  <https://docs.cloud.google.com/gemini/docs/codeassist/agent-mode>
- Gemini CLI `GEMINI.md` context documentation:
  <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md>
