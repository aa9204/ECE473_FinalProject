"""Extension A2 data collection (feasibility pilot and bounded collection).

Sources (all public, no API key):
  * Polygon JSON-RPC (config.yaml onchain.rpc_urls; drpc public endpoint):
      - eth_getTransactionByHash for a wallet's own fill transactions; the exchange calldata
        contains the signed Order structs (maker, signer, signatureType). The exchange only
        accepts a POLY_PROXY / POLY_GNOSIS_SAFE order if maker == CREATE2(signer) from the
        Polymarket factory, so a successful fill is contract-enforced evidence that `signer`
        controlled `maker` at that block.
      - eth_getCode / eth_call owner() for contract makers (deposit wallets / ERC-1271).
      - eth_getLogs probe for ERC-20 Transfer evidence (financial relationships).
  * Polymarket Gamma API GET /public-profile?address=... : only STRUCTURAL fields are kept
    (createdAt, proxyWallet present, users[].id, users[].creator/mod flags). Free-text and image
    fields (name, pseudonym, bio, profileImage, xUsername, ...) are dropped at read time and never
    stored.

Privacy: every pair-level / address-level artifact is written under data/a2_private/ (gitignored).
Only aggregate counts go to output/report_extensions/a2/.

Usage:
  python src/ext_a2_collect.py pilot [N]      # stratified pilot of N wallets (default 100)
  python src/ext_a2_collect.py collect        # bounded collection over the A2 wallet universe
"""
from __future__ import annotations

import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
PRIV = ROOT / "data" / "a2_private"
OUT = ROOT / "output" / "report_extensions" / "a2"
CACHE = ROOT / "output" / "report_extensions" / "cache"
RPC = "https://polygon.drpc.org"
GAMMA = "https://gamma-api.polymarket.com/public-profile"
SEED = 20261208
DEPOSIT_WALLET_LAUNCH = pd.Timestamp("2026-05-04", tz="UTC").timestamp()

EXCHANGE_VERSION = {
    "0x4bfb41d5b3570defd03c39a9a4d8de6bd8b8982e": "v1", "0xc5d563a36ae78145c45a50134d48a1215220f80a": "v1",
    "0xe111180000d2663c0091e4f400237545b87b996b": "v2", "0xe2222d279d744050d28e00520010520000310f59": "v2",
    # Operator wrappers (fee modules) that forward v1 Order structs to the v1 exchanges. Verified in the
    # pilot: their transactions succeed and the OrderFilled logs are emitted by the v1 exchange contracts.
    "0xb768891e3130f6df18214ac804d4db76c2c37730": "v1", "0xe3f18acc55091e2c48d883fc8c8413319d4ab7b0": "v1",
}
# word offset of signatureType / side relative to the `maker` word inside an Order tuple
LAYOUT = {"v1": {"signer": 1, "side": 9, "sigtype": 10}, "v2": {"signer": 1, "side": 5, "sigtype": 6}}
STRUCTURAL_PROFILE_FIELDS = ("createdAt", "proxyWallet", "users", "verifiedBadge", "displayUsernamePublic")

_lock = threading.Lock()
STATS = {"rpc_calls": 0, "rpc_errors": 0, "rpc_seconds": 0.0, "gamma_calls": 0, "gamma_errors": 0, "gamma_seconds": 0.0}


def _cached(path: Path, fetch):
    if path.exists():
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:  # partial write from an interrupted run: refetch
            pass
    val = fetch()
    if val is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(val))
        tmp.replace(path)  # atomic: concurrent readers never see a partial file
    return val


def rpc(method: str, params: list, retries: int = 5):
    delay = 1.0
    for _ in range(retries):
        t0 = time.time()
        try:
            r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=40)
            j = r.json()
            with _lock:
                STATS["rpc_calls"] += 1
                STATS["rpc_seconds"] += time.time() - t0
            if "error" not in j:
                return j.get("result")
            msg = str(j["error"])
        except Exception as e:  # network / decode
            msg = repr(e)
        with _lock:
            STATS["rpc_errors"] += 1
        if "execution reverted" in msg:
            return {"reverted": True}
        time.sleep(delay)
        delay *= 2
    return None


