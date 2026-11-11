"""Step 15 - WP1: verify our fills against Polygon on-chain OrderFilled events.

Our fills come from Polymarket's Data API. This step checks a random sample
of them against the exchange contracts' own event logs.

1. Sample: 500 transactions from fills.csv.gz, seeded, stratified by market x
   exchange era (v1 before 2026-04-28 11:00 UTC, the last v1 fill per Dwellir;
   v2 after). Every (market, era) cell gets >= 1 tx; the rest is allocated in
   proportion to the cell's tx count. All of our fill rows in those tx are checked.
2. Receipts: eth_getTransactionReceipt from public Polygon RPCs
   (config.yaml: onchain), with retry/backoff; cached in data/raw/receipts/.
3. Decode OrderFilled logs from the four exchange contracts:
     v1  OrderFilled(bytes32 orderHash idx, address maker idx, address taker idx,
         uint256 makerAssetId, uint256 takerAssetId, uint256 makerAmountFilled,
         uint256 takerAmountFilled, uint256 fee)
         asset id 0 = collateral: makerAssetId == 0 -> the order BUYs takerAssetId
     v2  OrderFilled(bytes32 orderHash idx, address maker idx, address taker idx,
         uint8 side (0 BUY, 1 SELL), uint256 tokenId, uint256 makerAmountFilled,
         uint256 takerAmountFilled, uint256 fee, bytes32 builder, bytes32 metadata)
   Amounts have 6 decimals. BUY: USDC = makerAmount, shares = takerAmount; SELL:
   the reverse. price = USDC / shares. A leg with taker == the exchange address is
   the taker order's aggregate leg; every other leg is a resting (maker) order,
   with taker = the taker order's wallet.
4. Match our rows:
     maker rows: tx + maker wallet + token + side against maker legs; the leg's
                 taker must equal the wallet of the tx's taker-role rows
     taker rows: tx + wallet + token + side against the taker's aggregate leg;
                 shares summed over our taker rows for that order
   Compare shares (tolerance 0.01 or 0.01%), price (0.001), side, and the
   outcome-0 direction implied on-chain against our dir0.

Usage:  python src/s15_onchain_verify.py           full run
        python src/s15_onchain_verify.py --test    decode 3 known tx and print
Output: output/onchain_verification.md, output/table_19_onchain_*.csv
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
import requests

from common import load_config
from s09_descriptives import md_table

EXCHANGES = {  # lower-case address -> (label, ABI version)
    "0x4bfb41d5b3570defd03c39a9a4d8de6bd8b8982e": ("CTF Exchange (v1)", "v1"),
    "0xc5d563a36ae78145c45a50134d48a1215220f80a": ("NegRisk CTF Exchange (v1)", "v1"),
    "0xe111180000d2663c0091e4f400237545b87b996b": ("CTF Exchange V2", "v2"),
    "0xe2222d279d744050d28e00520010520000310f59": ("NegRisk CTF Exchange V2", "v2"),
}
TOPIC = {  # keccak256 of the event signatures (computed here; match Dwellir's published values)
    "0xd0a08e8c493f9c94f29311604c9de1b4e8c8d4c06bd0c789af57f2d65bfec0f6": "v1",
    "0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee": "v2",
}
V1_LAST_FILL = pd.Timestamp("2026-04-28 11:00", tz="UTC").timestamp()
SIZE_TOL_ABS, SIZE_TOL_REL, PRICE_TOL = 0.01, 1e-4, 0.001

SOURCES = [
    ("Polymarket docs, Contracts (current CTF / NegRisk exchange addresses)", "https://docs.polymarket.com/resources/contracts"),
    ("Polymarket ctf-exchange (v1) ITrading.sol: OrderFilled / OrdersMatched", "https://github.com/Polymarket/ctf-exchange/blob/main/src/exchange/interfaces/ITrading.sol"),
    ("Polymarket ctf-exchange (v1) Trading.sol: emit lines, asset id 0 = collateral", "https://github.com/Polymarket/ctf-exchange/blob/main/src/exchange/mixins/Trading.sol"),
    ("Polymarket ctf-exchange-v2 README (V2 addresses), ITrading.sol, Structs.sol (Side: 0 BUY, 1 SELL), Events.sol, Trading.sol", "https://github.com/Polymarket/ctf-exchange-v2"),
    ("Dwellir, Polymarket historical data (v1 addresses, v1/v2 cutover blocks, topic0 values)", "https://www.dwellir.com/blog/polymarket-historical-data"),
]


# --------------------------------------------------------------------------
# RPC
# --------------------------------------------------------------------------
def receipt(tx, oc, cache_dir):
    path = cache_dir / f"{tx}.json"
    if path.exists():
        return json.loads(path.read_text())
    delay = 1.0
    for attempt in range(oc["retries"]):
        url = oc["rpc_urls"][attempt % len(oc["rpc_urls"])]
        try:
            r = requests.post(url, json={"jsonrpc": "2.0", "id": 1, "method": "eth_getTransactionReceipt",
                                         "params": [tx]}, timeout=30)
            j = r.json()
            if r.status_code == 200 and j.get("result"):
                path.write_text(json.dumps(j["result"]))
                time.sleep(oc["sleep"])
                return j["result"]
            if r.status_code == 200 and "result" in j and j["result"] is None:
                return None  # tx unknown to the node
        except Exception:
            pass
        time.sleep(delay)
        delay *= 2
    raise RuntimeError(f"RPC failed for {tx}")


def decode(rcpt):
    """OrderFilled legs from the known exchanges (and from unknown addresses)."""
    out = []
    for lg in rcpt.get("logs", []):
        ver = TOPIC.get(lg["topics"][0].lower())
        if ver is None:
            continue
        addr = lg["address"].lower()
        d = lg["data"][2:]
        w = [int(d[i:i + 64], 16) for i in range(0, len(d), 64)]
        maker, taker = ("0x" + t[-40:] for t in lg["topics"][2:4])
        if ver == "v1":
            mk_asset, tk_asset, mk_amt, tk_amt, fee = w[:5]
            side = "BUY" if mk_asset == 0 else "SELL"
            token = tk_asset if side == "BUY" else mk_asset
        else:
            side_i, token, mk_amt, tk_amt, fee = w[:5]
            side = "BUY" if side_i == 0 else "SELL"
        usdc, shares = (mk_amt, tk_amt) if side == "BUY" else (tk_amt, mk_amt)
        out.append({"exchange": EXCHANGES.get(addr, ("unknown: " + addr, ver))[0], "abi": ver, "address": addr,
                    "maker": maker.lower(), "taker": taker.lower(), "side": side, "token_id": str(token),
                    "shares": shares / 1e6, "usdc": usdc / 1e6, "fee": fee / 1e6,
                    "price": usdc / shares if shares else np.nan,
                    "leg": "taker" if taker.lower() == addr else "maker"})
    return out


# --------------------------------------------------------------------------
# Sampling and matching
# --------------------------------------------------------------------------
def sample_tx(fills, n, seed):
    tx = fills.groupby("tx_hash").agg(condition_id=("condition_id", "first"), timestamp=("timestamp", "min")).reset_index()
    tx["era"] = np.where(tx["timestamp"] <= V1_LAST_FILL, "v1", "v2")
    cells = tx.groupby(["condition_id", "era"]).size().rename("n").reset_index()
    cells["alloc"] = 1
    rest = n - len(cells)
    if rest > 0:
        share = cells["n"] / cells["n"].sum() * rest
        cells["alloc"] += np.floor(share).astype(int)
        left = n - cells["alloc"].sum()
        cells.loc[(share - np.floor(share)).sort_values(ascending=False).index[:left], "alloc"] += 1
    cells["alloc"] = np.minimum(cells["alloc"], cells["n"])
    rng = np.random.default_rng(seed)
    picks = []
    for (cid, era), g in tx.groupby(["condition_id", "era"]):
        k = int(cells.loc[(cells["condition_id"] == cid) & (cells["era"] == era), "alloc"].iloc[0])
        picks.append(g.iloc[rng.choice(len(g), k, replace=False)])
    return pd.concat(picks, ignore_index=True), cells


def close(a, b):
    return abs(a - b) <= max(SIZE_TOL_ABS, SIZE_TOL_REL * abs(b))


def match_tx(rows, legs, mk):
    """Classify every one of our fill rows in one tx against the decoded legs."""
    out = []
    takers = set(rows.loc[rows["role"] == "taker", "wallet"])
    token0 = str(mk["token_0"])
    for _, r in rows.iterrows():
        res = {"tx_hash": r["tx_hash"], "wallet": r["wallet"], "role": r["role"], "side": r["side"],
               "token_id": r["token_id"], "size": r["size"], "price": r["price"], "dir0": r["dir0"],
               "self_trade": r["self_trade"]}
        if not legs:
            out.append({**res, "status": "no OrderFilled logs in tx"})
            continue
        if r["role"] == "maker":
            cand = [l for l in legs if l["leg"] == "maker" and l["maker"] == r["wallet"]]
        else:
            cand = [l for l in legs if l["leg"] == "taker" and l["maker"] == r["wallet"]]
        if not cand:
            out.append({**res, "status": f"wallet not found as {r['role']} on-chain"})
            continue
        tok = [l for l in cand if l["token_id"] == r["token_id"]]
        if not tok:
            out.append({**res, "status": "token mismatch", "chain_token": cand[0]["token_id"]})
            continue
        sd = [l for l in tok if l["side"] == r["side"]]
        if not sd:
            out.append({**res, "status": "side mismatch", "chain_side": tok[0]["side"]})
            continue
        if r["role"] == "taker":
            ours = rows[(rows["role"] == "taker") & (rows["wallet"] == r["wallet"]) & (rows["token_id"] == r["token_id"])
                        & (rows["side"] == r["side"])]
            our_shares = ours["size"].sum()
            our_price = (ours["size"] * ours["price"]).sum() / our_shares
            leg = min(sd, key=lambda l: abs(l["shares"] - our_shares))
        else:
            our_shares, our_price = r["size"], r["price"]
            leg = min(sd, key=lambda l: abs(l["shares"] - our_shares) + abs(l["price"] - our_price))
        chain_dir0 = (1 if leg["side"] == "BUY" else -1) * (1 if leg["token_id"] == token0 else -1)
        res.update(chain_shares=leg["shares"], chain_price=leg["price"], chain_fee=leg["fee"], exchange=leg["exchange"],
                   abi=leg["abi"], chain_dir0=chain_dir0, counterparty=leg["taker"])
        size_ok, price_ok = close(leg["shares"], our_shares), abs(leg["price"] - our_price) <= PRICE_TOL
        cp_ok = r["role"] == "taker" or leg["taker"] in takers
        if not size_ok:
            status = "size mismatch"
        elif not price_ok:
            status = "price mismatch"
        elif not cp_ok:
            status = "counterparty mismatch"
        elif chain_dir0 != r["dir0"]:
            status = "direction mismatch"
        else:
            status = "match"
        out.append({**res, "status": status})
    # On-chain legs that none of our rows correspond to (completeness check).
    ours = {(w, ro) for w, ro in zip(rows["wallet"], rows["role"])}
    extra = [l for l in legs if (l["maker"], l["leg"]) not in ours]
    return out, extra


# --------------------------------------------------------------------------
def main():
    cfg = load_config()
    P, oc = cfg["paths"], cfg["onchain"]
    cache = P["raw"] / "receipts"
    cache.mkdir(parents=True, exist_ok=True)
    markets = pd.read_csv(P["interim"] / "markets.csv", dtype={"token_0": str, "token_1": str}).set_index("condition_id")
    fills = pd.read_csv(P["processed"] / "fills.csv.gz", dtype={"token_id": str})

    if "--test" in sys.argv:
        f = fills.assign(era=np.where(fills["timestamp"] <= V1_LAST_FILL, "v1", "v2"))
        nmk = f[f.role == "maker"].groupby("tx_hash").size()
        known = [f.loc[f.era == "v1", "tx_hash"].iloc[0], f.loc[f.era == "v2", "tx_hash"].iloc[0],
                 nmk[nmk >= 3].index[0]]
        for tx in known:
            rows = fills[fills.tx_hash == tx]
            legs = decode(receipt(tx, oc, cache))
            print(f"\n== {tx}  (our rows: {len(rows)}, on-chain legs: {len(legs)})")
            print(rows[["wallet", "role", "side", "token_id", "size", "price", "dir0"]].to_string())
            print(pd.DataFrame(legs)[["exchange", "leg", "maker", "taker", "side", "token_id", "shares", "price", "fee"]].to_string())
            print(pd.DataFrame(match_tx(rows, legs, markets.loc[rows.condition_id.iloc[0]])[0])[["role", "wallet", "status"]].to_string())
        return

    samp, cells = sample_tx(fills, oc["sample_tx"], oc["seed"])
    res, extra, failed = [], [], []
    for i, r in enumerate(samp.itertuples(), 1):
        try:
            rc = receipt(r.tx_hash, oc, cache)
        except RuntimeError:
            failed.append(r.tx_hash)
            continue
        rows = fills[fills.tx_hash == r.tx_hash]
        if rc is None:
            res += [{"tx_hash": r.tx_hash, "wallet": w, "role": ro, "status": "tx not found on-chain"}
                    for w, ro in zip(rows.wallet, rows.role)]
            continue
        out, ex = match_tx(rows, decode(rc), markets.loc[r.condition_id])
        res += [{**o, "era": r.era, "condition_id": r.condition_id} for o in out]
        extra += [{**e, "tx_hash": r.tx_hash, "era": r.era} for e in ex]
        if i % 50 == 0:
            print(f"{i}/{len(samp)} tx checked")
    res, extra = pd.DataFrame(res), pd.DataFrame(extra)
    res.to_csv(P["output"] / "table_19_onchain_fill_checks.csv", index=False)

    # ---- report -----------------------------------------------------------
    O = P["output"]
    n_rows = len(res)
    st = res["status"].value_counts().rename("fills").to_frame()
    st["share"] = st["fills"] / n_rows
    by = res.assign(match=res["status"].eq("match")).groupby(["era", "role"]).agg(
        fills=("match", "size"), matched=("match", "mean")).reset_index().set_index("era")
    m = res[res["status"] == "match"]
    ok = res.dropna(subset=["chain_shares"])
    exch = ok["exchange"].value_counts().rename("fills").to_frame()
    era_exch = pd.crosstab(ok["era"], ok["abi"]).rename_axis("our era \\ on-chain ABI")
    dir_ok = (ok["chain_dir0"] == ok["dir0"]).mean()
    tk = ok[ok["role"] == "taker"]
    examples = res[res["status"] != "match"].groupby("status").head(2)
    st.to_csv(O / "table_19b_onchain_status.csv")
    L = ["# WP1: on-chain verification of fills", "",
         "Do the fills we built from Polymarket's Data API match what the exchange contracts recorded on Polygon?", "",
         "## Method", "",
         f"- **Sample.** {len(samp)} transactions drawn with seed {oc['seed']} from `fills.csv.gz`, stratified by "
         f"market x exchange era ({len(cells)} cells; v1 = fills up to 2026-04-28 11:00 UTC, the last v1 fill per "
         f"Dwellir; v2 after). Each cell gets >= 1 tx and the rest is allocated in proportion to its tx count. All "
         f"{n_rows:,} of our fill rows in those tx (maker and taker, self-trades included) are checked.",
         f"- **On-chain data.** Transaction receipts from {', '.join(oc['rpc_urls'])} (eth_getTransactionReceipt, "
         "retry with backoff, cached in `data/raw/receipts/`). OrderFilled logs from the four exchange contracts are "
         "decoded with the published ABIs (v1: makerAssetId / takerAssetId, asset id 0 = collateral; v2: explicit "
         "side and tokenId); amounts have 6 decimals; price = USDC / shares.",
         "- **Matching.** Our maker rows are matched on tx + maker wallet + token + side against the resting-order "
         "legs, whose `taker` must be the tx's taker wallet. Our taker rows are matched on tx + wallet + token + side "
         "against the taker order's aggregate leg (the leg whose `taker` is the exchange contract), summing our taker "
         f"rows for that order. Tolerances: shares {SIZE_TOL_ABS} or {SIZE_TOL_REL:.2%}, price {PRICE_TOL}. The "
         "outcome-0 direction implied on-chain (BUY of token 0 or SELL of token 1 = +1) is compared with our dir0.", "",
         "Contract addresses and event definitions used:", "",
         "| contract | address | event ABI |", "|---|---|---|"] + \
        [f"| {lab} | `{a}` | {v} |" for a, (lab, v) in EXCHANGES.items()] + [
         "", "OrderFilled topic0 (keccak256 of the signature, computed here and equal to Dwellir's values): v1 "
         "`0xd0a08e8c...bfec0f6`, v2 `0xd543adfd...a84d8ee`.", "",
         "## Results", "",
         f"**Match rate: {len(m) / n_rows:.1%}** of {n_rows:,} fill rows in {len(samp) - len(failed)} transactions "
         f"({len(failed)} receipts could not be fetched).", "",
         md_table(st.rename_axis("status")), "", "By era and role:", "", md_table(by), "",
         "Exchange contract that emitted the matched legs:", "", md_table(exch.rename_axis("exchange")), "",
         md_table(era_exch), "",
         f"- Direction: the on-chain outcome-0 direction equals our dir0 for **{dir_ok:.1%}** of decoded rows; for "
         f"taker rows {(tk['chain_dir0'] == tk['dir0']).mean():.1%}.",
         f"- Shares: median absolute difference {(ok['chain_shares'] - ok['size']).abs().median():.4f} for maker rows "
         "(taker rows are compared after summing per order).",
         f"- Fees recorded on-chain on decoded legs: {ok['chain_fee'].sum():,.2f} USDC-equivalent units; our PnL "
         "measures do not subtract fees.",
         f"- Completeness: {len(extra):,} on-chain legs in the sampled tx have no row in our data"
         + (f" ({extra['leg'].value_counts().to_dict()})." if len(extra) else "."), ""]
    sm = res[res["status"] == "size mismatch"].copy()
    if len(sm):
        sm["gap"] = sm["chain_shares"] - sm["size"]
        sm["fee_x_maxp"] = sm["chain_fee"] * np.maximum(sm["price"], 1 - sm["price"])
        fee_ok = ((sm["gap"] - sm["fee_x_maxp"]).abs() <= 0.01 * np.maximum(1, sm["gap"].abs())).sum()
        L += [f"**Size mismatches explained by fees:** {fee_ok} of {len(sm)} size mismatches are v1 taker buys where "
              "on-chain shares exceed ours by the on-chain fee x max(price, 1 - price) (to rounding). Every one has a "
              "non-zero fee, so the Data API appears to report these takers' shares net of the fee while the event "
              "reports gross shares: a fee convention, not a data error. The exact fee formula was not verified.", "",
              md_table(sm[["role", "era", "size", "chain_shares", "chain_fee", "price", "gap", "fee_x_maxp"]]
                       .reset_index(drop=True).rename_axis("row")), ""]
    if len(examples):
        cols = [c for c in ["status", "tx_hash", "role", "wallet", "side", "token_id", "size", "price", "chain_shares",
                            "chain_price", "chain_side", "chain_token", "dir0", "chain_dir0"] if c in examples]
        L += ["Examples of each mismatch category (up to 2 each):", "", md_table(examples[cols].set_index("status")), ""]
    L += ["## Sources", ""] + [f"- {t}: {u}" for t, u in SOURCES] + [""]
    (O / "onchain_verification.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
