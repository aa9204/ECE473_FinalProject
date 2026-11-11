"""Step 16 - EXTENSION B: power. What effects could Designs 1 and 2 detect?

Specified after the Design 2 results. Adds outputs only.

RULES (written before results)
  Minimum detectable effect at 80% power, one-sided alpha = 0.05:
      MDE = (z_0.95 + z_0.80) x SE = (1.645 + 0.842) x SE = 2.487 x SE
  SE = the primary specification's clustered SE (Design 1: market-clustered,
  as in s11; Design 2: event-clustered, as in s14, with the date-clustered MDE
  alongside). Q1: Spearman SE ~= 1 / sqrt(n - 2); the High - Low ROI gap SE is
  s10's two-sample SE.

  Simulation check: in the real primary sample of each test, remove the
  estimated effect of the tested regressor, inject an effect of exactly the
  MDE in the predicted direction, and redraw residuals with a wild cluster
  bootstrap (Rademacher sign per cluster; preserves within-cluster
  correlation and heteroskedasticity). Re-estimate with the same FE, weights,
  controls and clustered SE; detection = one-sided p < 0.05 in the predicted
  direction. R = 1000 draws. If the SEs are right, detection ~= 80%
  (Monte Carlo SE ~1.3 points). Q1 Spearman: real n and real estimation-period
  skill ranks, test-period ranks drawn with Spearman correlation = MDE
  (Gaussian copula). Q1 ROI gap: wallet ROIs resampled under H0 plus the MDE
  for High wallets, s10's one-sided test.

Output: output/power.md, output/table_18_power.csv
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from common import load_config
from s07_build_measures import skill_table
from s09_descriptives import md_table
from s10_skill_and_informativeness import p_one_sided, spearman
from s11_milestone2 import POS_CTRL, TRADE_CTRL, build_design1
from s14_design2 import build_design2

K = 1.6448536 + 0.8416212
R = 1000
SEED = 20261112


# --------------------------------------------------------------------------
# Fast FE regression on fixed demeaned regressors, for the wild bootstrap
# --------------------------------------------------------------------------
class FEModel:
    """Market-FE WLS with CR1 SEs (same algebra as s11/s14 fe_wls), set up once so
    that many outcome vectors can be estimated quickly."""

    def __init__(self, d, y, xs, w, cluster):
        d = d.dropna(subset=[y] + xs)
        m, _ = pd.factorize(d["condition_id"])
        self.g, _ = pd.factorize(d[cluster])
        self.G = self.g.max() + 1
        wt = np.ones(len(d)) if w is None else d[w].to_numpy(float)
        wt = wt / wt.mean()
        sw = np.bincount(m, weights=wt)
        dm = lambda v: v - (np.bincount(m, weights=wt * v) / sw)[m]
        X = np.column_stack([dm(d[c].to_numpy(float)) for c in xs])
        keep = [j for j in range(X.shape[1]) if np.average(X[:, j] ** 2, weights=wt) > 1e-12]
        self.names = [xs[j] for j in keep]
        self.X = X[:, keep]
        self.y = dm(d[y].to_numpy(float))
        self.s = np.sqrt(wt)
        self.Xs = self.X * self.s[:, None]
        self.A = np.linalg.pinv(self.Xs.T @ self.Xs)
        self.n, self.k = self.X.shape
        self.c = self.G / (self.G - 1) * (self.n - 1) / (self.n - self.k)
        self.sd_y = float(d[y].std())

    def fit(self, y=None):
        y = self.y if y is None else y
        ys = y * self.s
        b = self.A @ (self.Xs.T @ ys)
        sc = self.Xs * (ys - self.Xs @ b)[:, None]
        S = np.column_stack([np.bincount(self.g, weights=sc[:, j], minlength=self.G) for j in range(self.k)])
        se = np.sqrt(np.clip(np.diag(self.c * self.A @ (S.T @ S) @ self.A), 0, None))
        return b, se

    def power(self, coef, sign, effect, rng, reps=R):
        j = self.names.index(coef)
        b, _ = self.fit()
        u = self.y - self.X @ b
        b0 = b.copy()
        b0[j] = 0.0
        base = self.X @ b0 + sign * effect * self.X[:, j]
        hits = 0
        for _ in range(reps):
            flip = rng.choice([-1.0, 1.0], self.G)[self.g]
            bb, se = self.fit(base + flip * u)
            hits += (sign * bb[j] / se[j]) > 1.6448536
        return hits / reps


# --------------------------------------------------------------------------
# Q1 helpers
# --------------------------------------------------------------------------
def q1_inputs(pos_test, sk_est, lab):
    ev = skill_table(pos_test, min_n=3)
    both = sk_est[["wallet", "skill_t"]].merge(ev[["wallet", "skill_t"]], on="wallet", suffixes=("", "_t"))
    pc = pos_test[(pos_test["incomplete"] == 0) & (pos_test["capital"] > 0)]
    w = pc.groupby("wallet").agg(pnl=("pnl", "sum"), cap=("capital", "sum")).reset_index()
    w["roi"] = (w["pnl"] / w["cap"]).clip(-1, 5)
    w["grp"] = w["wallet"].map(lab)
    hi, lo = w.loc[w["grp"] == "high", "roi"].to_numpy(), w.loc[w["grp"] == "low", "roi"].to_numpy()
    return both, hi, lo


def spearman_power(est, rho_s, rng, reps=R):
    """Detection rate of Spearman > 0 (one-sided 5%) at true Spearman rho_s,
    keeping the real estimation-period values."""
    z = pd.Series(est).rank().to_numpy()
    z = (z - z.mean()) / z.std()
    r = 2 * math.sin(math.pi * rho_s / 6)  # Pearson for a Gaussian copula with this Spearman
    hits = 0
    for _ in range(reps):
        y = r * z + math.sqrt(1 - r * r) * rng.standard_normal(len(z))
        hits += spearman(pd.Series(est), pd.Series(y))[1] < 0.05
    return hits / reps


def gap_power(hi, lo, effect, rng, reps=R):
    pooled = np.concatenate([hi - hi.mean(), lo - lo.mean()])
    hits = 0
    for _ in range(reps):
        h = rng.choice(pooled, len(hi)) + effect
        l = rng.choice(pooled, len(lo))
        se = math.sqrt(h.var(ddof=1) / len(h) + l.var(ddof=1) / len(l))
        hits += p_one_sided((h.mean() - l.mean()) / se) < 0.05
    return hits / reps


def units(test, outcome, mde, extra=None):
    if outcome == "entry_life":
        return f"{100 * mde:.1f} points of market life"
    if outcome == "log_hours":
        return f"{mde:.3f} log points = {100 * (1 - math.exp(-mde)):.0f}% fewer hours before resolution"
    if outcome == "build_hhi":
        return f"{mde:.3f} HHI" + (f" ({mde / extra:.0%} of the mean HHI {extra:.2f})" if extra else "")
    if outcome.startswith("z_"):
        return f"{mde:.3f} z units"
    if outcome == "spearman":
        return f"rho = {mde:.3f}"
    if outcome == "roi_gap":
        return f"{100 * mde:.1f} points of ROI"
    return f"{mde:.4f}"


# --------------------------------------------------------------------------
def power_rows(specs, rng):
    """MDE and simulated detection for each regression test in `specs`."""
    rows = []
    for design, test, d, y, xs, coef, sign, ctrl, w, cls in specs:
        mods = {c: FEModel(d, y, xs + ctrl, w, c) for c in cls}
        m0 = mods[cls[0]]
        b, se = m0.fit()
        j = m0.names.index(coef)
        mde = K * se[j]
        row = {"design": design, "test": test, "outcome": y, "coefficient": coef,
               "predicted": "+" if sign > 0 else "-", "clusters": m0.G, "obs": m0.n,
               "estimate": b[j], "SE": se[j], "MDE": mde,
               "MDE (units)": units(test, y, mde, d["build_hhi"].mean() if y == "build_hhi" else None),
               "MDE / SD(y)": mde / m0.sd_y, "|estimate| / MDE": abs(b[j]) / mde,
               "detection at MDE": m0.power(coef, sign, mde, rng)}
        if len(cls) > 1:
            m1 = mods[cls[1]]
            row["MDE (date-clustered)"] = K * m1.fit()[1][m1.names.index(coef)]
            row["date clusters"] = m1.G
        rows.append(row)

    return rows


def q1_rows(q1_sets, rng):
    """MDE and simulated detection for Q1 (Spearman and ROI gap)."""
    rows = []
    for design, pt, sk, lab in q1_sets:
        both, hi, lo = q1_inputs(pt, sk, lab)
        n = len(both)
        r, _ = spearman(both["skill_t"], both["skill_t_t"])
        mde_r = K / math.sqrt(n - 2)
        rows.append({"design": design, "test": "Q1 persistence (Spearman)", "outcome": "spearman",
                     "coefficient": "rho", "predicted": "+", "obs": n, "estimate": r, "SE": 1 / math.sqrt(n - 2),
                     "MDE": mde_r, "MDE (units)": units("", "spearman", mde_r), "|estimate| / MDE": abs(r) / mde_r,
                     "detection at MDE": spearman_power(both["skill_t"].to_numpy(), mde_r, rng)})
        se_g = math.sqrt(hi.var(ddof=1) / len(hi) + lo.var(ddof=1) / len(lo))
        gap = hi.mean() - lo.mean()
        rows.append({"design": design, "test": "Q1 High - Low ROI", "outcome": "roi_gap", "coefficient": "gap",
                     "predicted": "+", "obs": len(hi) + len(lo), "estimate": gap, "SE": se_g, "MDE": K * se_g,
                     "MDE (units)": units("", "roi_gap", K * se_g), "|estimate| / MDE": abs(gap) / (K * se_g),
                     "detection at MDE": gap_power(hi, lo, K * se_g, rng)})

    return rows


def main():
    cfg = load_config()
    P, M = cfg["paths"], cfg["measures"]
    O = P["output"]
    rng = np.random.default_rng(SEED)
    D1 = build_design1(cfg)
    D2 = build_design2(cfg)

    L = ["# Extension B: statistical power of Designs 1 and 2", "",
         "**Specified after the Design 2 results.** Adds outputs only; no earlier output changes.", "",
         "## Rules (fixed before the results below)", "",
         f"- **MDE** at 80% power, one-sided alpha 0.05: MDE = (1.645 + 0.842) x SE = {K:.3f} x SE, with the SE of",
         "  each test's primary specification (Design 1: market-clustered as in s11; Design 2: event-clustered as",
         "  in s14, date-clustered MDE alongside). For Q1: Spearman SE ~= 1/sqrt(n - 2); ROI-gap SE as in s10.",
         "- **Units:** points of market life (entry_life), % fewer hours before resolution (log hours), HHI,",
         "  z units (standardized markouts), Spearman rho, points of ROI. MDE / SD(y) is shown for scale.",
         f"- **Simulation check** (R = {R} per test): in the real primary sample, remove the estimated effect, inject",
         "  an effect of exactly the MDE in the predicted direction, redraw residuals with a wild cluster bootstrap",
         "  (random sign per cluster), re-estimate with the same FE, weights, controls and clustered SE, and count",
         "  one-sided p < 0.05 in the predicted direction. Correct SEs give ~80% (Monte Carlo SE ~1.3 points).",
         "  Q1: real n and estimation-period ranks, test ranks drawn at Spearman = MDE; ROI gap: wallet ROIs",
         "  resampled under H0 plus the MDE for High wallets.", ""]

    specs = [  # design, test, data, y, xs, coef, sign, ctrl, weight, cluster(s)
        ("Design 1", "A1 timing", D1["PD"]["fwd"], "entry_life", ["high"], "high", +1, POS_CTRL, None, ["condition_id"]),
        ("Design 1", "A2 late informativeness", D1["TD"]["fwd"], "z_res", ["high", "late", "hxl"], "hxl", +1, TRADE_CTRL, "cell_w", ["condition_id"]),
        ("Design 1", "B splitting", D1["PD"]["fwd"], "build_hhi", ["high"], "high", -1, POS_CTRL, None, ["condition_id"]),
        ("Design 1", "C 24h markout", D1["TD"]["fwd"], "z_24h", ["high", "late"], "high", +1, TRADE_CTRL, "cell_w", ["condition_id"]),
        ("Design 1", "C 1h markout", D1["TD"]["fwd"], "z_1h", ["high", "late"], "high", +1, TRADE_CTRL, "cell_w", ["condition_id"]),
        ("Design 2", "A1 timing", D2["PD"]["pri"], "log_hours", ["high"], "high", -1, D2["pctrl"], None, ["event", "res_date"]),
        ("Design 2", "A1 timing (entry_life)", D2["PD"]["pri"], "entry_life", ["high"], "high", +1, D2["pctrl"], None, ["event", "res_date"]),
        ("Design 2", "A2 late informativeness", D2["TD"]["pri"], "z_res", ["high", "late", "hxl"], "hxl", +1, D2["tctrl"], "cell_w", ["event", "res_date"]),
        ("Design 2", "B splitting", D2["PD"]["pri"], "build_hhi", ["high"], "high", -1, D2["pctrl"], None, ["event", "res_date"]),
        ("Design 2", "C 24h markout", D2["TD"]["pri"], "z_24h", ["high", "late"], "high", +1, D2["tctrl"], "cell_w", ["event", "res_date"]),
        ("Design 2", "C 1h markout", D2["TD"]["pri"], "z_1h", ["high", "late"], "high", +1, D2["tctrl"], "cell_w", ["event", "res_date"]),
    ]
    rows = power_rows(specs, rng)

    # Q1
    mk = D1["markets"]
    pos_all = pd.read_csv(P["processed"] / "positions.csv.gz")
    cut = mk["resolution_ts"].quantile(M["skill_split_quantile"])
    q1_sets = [("Design 1", pos_all[pos_all["condition_id"].isin(mk.loc[mk["resolution_ts"] > cut, "condition_id"])],
                pd.read_csv(P["processed"] / "wallet_skill.csv"), D1["lab"]["fwd"]),
               ("Design 2", pos_all, D2["sk_pre"], D2["lab"]["pri"])]
    rows += q1_rows(q1_sets, rng)

    t = pd.DataFrame(rows)
    # Check: the primary estimates reproduce the published s11 / s14 tables.
    pub = []
    for f, des in [("table_9_test_a_timing.csv", "Design 1"), ("table_10_test_a2_late_informativeness.csv", "Design 1"),
                   ("table_11_test_b_splitting.csv", "Design 1"), ("table_12_test_c_short_horizon.csv", "Design 1"),
                   ("table_16b_design2_tests.csv", "Design 2")]:
        x = pd.read_csv(O / f)
        x = x[x["role"] == "primary"][["outcome", "coefficient", "coef", "se"]].assign(design=des)
        pub.append(x)
    pub = pd.concat(pub).drop_duplicates(["design", "outcome", "coefficient"])
    chk = t.merge(pub, on=["design", "outcome", "coefficient"])
    max_diff = float(np.max(np.abs(np.r_[chk["estimate"] - chk["coef"], chk["SE"] - chk["se"]])))
    t.to_csv(O / "table_18_power.csv", index=False)
    show = t.set_index(["design", "test"])[["predicted", "estimate", "SE", "MDE", "MDE (units)", "MDE / SD(y)",
                                             "|estimate| / MDE", "detection at MDE", "clusters"]].copy()
    show["clusters"] = show["clusters"].map(lambda v: "" if pd.isna(v) else f"{int(v)}")
    show = show.reset_index().set_index("design")
    d2 = t[t["design"] == "Design 2"].dropna(subset=["MDE (date-clustered)"]).set_index("test")[
        ["MDE", "MDE (date-clustered)", "date clusters"]]
    d2["date clusters"] = d2["date clusters"].map(lambda v: f"{int(v)}")
    det = t["detection at MDE"]
    off = t[(det - 0.8).abs() > 0.05]
    L += ["## Results", "",
          f"Check: the {len(chk)} regression estimates and SEs reproduce the published s11 / s14 primary results "
          f"(max absolute difference {max_diff:.1e}).", "", md_table(show), "",
          "Design 2, event- vs date-clustered MDE:", "", md_table(d2), "",
          f"Simulated detection at the MDE ranges {det.min():.0%}-{det.max():.0%} (target 80%).", ""]
    if len(off):
        L += ["Tests where detection is more than 5 points from 80% (the clustered SE is then too small or too",
              "large for that data structure, so its MDE is optimistic or conservative):", ""]
        L += [f"- {r['design']}, {r['test']}: {r['detection at MDE']:.0%}" for _, r in off.iterrows()] + [""]
    L += nonus_power(cfg, rng)
    (O / "power.md").write_text("\n".join(L))
    print("\n".join(L))


def nonus_power(cfg, rng):
    """Extension B on the non-US sample (s17); appended to power.md and extension_nonus.md."""
    from s17_nonus import build_nonus
    O = cfg["paths"]["output"]
    if not (cfg["paths"]["interim"] / "markets_nonus.csv").exists():
        return []
    D = build_nonus(cfg)
    PD, TD, pc, tc = D["PD"]["pri"], D["TD"]["pri"], D["pctrl"], D["tctrl"]
    specs = [
        ("Non-US", "A1 timing", PD, "log_hours", ["high"], "high", -1, pc, None, ["event", "res_date"]),
        ("Non-US", "A1 timing (entry_life)", PD, "entry_life", ["high"], "high", +1, pc, None, ["event", "res_date"]),
        ("Non-US", "A2 late informativeness", TD, "z_res", ["high", "late", "hxl"], "hxl", +1, tc, "cell_w", ["event", "res_date"]),
        ("Non-US", "B splitting", PD, "build_hhi", ["high"], "high", -1, pc, None, ["event", "res_date"]),
        ("Non-US", "C 24h markout", TD, "z_24h", ["high", "late"], "high", +1, tc, "cell_w", ["event", "res_date"]),
        ("Non-US", "C 1h markout", TD, "z_1h", ["high", "late"], "high", +1, tc, "cell_w", ["event", "res_date"]),
    ]
    rows = power_rows(specs, rng) + q1_rows([("Non-US", D["pos_test"], D["sk"], D["lab"]["pri"])], rng)
    t = pd.DataFrame(rows)
    chk, max_diff = [], float("nan")
    if (O / "table_17b_nonus_tests.csv").exists():  # only written when the Q1 gate passed
        pub = pd.read_csv(O / "table_17b_nonus_tests.csv")
        pub = pub[pub["role"] == "primary"][["outcome", "coefficient", "coef", "se"]].drop_duplicates(["outcome", "coefficient"])
        chk = t.merge(pub, on=["outcome", "coefficient"])
        max_diff = float(np.max(np.abs(np.r_[chk["estimate"] - chk["coef"], chk["SE"] - chk["se"]])))
    t.to_csv(O / "table_18b_power_nonus.csv", index=False)
    show = t.set_index("test")[["predicted", "estimate", "SE", "MDE", "MDE (units)", "MDE / SD(y)",
                                "|estimate| / MDE", "detection at MDE", "MDE (date-clustered)", "clusters"]].copy()
    show["clusters"] = show["clusters"].map(lambda v: "" if pd.isna(v) else f"{int(v)}")
    det = t["detection at MDE"]
    S = ["## Addendum: power on the non-US sample (Extension A)", "",
         "Same rules as above, applied to the 197-market non-US sample (s17: skill from the earliest 40% of markets,",
         f"tests on the rest; event-clustered, date-clustered MDE alongside). Check: the {len(chk)} regression estimates",
         f"and SEs reproduce `extension_nonus.md` (max absolute difference {max_diff:.1e}).", "",
         md_table(show), "",
         f"Simulated detection at the MDE ranges {det.min():.0%}-{det.max():.0%} (target 80%).", ""]
    ext = O / "extension_nonus.md"
    if ext.exists():
        txt = ext.read_text().split("\n## Addendum: power")[0].rstrip("\n")
        ext.write_text(txt + "\n\n" + "\n".join(S).replace("## Addendum: power on the non-US sample (Extension A)",
                                                          "## Addendum: power (from s16_power.py)") + "\n")
    return S


if __name__ == "__main__":
    main()
