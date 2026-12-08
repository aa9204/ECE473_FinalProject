"""Extension A2, Priority 2: on-chain financial evidence (stablecoin transfers) via Alchemy.

Source: alchemy_getAssetTransfers (Polygon mainnet), ERC-20 transfers of the collateral/stablecoins
(USDC.e, native USDC, pUSD), both directions, paginated (1,000 per page; capped, truncation
recorded). The API key is read from data/a2_private/api_keys.env (gitignored) or the environment and
is never printed or written anywhere.

Raw transfers are cached per wallet under data/a2_private/transfers/ (gitignored). Only aggregate
statistics leave that folder.

Usage:
  python src/ext_a2_financial.py pilot     # the 99 Extension A2 pilot wallets
  python src/ext_a2_financial.py collect   # the full A2 wallet universe
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
PRIV = ROOT / "data" / "a2_private"
OUT = ROOT / "output" / "report_extensions" / "a2"
TOKENS = {  # Polygon stablecoin / collateral contracts
    "0x2791bca1f2de4661ed88a30c99a7a9449aa84174": "USDC.e",
    "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359": "USDC",
    "0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb": "pUSD",
}
PAGE_CAP = 10
_lock = threading.Lock()
STATS = {"calls": 0, "errors": 0, "rate_limited": 0, "seconds": 0.0, "truncated_wallet_dirs": 0}


def _key() -> str:
    k = os.environ.get("ALCHEMY_API_KEY")
    f = PRIV / "api_keys.env"
    if not k and f.exists():
        for line in f.read_text().splitlines():
            if line.strip().startswith("ALCHEMY_API_KEY="):
                k = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not k:
        raise SystemExit("ALCHEMY_API_KEY not found (data/a2_private/api_keys.env or environment)")
    return k


URL = None


def call(params: dict) -> dict | None:
    delay = 1.0
    for _ in range(7):
        t0 = time.time()
        try:
            r = requests.post(URL, json={"jsonrpc": "2.0", "id": 1, "method": "alchemy_getAssetTransfers", "params": [params]}, timeout=60)
            with _lock:
                STATS["calls"] += 1
                STATS["seconds"] += time.time() - t0
            if r.status_code == 429:
                with _lock:
                    STATS["rate_limited"] += 1
                time.sleep(delay)
                delay = min(delay * 2, 8.0)
                continue
            j = r.json()
            if "result" in j:
                return j["result"]
        except Exception:
            pass
        with _lock:
            STATS["errors"] += 1
        time.sleep(delay)
        delay = min(delay * 2, 8.0)
    return None


def wallet_transfers(wallet: str) -> dict:
    path = PRIV / "transfers" / f"{wallet}.json"
    if path.exists():
        return json.loads(path.read_text())
    out = {"wallet": wallet, "in": [], "out": [], "truncated": {}, "complete": True}
    for direction, field in (("in", "toAddress"), ("out", "fromAddress")):
        page, n = None, 0
        while True:
            p = {"fromBlock": "0x0", "toBlock": "latest", field: wallet, "category": ["erc20"],
                 "contractAddresses": list(TOKENS), "maxCount": "0x3e8", "withMetadata": True, "excludeZeroValue": True}
            if page:
                p["pageKey"] = page
            res = call(p)
            if res is None:
                out["complete"] = False
                break
            for t in res.get("transfers", []):
                out[direction].append({"hash": t.get("hash"), "from": (t.get("from") or "").lower(), "to": (t.get("to") or "").lower(),
                                       "token": TOKENS.get(((t.get("rawContract") or {}).get("address") or "").lower(), "other"),
                                       "value": t.get("value"), "block": t.get("blockNum"),
                                       "ts": (t.get("metadata") or {}).get("blockTimestamp")})
            page, n = res.get("pageKey"), n + 1
            if not page:
                break
            if n >= PAGE_CAP:
                out["truncated"][direction] = True
                with _lock:
                    STATS["truncated_wallet_dirs"] += 1
                break
    if out["complete"]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out))
    return out


def wallet_funding(wallet: str) -> dict:
    """Earliest 100 incoming stablecoin transfers (ascending): initial funding evidence. One call."""
    path = PRIV / "funding" / f"{wallet}.json"
    if path.exists():
        return json.loads(path.read_text())
    res = call({"fromBlock": "0x0", "toBlock": "latest", "toAddress": wallet, "category": ["erc20"], "order": "asc",
                "contractAddresses": list(TOKENS), "maxCount": "0x64", "withMetadata": True, "excludeZeroValue": True})
    if res is None:
        return {"wallet": wallet, "complete": False, "in": []}
    out = {"wallet": wallet, "complete": True, "more": bool(res.get("pageKey")),
           "in": [{"hash": t.get("hash"), "from": (t.get("from") or "").lower(),
                   "token": TOKENS.get(((t.get("rawContract") or {}).get("address") or "").lower(), "other"),
                   "value": t.get("value"), "block": t.get("blockNum"), "ts": (t.get("metadata") or {}).get("blockTimestamp")}
                  for t in res.get("transfers", [])]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out))
    return out


def pair_transfers(a: str, b: str) -> dict:
    """All stablecoin transfers a->b and b->a (two calls; pages capped)."""
    path = PRIV / "pairs" / f"{a}_{b}.json"
    if path.exists():
        return json.loads(path.read_text())
    out = {"a": a, "b": b, "complete": True, "transfers": []}
    for f, t in ((a, b), (b, a)):
        page, n = None, 0
        while True:
            p = {"fromBlock": "0x0", "toBlock": "latest", "fromAddress": f, "toAddress": t, "category": ["erc20"],
                 "contractAddresses": list(TOKENS), "maxCount": "0x3e8", "withMetadata": True, "excludeZeroValue": True}
            if page:
                p["pageKey"] = page
            res = call(p)
            if res is None:
                out["complete"] = False
                break
            out["transfers"] += [{"hash": x.get("hash"), "from": f, "to": t, "value": x.get("value"),
                                  "ts": (x.get("metadata") or {}).get("blockTimestamp")} for x in res.get("transfers", [])]
            page, n = res.get("pageKey"), n + 1
            if not page or n >= 3:
                break
    if out["complete"]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out))
    return out


def run_funding(wallets: list[str], tag: str) -> None:
    t0 = time.time()
    with ThreadPoolExecutor(3) as pool:
        recs = list(pool.map(wallet_funding, wallets))
    wall = time.time() - t0
    s = {"tag": f"funding_{tag}", "wallets": len(recs), "complete": int(sum(r["complete"] for r in recs)),
         "with_any_incoming": int(sum(bool(r["in"]) for r in recs)), "wall_seconds": round(wall, 1),
         "api": {k: (round(v, 1) if isinstance(v, float) else v) for k, v in STATS.items()},
         "retrieved_utc": pd.Timestamp.now("UTC").isoformat(), "endpoint": "alchemy_getAssetTransfers (polygon-mainnet)"}
    if STATS["calls"]:
        (OUT / f"a2_financial_funding_{tag}_manifest.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


def run_pairs(pairs: list[tuple[str, str]], tag: str) -> None:
    t0 = time.time()
    with ThreadPoolExecutor(3) as pool:
        recs = list(pool.map(lambda ab: pair_transfers(*ab), pairs))
    s = {"tag": f"pairs_{tag}", "pairs": len(recs), "complete": int(sum(r["complete"] for r in recs)),
         "wall_seconds": round(time.time() - t0, 1), "api": {k: (round(v, 1) if isinstance(v, float) else v) for k, v in STATS.items()},
         "retrieved_utc": pd.Timestamp.now("UTC").isoformat()}
    if STATS["calls"]:
        (OUT / f"a2_financial_pairs_{tag}_manifest.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


def main(tag: str) -> None:
    global URL
    URL = f"https://polygon-mainnet.g.alchemy.com/v2/{_key()}"
    if tag == "pilot":
        wallets = [r["wallet"] for r in json.loads((PRIV / "pilot_records.json").read_text())]
    else:
        c = pd.read_csv(ROOT / "output" / "report_extensions" / "cache" / "Non-US_b_cohorts.csv.gz", index_col=0)
        c.index = c.index.astype(str).str.lower()
        wallets = list(c[c["active"].astype(bool) & c["cohort"].notna()].index)
    t0 = time.time()
    with ThreadPoolExecutor(4) as pool:
        recs = list(pool.map(wallet_transfers, wallets))
    wall = time.time() - t0
    n_in = [len(r["in"]) for r in recs]
    n_out = [len(r["out"]) for r in recs]
    s = {"tag": tag, "wallets": len(recs), "complete": int(sum(r["complete"] for r in recs)),
         "wall_seconds": round(wall, 1), "wallets_per_min": round(60 * len(recs) / max(wall, 1e-9), 1),
         "api": {k: (round(v, 1) if isinstance(v, float) else v) for k, v in STATS.items()},
         "transfers_in_median": float(pd.Series(n_in).median()), "transfers_in_p90": float(pd.Series(n_in).quantile(.9)),
         "transfers_out_median": float(pd.Series(n_out).median()), "transfers_out_p90": float(pd.Series(n_out).quantile(.9)),
         "wallets_truncated": int(sum(bool(r["truncated"]) for r in recs)),
         "retrieved_utc": pd.Timestamp.now("UTC").isoformat(), "endpoint": "alchemy_getAssetTransfers (polygon-mainnet)",
         "tokens": TOKENS, "page_cap": PAGE_CAP}
    if STATS["calls"] == 0 and (OUT / f"a2_financial_{tag}_manifest.json").exists():
        return print("fully cached; manifest kept")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"a2_financial_{tag}_manifest.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


def universe() -> list[str]:
    c = pd.read_csv(ROOT / "output" / "report_extensions" / "cache" / "Non-US_b_cohorts.csv.gz", index_col=0)
    c.index = c.index.astype(str).str.lower()
    return list(c[c["active"].astype(bool) & c["cohort"].notna()].index)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    if cmd in ("funding", "pairs"):
        URL = f"https://polygon-mainnet.g.alchemy.com/v2/{_key()}"
    if cmd == "funding":
        run_funding(universe(), "full")
    elif cmd == "pairs":  # pair list (private) produced by ext_a2_track1.py
        pl = pd.read_csv(PRIV / "pairs_to_query.csv")
        run_pairs(list(zip(pl["wallet_a"], pl["wallet_b"])), "full")
    else:
        main(cmd)
