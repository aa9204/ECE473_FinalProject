"""Step 22 - POST HOC DIAGNOSTIC: how much do single events drive skill persistence?

Not pre-registered. For every skill-persistence result (Design 1 Q1, Design 2 Q1,
Extension A Q1, WP2 H2.4a/b in the US and non-US samples):
  * leave-one-EVENT-out distribution of rho (Spearman, estimation vs test skill_t)
    and of the High - Low test ROI gap: min, median, max, share with the same sign
    as the full estimate; the 3 most influential events (largest |change in rho|)
  * cluster bootstrap by event: 1,000 draws of events with replacement (all of an
    event's markets enter with the event's multiplicity), percentile 95% CIs.
Each result is rebuilt from the same rows and rules as its original script, and the
full-sample rho and gap are checked against the published values.
Classification (post hoc): STABLE if every leave-one-event-out rho has the full
estimate's sign and the bootstrap 95% CI for rho excludes 0; DOMINATED BY ONE EVENT
if dropping a single event flips the sign of rho or moves it by more than half;
otherwise MIXED.

Output: output/diagnostics_influence.md, output/table_24_influence_*.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import load_config
from s09_descriptives import md_table
from s18_wp2_makers import role_table
from wp_common import load_samples

B = 1000
SEED = 20261111


class Persistence:
    """Re-estimates a persistence result from per wallet x market rows, with the original
    scripts' pandas mean / std (so the full sample reproduces the published numbers).
    A draw is a vector of event multiplicities; an event's rows enter that many times."""

    def __init__(self, rows, min_est=5, min_test=3):
        r = rows.dropna(subset=["roi"]).reset_index(drop=True)
        self.r = r
        self.e_code, self.events = pd.factorize(r["event"])
        self.by_event = [np.where(self.e_code == k)[0] for k in range(len(self.events))]
        self.min_est, self.min_test = min_est, min_test

    @staticmethod
    def _skill(d, min_n):
        g = d.groupby("wallet")["roi"].agg(["size", "mean", "std"])
        g = g[g["size"] >= min_n]
        return (g["mean"] / (g["std"].where(g["std"] > 0) / np.sqrt(g["size"]))).dropna()

    def run(self, ev_w=None):
        if ev_w is None:
            d = self.r
        else:
            idx = np.concatenate([np.repeat(self.by_event[k], int(c)) for k, c in enumerate(ev_w) if c > 0])
            d = self.r.iloc[idx]
        est, test = d[d["set"] == "estimation"], d[d["set"] != "estimation"]
        e = self._skill(est, self.min_est)
        if len(e) < 9:
            return np.nan, np.nan
        lab = pd.Series(pd.qcut(e.rank(method="first"), 3, labels=["low", "mid", "high"]).astype(str), index=e.index)
        t = self._skill(test, self.min_test)
        both = e.to_frame("e").join(t.rename("t"), how="inner")
        if len(both) < 10:
            return np.nan, np.nan
        rho = both["e"].rank().corr(both["t"].rank())
        w = test.groupby("wallet")[["pnl", "cap"]].sum()
        roi = (w["pnl"] / w["cap"]).clip(-1, 5)
        grp = lab.reindex(roi.index)
        return rho, roi[grp == "high"].mean() - roi[grp == "low"].mean()

    def degenerate(self):
        """Wallets whose |skill_t| > 1e6: ROI constant up to floating-point noise."""
        est, test = self.r[self.r["set"] == "estimation"], self.r[self.r["set"] != "estimation"]
        e, t = self._skill(est, self.min_est), self._skill(test, self.min_test)
        return int((e.abs() > 1e6).sum()), len(e), int((t.abs() > 1e6).sum()), len(t)


def pos_rows(pos, mk, set_col="set"):
    p = pos.merge(mk[["condition_id", "event", set_col]], on="condition_id")
    p = p[(p["incomplete"] == 0) & (p["capital"] > 0)]
    return pd.DataFrame({"wallet": p["wallet"], "event": p["event"], "set": p[set_col], "roi": p["pnl"] / p["capital"],
                         "pnl": p["pnl"], "cap": p["capital"]})


