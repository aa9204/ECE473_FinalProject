"""Extension A2 Track 1: real-wallet linkage evidence (preregistered: PREREG_ADDENDUM_A2_MULTIMODAL_LINKAGE.md).

  python src/ext_a2_track1.py prepare   # positives, matched comparisons, Track 1B pairs -> data/a2_private/
  python src/ext_a2_track1.py analyze   # features, endpoints -> aggregate tables in output/report_extensions/a2/

Pair-level data never leaves data/a2_private/ (gitignored).
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ext_a_linkage import FEATS, average_precision, fit_logistic, pair_features, predict, profiles  # noqa: E402
from ext_detection import DAY  # noqa: E402
import ext_a2_collect as COL  # noqa: E402

PRIV = ROOT / "data" / "a2_private"
OUT = ROOT / "output" / "report_extensions" / "a2"
CACHE = ROOT / "output" / "report_extensions" / "cache"
SEED = 20261208
N_COMP = 10            # comparisons per positive member (prereg: 10 (a,b') + 10 (b,a'))
FLAG_RATE = 0.001      # comparison-pair flag rate (NOT a false-link rate)
INFRA_DEG = 20         # funder degree threshold (sensitivity 5, 100)
N_BOOT = 1000
N_1B = 1000
INFRA = {  # Polymarket contracts (docs resources/contracts; s15; A2 audit)
    "0x4bfb41d5b3570defd03c39a9a4d8de6bd8b8982e", "0xc5d563a36ae78145c45a50134d48a1215220f80a",
    "0xe111180000d2663c0091e4f400237545b87b996b", "0xe2222d279d744050d28e00520010520000310f59",
    "0xb768891e3130f6df18214ac804d4db76c2c37730", "0xe3f18acc55091e2c48d883fc8c8413319d4ab7b0",
    "0x4d97dcd97ec945f40cf65f87097ace5ea0476045", "0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb",
    "0xd91e80cf2e7be2e162c6513ced06f1dd0da35296", "0xe3333700ca9d93003f00f0f71f8515005f6c00aa",
    "0xab45c5a4b0c941a2f231c04c3f49182e1a254052", "0xaacfeea03eb1561c4e67d661e40682bd20e3541b",
    "0x00000000000fb5c9adea0298d729a0cb3823cc07", "0x0000000000000000000000000000000000000000",
}
B_FEATS = list(FEATS)
F_FEATS = ["direct_transfer", "log_n_direct", "shared_funder", "inv_degree_funder_overlap", "neg_log_funding_gap", "fin_missing"]
O_FEATS = ["shared_account_id", "neg_log_created_gap", "off_missing"]


# ------------------------------------------------------------------ inputs
def universe() -> pd.DataFrame:
    c = pd.read_csv(CACHE / "Non-US_b_cohorts.csv.gz", index_col=0)
    c.index = c.index.astype(str).str.lower()
    c = c[c["active"].astype(bool) & c["cohort"].notna()].copy()
    c["act_tercile"] = pd.qcut(c["n_markets_window"].rank(method="first"), 3, labels=False)
    return c


def executions(wallets: set) -> pd.DataFrame:
    ex = pd.read_csv(CACHE / "Non-US_execs.csv.gz", dtype={"wallet": str, "condition_id": str})
    ex["wallet"] = ex["wallet"].str.lower()
    ex = ex[ex["wallet"].isin(wallets)].copy()
    ex["timestamp"] = pd.to_numeric(ex["timestamp"], errors="coerce").astype(float)
    mk = pd.read_csv(ROOT / "data" / "interim" / "markets_nonus.csv", dtype={"condition_id": str})
    ev = mk.set_index("condition_id")["event_slug"]
    ex["event_slug"] = ex["condition_id"].map(ev).fillna(ex["condition_id"])
    ex["identity"] = ex["wallet"]
    return ex


# ------------------------------------------------------------------ prepare
def prepare() -> None:
    rng = np.random.default_rng(SEED)
    U = universe()
    ctrl = pd.read_csv(PRIV / "wallet_controllers.csv").set_index("wallet")
    ok = ctrl[(ctrl["control_status"] == "verified") & (ctrl["consistent"] != False)]  # noqa: E712
    pos = pd.read_csv(PRIV / "control_pairs.csv")
    pos = pos[pos["wallet_a"].isin(ok.index) & pos["wallet_b"].isin(ok.index)]
    pos = pos[pos["wallet_a"].isin(U.index) & pos["wallet_b"].isin(U.index)].copy()
    pos["group"] = pos["controller"]
    pos["y"] = 1
    owner = ok["controller"]
    rows = []
    for r in pos.itertuples():
        for anchor, other in ((r.wallet_a, r.wallet_b), (r.wallet_b, r.wallet_a)):
            o = U.loc[other]
            cand = U[(U["cohort"] == o["cohort"]) & (U["act_tercile"] == o["act_tercile"])].copy()
            cand = cand.drop(index=[x for x in (anchor, other) if x in cand.index])
            cand = cand[cand.index.map(lambda w: owner.get(w) != owner.get(anchor))]
            cand["d"] = (cand["first_ts"] - o["first_ts"]).abs()
            win = cand[cand["d"] <= 14 * DAY]
            pool = win if len(win) >= N_COMP else cand.nsmallest(max(N_COMP, 1) * 3, "d")
            pick = rng.choice(pool.index.to_numpy(), size=min(N_COMP, len(pool)), replace=False)
            rows += [{"wallet_a": anchor, "wallet_b": w, "group": r.group, "y": 0} for w in pick]
    comp = pd.DataFrame(rows)
    t1a = pd.concat([pos[["wallet_a", "wallet_b", "group", "y"]], comp], ignore_index=True)
    t1a["track"] = "1A"
    # Track 1B: top behavioral-similarity pairs among 200k random pairs, plus matched random pairs
    w = U.index.to_numpy()
    a = rng.choice(w, 200_000)
    b = rng.choice(w, 200_000)
    rp = pd.DataFrame({"wallet_a": a, "wallet_b": b})
    rp = rp[rp["wallet_a"] != rp["wallet_b"]].drop_duplicates()
    ctrl_pairs = set(map(frozenset, pos[["wallet_a", "wallet_b"]].to_numpy()))
    rp = rp[[frozenset(p) not in ctrl_pairs for p in rp[["wallet_a", "wallet_b"]].to_numpy()]]
    feats = behavioral_features(rp, U)
    ref = feats.sample(min(20_000, len(feats)), random_state=SEED)
    feats["s_simple"] = simple_score(feats, ref)
    top = feats.nlargest(N_1B, "s_simple")[["wallet_a", "wallet_b"]].assign(y=np.nan, group="1B_high", track="1B")
    rnd = feats.drop(top.index).sample(N_1B, random_state=SEED)[["wallet_a", "wallet_b"]].assign(y=np.nan, group="1B_random", track="1B")
    allp = pd.concat([t1a, top, rnd], ignore_index=True)
    allp.to_csv(PRIV / "pairs_to_query.csv", index=False)
    print({"positives": int(len(pos)), "comparisons": int(len(comp)), "controller_groups": int(pos["group"].nunique()),
           "track1b_pairs": 2 * N_1B, "total_pairs_to_query": int(len(allp))})


# ------------------------------------------------------------------ features
def behavioral_features(pairs: pd.DataFrame, U: pd.DataFrame) -> pd.DataFrame:
    """Extension A pairwise features at T_pair = max(first fills) + 7d; i = earlier-starting wallet."""
    p = pairs.copy().reset_index(drop=True)
    fa, fb = p["wallet_a"].map(U["first_ts"]), p["wallet_b"].map(U["first_ts"])
    p["i"] = np.where(fa <= fb, p["wallet_a"], p["wallet_b"])
    p["j"] = np.where(fa <= fb, p["wallet_b"], p["wallet_a"])
    p["T"] = np.maximum(fa, fb) + 7 * DAY
    p["Tday"] = np.floor(p["T"] / DAY)
    ex = executions(set(p["i"]) | set(p["j"]))
    idf_src = ex[ex["wallet"].isin(U.index[U["cohort"] == "val"])]
    df = idf_src.groupby("event_slug")["wallet"].nunique()
    idf = np.log((1 + idf_src["wallet"].nunique()) / (1 + df))
    last = ex.groupby("wallet")["timestamp"]
    parts = []
    for day, g in p.groupby("Tday"):
        cut = (day + 1) * DAY
        ws = set(g["i"]) | set(g["j"])
        e = ex[ex["wallet"].isin(ws)]
        pr = profiles(e, pd.Series(cut, index=list(ws)), idf)
        e_cut = e[e["timestamp"] <= cut]
        gg = g.copy()
        gg["i_last"] = gg["i"].map(e_cut.groupby("wallet")["timestamp"].max())
        gg["j_first"] = gg["j"].map(e_cut.groupby("wallet")["timestamp"].min())
        gg["j_first"] = np.maximum(gg["j_first"], gg["i_last"])  # overlap -> gap 0
        parts.append(pair_features(gg, pr, pr))
    return pd.concat(parts).sort_index()


def simple_score(df: pd.DataFrame, ref: pd.DataFrame) -> np.ndarray:
    cols = []
    for f in B_FEATS:
        med = ref[f].median()
        r = np.sort(ref[f].fillna(med).to_numpy())
        cols.append(np.searchsorted(r, df[f].fillna(med).to_numpy(), side="right") / len(r))
    return np.mean(cols, axis=0)


def tx_to(h: str) -> str | None:
    tx = COL._cached(PRIV / "rpc" / "tx" / f"{h}.json", lambda: COL.rpc("eth_getTransactionByHash", [h]))
    return (tx or {}).get("to", "").lower() if tx else None


def funding_table(U: pd.DataFrame, fills: set) -> pd.DataFrame:
    """Non-infrastructure, non-settlement incoming stablecoin transfers from F1 (earliest 100)."""
    rows = []
    for w in U.index:
        f = PRIV / "funding" / f"{w}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        for t in d["in"]:
            if t["from"] in INFRA or (t["hash"] or "").lower() in fills:
                continue
            rows.append({"wallet": w, "funder": t["from"], "hash": t["hash"],
                         "ts": pd.Timestamp(t["ts"]).timestamp() if t.get("ts") else np.nan})
    fd = pd.DataFrame(rows)
    if fd.empty:
        return fd
    # settlement check via the transaction's target contract (cached RPC lookups)
    with ThreadPoolExecutor(6) as pool:
        uniq = list(dict.fromkeys(fd["hash"]))
        tos = dict(zip(uniq, pool.map(tx_to, uniq)))
    fd["tx_to"] = fd["hash"].map(tos)
    fd = fd[~fd["tx_to"].isin(INFRA)]
    return fd


def financial_features(p: pd.DataFrame, U: pd.DataFrame, fd: pd.DataFrame, deg_thr: int, fills: set,
                       retrospective: bool = False) -> pd.DataFrame:
    out = p.copy()
    have_f1 = {w for w in U.index if (PRIV / "funding" / f"{w}.json").exists()}
    deg = fd.groupby("funder")["wallet"].nunique() if len(fd) else pd.Series(dtype=float)
    fdl = fd[fd["funder"].map(deg).fillna(0) < deg_thr] if len(fd) else fd
    T = out["T"].to_numpy()
    by_w = {w: g for w, g in fdl.groupby("wallet")} if len(fdl) else {}
    first_any = fd.groupby("wallet")["ts"].min() if len(fd) else pd.Series(dtype=float)
    sf, idw, gap, dt, nd, miss = [], [], [], [], [], []
    for (a, b, t) in zip(out["wallet_a"], out["wallet_b"], T):
        cut = np.inf if retrospective else t
        ga, gb = by_w.get(a), by_w.get(b)
        ga = ga[ga["ts"] <= cut] if ga is not None else None
        gb = gb[gb["ts"] <= cut] if gb is not None else None
        fa = set(ga["funder"]) if ga is not None else set()
        fb = set(gb["funder"]) if gb is not None else set()
        first_a = ga.nsmallest(1, "ts")["funder"].tolist() if ga is not None and len(ga) else []
        first_b = gb.nsmallest(1, "ts")["funder"].tolist() if gb is not None and len(gb) else []
        sf.append(float(bool(first_a) and first_a == first_b))
        idw.append(float(sum(1.0 / max(deg.get(x, 1), 1) for x in (fa & fb))))
        ta, tb = first_any.get(a, np.nan), first_any.get(b, np.nan)
        gap.append(-np.log1p(abs(ta - tb) / 3600.0) if np.isfinite(ta) and np.isfinite(tb) and max(ta, tb) <= cut else np.nan)
        miss.append(float(a not in have_f1 or b not in have_f1))
        # direct transfers from F2 (pair-directed)
        f2 = PRIV / "pairs" / f"{a}_{b}.json"
        n = np.nan
        if f2.exists():
            tr = json.loads(f2.read_text())["transfers"]
            n = 0
            for x in tr:
                ts = pd.Timestamp(x["ts"]).timestamp() if x.get("ts") else np.inf
                if ts > cut or (x["hash"] or "").lower() in fills:
                    continue
                if tx_to(x["hash"]) in INFRA:
                    continue
                n += 1
        nd.append(n)
        dt.append(np.nan if np.isnan(n) else float(n > 0))
    out["shared_funder"], out["inv_degree_funder_overlap"], out["neg_log_funding_gap"] = sf, idw, gap
    out["direct_transfer"], out["log_n_direct"], out["fin_missing"] = dt, np.log1p(np.array(nd, float)), miss
    out["direct_queried"] = ~np.isnan(np.array(nd, float))
    return out


def offchain_features(p: pd.DataFrame) -> pd.DataFrame:
    out = p.copy()
    prof = {}
    for w in set(out["wallet_a"]) | set(out["wallet_b"]):
        f = PRIV / "gamma" / f"{w}.json"
        prof[w] = json.loads(f.read_text()) if f.exists() else None
    ids = {w: tuple(sorted(u.get("id") for u in (v.get("users") or []) if u.get("id"))) if v else () for w, v in prof.items()}
    cr = {w: (pd.Timestamp(v["createdAt"]).timestamp() if v and v.get("createdAt") else np.nan) for w, v in prof.items()}
    out["shared_account_id"] = [float(bool(ids[a]) and ids[a] == ids[b]) for a, b in zip(out["wallet_a"], out["wallet_b"])]
    out["neg_log_created_gap"] = [(-np.log1p(abs(cr[a] - cr[b]) / 3600.0) if np.isfinite(cr[a]) and np.isfinite(cr[b]) else np.nan)
                                  for a, b in zip(out["wallet_a"], out["wallet_b"])]
    out["off_missing"] = [float(not ids[a] or not ids[b]) for a, b in zip(out["wallet_a"], out["wallet_b"])]
    return out


# ------------------------------------------------------------------ analysis
def fold_scores(d: pd.DataFrame, feats: list[str], folds: np.ndarray, kind: str) -> np.ndarray:
    s = np.full(len(d), np.nan)
    for k in np.unique(folds):
        tr, te = d[folds != k], d[folds == k]
        comp_tr = tr[tr["y"] == 0]
        if kind == "simple":
            s[folds == k] = simple_score(te, comp_tr)
        else:
            med = comp_tr[feats].median()
            Xtr = tr[feats].fillna(med)
            mu, sd = Xtr.mean(), Xtr.std().replace(0, 1).fillna(1)
            beta = fit_logistic(((Xtr - mu) / sd).to_numpy(), tr["y"].to_numpy(float))
            s[folds == k] = predict(beta, ((te[feats].fillna(med) - mu) / sd).to_numpy())
    return s


def recall_at_rate(d: pd.DataFrame, s: np.ndarray, folds: np.ndarray) -> np.ndarray:
    """1/0 flags per row using a threshold at the (1-FLAG_RATE) quantile of training-fold comparison scores."""
    flag = np.zeros(len(d), bool)
    for k in np.unique(folds):
        trc = s[(folds != k) & (d["y"].to_numpy() == 0)]
        tau = np.quantile(trc, 1 - FLAG_RATE) if len(trc) else np.inf
        flag[folds == k] = s[folds == k] > tau
    return flag


def cluster_boot(d: pd.DataFrame, fn, rng) -> np.ndarray:
    groups = d["group"].unique()
    idx = {g: np.flatnonzero(d["group"].to_numpy() == g) for g in groups}
    out = []
    for _ in range(N_BOOT):
        pick = rng.choice(groups, len(groups))
        rows = np.concatenate([idx[g] for g in pick])
        out.append(fn(rows))
    return np.array(out)


def verdict(lo: float, hi: float, n_pos: int, sup_margin: float = 0.0, rej_margin: float = 0.05) -> str:
    if n_pos < 30:
        return "underpowered (exploratory)"
    if lo > sup_margin:
        return "supported"
    if hi < rej_margin:
        return "rejected"
    return "inconclusive"


def analyze() -> None:
    rng = np.random.default_rng(SEED)
    U = universe()
    pairs = pd.read_csv(PRIV / "pairs_to_query.csv")
    fills = set(pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "nonus" / "executions.csv.gz",
                            usecols=["tx_hash"])["tx_hash"].astype(str).str.lower())
    b = behavioral_features(pairs[["wallet_a", "wallet_b"]], U)
    d = pd.concat([pairs.reset_index(drop=True), b.drop(columns=["wallet_a", "wallet_b"]).reset_index(drop=True)], axis=1)
    fd = funding_table(U, fills)
    infra_sens = {}
    for thr in (5, INFRA_DEG, 100):
        fx = financial_features(d, U, fd, thr, fills)
        infra_sens[thr] = fx
    d = infra_sens[INFRA_DEG]
    d = offchain_features(d)
    d["fin_rule"] = ((d["direct_transfer"].fillna(0) > 0) | (d["shared_funder"] > 0)).astype(float)
    d.to_csv(PRIV / "track1_pair_features.csv.gz", index=False)  # private

    # ---------- Track 1A
    a = d[d["track"] == "1A"].reset_index(drop=True)
    n_pos = int(a["y"].sum())
    groups = a["group"].unique()
    perm = rng.permutation(len(groups))
    gfold = {g: int(perm[i] % 5) for i, g in enumerate(groups)}
    folds = a["group"].map(gfold).to_numpy()
    scores = {
        "A1_behavioral_simple": fold_scores(a, B_FEATS, folds, "simple"),
        "A1_behavioral_logit": fold_scores(a, B_FEATS, folds, "logit"),
        "A2_financial_logit": fold_scores(a, F_FEATS, folds, "logit"),
        "A3_offchain_logit_retrospective": fold_scores(a, O_FEATS, folds, "logit"),
        "A4_behav_fin_logit": fold_scores(a, B_FEATS + F_FEATS, folds, "logit"),
        "A5_all_logit_retrospective": fold_scores(a, B_FEATS + F_FEATS + O_FEATS, folds, "logit"),
    }
    y = a["y"].to_numpy()
    flags = {m: recall_at_rate(a, s, folds) for m, s in scores.items()}
    flags["A2_rule_direct_or_shared_funder"] = a["fin_rule"].to_numpy() > 0
    flags["A3_rule_shared_account_id_retrospective"] = a["shared_account_id"].to_numpy() > 0
    rows = []
    for m, f in flags.items():
        rec = f[y == 1].mean() if n_pos else np.nan
        cfr = f[y == 0].mean()
        bs = cluster_boot(a, lambda r: f[r][y[r] == 1].mean() if (y[r] == 1).any() else np.nan, rng)
        rows.append({"method": m, "n_pos": n_pos, "n_comp": int((y == 0).sum()), "pos_recall": rec,
                     "pos_recall_ci_low": np.nanquantile(bs, .025), "pos_recall_ci_high": np.nanquantile(bs, .975),
                     "comparison_flag_rate": cfr, "n_pos_flagged": int(f[y == 1].sum()), "n_comp_flagged": int(f[y == 0].sum()),
                     "ap_pos_vs_comparison_PU": average_precision(scores[m], y) if m in scores else np.nan})
    meth = pd.DataFrame(rows)
    # endpoints
    def diff_rows(m1, m0):
        f1, f0 = flags[m1], flags[m0]
        est = f1[y == 1].mean() - f0[y == 1].mean()
        bs = cluster_boot(a, lambda r: f1[r][y[r] == 1].mean() - f0[r][y[r] == 1].mean() if (y[r] == 1).any() else np.nan, rng)
        lo, hi = np.nanquantile(bs, .025), np.nanquantile(bs, .975)
        return {"estimate": est, "ci_low": lo, "ci_high": hi, "verdict": verdict(lo, hi, n_pos)}
    ep = []
    for eid, (m1, m0), hyp in (("E1", ("A4_behav_fin_logit", "A1_behavioral_logit"), "H2"),
                               ("E3", ("A5_all_logit_retrospective", "A4_behav_fin_logit"), "H3 (retrospective)"),
                               ("E4", ("A5_all_logit_retrospective", "A1_behavioral_logit"), "H4 (retrospective)")):
        ep.append({"endpoint": eid, "hypothesis": hyp, "comparison": f"{m1} - {m0}", **diff_rows(m1, m0)})
    # E2 enrichment of evidence indicators
    enr = []
    for ind in ("fin_rule", "direct_transfer", "shared_funder", "shared_account_id"):
        v = a[ind].to_numpy(float)
        ok = ~np.isnan(v)
        pp, pc = np.nanmean(v[(y == 1) & ok]) if ((y == 1) & ok).any() else np.nan, np.nanmean(v[(y == 0) & ok])
        bs = cluster_boot(a, lambda r: (np.nanmean(v[r][y[r] == 1]), np.nanmean(v[r][y[r] == 0])), rng)
        enr.append({"indicator": ind, "coverage_pos": float(ok[y == 1].mean()) if n_pos else np.nan, "coverage_comp": float(ok[y == 0].mean()),
                    "rate_pos": pp, "rate_pos_ci_low": np.nanquantile(bs[:, 0], .025), "rate_pos_ci_high": np.nanquantile(bs[:, 0], .975),
                    "rate_comp": pc, "rate_comp_ci_low": np.nanquantile(bs[:, 1], .025), "rate_comp_ci_high": np.nanquantile(bs[:, 1], .975),
                    "enrichment_ratio": pp / pc if pc and pc > 0 else np.nan,
                    "retrospective": ind == "shared_account_id"})
    enr = pd.DataFrame(enr)
    ep.append({"endpoint": "E2", "hypothesis": "H2 (rule enrichment)", "comparison": "fin_rule rate: positives vs comparisons",
               "estimate": enr.loc[enr["indicator"] == "fin_rule", "rate_pos"].iloc[0] - enr.loc[enr["indicator"] == "fin_rule", "rate_comp"].iloc[0],
               "ci_low": np.nan, "ci_high": np.nan, "verdict": "descriptive"})
    # infrastructure-threshold sensitivity for the rule
    sens = []
    for thr, fx in infra_sens.items():
        fa = fx[fx["track"] == "1A"]
        r = ((fa["direct_transfer"].fillna(0) > 0) | (fa["shared_funder"] > 0)).astype(float)
        sens.append({"infra_degree_threshold": thr, "rule_rate_pos": r[fa["y"] == 1].mean(), "rule_rate_comp": r[fa["y"] == 0].mean(),
                     "shared_funder_rate_pos": fa.loc[fa["y"] == 1, "shared_funder"].mean(), "shared_funder_rate_comp": fa.loc[fa["y"] == 0, "shared_funder"].mean()})
    # retrospective financial variant
    fr = financial_features(a, U, fd, INFRA_DEG, fills, retrospective=True)
    rr = ((fr["direct_transfer"].fillna(0) > 0) | (fr["shared_funder"] > 0)).astype(float)
    sens.append({"infra_degree_threshold": f"{INFRA_DEG} (retrospective: all collected transfers)", "rule_rate_pos": rr[fr["y"] == 1].mean(),
                 "rule_rate_comp": rr[fr["y"] == 0].mean(), "shared_funder_rate_pos": fr.loc[fr["y"] == 1, "shared_funder"].mean(),
                 "shared_funder_rate_comp": fr.loc[fr["y"] == 0, "shared_funder"].mean()})

    # ---------- Track 1B
    bpairs = d[d["track"] == "1B"]
    t1b = []
    for g, sub in bpairs.groupby("group"):
        t1b.append({"pair_set": g, "pairs": len(sub), "direct_queried": int(sub["direct_queried"].sum()),
                    "direct_transfer_rate": sub["direct_transfer"].mean(), "shared_funder_rate": sub["shared_funder"].mean(),
                    "fin_rule_rate": sub["fin_rule"].mean(), "shared_account_id_rate_retrospective": sub["shared_account_id"].mean(),
                    "fin_missing_rate": sub["fin_missing"].mean(), "off_missing_rate": sub["off_missing"].mean(),
                    "agreement_fin_and_account": float(((sub["fin_rule"] > 0) & (sub["shared_account_id"] > 0)).mean())})
    t1b = pd.DataFrame(t1b)
    # ---------- coverage / difficulty
    cov = {"universe_wallets": int(len(U)), "wallets_with_F1": int(sum((PRIV / "funding" / f"{w}.json").exists() for w in U.index)),
           "wallets_with_noninfra_funder": int(fd["wallet"].nunique()) if len(fd) else 0,
           "funders_noninfra": int(fd["funder"].nunique()) if len(fd) else 0,
           "funders_high_degree_ge20": int((fd.groupby("funder")["wallet"].nunique() >= INFRA_DEG).sum()) if len(fd) else 0,
           "track1a_positive_pairs": n_pos, "track1a_controller_groups": int(len(groups)), "track1a_comparison_pairs": int((y == 0).sum()),
           "track1a_base_rate": n_pos / max(len(a), 1),
           "all_pairs_in_universe": int(len(U) * (len(U) - 1) / 2),
           "calibration": {"p_true_fin_rule_among_positives": float(a.loc[a["y"] == 1, "fin_rule"].mean()) if n_pos else None,
                           "p_bg_fin_rule_among_comparisons": float(a.loc[a["y"] == 0, "fin_rule"].mean()),
                           "missingness_no_F1_noninfra_funder": float(1 - (fd["wallet"].nunique() if len(fd) else 0) / len(U))}}
    OUT.mkdir(parents=True, exist_ok=True)
    meth.to_csv(OUT / "table_a2_track1a_methods.csv", index=False)
    pd.DataFrame(ep).to_csv(OUT / "table_a2_track1a_endpoints.csv", index=False)
    enr.to_csv(OUT / "table_a2_track1a_enrichment.csv", index=False)
    pd.DataFrame(sens).to_csv(OUT / "table_a2_track1a_infra_sensitivity.csv", index=False)
    t1b.to_csv(OUT / "table_a2_track1b_association.csv", index=False)
    (OUT / "a2_track1_coverage.json").write_text(json.dumps(cov, indent=1, default=float))
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(json.dumps(cov, indent=1, default=float))
        print(meth.to_string(index=False)); print(pd.DataFrame(ep).to_string(index=False))
        print(enr.to_string(index=False)); print(pd.DataFrame(sens).to_string(index=False)); print(t1b.to_string(index=False))


if __name__ == "__main__":
    {"prepare": prepare, "analyze": analyze}[sys.argv[1]]()
