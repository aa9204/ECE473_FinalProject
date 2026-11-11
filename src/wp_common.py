"""Shared helpers for the final-project work packages WP2-WP5 (s18-s21).

Specs are fixed in PREREGISTRATION.md (and Addendum 1). This module only
loads the two samples and implements the common inference:
  * mean_stat / reg_stat: estimates with SEs clustered by event (primary) and
    by election / release date (reported), via s14.fe_wls
  * verdict(): s10 / s14 rule (primary one-sided p < 0.05 AND the predicted
    sign in >= 3 of 4 robustness specs; OPPOSITE if mirrored)
  * loo_event(): leave-one-event-out range of a primary statistic
  * mde(): 2.487 x SE;  compare(): US vs non-US z-test (independent samples)
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from s10_skill_and_informativeness import p_one_sided
from s14_design2 import fe_wls

K_MDE = 1.6448536 + 0.8416212
SAMPLES = ["US", "Non-US"]


def load_samples(cfg, need=("fills", "ex", "pos", "prices")):
    """{'US': {...}, 'Non-US': {...}} with markets (event, res_date, econ, set) and requested tables."""
    P = cfg["paths"]
    out = {}
    spec = {
        "US": (P["interim"] / "markets.csv", P["processed"], P["raw"] / "prices.csv", cfg["measures"]["skill_split_quantile"]),
        "Non-US": (P["interim"] / "markets_nonus.csv", P["processed"] / "nonus", P["raw"] / "prices_nonus.csv", 0.40),
    }
    for name, (mpath, proc, ppath, q) in spec.items():
        if not mpath.exists() or not (proc / "fills.csv.gz").exists():
            continue
        mk = pd.read_csv(mpath, dtype={"token_0": str, "token_1": str})
        topic = mk["topic"] if "topic" in mk else pd.Series("all", index=mk.index)
        mk["econ"] = topic.isin(["economics", "nonus_central_banks"]).astype(float)
        mk["event"] = mk["event_slug"].fillna(mk["condition_id"]) if "event_slug" in mk else mk["condition_id"]
        mk["res_date"] = pd.to_datetime(mk["end_ts"], unit="s", utc=True).dt.strftime("%Y-%m-%d")
        mk["outcome0"] = (mk["winning_index"] == 0).astype(int)
        mk["set"] = np.where(mk["resolution_ts"] <= mk["resolution_ts"].quantile(q), "estimation", "test")
        d = {"markets": mk, "split_q": q, "proc": proc}
        if "fills" in need:
            f = pd.read_csv(proc / "fills.csv.gz", dtype={"token_id": str})
            d["fills"] = f[f["self_trade"] == 0].copy()
        if "ex" in need:
            d["ex"] = pd.read_csv(proc / "executions.csv.gz", dtype={"token_id": str})
        if "pos" in need:
            d["pos"] = pd.read_csv(proc / "positions.csv.gz")
        if "prices" in need:
            d["prices"] = pd.read_csv(ppath)
        out[name] = d
    return out


def attach(df, mk, cols=("event", "res_date", "econ", "outcome0", "resolution_ts", "start_ts", "set")):
    cols = [c for c in cols if c not in df.columns or c in ("event", "res_date")]
    return df.drop(columns=[c for c in cols if c in df.columns]).merge(mk[["condition_id"] + cols], on="condition_id")


def asof(df, ref, tcol, out, exact=True):
    """Last reference price at or before df[tcol] (strictly before if exact=False), per market."""
    q = df[["condition_id", tcol]].copy()
    q["_row"] = np.arange(len(q))
    q["_t"] = q[tcol].astype("int64")
    q = q.sort_values("_t")
    r = ref[["condition_id", "t", "p"]].rename(columns={"t": "_t"}).assign(_t=lambda x: x["_t"].astype("int64")).sort_values("_t")
    m = pd.merge_asof(q, r, on="_t", by="condition_id", direction="backward", allow_exact_matches=exact).sort_values("_row")
    df[out] = m["p"].to_numpy()
    return df


# --------------------------------------------------------------------------
# Inference
# --------------------------------------------------------------------------
def reg_stat(d, y, xs, coef, w=None, fe=False):
    """Coefficient with event- and date-clustered SEs (const if xs == [])."""
    d = d.dropna(subset=[y] + xs)
    if len(d) < 10:
        return None
    try:
        r = fe_wls(d, y, xs, w, fe, clusters=("event", "res_date"))
    except ValueError:  # no regressor left with (within-market) variation
        return None
    if not r or "event" not in r or coef not in r["event"].index:
        return None
    e, t = r["event"].loc[coef], r["res_date"].loc[coef] if "res_date" in r else None
    return {"coef": e["coef"], "se": e["se"], "t": e["t"], "t (date cl.)": t["t"] if t is not None else np.nan,
            "se (date cl.)": t["se"] if t is not None else np.nan,
            "obs": r["event"].attrs["n"], "events": r["event"].attrs["G"],
            "dates": r["res_date"].attrs["G"] if "res_date" in r else np.nan, "markets": d["condition_id"].nunique()}


def mean_stat(d, y, w=None):
    return reg_stat(d, y, [], "const", w, fe=False)


def finish(rows, sign):
    """Add one-sided p (predicted direction) to spec rows and return a table."""
    t = pd.DataFrame(rows)
    t["p (predicted dir.)"] = [p_one_sided(sign * v) if pd.notna(v) else np.nan for v in t["t"]]
    t["p (date cl.)"] = [p_one_sided(sign * v) if pd.notna(v) else np.nan for v in t["t (date cl.)"]]
    return t


def verdict(tab, sign):
    pr = tab[tab["role"] == "primary"].iloc[0]
    rob = tab[tab["role"] == "robustness"]
    same = int((np.sign(rob["coef"]) == sign).sum())
    opp = int((np.sign(rob["coef"]) == -sign).sum())
    if pr["p (predicted dir.)"] < 0.05 and same >= 3:
        v = "SUPPORTED"
    elif pd.notna(pr["t"]) and p_one_sided(-sign * pr["t"]) < 0.05 and opp >= 3:
        v = "OPPOSITE"
    else:
        v = "NOT SUPPORTED"
    vd = ("SUPPORTED" if pr["p (date cl.)"] < 0.05 and same >= 3 else
          "OPPOSITE" if pd.notna(pr["t (date cl.)"]) and p_one_sided(-sign * pr["t (date cl.)"]) < 0.05 and opp >= 3
          else "NOT SUPPORTED")
    return {"verdict": v, "verdict_date": vd, "coef": pr["coef"], "se": pr["se"], "t": pr["t"],
            "t_date": pr["t (date cl.)"], "p": pr["p (predicted dir.)"], "n_rob": same, "mde": K_MDE * pr["se"]}


def loo_event(d, fn):
    """Range of fn(d without one event) over events; fn returns a number."""
    vals = []
    for e in d["event"].unique():
        v = fn(d[d["event"] != e])
        if v is not None and pd.notna(v):
            vals.append((e, v))
    if not vals:
        return {"min": np.nan, "max": np.nan, "same sign": np.nan, "event": "", "value": np.nan}
    full = fn(d)
    o = pd.DataFrame(vals, columns=["event", "v"])
    top = o.loc[(o["v"] - full).abs().idxmax()]
    return {"min": o["v"].min(), "max": o["v"].max(), "same sign": float((np.sign(o["v"]) == np.sign(full)).mean()),
            "event": top["event"], "value": top["v"]}


def compare(a, b):
    """US - non-US difference, z and two-sided p (independent samples)."""
    if a is None or b is None or pd.isna(a.get("se")) or pd.isna(b.get("se")):
        return {"difference": np.nan, "z": np.nan, "p (two-sided)": np.nan}
    diff = a["coef"] - b["coef"]
    z = diff / math.sqrt(a["se"] ** 2 + b["se"] ** 2)
    return {"difference": diff, "z": z, "p (two-sided)": 2 * p_one_sided(abs(z))}


def fmt_specs(tab):
    from s09_descriptives import md_table
    cols = [c for c in ["coef", "se", "t", "p (predicted dir.)", "t (date cl.)", "obs", "markets", "events", "dates"]
            if c in tab]
    d = tab.set_index("specification")[cols].copy()
    d["p (predicted dir.)"] = d["p (predicted dir.)"].map(lambda v: "" if pd.isna(v) else f"{v:.3g}")
    for c in ["obs", "markets", "events", "dates"]:
        if c in d:
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{int(v):,}")
    return md_table(d, "{:,.4f}")


def summary_row(sample, hyp, v, loo):
    return {"sample": sample, "hypothesis": hyp, "primary": v["coef"], "t (event)": v["t"], "t (date)": v["t_date"],
            "robust same sign": f"{v['n_rob']}/4", "MDE": v["mde"],
            "leave-one-event-out range": f"{loo['min']:+.4f} to {loo['max']:+.4f}",
            "verdict": f"{v['verdict']} / {v['verdict_date']}"}
