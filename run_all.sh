#!/usr/bin/env bash
# Rebuild everything from scratch.
#   ./run_all.sh          real data (needs internet; steps 1-3 take a while)
#   ./run_all.sh sim      simulated data in ./sim (offline smoke test)
set -euo pipefail
cd "$(dirname "$0")"

if [[ "${1:-}" == "sim" ]]; then
  export PM_DATA_ROOT="$PWD/sim"
  python src/simulate.py
  python src/simulate_pre.py
  python src/simulate_nonus.py
else
  python src/s01_collect_markets.py
  python src/s02_collect_trades.py
  python src/s03_collect_prices.py
  python src/s13_collect_pre.py
  python src/s17_nonus.py --collect
  python src/s25_wp6_collect.py
  python src/s25_wp6_collect.py --statewide   # post hoc (deviation from Addendum 2)
fi

python src/s05_build_fills.py
python src/s06_build_positions.py
python src/s07_build_measures.py
python src/s08_validate.py
if [[ "${1:-}" != "sim" ]]; then
  python src/s15_onchain_verify.py   # WP1: needs a Polygon RPC; simulated tx do not exist on-chain
fi
python src/s09_descriptives.py
python src/s10_skill_and_informativeness.py
python src/s11_milestone2.py
python src/s12_exploratory_skill_measure.py
python src/s14_design2.py
python src/s17_nonus.py
python src/s16_power.py
python src/s18_wp2_makers.py
python src/s23_wp2_rewards.py         # post hoc: liquidity rewards / rebates bound (network)
python src/s19_wp3_calibration.py
if [[ "${1:-}" != "sim" ]]; then
  python src/event_times_table.py   # WP4 event times (sourced; real markets only)
fi
python src/s20_wp4_events.py
python src/s24_wp4_sensitivity.py   # post hoc: official event times only
python src/s21_wp5_impact.py
python src/s22_influence.py          # post hoc: leave-one-event-out and event bootstrap
python src/s26_wp6_general.py
python src/s27_wp6_robustness.py     # post hoc
python src/s28_permutation.py         # post hoc: style-only null for skill persistence
echo "Done. See ${PM_DATA_ROOT:-.}/output/"
