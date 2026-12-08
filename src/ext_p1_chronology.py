"""Phase 1 verification: fixed-split chronology of the Non-US 0.427 persistence result.

Independently recounts, with s33's own construction (corrected_eligible_positions, 0.40 resolution
quantile split, empirical_bayes_fixed, training_availability_by_wallet), how many Non-US
evaluation positions were entered (a) after and (b) at/before the wallet's latest training-outcome
availability, and whether s33 uses (a) only. Also recomputes the Spearman rho on (a) and,
for contrast only, on (a)+(b) (which would NOT be point-in-time at the wallet level).
Writes output/report_extensions/phase1/table_fixed_split_chronology.csv.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s33_phase1e_results import (  # noqa: E402
    corrected_eligible_positions, empirical_bayes_fixed, event_block_persistence, fixed_split_q1, load_corrected,
    training_availability_by_wallet,
)

OUT = ROOT / "output" / "report_extensions" / "phase1"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    markets, positions = load_corrected(ROOT / "data" / "interim" / "markets_nonus.csv",
                                        ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "nonus")
    d = corrected_eligible_positions(markets, positions)
    cut = markets["resolution_ts"].quantile(0.40)
    est_ids = set(markets.loc[markets["resolution_ts"] <= cut, "condition_id"])
    test_ids = set(markets.loc[markets["resolution_ts"] > cut, "condition_id"])
    est_rows = d[d["condition_id"].isin(est_ids)]
    test_rows = d[d["condition_id"].isin(test_ids)]
    est, test = empirical_bayes_fixed(est_rows, test_rows)
    latest = training_availability_by_wallet(est_rows, markets)
    test = test.join(latest.rename("latest_training_outcome_ts"), on="wallet")
    entry = pd.to_numeric(test["entry_ts"], errors="coerce")
    after = entry > pd.to_numeric(test["latest_training_outcome_ts"], errors="coerce")
    # population-level prior uses all training markets: how many 'after' positions precede the
    # last training-market availability overall (cross-wallet information in mu, tau^2)?
    max_train_avail = float(latest.max())
    rows = []
    for name, sub in (("pit_after_wallet_training_availability (used by s33)", test[after]),
                      ("contrast_all_eval_positions (NOT point-in-time)", test)):
        r = event_block_persistence(sub.rename(columns={"gross_roi": "_unused"}), "score", "gross_pnl", "gross_capital",
                                    min_markets=3, n_boot=200)
        rows.append({"subset": name, "eval_positions": len(sub), "wallets": r.get("wallets"), "events": r.get("events"),
                     "rho": r.get("rho"), "rho_ci_low": r.get("rho_ci_low"), "rho_ci_high": r.get("rho_ci_high"),
                     "perm_p_upper": r.get("permutation_upper_p")})
    summary = {"eval_positions_scored_wallets": len(test), "entered_after_wallet_training_availability": int(after.sum()),
               "entered_at_or_before": int((~after).sum()),
               "after_but_before_last_training_market_availability_overall": int((after & (entry <= max_train_avail)).sum()),
               "training_wallets_scored": len(est)}
    df = pd.DataFrame(rows)
    for k, v in summary.items():
        df[k] = v
    df.to_csv(OUT / "table_fixed_split_chronology.csv", index=False)
    print(df.T.to_string())
    # Exact reproduction of the committed headline row (s33.fixed_split_q1, 500 event-block draws)
    r = fixed_split_q1(markets, positions, 0.40)
    old = pd.read_csv(ROOT / "output" / "phase1e" / "table_1e_stage1_persistence.csv")
    old = old[(old["sample"] == "Non-US") & (old["specification"] == "fixed_resolution_split_gross")].iloc[0]
    keys = ["rho", "rho_n", "rho_ci_low", "rho_ci_high", "gap", "gap_ci_low", "gap_ci_high", "wallets", "events",
            "permutation_upper_p", "eval_positions_after_training_availability",
            "eval_positions_before_or_at_training_availability"]
    comp = pd.DataFrame({"metric": keys, "committed": [old[k] for k in keys], "reproduced": [r.get(k) for k in keys]})
    comp["abs_diff"] = (pd.to_numeric(comp["committed"]) - pd.to_numeric(comp["reproduced"])).abs()
    comp.to_csv(OUT / "table_repro_nonus_fixed_split.csv", index=False)
    print(comp.to_string(index=False))


if __name__ == "__main__":
    main()
