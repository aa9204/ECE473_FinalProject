"""Phase 1 reproduction of Stage 2 v2 persistence (US 24h D -> Future D rho = 0.314, Holm p = 0.017).

Runs s36.analyze_sample_v2 for US and Non-US on the rebuilt phase1b.v1 tables (GE was not rebuilt in
this session) and compares with the committed output/stage2/v2/table_persistence_v2.csv. The Holm
family is recomputed with reproduced US/Non-US p-values plus the committed GE p-values.
Writes output/report_extensions/repro/table_repro_stage2_persistence.csv (does not touch the committed
table).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from s36_stage2_v2 import SAMPLES, analyze_sample_v2  # noqa: E402
from stage2_skill import holm_bonferroni  # noqa: E402

OUT = ROOT / "output" / "report_extensions" / "repro"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    old = pd.read_csv(ROOT / "output" / "stage2" / "v2" / "table_persistence_v2.csv")
    rows = []
    for name in ("US", "Non-US"):
        mpath, ddir, sq = SAMPLES[name]
        rows.extend(analyze_sample_v2(name, ROOT / mpath, ROOT / ddir, sq)["persistence"])
    new = pd.DataFrame(rows)
    ge = old[old["sample"] == "GE"].drop(columns=["perm_p_holm"])
    fam = pd.concat([new, ge], ignore_index=True)
    fam["perm_p_holm"] = holm_bonferroni(fam["perm_p"].to_numpy(float))
    fam = fam[fam["sample"] != "GE"]
    key = ["sample", "horizon_h", "dimension"]
    m = old.merge(fam, on=key, suffixes=("_committed", "_reproduced"))
    for c in ("wallets", "rho", "ci_low", "ci_high", "perm_p", "perm_p_holm"):
        m[f"{c}_absdiff"] = (m[f"{c}_committed"] - m[f"{c}_reproduced"]).abs()
    m.to_csv(OUT / "table_repro_stage2_persistence.csv", index=False)
    cols = key + [f"{c}_{s}" for c in ("wallets", "rho", "perm_p_holm") for s in ("committed", "reproduced")]
    print(m[cols].to_string(index=False))
    print("max |diff| rho:", float(m["rho_absdiff"].max()), " wallets:", float(m["wallets_absdiff"].max()))


if __name__ == "__main__":
    main()