def role_rows(fills, mk, role):
    g = role_table(fills, mk)
    g = g[g["role"] == role]
    return pd.DataFrame({"wallet": g["wallet"], "event": g["event"], "set": g["set"], "roi": g["roi"],
                         "pnl": g["pnl"], "cap": g["usdc"]})


def main():
    cfg = load_config()
    P, O = cfg["paths"], cfg["paths"]["output"]
    data = load_samples(cfg, need=("fills", "pos"))
    us, nu = data["US"], data.get("Non-US")
    results = []
    # Design 1: split-half on the 134 US markets (s10 rule: est >= 5, test >= 3, ROI = pnl / capital)
    results.append(("Design 1 Q1 (US split-half)", pos_rows(us["pos"], us["markets"]), 0.093, -0.000))
    # Design 2: Jan-Apr pre-period estimation, all 134 markets as test
    if (P["processed"] / "positions_pre.csv.gz").exists():
        mp = pd.read_csv(P["interim"] / "markets_pre.csv")
        mp["event"] = mp["event_slug"].fillna(mp["condition_id"]) if "event_slug" in mp else mp["condition_id"]
        mp["set"] = "estimation"
        pre = pos_rows(pd.read_csv(P["processed"] / "positions_pre.csv.gz"), mp)
        test = pos_rows(us["pos"], us["markets"].assign(set="test"))
        results.append(("Design 2 Q1 (US pre-period)", pd.concat([pre, test]), 0.130, -0.159))
    if nu is not None:
        results.append(("Extension A Q1 (non-US)", pos_rows(nu["pos"], nu["markets"]), 0.417, 0.161))
    for s, S, pub in [("US", us, {"taker": (-0.178, -0.090), "maker": (0.066, None)}),
                      ("Non-US", nu, {"taker": (0.498, 0.180), "maker": (0.377, None)})]:
        if S is None:
            continue
        for role, hid in [("taker", "H2.4a"), ("maker", "H2.4b")]:
            results.append((f"WP2 {hid} {role} skill ({s})", role_rows(S["fills"], S["markets"], role), *pub[role]))

    rng = np.random.default_rng(SEED)
    L = ["# Influence diagnostics for skill persistence (POST HOC DIAGNOSTIC)", "",
         "**Post hoc diagnostic, not pre-registered.** It does not change any verdict. For each skill-persistence",
         "result, every event is dropped in turn (all of its markets, in both the estimation and test sets) and the",
         "result is re-estimated with the original script's rules; then events are resampled with replacement",
         f"({B:,} draws, seed {SEED}) for percentile 95% confidence intervals.", "",
         "**Classification (post hoc):** STABLE = every leave-one-event-out rho keeps the full estimate's sign AND the",
         "bootstrap 95% CI for rho excludes 0. DOMINATED BY ONE EVENT = dropping a single event flips the sign of rho",
         "or moves it by more than half. MIXED = neither.", ""]
    summ, tops = [], []
    for name, rows, pub_r, pub_g in results:
        m = Persistence(rows)
        rho, gap = m.run()
        loo = []
        for k, e in enumerate(m.events):
            ew = np.ones(len(m.events))
            ew[k] = 0
            r, g = m.run(ew)
            loo.append({"event": e, "rho": r, "gap": g})
        loo = pd.DataFrame(loo).dropna(subset=["rho"])
        loo["d_rho"] = loo["rho"] - rho
        boot = []
        for _ in range(B):
            cnt = np.bincount(rng.integers(0, len(m.events), len(m.events)), minlength=len(m.events)).astype(float)
            boot.append(m.run(cnt))
        boot = pd.DataFrame(boot, columns=["rho", "gap"]).dropna()
        ci = boot["rho"].quantile([0.025, 0.975]).to_numpy()
        gci = boot["gap"].quantile([0.025, 0.975]).to_numpy()
        same = float((np.sign(loo["rho"]) == np.sign(rho)).mean())
        flips = (np.sign(loo["rho"]) != np.sign(rho)).any() or (loo["d_rho"].abs() > 0.5 * abs(rho)).any()
        cls = ("STABLE" if same == 1 and (ci[0] > 0 or ci[1] < 0) else
               "DOMINATED BY ONE EVENT" if flips else "MIXED")
        top = loo.reindex(loo["d_rho"].abs().sort_values(ascending=False).index).head(3)
        summ.append({"result": name, "events": len(m.events), "rho": rho, "published rho": pub_r,
                     "LOO rho min": loo["rho"].min(), "LOO rho median": loo["rho"].median(), "LOO rho max": loo["rho"].max(),
                     "LOO rho same sign": same, "bootstrap 95% CI rho": f"[{ci[0]:+.3f}, {ci[1]:+.3f}]",
                     "gap": gap, "LOO gap min": loo["gap"].min(), "LOO gap median": loo["gap"].median(),
                     "LOO gap max": loo["gap"].max(), "LOO gap same sign": float((np.sign(loo["gap"]) == np.sign(gap)).mean()),
                     "bootstrap 95% CI gap": f"[{gci[0]:+.3f}, {gci[1]:+.3f}]", "classification": cls})
        tops += [{"result": name, "rank": i + 1, "event dropped": r["event"], "rho without": r["rho"],
                  "change in rho": r["d_rho"], "gap without": r["gap"]} for i, (_, r) in enumerate(top.iterrows())]
        de, ne, dt, nt = m.degenerate()
        summ[-1].update({"degenerate est wallets": f"{de}/{ne}", "degenerate test wallets": f"{dt}/{nt}"})
        print(f"{name}: rho {rho:.3f} (published {pub_r}), gap {gap:+.3f}; {cls}")
    summ, tops = pd.DataFrame(summ), pd.DataFrame(tops)
    summ.to_csv(O / "table_24a_influence_summary.csv", index=False)
    tops.to_csv(O / "table_24b_influence_top_events.csv", index=False)
    rho_cols = ["events", "rho", "published rho", "LOO rho min", "LOO rho median", "LOO rho max", "LOO rho same sign",
                "bootstrap 95% CI rho", "classification"]
    gap_cols = ["gap", "LOO gap min", "LOO gap median", "LOO gap max", "LOO gap same sign", "bootstrap 95% CI gap"]
    L += ["## Rank correlation of skill (rho)", "", md_table(summ.set_index("result")[rho_cols], "{:,.3f}"), "",
          "Published rho is the value in the original output (rounded); the rebuilt rho should match it.", "",
          "## High - Low test-period ROI gap", "", md_table(summ.set_index("result")[gap_cols], "{:,.3f}"), "",
          "## Numerical fragility in skill_t", "",
          "skill_t = mean ROI / (SD / sqrt(n)). A wallet whose per-market ROI is the same up to rounding (for example",
          "it lost every share in every market) has an SD of ~1e-16, so its skill_t is ~1e15 and its rank among such",
          "wallets is floating-point noise. These wallets sit at the extremes of every ranking. Counts (|skill_t| > 1e6):", "",
          md_table(summ.set_index("result")[["degenerate est wallets", "degenerate test wallets"]]), "",
          "## The three most influential events per result", "", md_table(tops.set_index("result"), "{:,.3f}"), "",
          "## Plain reading", ""]
    for _, r in summ.iterrows():
        t = tops[tops["result"] == r["result"]].iloc[0]
        L.append(f"- **{r['result']}: {r['classification']}.** rho {r['rho']:+.3f}, leave-one-event-out "
                 f"{r['LOO rho min']:+.3f} to {r['LOO rho max']:+.3f}, bootstrap CI {r['bootstrap 95% CI rho']}; most "
                 f"influential event *{t['event dropped']}* (rho without it {t['rho without']:+.3f}).")
    (O / "diagnostics_influence.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
