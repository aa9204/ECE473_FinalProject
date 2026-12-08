"""Extension A2 tests: control-label validity, label leakage, infrastructure filtering, temporal
availability, missingness, and contamination accounting for incorrect merges. Synthetic data only."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import ext_a2_control as CT  # noqa: E402
import ext_a2_track1 as T1  # noqa: E402
import ext_a2_track2 as T2  # noqa: E402

A, B, C, S, O = ("0x" + c * 40 for c in "abcde")


def rec(wallet, sigtype, signer=None, owner=None, n=1):
    orders = [{"maker": wallet, "signer": signer or wallet, "sigtype": sigtype, "side": 0, "version": "v2"}]
    tx = [{"which": "first", "ts": 1.0 + k, "orders": orders, **({"owner_at_block": owner} if sigtype == 3 else {})} for k in range(n)]
    return {"wallet": wallet, "tx": tx, "profile": None}


# ---------------- control-label validity
def test_controller_by_signature_type():
    c = CT.controllers([rec(A, 1, signer=S), rec(B, 2, signer=S), rec(C, 0), rec(O, 3, owner=S)]).set_index("wallet")
    assert c.loc[A, "controller"] == S and c.loc[B, "controller"] == S      # proxy / safe -> signer
    assert c.loc[C, "controller"] == C                                       # EOA -> itself
    assert c.loc[O, "controller"] == S                                       # deposit wallet -> owner at block
    assert (c["control_status"] == "verified").all()


def test_unrecovered_owner_and_undecoded_are_not_verified():
    r_un = {"wallet": A, "tx": [{"which": "first", "ts": 1.0, "orders": []}], "profile": None}
    c = CT.controllers([rec(O, 3, owner=None), r_un]).set_index("wallet")
    assert c.loc[O, "control_status"] == "owner_unrecovered"
    assert c.loc[A, "control_status"] == "undecoded"


def test_inconsistent_controller_flagged():
    r = rec(A, 1, signer=S)
    r["tx"].append({"which": "last", "ts": 9.0, "orders": [{"maker": A, "signer": C, "sigtype": 1, "side": 0, "version": "v2"}]})
    assert not CT.controllers([r]).iloc[0]["consistent"]


def test_shared_pairs_only_same_controller():
    df = pd.DataFrame({"wallet": [A, B, C], "controller": [S, S, C]})
    p = CT.shared_pairs(df, "controller")
    assert len(p) == 1 and {p.iloc[0]["wallet_a"], p.iloc[0]["wallet_b"]} == {A, B}


# ---------------- label leakage
def test_no_control_information_in_predictors():
    banned = ("controller", "signer", "sigtype", "signature", "owner", "deposit", "proxy", "safe", "eoa")
    for f in T1.B_FEATS + T1.F_FEATS + T1.O_FEATS:
        assert not any(b in f.lower() for b in banned), f


# ---------------- infrastructure filtering, temporal availability, missingness
@pytest.fixture
def priv(tmp_path, monkeypatch):
    monkeypatch.setattr(T1, "PRIV", tmp_path)
    monkeypatch.setattr(T1, "tx_to", lambda h: "0x" + "9" * 40 if h.startswith("0xsettle") else "0x" + "7" * 40)
    (tmp_path / "funding").mkdir()
    (tmp_path / "pairs").mkdir()
    return tmp_path


def write_funding(p, w, transfers):
    (p / "funding" / f"{w}.json").write_text(json.dumps({"wallet": w, "complete": True, "in": transfers}))


def tr(frm, ts, h="0xh"):
    return {"hash": h, "from": frm, "token": "USDC", "value": 1, "ts": pd.Timestamp(ts, unit="s", tz="UTC").isoformat()}


def test_infrastructure_and_settlement_excluded_from_funding(priv, monkeypatch):
    U = pd.DataFrame(index=[A, B])
    infra = next(iter(T1.INFRA))
    write_funding(priv, A, [tr(infra, 100), tr(S, 200, "0xsettle1"), tr(C, 300, "0xok1")])
    write_funding(priv, B, [])
    monkeypatch.setattr(T1, "INFRA", set(T1.INFRA) | {"0x" + "9" * 40})
    fd = T1.funding_table(U, fills=set())
    assert list(fd["funder"]) == [C]                     # infra counterparty and settlement tx dropped


def test_shared_funder_respects_point_in_time_and_degree(priv):
    U = pd.DataFrame(index=[A, B])
    write_funding(priv, A, [])
    write_funding(priv, B, [])
    fd = pd.DataFrame({"wallet": [A, B], "funder": [S, S], "hash": ["0x1", "0x2"], "ts": [100.0, 500.0]})
    pairs = pd.DataFrame({"wallet_a": [A, A], "wallet_b": [B, B], "T": [300.0, 1000.0]})
    f = T1.financial_features(pairs, U, fd, deg_thr=20, fills=set())
    assert f["shared_funder"].tolist() == [0.0, 1.0]     # B's funding at 500 is not available at T=300
    f2 = T1.financial_features(pairs, U, fd, deg_thr=2, fills=set())
    assert f2["shared_funder"].tolist() == [0.0, 0.0]    # funder with degree >= threshold is infrastructure
    fr = T1.financial_features(pairs, U, fd, deg_thr=20, fills=set(), retrospective=True)
    assert fr["shared_funder"].tolist() == [1.0, 1.0]    # retrospective variant ignores the cutoff


def test_missingness_flag_and_direct_transfer_settlement(priv):
    U = pd.DataFrame(index=[A, B, C])
    write_funding(priv, A, [])
    write_funding(priv, B, [])
    (priv / "pairs" / f"{A}_{B}.json").write_text(json.dumps({"a": A, "b": B, "complete": True, "transfers": [
        {"hash": "0xsettle9", "from": A, "to": B, "value": 1, "ts": pd.Timestamp(50, unit="s", tz="UTC").isoformat()},
        {"hash": "0xreal", "from": B, "to": A, "value": 1, "ts": pd.Timestamp(60, unit="s", tz="UTC").isoformat()},
        {"hash": "0xlate", "from": B, "to": A, "value": 1, "ts": pd.Timestamp(9999, unit="s", tz="UTC").isoformat()}]}))
    T1.INFRA.add("0x" + "9" * 40)
    try:
        pairs = pd.DataFrame({"wallet_a": [A, A], "wallet_b": [B, C], "T": [100.0, 100.0]})
        fd = pd.DataFrame(columns=["wallet", "funder", "hash", "ts"])
        f = T1.financial_features(pairs, U, fd, 20, fills=set())
    finally:
        T1.INFRA.discard("0x" + "9" * 40)
    assert f.loc[0, "direct_transfer"] == 1.0 and np.expm1(f.loc[0, "log_n_direct"]) == pytest.approx(1)  # settlement + late dropped
    assert np.isnan(f.loc[1, "direct_transfer"]) and not f.loc[1, "direct_queried"]                       # not queried -> missing, not 0
    assert f["fin_missing"].tolist() == [0.0, 1.0]                                                         # C has no F1 record


# ---------------- incorrect merges (Track 2 contamination accounting)
def fake_bench(flag_ids):
    b = T2.Bench.__new__(T2.Bench)
    b.test_set, b.pos_list = {"s1", "s2"}, ["s1"]
    b.pos_set = {"s1"}
    b.rel_ids = pd.Index(["s1#0", "s1#1", "s2#0"])
    b.id_source = pd.Series({"s1#0": "s1", "s1#1": "s1", "s2#0": "s2", "bg": "bg"})
    b.start = pd.Series({"s1": 0.0, "s2": 0.0})
    b.tau_e = 1.0
    b._single = {"s1#0": [], "s1#1": [], "s2#0": []}
    b._paths = lambda ids, mid_of: {r: pd.DataFrame({"t": [1.0], "econ_score": [2.0 if r in flag_ids else 0.0]})
                                    for r in set(mid_of.get(i, i) for i in ids)}
    return b


def test_true_merge_counts_as_clean_detection():
    r = fake_bench({"s1#0"}).downstream({"s1#0": "s1#0", "s1#1": "s1#0"})
    assert r["rec"].tolist() == [1.0] and r["cf"].tolist() == [1.0] and r["false_link_flags"] == 0


def test_false_merge_counts_as_contaminated_and_spurious():
    r = fake_bench({"s1#0", "s2#0"}).downstream({"s1#0": "s1#0", "bg": "s1#0", "s2#0": "s2#0", "s1#1": "s2#0"})
    assert r["rec"].tolist() == [1.0] and r["cf"].tolist() == [0.0]    # detected only via multi-owner chains
    assert r["false_link_flags"] == 3 and r["spurious"] == 1            # s2 (not a positive) flagged via a false link