def gamma_profile(addr: str):
    t0 = time.time()
    try:
        r = requests.get(GAMMA, params={"address": addr}, timeout=30)
        with _lock:
            STATS["gamma_calls"] += 1
            STATS["gamma_seconds"] += time.time() - t0
        if r.status_code == 404:
            return {"_status": 404}
        if r.status_code != 200:
            with _lock:
                STATS["gamma_errors"] += 1
            return None
        j = r.json()
        keep = {k: j.get(k) for k in STRUCTURAL_PROFILE_FIELDS}
        keep["proxyWallet"] = (keep["proxyWallet"] or "").lower() or None
        keep["users"] = [{k: u.get(k) for k in ("id", "creator", "mod")} for u in (j.get("users") or [])]
        keep["_status"] = 200
        return keep
    except Exception:
        with _lock:
            STATS["gamma_errors"] += 1
        return None


def decode_orders(inp: str, exchange: str) -> list[dict]:
    """Find every Order tuple in exchange calldata by structural validation.

    A word w[i] is accepted as `maker` when w[i+signer] is address-shaped, side in {0,1},
    signatureType in {0,1,2,3}, and the EOA / 1271 rule (signer == maker) holds for types 0 and 3.
    """
    ver = EXCHANGE_VERSION.get(exchange)
    if ver is None or not inp or len(inp) < 10:
        return []
    L = LAYOUT[ver]
    body = inp[10:]
    w = [body[64 * i:64 * (i + 1)] for i in range(len(body) // 64)]
    out = []
    for i in range(1, len(w) - L["sigtype"]):
        m, s = w[i], w[i + L["signer"]]
        # address words: 12 zero bytes of padding and a value far above any small integer field
        if m[:24] != "0" * 24 or s[:24] != "0" * 24 or int(m, 16) < 2 ** 96 or int(s, 16) < 2 ** 96:
            continue
        side, st = int(w[i + L["side"]], 16), int(w[i + L["sigtype"]], 16)
        if side not in (0, 1) or st not in (0, 1, 2, 3):
            continue
        maker, signer = "0x" + m[24:], "0x" + s[24:]
        if st in (0, 3) and maker != signer:
            continue
        out.append({"maker": maker, "signer": signer, "sigtype": st, "side": side, "version": ver})
    return out


def wallet_tx_sample(wallets: pd.Index) -> pd.DataFrame:
    ex = pd.read_csv(ROOT / "data" / "processed" / "corrected" / "phase1b.v1" / "nonus" / "executions.csv.gz",
                     usecols=["wallet", "tx_hash", "timestamp"], dtype={"wallet": str, "tx_hash": str})
    ex["wallet"] = ex["wallet"].str.lower()
    ex = ex[ex["wallet"].isin(set(wallets))].sort_values("timestamp")
    first = ex.groupby("wallet").head(1).assign(which="first")
    last = ex.groupby("wallet").tail(1).assign(which="last")
    return pd.concat([first, last]).drop_duplicates(["wallet", "tx_hash"])


def process_wallet(wallet: str, txs: pd.DataFrame) -> dict:
    rec = {"wallet": wallet, "tx": []}
    for t in txs.itertuples():
        tx = _cached(PRIV / "rpc" / "tx" / f"{t.tx_hash}.json", lambda: rpc("eth_getTransactionByHash", [t.tx_hash]))
        if not tx or "input" not in tx:
            rec["tx"].append({"which": t.which, "ts": t.timestamp, "status": "missing"})
            continue
        orders = [o for o in decode_orders(tx["input"], (tx.get("to") or "").lower()) if o["maker"] == wallet]
        rec["tx"].append({"which": t.which, "ts": float(t.timestamp), "block": tx.get("blockNumber"),
                          "exchange_version": EXCHANGE_VERSION.get((tx.get("to") or "").lower()),
                          "orders": orders, "status": "ok" if orders else "no_matching_order"})
        if orders and orders[0]["sigtype"] == 3:  # contract wallet: who owns it at this block?
            blk = tx.get("blockNumber")
            own = _cached(PRIV / "rpc" / "owner" / f"{wallet}_{blk}.json",
                          lambda: rpc("eth_call", [{"to": wallet, "data": "0x8da5cb5b"}, blk]))
            rec["tx"][-1]["owner_at_block"] = ("0x" + own[-40:]) if isinstance(own, str) and len(own) >= 42 else None
    code = _cached(PRIV / "rpc" / "code" / f"{wallet}.json", lambda: {"code_len": len(rpc("eth_getCode", [wallet, "latest"]) or "0x") // 2 - 1})
    rec["code_len_latest"] = code.get("code_len") if code else None
    rec["profile"] = _cached(PRIV / "gamma" / f"{wallet}.json", lambda: gamma_profile(wallet))
    return rec


def run(wallets: pd.Index, tag: str, workers: int = 4) -> list[dict]:
    txs = wallet_tx_sample(wallets)
    groups = dict(tuple(txs.groupby("wallet")))
    t0 = time.time()
    with ThreadPoolExecutor(workers) as pool:
        recs = list(pool.map(lambda w: process_wallet(w, groups.get(w, txs.iloc[:0])), list(wallets)))
    wall = time.time() - t0
    (PRIV / f"{tag}_records.json").write_text(json.dumps(recs))
    return recs, wall


def summarize(recs: list[dict], wall: float, n_universe: int, tag: str) -> dict:
    n = len(recs)
    st_first, st_last, owner_ok, change = [], [], 0, 0
    for r in recs:
        by = {t["which"]: t for t in r["tx"]}
        for k, lst in (("first", st_first), ("last", st_last)):
            t = by.get(k) or by.get("first")
            lst.append(t["orders"][0]["sigtype"] if t and t.get("orders") else None)
        sig = [t["orders"][0]["signer"] for t in r["tx"] if t.get("orders")]
        if len(set(sig)) > 1:
            change += 1
        owner_ok += any(t.get("owner_at_block") for t in r["tx"])
    vc = lambda xs: {str(k): int(v) for k, v in pd.Series(xs, dtype=object).fillna("undecoded").value_counts().items()}
    prof = [r["profile"] for r in recs]
    calls_per_wallet = (STATS["rpc_calls"] + STATS["gamma_calls"]) / max(n, 1)
    s = {
        "tag": tag, "wallets": n, "wall_seconds": round(wall, 1), "throughput_wallets_per_min": round(60 * n / max(wall, 1e-9), 1),
        "rpc": {k: (round(v, 1) if isinstance(v, float) else v) for k, v in STATS.items()},
        "signature_type_first_tx": vc(st_first), "signature_type_last_tx": vc(st_last),
        "wallets_with_signer_change_between_first_and_last_tx": change,
        "contract_wallets_owner_recovered_at_block": int(owner_ok),
        "contract_code_at_latest": vc(["contract" if (r.get("code_len_latest") or 0) > 0 else "eoa_or_undeployed" for r in recs]),
        "profile_status": vc([(p or {}).get("_status", "error") for p in prof]),
        "profile_has_createdAt": int(sum(bool((p or {}).get("createdAt")) for p in prof)),
        "profile_users_len": vc([len((p or {}).get("users") or []) for p in prof]),
        "profile_proxyWallet_equals_wallet": int(sum((p or {}).get("proxyWallet") == r["wallet"] for p, r in zip(prof, recs))),
        "projected_universe_wallets": n_universe,
        "projected_calls": int(calls_per_wallet * n_universe),
        "projected_minutes_at_pilot_rate": round(n_universe / max(60 * n / max(wall, 1e-9), 1e-9), 1),
        "retrieved_utc": pd.Timestamp.utcnow().isoformat(),
        "endpoints": {"rpc": RPC, "gamma": GAMMA},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    prev = OUT / f"a2_{tag}_manifest.json"
    if STATS["rpc_calls"] + STATS["gamma_calls"] == 0 and prev.exists():  # fully cached rerun: keep measured throughput
        old = json.loads(prev.read_text())
        for k in ("wall_seconds", "throughput_wallets_per_min", "rpc", "projected_calls", "projected_minutes_at_pilot_rate", "retrieved_utc"):
            s[k] = old.get(k, s[k])
    (OUT / f"a2_{tag}_manifest.json").write_text(json.dumps(s, indent=1))
    return s


def universe() -> pd.DataFrame:
    c = pd.read_csv(CACHE / "Non-US_b_cohorts.csv.gz", index_col=0)
    c.index = c.index.astype(str).str.lower()
    return c[c["active"].astype(bool) & c["cohort"].notna()]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    U = universe()
    if cmd == "pilot":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 100
        rng = np.random.default_rng(SEED)
        U = U.assign(era=np.where(U["first_ts"] >= DEPOSIT_WALLET_LAUNCH, "post_deposit_wallet", "pre"))
        strata = U.groupby(["cohort", "era"])
        pick = []
        for _, g in strata:  # proportional allocation, >= 5 per stratum
            k = max(5, int(round(n * len(g) / len(U))))
            pick += list(rng.choice(g.index.to_numpy(), size=min(k, len(g)), replace=False))
        recs, wall = run(pd.Index(pick), "pilot")
        print(json.dumps(summarize(recs, wall, len(U), "pilot"), indent=1))
    elif cmd == "collect":
        recs, wall = run(U.index, "full", workers=6)
        print(json.dumps(summarize(recs, wall, len(U), "full"), indent=1))
