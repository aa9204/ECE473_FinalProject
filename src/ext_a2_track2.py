"""Extension A2 Track 2: controlled synthetic benchmark with SIMULATED financial evidence.

Everything here is conditional on simulation assumptions (PREREG_ADDENDUM_A2 section 4). Uses the
Extension A test benchmark exactly (resolution-aware rotation, 7.40M test candidate pairs, 605 true
consecutive links, econ detector at the Extension B 10% threshold, 135 positive sources), loaded
from data/a2_private/a_benchmark.pkl (written by ext_a_linkage.py).

Simulated evidence per candidate pair: true consecutive pair -> Bernoulli(p_true); other pair ->
Bernoulli(p_bg); observed only with probability 1 - m. Linking rule (primary): link if observed
evidence OR Extension A logistic score >= its preregistered threshold; greedy one-to-one chaining
with evidence pairs ranked first. Secondary rule: evidence only.

Downstream detection is computed exactly as in Extension A (`recall_under`), but singleton
identities are scored once and only linked chains are re-scored. A regression check requires the
fast implementation to reproduce Extension A's published recalls before any simulated cell runs.

Outputs (aggregate only): output/report_extensions/a2/table_a2_track2_{grid,calibrated,regression}.csv
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ext_a_linkage import WINDOW, merge_chains  # noqa: E402
from ext_detection import DAY, score_paths  # noqa: E402

PRIV = ROOT / "data" / "a2_private"
OUT = ROOT / "output" / "report_extensions" / "a2"
SEED = 20261208
P_TRUE = [0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0]
P_BG = [1e-6, 1e-5, 1e-4, 1e-3]
MISS = [0.0, 0.3, 0.6]
N_REP_GRID = 20
N_REP_CAL = 20
N_BOOT = 1000
EMPTY_DIR = pd.DataFrame(columns=["wallet", "avail_ts", "value", "condition_id"])


class Bench:
    def __init__(self):
        b = pickle.loads((PRIV / "a_benchmark.pkl").read_bytes())
        self.__dict__.update(b)
        self.test_set = set(self.test_sources)
        self.pos_list = list(self.pos_sources)
        self.pos_set = set(self.pos_list)
        fm = self.fm
        self.rel_ids = pd.Index(fm.loc[fm["wallet"].isin(self.test_sources), "identity"].unique())
        e = self.econ.join(self.key, on=["wallet", "condition_id"])
        e["identity"] = e["identity"].fillna(e["wallet"])
        self.e = e
        self.e_by_id = {k: g for k, g in e.groupby("identity")}
        # singleton detection for every identity that can appear (test-source fragments + chain members)
        self._single = {}
        self._single_for(self.rel_ids)

    def _flag_sources(self, sub: pd.DataFrame, srcs: list) -> list:
        hit = []
        for s in srcs:
            el = (sub["t"] - self.start[s]) / DAY
            if ((el >= 0) & (el <= WINDOW) & (sub["econ_score"] >= self.tau_e)).any():
                hit.append(s)
        return hit

    def _paths(self, ids: list, mid_of: dict) -> dict:
        parts = [self.e_by_id[i] for i in ids if i in self.e_by_id]
        if not parts:
            return {}
        e = pd.concat(parts)
        e = e.assign(mid=e["identity"].map(lambda x: mid_of.get(x, x)))
        p = score_paths(e.drop(columns="wallet").rename(columns={"mid": "wallet"}), EMPTY_DIR)
        return {k: g for k, g in p.groupby("id")}

    def _single_for(self, ids) -> None:
        todo = [i for i in ids if i not in self._single]
        if not todo:
            return
        paths = self._paths(todo, {})
        for i in todo:
            s = self.id_source.get(i)
            srcs = [s] if s in self.test_set else []
            sub = paths.get(i)
            self._single[i] = self._flag_sources(sub, srcs) if sub is not None and srcs else []

    def downstream(self, root: dict) -> dict:
        """Equivalent of Extension A recall_under(root)."""
        root = dict(root)
        chains = pd.Series(root).groupby(pd.Series(root)).apply(lambda s: list(s.index)) if root else pd.Series(dtype=object)
        in_chain = set(root)
        det, det_clean, spurious, false_link = set(), set(), 0, 0
        # singletons: test-source fragments not in any chain
        for i in self.rel_ids:
            if i in in_chain:
                continue
            for s in self._single.get(i, []):
                det.add(s)
                det_clean.add(s)
        # chains: score the merged identity
        if len(chains):
            members_all = [m for ms in chains for m in ms]
            mid_of = {m: r for r, ms in chains.items() for m in ms}
            # only chains touching a test source matter
            relevant = {r: ms for r, ms in chains.items() if any(self.id_source.get(m) in self.test_set for m in ms)}
            if relevant:
                ids = [m for ms in relevant.values() for m in ms]
                paths = self._paths(ids, mid_of)
                for r, ms in relevant.items():
                    sub = paths.get(r)
                    if sub is None:
                        continue
                    owners = {self.id_source.get(m, m) for m in ms}
                    srcs = sorted({self.id_source.get(m) for m in ms if self.id_source.get(m) in self.test_set})
                    for s in self._flag_sources(sub, srcs):
                        det.add(s)
                        if len(owners) == 1:
                            det_clean.add(s)
                        else:
                            false_link += 1
                            if s not in self.pos_set:
                                spurious += 1
        rec = np.array([s in det for s in self.pos_list], float)
        cf = np.array([s in det_clean for s in self.pos_list], float)
        return {"rec": rec, "cf": cf, "false_link_flags": false_link, "spurious": spurious,
                "n_chains": int(len(chains)), "chains_multi_owner": int(sum(len({self.id_source.get(m, m) for m in ms}) > 1 for ms in chains))}


def regression(B: Bench) -> pd.DataFrame:
    oracle = {r.identity: f"{r.wallet}#oracle" for r in B.fm[B.fm["wallet"].isin(B.test_sources)].itertuples()}
    out = []
    for name, root in (("fragmented", {}), ("oracle", oracle),
                       ("s_logit", merge_chains(B.te, "s_logit", B.tau_logit))):
        r = B.downstream(root)
        out.append({"method": name, "recall_fast": r["rec"].mean(), "recall_published": B.published[name],
                    "abs_diff": abs(r["rec"].mean() - B.published[name]), "cf_recall_fast": r["cf"].mean()})
    return pd.DataFrame(out)


def simulate(B: Bench, p_true: float, p_bg: float, m: float, rng, rule: str = "or") -> dict:
    te = B.te
    y = te["y"].to_numpy()
    u = rng.random(len(te))
    ev = np.where(y == 1, u < p_true, u < p_bg)
    ev &= rng.random(len(te)) >= m
    d = te[["i", "j", "y", "s_logit"]].copy()
    if rule == "or":
        d["score"] = d["s_logit"] + 1e3 * ev
        tau = B.tau_logit
    else:
        d["score"] = ev.astype(float)
        tau = 0.5
    root = merge_chains(d, "score", tau)
    r = B.downstream(root)
    linked = d["score"].to_numpy() >= tau
    r.update({"pairs_linked": int(linked.sum()), "true_links": int((linked & (y == 1)).sum()),
              "false_links": int((linked & (y == 0)).sum()), "evidence_true": int((ev & (y == 1)).sum()),
              "evidence_false": int((ev & (y == 0)).sum())})
    return r


def cell_summary(reps: list[dict], Rf: np.ndarray, Ro: np.ndarray, rng) -> dict:
    rec = np.array([r["rec"] for r in reps])
    cf = np.array([r["cf"] for r in reps])
    den = Ro.mean() - Rf.mean()
    # replication-and-source bootstrap
    nR, nS = rec.shape
    bi_r = rng.integers(0, nR, (N_BOOT,))
    bi_s = rng.integers(0, nS, (N_BOOT, nS))
    def rcv(M):
        pts = (M.mean() - Rf.mean()) / den if den > 0 else np.nan
        bs = np.array([(M[bi_r[b], bi_s[b]].mean() - Rf[bi_s[b]].mean()) / (Ro[bi_s[b]].mean() - Rf[bi_s[b]].mean())
                       if (Ro[bi_s[b]].mean() - Rf[bi_s[b]].mean()) > 0 else np.nan for b in range(N_BOOT)])
        return pts, np.nanquantile(bs, .025), np.nanquantile(bs, .975)
    p, lo, hi = rcv(rec)
    pc, loc, hic = rcv(cf)
    agg = lambda k: float(np.mean([r[k] for r in reps]))
    return {"recall": rec.mean(), "cf_recall": cf.mean(), "recovery": p, "recovery_ci_low": lo, "recovery_ci_high": hi,
            "cf_recovery": pc, "cf_recovery_ci_low": loc, "cf_recovery_ci_high": hic,
            "spurious_flags": agg("spurious"), "false_link_flags": agg("false_link_flags"),
            "pairs_linked": agg("pairs_linked"), "true_links": agg("true_links"), "false_links": agg("false_links"),
            "chains_multi_owner": agg("chains_multi_owner")}


def verdict(lo, hi, pt):
    if not np.isfinite(pt):
        return "undefined"
    if pt >= 0.25 and lo > 0:
        return "supported"
    if hi < 0.25:
        return "rejected"
    return "inconclusive"


def main(mode: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    B = Bench()
    reg = regression(B)
    reg.to_csv(OUT / "table_a2_track2_regression.csv", index=False)
    print(reg.to_string(index=False), f"({time.time() - t0:.0f}s)", flush=True)
    assert reg["abs_diff"].max() < 1e-12, "fast downstream does not reproduce Extension A"
    fr = B.downstream({})
    oracle = {r.identity: f"{r.wallet}#oracle" for r in B.fm[B.fm["wallet"].isin(B.test_sources)].itertuples()}
    Rf, Ro = fr["rec"], B.downstream(oracle)["rec"]
    rng = np.random.default_rng(SEED)
    if mode in ("calibrated", "all"):
        cal = json.loads((OUT / "a2_track1_coverage.json").read_text())["calibration"]
        pt, pb, mm = cal["p_true_fin_rule_among_positives"], cal["p_bg_fin_rule_among_comparisons"], cal["missingness_no_F1_noninfra_funder"]
        rows = []
        for rule in ("or", "evidence_only"):
            reps = [simulate(B, pt, pb, mm, rng, rule) for _ in range(N_REP_CAL)]
            s = cell_summary(reps, Rf, Ro, rng)
            rows.append({"rule": rule, "p_true": pt, "p_bg": pb, "missingness": mm, "reps": N_REP_CAL,
                         "R_fragmented": Rf.mean(), "R_oracle": Ro.mean(), **s,
                         "H5_verdict_cf": verdict(s["cf_recovery_ci_low"], s["cf_recovery_ci_high"], s["cf_recovery"]) if rule == "or" else "secondary"})
            print(rows[-1], flush=True)
        pd.DataFrame(rows).to_csv(OUT / "table_a2_track2_calibrated.csv", index=False)
    if mode in ("ceiling", "all"):
        # H6 decomposition: perfect evidence on every TRUE candidate pair, none on false pairs.
        d = B.te[["i", "j", "y"]].copy()
        d["score"] = d["y"].astype(float)
        r = B.downstream(merge_chains(d, "score", 0.5))
        den = Ro.mean() - Rf.mean()
        n_true_window = int(B.te["y"].sum())
        pd.DataFrame([{"setting": "perfect evidence within the 7-day candidate window (no false links)",
                       "true_candidate_links": n_true_window, "R_fragmented": Rf.mean(), "R_oracle": Ro.mean(),
                       "recall": r["rec"].mean(), "cf_recall": r["cf"].mean(),
                       "recovery_ceiling": (r["rec"].mean() - Rf.mean()) / den if den > 0 else np.nan,
                       "cf_recovery_ceiling": (r["cf"].mean() - Rf.mean()) / den if den > 0 else np.nan}]
                     ).to_csv(OUT / "table_a2_track2_ceiling.csv", index=False)
        print(pd.read_csv(OUT / "table_a2_track2_ceiling.csv").T, flush=True)
    if mode in ("grid", "all"):
        rows = []
        for rule, pt in [(r, p) for r in ("or", "evidence_only") for p in P_TRUE]:
            for pb in P_BG:
                for mm in MISS:
                    reps = [simulate(B, pt, pb, mm, rng, rule) for _ in range(N_REP_GRID)]
                    rows.append({"rule": rule, "p_true": pt, "p_bg": pb, "missingness": mm, "reps": N_REP_GRID,
                                 "R_fragmented": Rf.mean(), "R_oracle": Ro.mean(), **cell_summary(reps, Rf, Ro, rng)})
                    print(f"{rule} {pt} {pb} {mm}: cf_rec={rows[-1]['cf_recovery']:.3f} rec={rows[-1]['recovery']:.3f} ({time.time() - t0:.0f}s)", flush=True)
                pd.DataFrame(rows).to_csv(OUT / "table_a2_track2_grid.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
