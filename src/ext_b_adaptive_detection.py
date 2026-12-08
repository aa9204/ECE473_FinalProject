"""Extension B: prospective economic vs directional vs adaptive detection (preregistered).

See docs/PREREG_ADDENDUM_3_REPORT_EXTENSIONS.md §0 and §2. Requires caches from ext_evidence.py.
Outputs to output/report_extensions/b/. Per-wallet flags and thresholds are cached for C and A.

Usage: python src/ext_b_adaptive_detection.py [Non-US US]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ext_detection import (  # noqa: E402
    DAY, POLICIES, calibrate_threshold, dir_evidence, econ_evidence, first_flags, max_scores, rmst,
    score_paths, window_paths,
)
from s34_phase1e_estimator_robustness import original_roi_tstat  # noqa: E402

CACHE = ROOT / "output" / "report_extensions" / "cache"
OUT = ROOT / "output" / "report_extensions" / "b"
SEED = 20261208
N_BOOT = 1000
WINDOW = 60.0
RATES = (0.10, 0.05, 0.20)
PRIMARY_RATE = 0.10
LAT_MIN_DAYS = 7.0
NI_MARGIN = 0.05
NI_SENS = (0.025, 0.10)
MIN_REF_POS = 20
MIN_POST_POS = 30
CLIP = (-1.0, 5.0)

COHORTS = {
    "Non-US": {"val": ("2026-01-01", "2026-02-28"), "test": ("2026-03-01", "2026-07-29"), "calendar": "2026-08-01"},
    "US": {"val": ("2026-03-01", "2026-05-15"), "test": ("2026-05-16", "2026-07-18"), "calendar": "2026-07-20"},
}


def _ts(s: str, end: bool = False) -> float:
    t = pd.Timestamp(s, tz="UTC")
    return (t + pd.Timedelta(days=1)).timestamp() - 1 if end else t.timestamp()


def load(sample: str) -> dict:
    econ = pd.read_csv(CACHE / f"{sample}_econ.csv.gz", dtype={"wallet": str, "condition_id": str})
    priced = pd.read_csv(CACHE / f"{sample}_priced.csv.gz", dtype={"wallet": str, "condition_id": str})
    execs = pd.read_csv(CACHE / f"{sample}_execs.csv.gz", dtype={"wallet": str, "condition_id": str})
    execs["timestamp"] = pd.to_numeric(execs["timestamp"], errors="coerce").astype(float)
    return {"econ_raw": econ, "priced": priced, "execs": execs}


def cohort_table(execs: pd.DataFrame, sample: str) -> pd.DataFrame:
    first = execs.groupby("wallet")["timestamp"].min().rename("first_ts")
    e = execs[["wallet", "condition_id", "timestamp"]].join(first, on="wallet")
    in_win = e[e["timestamp"] <= e["first_ts"] + WINDOW * DAY]
    n_mkts = in_win.groupby("wallet")["condition_id"].nunique()
    c = first.to_frame()
    c["n_markets_window"] = n_mkts.reindex(c.index).fillna(0).astype(int)
    c["active"] = c["n_markets_window"] >= 3
    cfg = COHORTS[sample]
    c["cohort"] = None
    for k in ("val", "test"):
        lo, hi = _ts(cfg[k][0]), _ts(cfg[k][1], end=True)
        c.loc[(c["first_ts"] >= lo) & (c["first_ts"] <= hi), "cohort"] = k
    buy = execs[execs["side"].eq("BUY")].groupby("wallet")["usdc"].sum()
    c["total_buy"] = buy.reindex(c.index).fillna(0.0)
    return c


def reference_labels(c: pd.DataFrame, econ: pd.DataFrame, dirn: pd.DataFrame, wallets: pd.Index) -> pd.DataFrame:
    """Post-window reference labels (econ-ref: future ROI-t; dir-ref: future D-t), top decile."""
    start = c.loc[wallets, "first_ts"]
    e = econ[econ["wallet"].isin(wallets)].copy()
    e = e[e["entry_ts"] > e["wallet"].map(start) + WINDOW * DAY]
    er = e.groupby("wallet").agg(n=("value", "size"), t=("value", lambda v: original_roi_tstat(v)))
    d = dirn[dirn["wallet"].isin(wallets)].copy()
    d = d[d["exec_ts"] > d["wallet"].map(start) + WINDOW * DAY]
    dm = d.groupby(["wallet", "condition_id"])["value"].mean().reset_index()
    dr = dm.groupby("wallet").agg(n=("value", "size"), t=("value", lambda v: original_roi_tstat(v)))
    lab = pd.DataFrame(index=wallets)
    for name, r in (("econ_ref", er), ("dir_ref", dr)):
        elig = r[(r["n"] >= 3) & np.isfinite(r["t"])]
        lab[f"{name}_eligible"] = lab.index.isin(elig.index)
        if len(elig):
            cut = elig["t"].quantile(0.9)
            pos = elig.index[elig["t"] >= cut]
        else:
            pos = []
        lab[name] = lab.index.isin(pos)
    return lab


# ----------------------------------------------------------------------------------------------
# Bootstrap helpers
# ----------------------------------------------------------------------------------------------

def event_sums(df: pd.DataFrame, val: str, events: pd.Index, weight: pd.Series | None = None) -> tuple[np.ndarray, np.ndarray]:
    idx = events.get_indexer(df["event_slug"].astype(str))
    w = np.ones(len(df)) if weight is None else weight.to_numpy(float)
    s = np.bincount(idx, weights=w * df[val].to_numpy(float), minlength=len(events))
    n = np.bincount(idx, weights=w, minlength=len(events))
    return s, n


def ci(a: np.ndarray) -> tuple[float, float, float]:
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return np.nan, np.nan, np.nan
    return float(np.quantile(a, 0.025)), float(np.quantile(a, 0.975)), float(a.mean())


def run(sample: str) -> None:
    rng = np.random.default_rng(SEED)
    data = load(sample)
    econ = econ_evidence(data["econ_raw"])
    pos_full = data["econ_raw"].copy()
    pos_full["wallet"] = pos_full["wallet"].str.lower()
    pos_full["entry_ts"] = pd.to_numeric(pos_full["entry_ts"], errors="coerce")
    pos_full["roi_clip"] = pos_full["gross_roi"].clip(*CLIP)
    priced = data["priced"]
    dirn = dir_evidence(priced)
    dirn["event_slug"] = priced.loc[priced["A_24h"].notna(), "event_slug"].astype(str).values
    execs = data["execs"]
    c = cohort_table(execs, sample)

    coh = c[c["cohort"].notna()]
    wallets = coh.index
    paths = score_paths(econ[econ["wallet"].isin(wallets)], dirn[dirn["wallet"].isin(wallets)])
    id_to_source = pd.Series(wallets, index=wallets)
    wp = window_paths(paths, id_to_source, c["first_ts"], WINDOW)
    wp["cohort"] = wp["source"].map(c["cohort"])
    wp["active"] = wp["source"].map(c["active"])

    val_act = coh[(coh["cohort"] == "val") & coh["active"]].index
    test_act = coh[(coh["cohort"] == "test") & coh["active"]].index
    test_all = coh[coh["cohort"] == "test"].index
    OUT.mkdir(parents=True, exist_ok=True)

    # ---------------- thresholds (validation active cohort) ----------------
    thr_rows, taus = [], {}
    wp_val = wp[wp["source"].isin(val_act)]
    for pol in POLICIES:
        mx = max_scores(wp_val, pol)
        elig_share = float(mx.notna().sum() / len(val_act))
        for r in RATES:
            tau, ach = calibrate_threshold(mx, len(val_act), r)
            taus[(pol, r)] = tau
            thr_rows.append({"sample": sample, "policy": pol, "target_rate": r, "tau": tau, "val_achieved_rate": ach,
                             "val_ever_eligible_share": elig_share, "n_val_active": len(val_act),
                             "rate_unmatched": ach < r - 1.0 / len(val_act) - 1e-12})
    thr = pd.DataFrame(thr_rows)

    # ---------------- reference labels ----------------
    labels = reference_labels(c, econ, dirn, test_act)
    attr = {"sample": sample, "n_test_active": len(test_act),
            "econ_ref_eligible": int(labels["econ_ref_eligible"].sum()), "econ_ref_pos": int(labels["econ_ref"].sum()),
            "dir_ref_eligible": int(labels["dir_ref_eligible"].sum()), "dir_ref_pos": int(labels["dir_ref"].sum())}

    # ---------------- flags on test ----------------
    flags = {}
    for pol in POLICIES:
        for r in RATES:
            for popname, pop in (("active", test_act), ("all", test_all)):
                f = first_flags(wp[wp["source"].isin(pop)], pol, taus[(pol, r)])
                flags[(pol, r, popname)] = f.set_index("source")

    # Persist primary-rate flags + thresholds for Extensions C and A
    fl_rows = []
    for pol in POLICIES:
        f = flags[(pol, PRIMARY_RATE, "active")]
        fl_rows.append(f.reset_index().assign(policy=pol))
    pd.concat(fl_rows).to_csv(CACHE / f"{sample}_b_flags_active_test.csv.gz", index=False)
    (CACHE / f"{sample}_b_thresholds.json").write_text(json.dumps({f"{p}|{r}": t for (p, r), t in taus.items()}, indent=1))
    c.to_csv(CACHE / f"{sample}_b_cohorts.csv.gz")
    labels.to_csv(CACHE / f"{sample}_b_labels_test.csv.gz")

    # ---------------- metrics ----------------
    events = pd.Index(sorted(set(pos_full["event_slug"].astype(str)) | set(dirn["event_slug"])))
    boot_counts = rng.multinomial(len(events), np.full(len(events), 1 / len(events)), size=N_BOOT).astype(float)
    metrics, curve_rows = [], []
    post_store = {}

    def add(pol, r, popname, metric, est, lo=np.nan, hi=np.nan, bmean=np.nan, n=np.nan, note=""):
        metrics.append({"sample": sample, "policy": pol, "target_rate": r, "population": popname, "metric": metric,
                        "estimate": est, "ci_low": lo, "ci_high": hi, "boot_mean": bmean, "n": n, "note": note})

    for pol in POLICIES:
        for r in RATES:
            for popname, pop in (("active", test_act), ("all", test_all)):
                f = flags[(pol, r, popname)]
                fd = f["flag_days"].astype(float).reindex(pop)
                add(pol, r, popname, "realized_flag_rate", float(fd.notna().mean()), n=len(pop))
                for h in (7, 14, 30, 60):
                    add(pol, r, popname, f"coverage_by_day_{h}", float((fd <= h).mean()), n=len(pop))
                add(pol, r, popname, "rmst_days_all", rmst(fd, WINDOW), n=len(pop))
                if popname != "active":
                    continue
                # EXPLORATORY (added after prereg; mechanism only): when does each policy's score first exist?
                sc = wp[wp["source"].isin(pop)].copy()
                from ext_detection import policy_score as _ps
                sc = sc[np.isfinite(_ps(sc, pol))]
                fe = sc.groupby("source")["elapsed_days"].min().reindex(pop)
                add(pol, r, popname, "EXPLORATORY_ever_eligible_share", float(fe.notna().mean()), n=len(pop))
                add(pol, r, popname, "EXPLORATORY_median_days_to_first_eligibility",
                    float(fe.dropna().median()) if fe.notna().any() else np.nan, n=int(fe.notna().sum()),
                    note="conditional on ever eligible")
                for h in (7, 14, 30):
                    add(pol, r, popname, f"EXPLORATORY_eligible_by_day_{h}", float((fe <= h).mean()), n=len(pop))
                add(pol, r, popname, "conditional_median_days_to_flag", float(fd.dropna().median()) if fd.notna().any() else np.nan,
                    n=int(fd.notna().sum()), note="supplementary; conditional on being flagged")
                for lab in ("econ_ref", "dir_ref"):
                    posw = labels.index[labels[lab]]
                    eligw = labels.index[labels[f"{lab}_eligible"]]
                    add(pol, r, popname, f"rmst_days_{lab}_pos", rmst(fd.reindex(posw), WINDOW), n=len(posw))
                    add(pol, r, popname, f"recall_{lab}", float(fd.reindex(posw).notna().mean()) if len(posw) else np.nan, n=len(posw))
                    flagged_elig = fd.reindex(eligw).dropna().index
                    add(pol, r, popname, f"precision_{lab}_among_label_eligible_flagged",
                        float(labels.loc[flagged_elig, lab].mean()) if len(flagged_elig) else np.nan, n=len(flagged_elig),
                        note="base rate = 0.10 by construction")
                    if r == PRIMARY_RATE:
                        for day in range(0, 61):
                            curve_rows.append({"sample": sample, "policy": pol, "group": f"{lab}_pos", "day": day,
                                               "coverage": float((fd.reindex(posw) <= day).mean()) if len(posw) else np.nan})
                if r == PRIMARY_RATE:
                    for day in range(0, 61):
                        curve_rows.append({"sample": sample, "policy": pol, "group": "active_all", "day": day,
                                           "coverage": float((fd <= day).mean())})
                # remaining BUY capital after flag (unfragmented)
                b = execs[execs["wallet"].isin(f.index) & execs["side"].eq("BUY")][["wallet", "timestamp", "usdc"]]
                b = b[b["timestamp"] > b["wallet"].map(f["flag_t"])]
                rem = (b.groupby("wallet")["usdc"].sum() / c["total_buy"]).reindex(pop).fillna(0.0)
                add(pol, r, popname, "remaining_buy_capital_share_mean_all", float(rem.mean()), n=len(pop))
                add(pol, r, popname, "remaining_buy_capital_share_mean_flagged",
                    float(rem.reindex(f.index).mean()) if len(f) else np.nan, n=len(f))
                # post-flag positions / markouts
                pp = pos_full[pos_full["wallet"].isin(f.index)].copy()
                pp = pp[pp["entry_ts"] > pp["wallet"].map(f["flag_t"])]
                dd = dirn[dirn["wallet"].isin(f.index)].copy()
                dd = dd[dd["exec_ts"] > dd["wallet"].map(f["flag_t"])]
                post_store[(pol, r)] = (pp, dd)
                s_roi, n_roi = event_sums(pp, "roi_clip", events)
                s_pnl, _ = event_sums(pp, "gross_pnl", events)
                s_cap, _ = event_sums(pp, "gross_capital", events)
                s_mk, n_mk = event_sums(dd, "value", events)
                bm = boot_counts @ s_roi / np.where(boot_counts @ n_roi > 0, boot_counts @ n_roi, np.nan)
                add(pol, r, popname, "postflag_mean_clipped_roi", float(pp["roi_clip"].mean()) if len(pp) else np.nan,
                    *ci(bm), n=len(pp), note=f"wallets={pp['wallet'].nunique()}, events={pp['event_slug'].nunique()}")
                bp = boot_counts @ s_pnl / np.where(boot_counts @ s_cap > 0, boot_counts @ s_cap, np.nan)
                add(pol, r, popname, "postflag_pooled_roi",
                    float(pp["gross_pnl"].sum() / pp["gross_capital"].sum()) if len(pp) else np.nan, *ci(bp), n=len(pp))
                bk = boot_counts @ s_mk / np.where(boot_counts @ n_mk > 0, boot_counts @ n_mk, np.nan)
                add(pol, r, popname, "postflag_mean_A24h_markout", float(dd["value"].mean()) if len(dd) else np.nan,
                    *ci(bk), n=len(dd), note=f"wallets={dd['wallet'].nunique()}")
                # matched control: unflagged active wallets' positions after the same elapsed day
                ctrl_w = pop.difference(f.index)
                cp = pos_full[pos_full["wallet"].isin(ctrl_w)].copy()
                cp["elapsed"] = (cp["entry_ts"] - cp["wallet"].map(c["first_ts"])) / DAY
                fdays = np.sort(f["flag_days"].to_numpy(float))
                cp["w"] = np.searchsorted(fdays, cp["elapsed"].to_numpy(float), side="left") / max(1, len(fdays))
                cp = cp[cp["w"] > 0]
                s_c, n_c = event_sums(cp, "roi_clip", events, cp["w"])
                ctrl_est = float((cp["w"] * cp["roi_clip"]).sum() / cp["w"].sum()) if len(cp) else np.nan
                bc = boot_counts @ s_c / np.where(boot_counts @ n_c > 0, boot_counts @ n_c, np.nan)
                add(pol, r, popname, "matched_control_mean_clipped_roi", ctrl_est, *ci(bc), n=len(cp))
                ex_est = (float(pp["roi_clip"].mean()) if len(pp) else np.nan) - ctrl_est
                add(pol, r, popname, "postflag_minus_matched_control_clipped_roi", ex_est, *ci(bm - bc), n=len(pp))
                # common-calendar comparison
                C = _ts(COHORTS[sample]["calendar"])
                fw = f.index[f["flag_t"] < C]
                cc = pos_full[pos_full["wallet"].isin(fw) & (pos_full["entry_ts"] >= C)]
                s_cc, n_cc = event_sums(cc, "roi_clip", events)
                bcc = boot_counts @ s_cc / np.where(boot_counts @ n_cc > 0, boot_counts @ n_cc, np.nan)
                add(pol, r, popname, "common_calendar_mean_clipped_roi", float(cc["roi_clip"].mean()) if len(cc) else np.nan,
                    *ci(bcc), n=len(cc), note=f"positions entered >= {COHORTS[sample]['calendar']} by wallets flagged before it")

    met = pd.DataFrame(metrics)

    # ---------------- primary endpoints & paired comparisons ----------------
    prim = []
    econ_pos = labels.index[labels["econ_ref"]]
    for r in RATES:
        for comp in ("adaptive", "dir", "combined"):
            fd_e = flags[("econ", r, "active")]["flag_days"].astype(float).reindex(econ_pos).fillna(WINDOW).clip(upper=WINDOW).to_numpy(float)
            fd_c = flags[(comp, r, "active")]["flag_days"].astype(float).reindex(econ_pos).fillna(WINDOW).clip(upper=WINDOW).to_numpy(float)
            d_rmst = float(fd_e.mean() - fd_c.mean()) if len(econ_pos) else np.nan
            if len(econ_pos):
                bi = rng.integers(0, len(econ_pos), size=(N_BOOT, len(econ_pos)))
                bd = (fd_e[bi] - fd_c[bi]).mean(axis=1)
                lo_l, hi_l, bm_l = ci(bd)
            else:
                lo_l = hi_l = bm_l = np.nan
            lat = "met" if (d_rmst >= LAT_MIN_DAYS and lo_l > 0) else ("failed" if hi_l < LAT_MIN_DAYS else "inconclusive")
            pp_e, _ = post_store[("econ", r)]
            pp_c, _ = post_store[(comp, r)]
            se, ne = event_sums(pp_e, "roi_clip", events)
            sc_, nc_ = event_sums(pp_c, "roi_clip", events)
            be = boot_counts @ se / np.where(boot_counts @ ne > 0, boot_counts @ ne, np.nan)
            bcm = boot_counts @ sc_ / np.where(boot_counts @ nc_ > 0, boot_counts @ nc_, np.nan)
            d_roi = (float(pp_c["roi_clip"].mean()) - float(pp_e["roi_clip"].mean())) if len(pp_c) and len(pp_e) else np.nan
            lo_r, hi_r, bm_r = ci(bcm - be)
            ni = {}
            for m in (NI_MARGIN, *NI_SENS):
                ni[m] = "noninferior" if lo_r > -m else ("inferior" if hi_r < -m else "not_established")
            under = len(econ_pos) < MIN_REF_POS or len(pp_c) < MIN_POST_POS or len(pp_e) < MIN_POST_POS
            if under:
                verdict = "inconclusive (underpowered)"
            elif lat == "met" and ni[NI_MARGIN] == "noninferior":
                verdict = "supported"
            elif lat == "failed" or ni[NI_MARGIN] == "inferior":
                verdict = "rejected"
            else:
                verdict = "inconclusive"
            prim.append({"sample": sample, "target_rate": r, "comparison": f"{comp}_vs_econ",
                         "n_econ_ref_pos": len(econ_pos), "rmst_econ": float(fd_e.mean()) if len(econ_pos) else np.nan,
                         "rmst_comp": float(fd_c.mean()) if len(econ_pos) else np.nan, "delta_rmst_days": d_rmst,
                         "delta_rmst_ci_low": lo_l, "delta_rmst_ci_high": hi_l, "delta_rmst_boot_mean": bm_l,
                         "endpoint1_latency": lat, "n_postflag_pos_econ": len(pp_e), "n_postflag_pos_comp": len(pp_c),
                         "postflag_roi_econ": float(pp_e["roi_clip"].mean()) if len(pp_e) else np.nan,
                         "postflag_roi_comp": float(pp_c["roi_clip"].mean()) if len(pp_c) else np.nan,
                         "delta_roi": d_roi, "delta_roi_ci_low": lo_r, "delta_roi_ci_high": hi_r, "delta_roi_boot_mean": bm_r,
                         "endpoint2_ni_5pp": ni[NI_MARGIN], "ni_2_5pp": ni[0.025], "ni_10pp": ni[0.10],
                         "verdict": verdict,
                         "role": "PRIMARY" if (comp == "adaptive" and r == PRIMARY_RATE) else "secondary"})
    prim = pd.DataFrame(prim)

    # ---------------- exploratory timing (B6) ----------------
    tw = coh[coh["active"]].index
    pos_t = pos_full[pos_full["wallet"].isin(tw)].copy()
    mk = dirn[dirn["wallet"].isin(tw)].groupby(["wallet", "condition_id"])["value"].mean().rename("mean_A24h")
    pos_t = pos_t.join(mk, on=["wallet", "condition_id"]).dropna(subset=["mean_A24h", "roi_clip"])
    res = pd.to_numeric(pos_t["condition_id"].map(priced.drop_duplicates("condition_id").set_index("condition_id")["resolution_ts"]), errors="coerce")
    pos_t["days_to_res"] = (res - pos_t["entry_ts"]) / DAY
    pos_t["entry_price_bucket"] = pd.cut(pos_t["entry_price"], [-np.inf, 0.2, 0.5, 0.8, np.inf], labels=["<0.2", "0.2-0.5", "0.5-0.8", ">=0.8"])
    pos_t["ttr_bucket"] = pd.cut(pos_t["days_to_res"], [-np.inf, 1, 7, 30, np.inf], labels=["<1d", "1-7d", "7-30d", ">=30d"])
    trows = []
    for fam in ("entry_price_bucket", "ttr_bucket"):
        for b, g in pos_t.groupby(fam, observed=True):
            posm = g["mean_A24h"] > 0
            r_s = g[["mean_A24h", "roi_clip"]].corr(method="spearman").iloc[0, 1] if len(g) > 10 else np.nan
            trows.append({"sample": sample, "family": fam, "bucket": str(b), "n_positions": len(g),
                          "n_events": g["event_slug"].nunique(), "spearman_markout_vs_clipped_roi": r_s,
                          "share_neg_roi_all": float((g["roi_clip"] < 0).mean()),
                          "share_neg_roi_pos_markout": float((g.loc[posm, "roi_clip"] < 0).mean()) if posm.any() else np.nan,
                          "share_neg_roi_nonpos_markout": float((g.loc[~posm, "roi_clip"] < 0).mean()) if (~posm).any() else np.nan,
                          "mean_clipped_roi_pos_markout": float(g.loc[posm, "roi_clip"].mean()) if posm.any() else np.nan})
    timing = pd.DataFrame(trows)

    pop_rows = [{"sample": sample, "cohort": k, "population": p, "n": int(((coh["cohort"] == k) & (coh["active"] if p == "active" else True)).sum())}
                for k in ("val", "test") for p in ("active", "all")]
    for name, df in (("thresholds", thr), ("metrics", met), ("primary_endpoints", prim), ("coverage_curves", pd.DataFrame(curve_rows)),
                     ("timing_exploratory", timing), ("populations", pd.DataFrame(pop_rows)), ("reference_attrition", pd.DataFrame([attr]))):
        df.to_csv(OUT / f"table_b_{name}_{sample.replace('-', '').lower()}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 40):
        print(thr.to_string(index=False))
        print(pd.DataFrame([attr]).to_string(index=False))
        print(prim.to_string(index=False))


if __name__ == "__main__":
    for s in (sys.argv[1:] or ["Non-US", "US"]):
        run(s)
