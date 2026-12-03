"""Step 28 - POST HOC DIAGNOSTIC: is skill persistence more than persistent betting style?

Not pre-registered; changes no earlier output. WP6's common-shock permutation showed that
skill_t rank persistence can arise with no information at all: skill_t (mean ROI / SE)
depends on a wallet's betting style (longshot bettors' returns are skewed), and style persists.
This applies the same test to the earlier persistence results:
  Extension A Q1 (non-US), WP2 H2.4a / H2.4b (non-US taker / maker skill), Design 1 Q1 (US).
Estimation-period skill and every wallet's test-period bets (cash and shares per market)
are held fixed; test-period outcomes are redrawn from each market's price 24 hours before
resolution (the market-implied probability), so a wallet's test returns contain style but
no information. rho is recomputed 1,000 times. Two dependence assumptions for the legs of one
event: independent legs, and one shared uniform per event (legs move together).
Observed rho is computed the same way (two-pass SD on the same rows) and checked against
the published value.
Output: output/diagnostics_permutation.md, output/table_27_permutation.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import load_config
from s09_descriptives import md_table
from s18_wp2_makers import role_table, wallet_skill
from wp_common import attach, load_samples
from markout_inference import finite_permutation_pvalue

SIMS = 1000
SEED = 20261113


def holdings(rows, keys):
    """Cash, shares of token 0 / 1, and gross USDC per group (executions or fills)."""
    buy = rows["side"].eq("BUY")
    h = rows.assign(cash=np.where(buy, -rows["usdc"], rows["usdc"]),
                    cap=np.where(buy, rows["usdc"], 0.0), vol=rows["usdc"],
                    s0=np.where(rows["outcome_index"] == 0, np.where(buy, 1, -1) * rows["size"], 0.0),
                    s1=np.where(rows["outcome_index"] == 1, np.where(buy, 1, -1) * rows["size"], 0.0))
    return h.groupby(keys, as_index=False)[["cash", "cap", "vol", "s0", "s1"]].sum()


class Perm:
    def __init__(self, test_rows, est_skill, denom, min_test=3):
        r = test_rows.reset_index(drop=True)
        self.w_code, self.wallets = pd.factorize(r["wallet"])
        self.m_code, self.markets = pd.factorize(r["condition_id"])
        self.cash, self.s0, self.s1 = r["cash"].to_numpy(), r["s0"].to_numpy(), r["s1"].to_numpy()
        self.den = r[denom].to_numpy()
        self.est = est_skill.reindex(self.wallets).to_numpy()
        self.min_test = min_test

    def rho(self, y_mkt):
        y = y_mkt[self.m_code]
        roi = (self.cash + self.s0 * y + self.s1 * (1 - y)) / self.den
        nw = len(self.wallets)
        n = np.bincount(self.w_code, minlength=nw).astype(float)
        m = np.bincount(self.w_code, weights=roi, minlength=nw) / np.where(n > 0, n, 1)
        dev = np.bincount(self.w_code, weights=(roi - m[self.w_code]) ** 2, minlength=nw)
        with np.errstate(invalid="ignore", divide="ignore"):
            t = m / (np.sqrt(dev / (n - 1)) / np.sqrt(n))
        ok = (n >= self.min_test) & np.isfinite(t) & (dev > 0) & np.isfinite(self.est)
        return pd.Series(self.est[ok]).rank().corr(pd.Series(t[ok]).rank())


def pre_price(mk, prices, hours=24):
    d = mk[["condition_id", "resolution_ts"]].assign(t=lambda x: x["resolution_ts"] - hours * 3600)
    p = prices.sort_values("t")
    out = {}
    for cid, t in zip(d["condition_id"], d["t"]):
        g = p[(p["condition_id"] == cid) & (p["t"] <= t)]
        out[cid] = g["p"].iloc[-1] if len(g) else np.nan
    return pd.Series(out)


def run(name, perm, mk_test, published, rng):
    p_pre = pre_price(mk_test, mk_test.attrs["prices"]).reindex(perm.markets).to_numpy()
    y_obs = mk_test.set_index("condition_id")["outcome0"].reindex(perm.markets).to_numpy(float)
    ev = mk_test.set_index("condition_id")["event"].reindex(perm.markets)
    e_code, _ = pd.factorize(ev)
    p_use = np.where(np.isfinite(p_pre), p_pre, 0.5)
    obs = perm.rho(y_obs)
    ind = np.array([perm.rho((rng.random(len(p_use)) < p_use).astype(float)) for _ in range(SIMS)])
    shared = np.array([perm.rho((rng.random(e_code.max() + 1)[e_code] < p_use).astype(float)) for _ in range(SIMS)])
    row = {"result": name, "published rho": published, "observed rho": obs, "test wallets": int(np.isfinite(perm.est).sum())}
    for lab, s in [("independent legs", ind), ("shared draw per event", shared)]:
        row[f"null mean ({lab})"] = s.mean()
        row[f"null 95% ({lab})"] = f"[{np.quantile(s, .025):+.3f}, {np.quantile(s, .975):+.3f}]"
        row[f"p ({lab})"] = finite_permutation_pvalue(s, obs, "greater")
        row[f"rho above null ({lab})"] = obs - s.mean()
    print(f"{name}: observed {obs:.3f} (published {published}); null mean {ind.mean():.3f} / {shared.mean():.3f}; "
          f"p {row['p (independent legs)']:.3f} / {row['p (shared draw per event)']:.3f}")
    return row


def main():
    cfg = load_config()
    P, O = cfg["paths"], cfg["paths"]["output"]
    data = load_samples(cfg, need=("fills", "ex", "pos", "prices"))
    rng = np.random.default_rng(SEED)
    rows = []
    for s, pub_q, pub_t, pub_m in [("Non-US", 0.417, 0.498, 0.377), ("US", 0.093, None, None)]:
        if s not in data:
            continue
        S = data[s]
        mk = S["markets"].copy()
        test_mk = mk[mk["set"] == "test"].copy()
        test_mk.attrs["prices"] = S["prices"]
        test_ids = set(test_mk["condition_id"])
        # Q1: positions-based skill_t (complete positions, capital > 0), as s10 / s17
        pos = S["pos"].merge(mk[["condition_id", "set"]], on="condition_id")
        pc = pos[(pos["incomplete"] == 0) & (pos["capital"] > 0)]
        e = pc[pc["set"] == "estimation"].assign(roi=lambda x: x["pnl"] / x["capital"])
        eg = e.groupby("wallet")["roi"].agg(["size", "mean", "std"])
        eg = eg[eg["size"] >= cfg["measures"]["min_markets_for_skill"]]
        est = (eg["mean"] / (eg["std"].where(eg["std"] > 0) / np.sqrt(eg["size"]))).dropna()
        ex = S["ex"][S["ex"]["condition_id"].isin(test_ids)]
        h = holdings(ex, ["wallet", "condition_id"]).merge(
            pc[["wallet", "condition_id"]], on=["wallet", "condition_id"])  # same rows as skill_table
        h = h[h["cap"] > 0]
        label = "Extension A Q1 (non-US)" if s == "Non-US" else "Design 1 Q1 (US)"
        rows.append(run(label, Perm(h, est, "cap"), test_mk, pub_q, rng))
        if s != "Non-US":
            continue
        # WP2 H2.4a / b: role skill, ROI = PnL / USDC traded in the role
        g = role_table(S["fills"], mk)
        f = attach(S["fills"].copy(), mk, cols=("event", "res_date", "resolution_ts", "set"))
        f = f[(f["timestamp"] <= f["resolution_ts"]) & f["condition_id"].isin(test_ids)]
        for role, hid, pub in [("taker", "H2.4a", pub_t), ("maker", "H2.4b", pub_m)]:
            est_r = wallet_skill(g[(g["role"] == role) & (g["set"] == "estimation")], "roi", 5)["skill_t"].dropna()
            hr = holdings(f[f["role"] == role], ["wallet", "condition_id"])
            hr = hr[hr["vol"] > 0]
            rows.append(run(f"WP2 {hid} {role} skill (non-US)", Perm(hr, est_r, "vol"), test_mk, pub, rng))
    t = pd.DataFrame(rows).set_index("result")
    t.to_csv(O / "table_27_permutation.csv")
    main_cols = ["published rho", "observed rho", "null mean (independent legs)", "null 95% (independent legs)",
                 "p (independent legs)", "null mean (shared draw per event)", "null 95% (shared draw per event)",
                 "p (shared draw per event)"]
    L = ["# Is skill persistence more than betting style? (POST HOC DIAGNOSTIC)", "",
         "**Post hoc diagnostic, not pre-registered; no earlier result or verdict changes.**", "",
         "WP6's common-shock permutation found that skill_t rank persistence arises even when outcomes carry no",
         "information: skill_t = mean ROI / SE depends on betting style (a longshot bettor's returns are skewed), and",
         "wallets keep their style. This applies the same test to the earlier persistence results.", "",
         "**Method.** Estimation-period skill and every wallet's test-period bets (cash and shares per market) are held",
         "fixed. Test-period outcomes are redrawn from each market's price 24 hours before resolution, so test returns",
         f"keep each wallet's style but contain no information. rho is recomputed {SIMS:,} times under two assumptions",
         "for the legs of one event: independent, or one shared uniform draw (legs move together). "
         "p = (1 + count(rho_sim >= rho_observed)) / (B + 1). "
         "Observed rho uses the same rows and a two-pass SD; it should match the",
         "published value up to the numerical-noise wallets flagged in `diagnostics_influence.md`.", "",
         md_table(t[main_cols], "{:,.3f}"), "",
         "## Reading", ""]
    for name, r in t.iterrows():
        beyond = r["p (independent legs)"] < 0.05 and r["p (shared draw per event)"] < 0.05
        L.append(f"- **{name}:** observed rho {r['observed rho']:+.3f} vs a style-only null of "
                 f"{r['null mean (independent legs)']:+.3f} / {r['null mean (shared draw per event)']:+.3f} "
                 f"(p = {r['p (independent legs)']:.3f} / {r['p (shared draw per event)']:.3f}). "
                 + ("**Persistence exceeds what style alone produces.**" if beyond else
                    "**Not distinguishable from persistent betting style.**"))
    (O / "diagnostics_permutation.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
