"""Simulated PRE-PERIOD markets for testing Design 2 (s14) offline.

Same mechanics and the SAME wallet addresses as simulate.py (informed wallets
trade the right way, late, in slices), but markets resolve Jan-Apr 2026, before
the simulated main sample. Writes, under $PM_DATA_ROOT (default ./sim):
  data/interim/markets_pre.csv   and   data/raw/trades/<cid>__*.jsonl
It never deletes or overwrites the main simulated files. Run simulate.py first.
NOTHING produced from this data is a finding.

Usage:  PM_DATA_ROOT=sim python src/simulate_pre.py
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("PM_DATA_ROOT", str(Path(__file__).resolve().parents[1] / "sim"))

import numpy as np
import pandas as pd

from common import append_jsonl, load_config, write_table
from simulate import N_INFORMED, N_MAKERS, N_NOISE, wallet

rng = np.random.default_rng(11)
N_MKT = 60
T0 = pd.Timestamp("2025-12-15", tz="UTC").timestamp()
CID_OFFSET = 10**6  # keeps condition ids distinct from simulate.py's


def price_path(start, end, outcome):
    t = np.arange(start, end + 600, 600)
    life = (t - start) / (end - start)
    drift = 0.5 + (outcome - 0.5) * 0.9 * life ** 2
    noise = np.cumsum(rng.normal(0, 0.006, len(t)))
    noise -= noise[-1] * life
    return t, np.clip(drift + noise, 0.02, 0.98)


def main(out_name="markets_pre.csv", n_mkt=N_MKT, t0=T0, span_days=70, cid_offset=CID_OFFSET,
         token_base=2 * 10**20, prices_name=None, check_pre=True, slug_prefix="sim-pre"):
    """Defaults reproduce the Design 2 pre-period sim; simulate_nonus.py passes others."""
    cfg = load_config()
    P = cfg["paths"]
    tdir = P["raw"] / "trades"
    tdir.mkdir(parents=True, exist_ok=True)
    informed = [wallet(i, "a") for i in range(N_INFORMED)]
    noise = [wallet(i, "b") for i in range(N_NOISE)]
    makers = [wallet(i, "c") for i in range(N_MAKERS)]

    mrows, prow = [], []
    for k in range(n_mkt):
        cid = f"0x{k + cid_offset:064x}"
        start = t0 + rng.uniform(0, span_days) * 86400
        end = start + rng.uniform(10, 40) * 86400
        outcome0 = int(rng.random() < 0.5)
        tok = (str(token_base + 2 * k), str(token_base + 2 * k + 1))
        t, p = price_path(start, end, outcome0)
        prow.append(pd.DataFrame({"condition_id": cid, "t": t.astype(int), "p": p.round(4)}))
        taker_rows, maker_rows = [], []
        tx_n = 0

        def emit(w, ts, direction, usdc_target, reduce=False):
            nonlocal tx_n
            tx_n += 1
            tx = f"0x{k + cid_offset:08x}{tx_n:056x}"
            p0 = float(np.clip(np.interp(ts, t, p) + direction * rng.uniform(0.002, 0.01), 0.01, 0.99))
            held_dir = -direction if reduce else direction
            token, oi, price = (tok[0], 0, p0) if held_dir > 0 else (tok[1], 1, 1 - p0)
            side = "SELL" if reduce else "BUY"
            size = round(usdc_target / price, 2)
            row = dict(transaction_hash=tx, timestamp=int(ts), condition_id=cid, asset=token,
                       outcome_index=oi, outcome=["Yes", "No"][oi], proxy_wallet=w, side=side,
                       size=size, price=round(price, 4))
            taker_rows.append(row)
            for q in rng.dirichlet(np.ones(rng.integers(1, 4))) * size:
                maker_rows.append({**row, "proxy_wallet": rng.choice(makers),
                                   "side": "SELL" if side == "BUY" else "BUY", "size": round(float(q), 2)})

        life_len = end - start
        for w in rng.choice(informed, size=rng.integers(8, 20), replace=False):
            if rng.random() < 0.15:
                continue
            d = (1 if outcome0 else -1) if rng.random() < 0.78 else (-1 if outcome0 else 1)
            ts0 = start + rng.beta(5, 1.4) * life_len * 0.98
            for s in rng.dirichlet(np.ones(rng.integers(4, 15))) * rng.lognormal(7, 0.8):
                ts0 = min(ts0 + rng.exponential(1800), end - 60)
                emit(w, ts0, d, s)
        for w in rng.choice(noise, size=rng.integers(60, 160), replace=False):
            d = rng.choice([-1, 1])
            ts = start + rng.uniform(0, 0.98) * life_len
            total = rng.lognormal(5, 1.0)
            for s in rng.dirichlet(np.ones(rng.integers(1, 3))) * total:
                emit(w, ts, d, s)
                ts = min(ts + rng.exponential(600), end - 60)
            if rng.random() < 0.2:
                emit(w, min(ts + rng.uniform(1, 48) * 3600, end - 60), -d, total * 0.4, reduce=True)

        for f in tdir.glob(f"{cid}*"):
            f.unlink()
        append_jsonl(taker_rows, tdir / f"{cid}__taker.jsonl")
        allr = taker_rows + maker_rows
        rng.shuffle(allr)
        append_jsonl(allr, tdir / f"{cid}__all.jsonl")
        (tdir / f"{cid}.done").touch()
        mrows.append(dict(condition_id=cid, market_id=k + cid_offset, slug=f"{slug_prefix}-{k}",
                          question=f"Sim pre-period market {k}?", category="sim", event_slug=None,
                          neg_risk=False, version="v1", n_outcomes=2, outcome_0="Yes", outcome_1="No",
                          token_0=tok[0], token_1=tok[1], winning_index=0 if outcome0 else 1,
                          start_ts=start, end_ts=end, closed_ts=end, volume_gamma=np.nan,
                          liquidity_gamma=np.nan, resolution_ts=end))

    markets = pd.DataFrame(mrows).sort_values("resolution_ts")
    if check_pre:
        assert markets["resolution_ts"].max() < pd.Timestamp("2026-05-01", tz="UTC").timestamp()
    write_table(markets, P["interim"] / out_name)
    if prices_name:
        write_table(pd.concat(prow), P["raw"] / prices_name)
    print(f"simulated {len(markets)} {out_name} markets under {os.environ['PM_DATA_ROOT']}")


if __name__ == "__main__":
    main()
