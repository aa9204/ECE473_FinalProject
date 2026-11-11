"""Step 20 - WP4: when does information reach prices around scheduled events?

Pre-registered in PREREGISTRATION.md (WP4; Addendum 1 for non-US). Event times
come from data/interim/event_times.csv (committed before this script ran).
p_t = 10-minute price history of outcome 0; p_open = first point; y = outcome0;
T = y - p_open (markets with |T| < 0.05 dropped); e = event time.
  S_after = (y - p_{e-}) / T, p_{e-} = last price strictly before e
  L = sgn(T) [(p_{e-} - p_{e-1h}) - (p_{e-1h} - p_{e-25h}) / 24]
  V = log((1 + taker USDC in [e, e+1h)) / (1 + mean hourly taker USDC in [e-25h, e-1h)))
H4.1 mean S_after - 0.5 > 0; H4.2 mean L > 0; H4.3 mean V > 0 (event-clustered).
  R1 first-close event time (multi-zone jurisdictions); R2 taker VWAP per 10 minutes
  instead of price history; R3 one observation per event (legs averaged); R4 |T| >= 0.2.
Simulated data have no event table; there (test only) e = resolution - 6h.

Output: output/wp4_events.md, table_22_wp4_*.csv, fig16_wp4_event_time.png
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import load_config
from s09_descriptives import MUTED, TERCILE, md_table
from wp_common import SAMPLES, asof, compare, finish, fmt_specs, load_samples, loo_event, mean_stat, summary_row, verdict

COLORS = {"US": TERCILE["high"], "Non-US": TERCILE["low"]}
H = 3600


def vwap_series(ex):
    """Taker VWAP per 10-minute bin (bin end time), the R2 price series."""
    tk = ex[ex["role"] == "taker"][["condition_id", "timestamp", "p0", "usdc"]].copy()
    tk["t"] = (tk["timestamp"] // 600 + 1) * 600
    tk["pu"] = tk["p0"] * tk["usdc"]
    g = tk.groupby(["condition_id", "t"])[["pu", "usdc"]].sum().reset_index()
    g["p"] = g["pu"] / g["usdc"]
    return g[["condition_id", "t", "p"]]


def event_stats(mk, prices, ex, etime_col):
    d = mk.dropna(subset=[etime_col]).copy()
    d["e"] = d[etime_col]
    d = d[(d["e"] > d["start_ts"]) & (d["e"] < d["resolution_ts"])].copy()
    first = prices.sort_values("t").groupby("condition_id")["p"].first()
    d["p_open"] = d["condition_id"].map(first)
    d["T"] = d["outcome0"] - d["p_open"]
    d["e_minus"], d["e1"], d["e25"] = d["e"], d["e"] - H, d["e"] - 25 * H
    d = asof(d, prices, "e_minus", "p_e", exact=False)
    d = asof(d, prices, "e1", "p_e1")
    d = asof(d, prices, "e25", "p_e25")
    d["S_after"] = (d["outcome0"] - d["p_e"]) / d["T"]
    d["H41"] = d["S_after"] - 0.5
    d["L"] = np.sign(d["T"]) * ((d["p_e"] - d["p_e1"]) - (d["p_e1"] - d["p_e25"]) / 24)
    tk = ex[ex["role"] == "taker"]
    post, pre = [], []
    for cid, e in zip(d["condition_id"], d["e"]):
        x = tk[tk["condition_id"] == cid]
        post.append(x.loc[(x["timestamp"] >= e) & (x["timestamp"] < e + H), "usdc"].sum())
        pre.append(x.loc[(x["timestamp"] >= e - 25 * H) & (x["timestamp"] < e - H), "usdc"].sum() / 24)
    d["V"] = np.log((1 + np.array(post)) / (1 + np.array(pre)))
    return d[d["T"].abs() >= 0.05]


def specs(base, r1, r2, stat):
    rows = []
    by_event = base.groupby(["event", "res_date"], as_index=False)[stat].mean().assign(condition_id=lambda x: x["event"])
    for name, role, d in [("PRIMARY: price history, last-close event time", "primary", base),
                          ("R1: first-close event time", "robustness", r1),
                          ("R2: taker VWAP per 10 minutes", "robustness", r2),
                          ("R3: one observation per event", "robustness", by_event),
                          ("R4: |T| >= 0.2", "robustness", base[base["T"].abs() >= 0.2])]:
        r = mean_stat(d, stat) or {"coef": np.nan, "se": np.nan, "t": np.nan, "t (date cl.)": np.nan}
        rows.append({"specification": name, "role": role, **r})
    return finish(rows, +1)


def profile(d, prices, ex, sample):
    """Hourly taker USDC (relative to the market's mean hourly volume in [e-48h, e+24h)) and mean |dp|."""
    tk = ex[ex["role"] == "taker"]
    out = []
    for cid, e in zip(d["condition_id"], d["e"]):
        x = tk[(tk["condition_id"] == cid) & (tk["timestamp"] >= e - 48 * H) & (tk["timestamp"] < e + 24 * H)]
        h = ((x["timestamp"] - e) // H).astype(int)
        vol = x.groupby(h)["usdc"].sum().reindex(range(-48, 24), fill_value=0)
        pr = prices[(prices["condition_id"] == cid) & (prices["t"] >= e - 48 * H) & (prices["t"] < e + 24 * H)].sort_values("t")
        dp = pr["p"].diff().abs()
        hp = ((pr["t"] - e) // H).astype(int)
        adp = dp.groupby(hp).sum().reindex(range(-48, 24), fill_value=0)
        m = vol.mean()
        out.append(pd.DataFrame({"hour": range(-48, 24), "vol_rel": vol.to_numpy() / m if m > 0 else np.nan,
                                 "abs_dp": adp.to_numpy()}))
    p = pd.concat(out).groupby("hour").mean().reset_index()
    return p.assign(sample=sample)


def main():
    cfg = load_config()
    P, O = cfg["paths"], cfg["paths"]["output"]
    data = load_samples(cfg, need=("ex", "prices"))
    path = P["interim"] / "event_times.csv"
    et = pd.read_csv(path) if path.exists() else None
    L = ["# WP4: when does information reach prices around scheduled events?", "",
         "Pre-registered in `PREREGISTRATION.md` (WP4) and Addendum 1; copied, not changed. Event times are in",
         "`data/interim/event_times.csv` (committed before this analysis ran), with a source for every row.", "",
         "## Pre-registered hypotheses and rule", "",
         "p_t = 10-minute price history of outcome 0, p_open = its first point, y = outcome0, T = y - p_open (markets",
         "with |T| < 0.05 dropped), e = event time (CPI 08:30 ET, FOMC 14:00 ET, last polls close, central-bank",
         "announcement). One observation per market; mean with SEs clustered by event (date-clustered t alongside).", "",
         "| id | hypothesis | statistic | predicted |", "|---|---|---|---|",
         "| H4.1 | most of the information arrives at the event | mean S_after - 0.5, S_after = (y - p_{e-}) / T | > 0 |",
         "| H4.2 | information leaks before the event | mean L = sgn(T)[(p_{e-} - p_{e-1h}) - (p_{e-1h} - p_{e-25h})/24] | > 0 |",
         "| H4.3 | trading jumps at the event | mean V = log((1 + USDC in [e, e+1h)) / (1 + mean hourly USDC in [e-25h, e-1h))) | > 0 |", "",
         "**Rule.** SUPPORTED: predicted sign with one-sided p < 0.05 in the primary spec AND the same sign in >= 3 of",
         "R1 first-close event time, R2 taker VWAP prices, R3 one observation per event, R4 |T| >= 0.2. OPPOSITE if",
         "mirrored. (For H4.3, R2 changes only the price series, which V does not use, so R2 repeats the primary.)", ""]
    if et is None:
        L += ["**Simulated test run:** no event table exists for `sim/`, so e = resolution - 6h for every market. Not a result.", ""]
    summ, comp, allt, prof = [], [], [], []
    prim = {s: {} for s in SAMPLES}
    for s in [x for x in SAMPLES if x in data]:
        S = data[s]
        mk = S["markets"].copy()
        if et is not None:
            e = et[(et["sample"] == s) & (et["include"] == 1)]
            to_ts = lambda c: pd.to_datetime(e[c].str.replace(" UTC", ""), utc=True).map(lambda x: x.timestamp())
            mk["e_last"] = mk["event"].map(dict(zip(e["event"], to_ts("event_utc"))))
            mk["e_first"] = mk["event"].map(dict(zip(e["event"], to_ts("first_utc"))))
        else:
            mk["e_last"] = mk["e_first"] = mk["resolution_ts"] - 6 * H
        base = event_stats(mk, S["prices"], S["ex"], "e_last")
        r1 = event_stats(mk, S["prices"], S["ex"], "e_first")
        r2 = event_stats(mk, vwap_series(S["ex"]), S["ex"], "e_last")
        n_ev = mk["e_last"].notna().groupby(mk["event"]).any().sum()
        L += [f"## {s}", "",
              f"{int(mk['e_last'].notna().sum())} of {len(mk)} markets ({n_ev} events) have an event time; {len(base)} remain "
              f"with the event inside the market's life and |T| >= 0.05 ({base['event'].nunique()} events, "
              f"{base['res_date'].nunique()} dates). Median S_after {base['S_after'].median():.2f}.", ""]
        for hid, stat, what in [("H4.1", "H41", "most of the information arrives at the event"),
                                ("H4.2", "L", "information leaks before the event"),
                                ("H4.3", "V", "trading jumps at the event")]:
            tab = specs(base, r1, r2, stat)
            v = verdict(tab, +1)
            loo = loo_event(base, lambda d: (mean_stat(d, stat) or {}).get("coef"))
            prim[s][hid] = v
            allt.append(tab.assign(sample=s, hypothesis=hid))
            summ.append(summary_row(s, f"{hid} {what}", v, loo))
            L += [f"### {hid}: {what}", "", fmt_specs(tab), "",
                  f"Leave one event out: {loo['min']:+.4f} to {loo['max']:+.4f} (same sign in {loo['same sign']:.0%}; most "
                  f"influential *{loo['event']}*). MDE {v['mde']:.4f}.", "",
                  f"Verdict ({s}): **{v['verdict']}** (date-clustered: {v['verdict_date']}).", ""]
        if len(base):
            prof.append(profile(base, S["prices"], S["ex"], s))
        base.to_csv(O / f"table_22a_wp4_markets_{s.replace('-', '').lower()}.csv", index=False)
    for hid in ["H4.1", "H4.2", "H4.3"]:
        comp.append({"hypothesis": hid, **compare(prim.get("US", {}).get(hid), prim.get("Non-US", {}).get(hid))})
    pd.concat(allt).to_csv(O / "table_22b_wp4_specs.csv", index=False)
    summ = pd.DataFrame(summ)
    summ.to_csv(O / "table_22c_wp4_summary.csv", index=False)
    L += ["## Summary: US and non-US side by side", "", md_table(summ.set_index("sample"), "{:,.4f}"), "",
          "## US vs non-US (secondary, Addendum 1)", "", md_table(pd.DataFrame(comp).set_index("hypothesis"), "{:,.4f}"), "",
          "Coverage caveat: the non-US sample has an event time for only 24 of 99 events (Addendum 1: only times read",
          "on a fetched page), dominated by the June 3 Korean local elections; US poll-closing hours come from a 2014",
          "compilation of state statutes (see `event_times.csv`).", ""]
    if prof:
        pf = pd.concat(prof)
        pf.to_csv(O / "table_22d_wp4_event_time_profile.csv", index=False)
        fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.6))
        for s, g in pf.groupby("sample"):
            axes[0].plot(g["hour"], g["vol_rel"], color=COLORS[s], linewidth=2, label=s)
            axes[1].plot(g["hour"], g["abs_dp"], color=COLORS[s], linewidth=2, label=s)
        for ax, ttl, yl in [(axes[0], "Taker volume", "Hourly USDC / market's mean hour"),
                            (axes[1], "Price movement", "Mean sum of |10-min price change| per hour")]:
            ax.axvline(0, color=MUTED, linewidth=1, linestyle="--")
            ax.set_xlabel("Hours relative to the event")
            ax.set_ylabel(yl)
            ax.set_title(ttl, fontsize=10)
        axes[0].legend(loc="upper left", fontsize=8)
        fig.suptitle("Trading and price movement in event time", fontweight="bold", fontsize=11)
        fig.savefig(O / "fig16_wp4_event_time.png")
        plt.close(fig)
    (O / "wp4_events.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
