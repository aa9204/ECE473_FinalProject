"""Extension A (lean): controlled behavioral wallet-linkage benchmark (preregistered, Non-US).

Synthetic concealment: resolution-aware rotation (k=3) of active cohort wallets' full histories.
Train sources = validation cohort; test sources = test cohort (source-disjoint, chronological).

Candidates: for each predecessor identity i (fragments of sources + unrotated active cohort
wallets as background predecessors), every identity j in the sample universe (fragments or
unfragmented background wallets) whose first execution falls in (last entry of i, +7 days].
Positive = j is the next fragment of i's source. Same-source non-consecutive fragments are
excluded. Point-in-time profiles: i from executions up to (i's last entry + 7d); j from its first
7 days; both available at the decision time (j's first execution + 7d).

Pairwise features only (no identifiers / single-identity levels): event Jaccard, IDF-weighted event
overlap (IDF from validation-period activity), |Δ median log USDC|, |Δ median BUY price|, hour-of-day
cosine, |Δ taker share|, log handoff gap (hours).
Methods: none, simple similarity (mean oriented percentile rank), L2 logistic (IRLS), oracle.
Leakage diagnostic: activity-only logistic using only j's own activity.
Downstream: econ (ROI-t) detector with the Extension B validation threshold (10%) on merged
identities; positives = test sources flagged within the window on unfragmented histories.
Outputs: output/report_extensions/a/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ext_detection import DAY, econ_evidence, first_flags, fragment_map, score_paths, window_paths  # noqa: E402
from ext_c_extended_game import market_availability  # noqa: E402

CACHE = ROOT / "output" / "report_extensions" / "cache"
OUT = ROOT / "output" / "report_extensions" / "a"
SAMPLE = "Non-US"
SEED = 20261208
WINDOW = 60.0
GAP = 7 * DAY
FLR_TARGET = 0.001
RECOVERY_MIN = 0.25
N_BOOT = 1000
FEATS = ["jaccard", "idf_overlap", "neg_d_logsize", "neg_d_price", "hour_cos", "neg_d_taker", "neg_log_gap"]
ACT_FEATS = ["j_log_exec", "j_log_mkts", "j_log_usdc"]


def profiles(ex: pd.DataFrame, cutoff: pd.Series, idf: pd.Series) -> pd.DataFrame:
    """Per-identity behavioral profile from executions with timestamp <= cutoff[identity]."""
    e = ex[ex["timestamp"] <= ex["identity"].map(cutoff)].copy()
    e["hour"] = ((e["timestamp"] % DAY) // 3600).astype(int)
    e["logu"] = np.log1p(e["usdc"].clip(lower=0))
    g = e.groupby("identity")
    prof = pd.DataFrame({
        "med_logsize": g["logu"].median(),
        "med_buy_price": e[e["side"].eq("BUY")].groupby("identity")["p0"].median(),
        "taker_share": g["role"].apply(lambda r: float((r == "taker").mean())),
        "n_exec": g.size(), "n_mkts": g["condition_id"].nunique(), "usdc": g["usdc"].sum(),
    })
    hh = e.groupby(["identity", "hour"]).size().unstack(fill_value=0).reindex(columns=range(24), fill_value=0)
    hh = hh.div(np.sqrt((hh ** 2).sum(axis=1)), axis=0)
    events = e[["identity", "event_slug"]].drop_duplicates()
    events["idf"] = events["event_slug"].map(idf).fillna(idf.max() if len(idf) else 1.0)
    return prof, hh, events


def pair_features(pairs: pd.DataFrame, pi, pj) -> pd.DataFrame:
    prof_i, hh_i, ev_i = pi
    prof_j, hh_j, ev_j = pj
    p = pairs.copy()
    a = prof_i.reindex(p["i"]).reset_index(drop=True)
    b = prof_j.reindex(p["j"]).reset_index(drop=True)
    p["neg_d_logsize"] = -(a["med_logsize"] - b["med_logsize"]).abs().to_numpy()
    p["neg_d_price"] = -(a["med_buy_price"] - b["med_buy_price"]).abs().to_numpy()
    p["neg_d_taker"] = -(a["taker_share"] - b["taker_share"]).abs().to_numpy()
    p["hour_cos"] = np.einsum("ij,ij->i", hh_i.reindex(p["i"]).fillna(0).to_numpy(), hh_j.reindex(p["j"]).fillna(0).to_numpy())
    p["neg_log_gap"] = -np.log1p((p["j_first"] - p["i_last"]) / 3600.0)
    p["j_log_exec"] = np.log1p(b["n_exec"].to_numpy(float))
    p["j_log_mkts"] = np.log1p(b["n_mkts"].to_numpy(float))
    p["j_log_usdc"] = np.log1p(b["usdc"].to_numpy(float))
    # event overlap via merge
    p["pid"] = np.arange(len(p))
    jx = p[["pid", "i", "j"]].merge(ev_j.rename(columns={"identity": "j"}), on="j")
    jx = jx.merge(ev_i.rename(columns={"identity": "i"})[["i", "event_slug"]].assign(hit=1), on=["i", "event_slug"], how="left")
    jx["hit"] = jx["hit"].fillna(0)
    inter = jx.groupby("pid")["hit"].sum()
    widf = (jx["hit"] * jx["idf"]).groupby(jx["pid"]).sum()
    tot_idf_j = jx.groupby("pid")["idf"].sum()
    n_i = ev_i.groupby("identity").size()
    n_j = ev_j.groupby("identity").size()
    union = p["i"].map(n_i).fillna(0).to_numpy() + p["j"].map(n_j).fillna(0).to_numpy() - inter.reindex(p["pid"]).fillna(0).to_numpy()
    p["jaccard"] = np.where(union > 0, inter.reindex(p["pid"]).fillna(0).to_numpy() / np.maximum(union, 1), 0.0)
    p["idf_overlap"] = (widf.reindex(p["pid"]).fillna(0) / tot_idf_j.reindex(p["pid"]).replace(0, np.nan)).fillna(0).to_numpy()
    return p.drop(columns="pid")


def fit_logistic(X: np.ndarray, y: np.ndarray, lam: float = 1.0, iters: int = 50) -> np.ndarray:
    Xb = np.column_stack([np.ones(len(X)), X])
    beta = np.zeros(Xb.shape[1])
    R = lam * np.eye(Xb.shape[1])
    R[0, 0] = 0
    for _ in range(iters):
        z = np.clip(Xb @ beta, -30, 30)
        pr = 1 / (1 + np.exp(-z))
        W = pr * (1 - pr)
        H = Xb.T @ (Xb * W[:, None]) + R
        g = Xb.T @ (y - pr) - R @ beta
        step = np.linalg.solve(H, g)
        beta += step
        if np.abs(step).max() < 1e-8:
            break
    return beta


def predict(beta, X):
    return np.column_stack([np.ones(len(X)), X]) @ beta


def average_precision(score: np.ndarray, y: np.ndarray) -> float:
    o = np.argsort(-score, kind="mergesort")
    ys = y[o]
    tp = np.cumsum(ys)
    prec = tp / np.arange(1, len(ys) + 1)
    return float((prec * ys).sum() / max(1, ys.sum()))


def merge_chains(pairs: pd.DataFrame, score_col: str, tau: float) -> dict:
    """Greedy one-predecessor / one-successor chaining above tau. Returns identity -> chain root."""
    c = pairs[pairs[score_col] >= tau].sort_values(score_col, ascending=False)
    succ, pred = {}, {}
    for i, j in zip(c["i"], c["j"]):
        if i in succ or j in pred or i == j:
            continue
        succ[i] = j
        pred[j] = i
    root = {}
    for start in set(succ) | set(pred):
        r = start
        seen = {r}
        while r in pred and pred[r] not in seen:
            r = pred[r]
            seen.add(r)
        root[start] = r
    return root


def run() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    cohorts = pd.read_csv(CACHE / f"{SAMPLE}_b_cohorts.csv.gz", index_col=0)
    taus = json.loads((CACHE / f"{SAMPLE}_b_thresholds.json").read_text())
    tau_e = taus["econ|0.1"]
    flags_b = pd.read_csv(CACHE / f"{SAMPLE}_b_flags_active_test.csv.gz")
    ex = pd.read_csv(CACHE / f"{SAMPLE}_execs.csv.gz", dtype={"wallet": str, "condition_id": str})
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce").astype(float)
    mk = pd.read_csv(ROOT / "data" / "interim" / "markets_nonus.csv", dtype={"condition_id": str})
    ex["event_slug"] = ex["condition_id"].map(mk.set_index("condition_id")["event_slug"].fillna(mk.set_index("condition_id").index.to_series()))
    econ = econ_evidence(pd.read_csv(CACHE / f"{SAMPLE}_econ.csv.gz", dtype={"wallet": str, "condition_id": str}))

    act = cohorts[cohorts["active"] & cohorts["cohort"].notna()]
    entries = ex[ex["wallet"].isin(act.index)].groupby(["wallet", "condition_id"], as_index=False)["timestamp"].min().rename(columns={"timestamp": "entry_ts"})
    entries["outcome_available_ts"] = entries["condition_id"].map(market_availability(SAMPLE))
    fm = fragment_map(entries, "resolved")
    nid = fm.groupby("wallet")["identity"].nunique()
    sources = nid.index[nid >= 2]
    split = act.loc[sources, "cohort"].map({"val": "train", "test": "test"})
    fm = fm[fm["wallet"].isin(sources)]
    key = fm.set_index(["wallet", "condition_id"])["identity"]

    # identity-level executions: sources -> fragments; everyone else -> own wallet id
    exi = ex.join(key, on=["wallet", "condition_id"])
    exi["identity"] = exi["identity"].fillna(exi["wallet"])
    exi = exi[~(exi["wallet"].isin(sources) & exi["identity"].eq(exi["wallet"]))]  # source wallets themselves do not exist
    id_source = exi.drop_duplicates("identity").set_index("identity")["wallet"]
    first = exi.groupby("identity")["timestamp"].min()
    ent = exi.groupby(["identity", "condition_id"])["timestamp"].min().groupby("identity").max()  # last market entry
    # IDF from validation-period activity only
    val_lo = pd.Timestamp("2026-01-01", tz="UTC").timestamp()
    val_hi = pd.Timestamp("2026-03-01", tz="UTC").timestamp()
    vv = ex[(ex["timestamp"] >= val_lo) & (ex["timestamp"] < val_hi)]
    idf = np.log(vv["wallet"].nunique() / vv.groupby("event_slug")["wallet"].nunique())

    # predecessors: source fragments + unrotated active cohort wallets (background predecessors)
    frag_ids = fm["identity"].unique()
    bg_pred = act.index.difference(sources)
    preds = pd.Index(frag_ids).append(pd.Index(bg_pred))
    P = pd.DataFrame({"i": preds, "i_last": ent.reindex(preds).to_numpy()}).dropna()
    starts = first.sort_values()
    s_ids, s_t = starts.index.to_numpy(), starts.to_numpy()
    rows_i, rows_j = [], []
    for i, last in zip(P["i"], P["i_last"]):
        lo = np.searchsorted(s_t, last, side="right")
        hi = np.searchsorted(s_t, last + GAP, side="right")
        if hi > lo:
            rows_i.append(np.full(hi - lo, i, dtype=object))
            rows_j.append(s_ids[lo:hi])
    pairs = pd.DataFrame({"i": np.concatenate(rows_i), "j": np.concatenate(rows_j)})
    pairs = pairs[pairs["i"] != pairs["j"]]
    pairs["i_last"] = pairs["i"].map(ent)
    pairs["j_first"] = pairs["j"].map(first)
    pairs["src_i"] = pairs["i"].map(id_source)
    pairs["src_j"] = pairs["j"].map(id_source)
    frag_idx = pairs["i"].str.extract(r"#resolved(\d+)$")[0].astype(float)
    frag_jdx = pairs["j"].str.extract(r"#resolved(\d+)$")[0].astype(float)
    same = pairs["src_i"].eq(pairs["src_j"]) & pairs["i"].str.contains("#resolved")
    pairs["y"] = (same & (frag_jdx == frag_idx + 1)).astype(int)
    pairs = pairs[~(same & (pairs["y"] == 0))].copy()  # drop same-source non-consecutive
    pairs["split"] = pairs["src_i"].map(split).fillna("background")
    # background predecessors: assign split by their cohort
    bgm = pairs["split"].eq("background")
    pairs.loc[bgm, "split"] = pairs.loc[bgm, "i"].map(act["cohort"]).map({"val": "train", "test": "test"})

    # blocking loss: true consecutive pairs outside the candidate window
    true_pairs = fm.assign(idx=fm["identity"].str.extract(r"#resolved(\d+)$")[0].astype(int)).drop_duplicates("identity")
    tp = true_pairs.merge(true_pairs, on="wallet", suffixes=("_i", "_j"))
    tp = tp[tp["idx_j"] == tp["idx_i"] + 1]
    tp["gap"] = tp["identity_j"].map(first) - tp["identity_i"].map(ent)
    blocking = {"true_consecutive_pairs": len(tp), "within_7d_candidate_window": int(((tp["gap"] > 0) & (tp["gap"] <= GAP)).sum())}

    # profiles (point-in-time) and features
    cut_i = (ent + GAP)
    cut_j = (first + GAP)
    pi = profiles(exi[exi["identity"].isin(pairs["i"].unique())], cut_i, idf)
    pj = profiles(exi[exi["identity"].isin(pairs["j"].unique())], cut_j, idf)
    pairs = pair_features(pairs.reset_index(drop=True), pi, pj)
    for f in FEATS + ACT_FEATS:
        pairs[f] = pairs[f].astype(float)
    tr = pairs[pairs["split"] == "train"]
    te = pairs[pairs["split"] == "test"]

    # simple similarity: mean of oriented percentile ranks, ranks referenced to the training pool
    def simple_score(df):
        cols = []
        for f in FEATS:
            ref = np.sort(tr[f].fillna(tr[f].median()).to_numpy())
            cols.append(np.searchsorted(ref, df[f].fillna(tr[f].median()).to_numpy(), side="right") / len(ref))
        return np.mean(cols, axis=0)

    mu = tr[FEATS].mean()
    sd = tr[FEATS].std().replace(0, 1)
    Xtr = ((tr[FEATS].fillna(mu) - mu) / sd).to_numpy()
    beta = fit_logistic(Xtr, tr["y"].to_numpy(float))
    amu, asd = tr[ACT_FEATS].mean(), tr[ACT_FEATS].std().replace(0, 1)
    beta_act = fit_logistic(((tr[ACT_FEATS] - amu) / asd).to_numpy(), tr["y"].to_numpy(float))
    for df in (tr, te):
        df.loc[:, "s_simple"] = simple_score(df)
        df.loc[:, "s_logit"] = predict(beta, ((df[FEATS].fillna(mu) - mu) / sd).to_numpy())
        df.loc[:, "s_activity_only"] = predict(beta_act, ((df[ACT_FEATS] - amu) / asd).to_numpy())

    pair_rows, pr_rows = [], []
    for m in ("s_simple", "s_logit", "s_activity_only"):
        neg_tr = tr.loc[tr["y"] == 0, m].to_numpy()
        tau = float(np.quantile(neg_tr, 1 - FLR_TARGET))
        for nm, df in (("train", tr), ("test", te)):
            y = df["y"].to_numpy()
            s = df[m].to_numpy()
            link = s >= tau
            tpn = int((link & (y == 1)).sum())
            fpn = int((link & (y == 0)).sum())
            pair_rows.append({"method": m, "split": nm, "tau": tau, "n_candidates": len(df), "n_pos": int(y.sum()),
                              "prevalence": float(y.mean()), "pr_auc": average_precision(s, y),
                              "linked_true": tpn, "linked_false": fpn, "realized_flr": fpn / max(1, int((y == 0).sum())),
                              "pair_recall": tpn / max(1, int(y.sum())), "pair_precision": tpn / max(1, tpn + fpn)})
            if nm == "test":
                o = np.argsort(-s)
                ys = y[o]
                tpc = np.cumsum(ys)
                k = np.unique(np.linspace(1, len(ys), 200).astype(int))
                for kk in k:
                    pr_rows.append({"method": m, "k": int(kk), "precision": tpc[kk - 1] / kk, "recall": tpc[kk - 1] / max(1, ys.sum())})
    pair_tab = pd.DataFrame(pair_rows)

    # ---------------- downstream detection (test sources) ----------------
    test_sources = split.index[split == "test"]
    pos_sources = pd.Index(flags_b.loc[flags_b["policy"].eq("econ"), "source"]).intersection(test_sources)
    start = cohorts["first_ts"]

    def recall_under(id_map: pd.Series, label: str) -> tuple[pd.Series, dict]:
        """id_map: identity -> merged id for identities touched; others keep their id."""
        id_map = dict(id_map.items()) if hasattr(id_map, "items") else {}
        rel_ids = pd.Index(fm.loc[fm["wallet"].isin(test_sources), "identity"].unique())
        involved = set(rel_ids) | set(id_map)
        e = econ.copy()
        e = e.join(key, on=["wallet", "condition_id"])
        e["identity"] = e["identity"].fillna(e["wallet"])
        e = e[e["identity"].isin(involved)]
        e["mid"] = e["identity"].map(lambda x: id_map.get(x, x))
        paths = score_paths(e.drop(columns="wallet").rename(columns={"mid": "wallet"}), pd.DataFrame(columns=["wallet", "avail_ts", "value", "condition_id"]))
        paths_by_id = {k: g for k, g in paths.groupby("id")}
        test_set, pos_set = set(test_sources), set(pos_sources)
        members = e.groupby("mid")["identity"].unique()
        det, det_clean, spurious, false_link_flags = {}, {}, 0, 0
        for mid, mem in members.items():
            srcs = sorted({id_source.get(x) for x in mem if id_source.get(x) in test_set})
            sub = paths_by_id.get(mid)
            if sub is None or sub.empty or not srcs:
                continue
            owners = {id_source.get(x, x) for x in mem}
            for s in srcs:
                el = (sub["t"] - start[s]) / DAY
                ok = sub[(el >= 0) & (el <= WINDOW) & (sub["econ_score"] >= tau_e)]
                if len(ok):
                    det[s] = True
                    if len(owners) == 1:
                        det_clean[s] = True
                    if len(owners) > 1:
                        false_link_flags += 1
                        if s not in pos_set:
                            spurious += 1
        rec = pd.Series({s: bool(det.get(s, False)) for s in pos_sources})
        return rec, {"flagged_sources_via_false_link_chains": false_link_flags, "spurious_flags_nonpositive_sources": spurious,
                     "test_sources_flagged_total": int(sum(det.values())),
                     "recall_without_false_owner_chain": float(np.mean([bool(det_clean.get(s, False)) for s in pos_sources])) if len(pos_sources) else np.nan}

    oracle_map = {r.identity: f"{r.wallet}#oracle" for r in fm[fm["wallet"].isin(test_sources)].itertuples()}
    results, recs = [], {}
    recs["fragmented"], info_f = recall_under({}, "fragmented")
    recs["oracle"], info_o = recall_under(oracle_map, "oracle")
    results.append({"method": "fragmented_no_linkage", "recall": recs["fragmented"].mean(), **info_f})
    results.append({"method": "oracle_linkage", "recall": recs["oracle"].mean(), **info_o})
    false_merge_rows = []
    for m in ("s_simple", "s_logit"):
        tau = pair_tab.query("method == @m and split == 'test'")["tau"].iloc[0]
        root = merge_chains(te, m, tau)
        rec, info = recall_under(root, m)
        recs[m] = rec
        chains = pd.Series(root)
        own = chains.index.map(lambda x: id_source.get(x, x))
        cm = pd.DataFrame({"root": chains.values, "owner": own})
        n_owner = cm.groupby("root")["owner"].nunique()
        false_merge_rows.append({"method": m, "n_links": int(len(chains) - chains.nunique()) if len(chains) else 0,
                                 "chains": int(chains.nunique()), "chains_with_multiple_owners": int((n_owner > 1).sum()),
                                 "test_sources": len(test_sources),
                                 "false_merges_per_test_source": float(((n_owner > 1).sum()) / max(1, len(test_sources)))})
        results.append({"method": m, "recall": rec.mean(), **info})
    res = pd.DataFrame(results)
    Rf, Ro = recs["fragmented"].to_numpy(float), recs["oracle"].to_numpy(float)
    rec_rows = []
    for m in ("s_simple", "s_logit"):
        Re = recs[m].to_numpy(float)
        den = Ro.mean() - Rf.mean()
        point = (Re.mean() - Rf.mean()) / den if den > 0 else np.nan
        bi = rng.integers(0, len(Re), size=(N_BOOT, len(Re))) if len(Re) else np.zeros((0, 0), int)
        bden = Ro[bi].mean(1) - Rf[bi].mean(1) if len(Re) else np.array([])
        bnum = Re[bi].mean(1) - Rf[bi].mean(1) if len(Re) else np.array([])
        brec = np.where(bden > 0, bnum / np.where(bden > 0, bden, 1), np.nan)
        lo, hi = (float(np.nanquantile(brec, .025)), float(np.nanquantile(brec, .975))) if np.isfinite(brec).any() else (np.nan, np.nan)
        flr = pair_tab.query("method == @m and split == 'test'")["realized_flr"].iloc[0]
        if not np.isfinite(point):
            verdict = "undefined (oracle does not improve recall)"
        elif flr <= FLR_TARGET and point >= RECOVERY_MIN and lo > 0:
            verdict = "supported"
        elif hi < RECOVERY_MIN:
            verdict = "rejected"
        else:
            verdict = "inconclusive"
        rec_rows.append({"method": m, "n_positive_sources": len(Re), "R_fragmented": Rf.mean(), "R_oracle": Ro.mean(),
                         "R_estimated": Re.mean(), "recovery": point, "recovery_ci_low": lo, "recovery_ci_high": hi,
                         "realized_test_flr": flr, "verdict": verdict, "role": "PRIMARY" if m == "s_logit" else "secondary"})
    recdf = pd.DataFrame(rec_rows)
    info = {"n_sources_train": int((split == "train").sum()), "n_sources_test": int((split == "test").sum()),
            "n_background_predecessors": len(bg_pred), **blocking, "logit_coefficients": dict(zip(["intercept"] + FEATS, map(float, beta)))}
    # A2 Track 2 hook: persist the benchmark objects (real wallet ids -> gitignored private folder)
    import pickle
    priv = ROOT / "data" / "a2_private"
    priv.mkdir(parents=True, exist_ok=True)
    with open(priv / "a_benchmark.pkl", "wb") as fh:
        pickle.dump({"te": te[["i", "j", "y", "s_logit", "s_simple", "src_i", "src_j"]], "tau_logit": float(pair_tab.query("method == 's_logit' and split == 'test'")["tau"].iloc[0]),
                     "fm": fm, "econ": econ, "key": key, "id_source": id_source, "test_sources": test_sources,
                     "pos_sources": pos_sources, "start": start, "tau_e": tau_e,
                     "published": {"fragmented": recs["fragmented"].mean(), "oracle": recs["oracle"].mean(),
                                   "s_logit": recs["s_logit"].mean(), "s_simple": recs["s_simple"].mean()}}, fh)
    pair_tab.to_csv(OUT / "table_a_pairwise_linkage.csv", index=False)
    pd.DataFrame(pr_rows).to_csv(OUT / "table_a_pr_curves_test.csv", index=False)
    res.to_csv(OUT / "table_a_downstream_recall.csv", index=False)
    recdf.to_csv(OUT / "table_a_recovery.csv", index=False)
    pd.DataFrame(false_merge_rows).to_csv(OUT / "table_a_false_merges.csv", index=False)
    (OUT / "a_design_info.json").write_text(json.dumps(info, indent=1))
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(json.dumps(info, indent=1))
        print(pair_tab.to_string(index=False))
        print(res.to_string(index=False))
        print(recdf.to_string(index=False))
        print(pd.DataFrame(false_merge_rows).to_string(index=False))


if __name__ == "__main__":
    run()
