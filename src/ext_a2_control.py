"""Extension A2, Priority 1: verified common-control relationships among real trading addresses.

Controller of a trading address (maker), from its own successful fills:
  POLY_PROXY (1), POLY_GNOSIS_SAFE (2): the order signer. The exchange accepts the order only if
      ECDSA recovers to `signer` AND maker == CREATE2(factory, salt(signer)), so every successful fill
      is contract-enforced evidence that `signer` controlled `maker` at that block.
  EOA (0): the address itself (signer == maker).
  POLY_1271 / deposit wallet (3): owner() of the wallet contract read at the fill block (historical
      eth_call); unknown if not recoverable. Session-key signers are delegated, not controllers.
Off-chain structural account evidence: Gamma public-profile users[].id (account id), kept separate.

Positive common-control pair = two distinct trading addresses whose controller is the same address
(on-chain) -- "verified shared control", which is NOT common individual ownership.
Different controllers are NOT treated as verified negatives.

Writes pair-level data ONLY to data/a2_private/ (gitignored); aggregate counts to
output/report_extensions/a2/table_a2_control_coverage.csv and a2_control_summary.json.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PRIV = ROOT / "data" / "a2_private"
OUT = ROOT / "output" / "report_extensions" / "a2"
SIG = {0: "EOA", 1: "POLY_PROXY", 2: "POLY_GNOSIS_SAFE", 3: "POLY_1271_deposit_wallet"}


def controllers(recs: list[dict]) -> pd.DataFrame:
    rows = []
    for r in recs:
        w = r["wallet"]
        ev = [t for t in r["tx"] if t.get("orders")]
        if not ev:
            rows.append({"wallet": w, "sigtype": None, "controller": None, "control_status": "undecoded",
                         "evidence_ts": None, "n_evidence_tx": 0, "consistent": None})
            continue
        ctrl = []
        for t in ev:
            o = t["orders"][0]
            if o["sigtype"] in (1, 2):
                ctrl.append(o["signer"])
            elif o["sigtype"] == 0:
                ctrl.append(w)
            else:
                ctrl.append(t.get("owner_at_block"))
        st = ev[0]["orders"][0]["sigtype"]
        known = [c for c in ctrl if c]
        rows.append({"wallet": w, "sigtype": SIG[st], "controller": known[0] if known else None,
                     "control_status": "verified" if known else "owner_unrecovered",
                     "evidence_ts": min(t["ts"] for t in ev), "n_evidence_tx": len(ev),
                     "consistent": len(set(known)) <= 1})
    return pd.DataFrame(rows)


def account_ids(recs: list[dict]) -> pd.DataFrame:
    rows = []
    for r in recs:
        p = r.get("profile") or {}
        ids = [u.get("id") for u in (p.get("users") or []) if u.get("id")]
        rows.append({"wallet": r["wallet"], "profile_status": p.get("_status", "error"),
                     "account_id": ids[0] if len(ids) == 1 else (None if not ids else "|".join(sorted(ids))),
                     "n_account_ids": len(ids), "has_created_at": bool(p.get("createdAt")),
                     "proxy_wallet_matches": p.get("proxyWallet") == r["wallet"]})
    return pd.DataFrame(rows)


def shared_pairs(df: pd.DataFrame, key: str) -> pd.DataFrame:
    g = df.dropna(subset=[key]).groupby(key)["wallet"].apply(lambda s: sorted(set(s)))
    pairs = [(k, a, b) for k, ws in g.items() if len(ws) > 1 for a, b in itertools.combinations(ws, 2)]
    return pd.DataFrame(pairs, columns=[key, "wallet_a", "wallet_b"])


def main(tag: str = "full") -> None:
    recs = json.loads((PRIV / f"{tag}_records.json").read_text())
    c = controllers(recs)
    a = account_ids(recs)
    cohorts = pd.read_csv(ROOT / "output" / "report_extensions" / "cache" / "Non-US_b_cohorts.csv.gz", index_col=0)
    cohorts.index = cohorts.index.astype(str).str.lower()
    c["cohort"] = c["wallet"].map(cohorts["cohort"])
    m = c.merge(a, on="wallet")
    pc = shared_pairs(c[c["control_status"] == "verified"], "controller")
    pa = shared_pairs(a, "account_id")
    # agreement between the on-chain and off-chain relationships (aggregate only)
    key = lambda d: set(map(tuple, d[["wallet_a", "wallet_b"]].to_numpy())) if len(d) else set()
    both = key(pc) & key(pa)
    if len(pc):
        pc["cross_cohort"] = pc["wallet_a"].map(c.set_index("wallet")["cohort"]) != pc["wallet_b"].map(c.set_index("wallet")["cohort"])
        st = c.set_index("wallet")["sigtype"]
        pc["type_pair"] = [ "+".join(sorted([str(st.get(x)), str(st.get(y))])) for x, y in zip(pc["wallet_a"], pc["wallet_b"])]
    PRIV.joinpath("control_pairs.csv").write_text(pc.to_csv(index=False))      # private
    PRIV.joinpath("account_pairs.csv").write_text(pa.to_csv(index=False))      # private
    m.to_csv(PRIV / "wallet_controllers.csv", index=False)                     # private

    cov = (m.groupby(["sigtype"], dropna=False).agg(wallets=("wallet", "size"),
                                                     control_verified=("control_status", lambda s: int((s == "verified").sum())),
                                                     profile_200=("profile_status", lambda s: int((s == 200).sum())),
                                                     single_account_id=("n_account_ids", lambda s: int((s == 1).sum())))
           .reset_index())
    cov["sigtype"] = cov["sigtype"].fillna("undecoded")
    OUT.mkdir(parents=True, exist_ok=True)
    cov.to_csv(OUT / "table_a2_control_coverage.csv", index=False)
    summ = {
        "wallets": int(len(m)), "decoded": int((m["control_status"] != "undecoded").sum()),
        "control_verified": int((m["control_status"] == "verified").sum()),
        "owner_unrecovered": int((m["control_status"] == "owner_unrecovered").sum()),
        "inconsistent_controller_across_tx": int((m["consistent"] == False).sum()),  # noqa: E712
        "distinct_controllers": int(m.loc[m["control_status"] == "verified", "controller"].nunique()),
        "controllers_with_multiple_trading_addresses": int((c[c["control_status"] == "verified"].groupby("controller").size() > 1).sum()),
        "verified_shared_control_pairs": int(len(pc)),
        "shared_control_pairs_by_type": pc["type_pair"].value_counts().to_dict() if len(pc) else {},
        "shared_control_pairs_cross_cohort": int(pc["cross_cohort"].sum()) if len(pc) else 0,
        "wallets_in_shared_control_pairs": int(len(set(pc["wallet_a"]) | set(pc["wallet_b"]))) if len(pc) else 0,
        "profile_200": int((m["profile_status"] == 200).sum()), "profile_404": int((m["profile_status"] == 404).sum()),
        "profiles_with_created_at": int(m["has_created_at"].sum()),
        "wallets_with_multiple_account_ids": int((m["n_account_ids"] > 1).sum()),
        "shared_account_id_pairs": int(len(pa)),
        "pairs_shared_control_and_shared_account": int(len(both)),
        "note": "Shared control != common individual ownership; different controllers are not verified negatives.",
    }
    (OUT / "a2_control_summary.json").write_text(json.dumps(summ, indent=1, default=int))
    print(json.dumps(summ, indent=1, default=int))
    print(cov.to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "full")
