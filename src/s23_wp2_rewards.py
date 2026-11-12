"""Step 23 - POST HOC DIAGNOSTIC: do liquidity rewards / maker rebates change WP2?

Not pre-registered; appended to output/wp2_makers.md without changing its WP2 results.

Availability (checked 2026-11-11):
  * Per-market reward earnings: GET https://clob.polymarket.com/rewards/user ("Returns an
    array of user earnings per market for a provided day"; "Requires CLOB L2 Auth headers"),
    i.e. only the maker's own credentials can read it.
  * Public: GET https://data-api.polymarket.com/v2/activity?user=..&type=REWARD|MAKER_REBATE
    returns daily wallet-level payments (usdc_size, timestamp) with an EMPTY condition_id,
    so a payment cannot be tied to a market.
Hence rewards are bounded, not measured:
  * break-even: the per-share payment makers would need for mean RS_h = 0;
  * upper bound: ALL REWARD + MAKER_REBATE payments a wallet received while the sample was
    live, divided by its maker shares in the sample (assumes no other market earned them).
    Wallets covering 90% of the sample's maker shares are queried; others get 0.
  * H2.2 / H2.3 re-estimated with each fill's RS_h plus its wallet's upper-bound rate.

Payments are cached in data/raw/rewards/<wallet>__<type>.json (never re-downloaded).
Output: appended section in output/wp2_makers.md, table_20d_wp2_rewards.csv
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import pandas as pd
import requests

from common import load_config
from s09_descriptives import md_table
from s18_wp2_makers import maker_fills
from wp_common import SAMPLES, finish, fmt_specs, load_samples, mean_stat, verdict

API = "https://data-api.polymarket.com/v2/activity"
TYPES = ["REWARD", "MAKER_REBATE"]
COVER = 0.90
MARK = "\n## Post hoc diagnostic: maker liquidity rewards and rebates"


def fetch(wallet, typ, start, end, cache, sleep):
    path = cache / f"{wallet}__{typ}.json"
    if path.exists():
        return json.loads(path.read_text())
    rows, cursor = [], None
    while True:
        for attempt in range(10):  # survives short network / DNS outages
            try:
                params = {"user": wallet, "type": typ, "start": int(start), "end": int(end), "limit": 500}
                if cursor:
                    params["cursor"] = cursor  # the API pages by cursor only
                r = requests.get(API, params=params, timeout=30, headers={"User-Agent": "research-client/1.0"})
                if r.status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(min(2 ** attempt, 60))
        else:
            raise RuntimeError(f"activity fetch failed for {wallet} {typ}")
        j = r.json()
        page = j.get("data", []) if isinstance(j, dict) else j
        rows += [{"timestamp": x["timestamp"], "usdc": float(x.get("usdc_size") or 0)} for x in page]
        pg = (j.get("pagination") or {}) if isinstance(j, dict) else {}
        cursor = pg.get("next_cursor")
        if not pg.get("has_more") or not cursor or not page:
            break
        time.sleep(sleep)
    path.write_text(json.dumps(rows))
    time.sleep(sleep)
    return rows


def main():
    cfg = load_config()
    P, O = cfg["paths"], cfg["paths"]["output"]
    sim = "sim" in os.environ.get("PM_DATA_ROOT", "")
    cache = P["raw"] / "rewards"
    cache.mkdir(parents=True, exist_ok=True)
    data = load_samples(cfg)
    dec = pd.read_csv(O / "table_20a_wp2_decomposition.csv")
    rows, S_ = [], ["", MARK.strip(), "",
                    "**Post hoc diagnostic, not pre-registered.** The WP2 verdicts above are unchanged.", "",
                    "**Are rewards available?** Polymarket's per-market reward earnings endpoint",
                    "(`GET https://clob.polymarket.com/rewards/user`, documented at",
                    "https://docs.polymarket.com/api-reference/rewards/get-earnings-for-user-by-date) \"Requires CLOB L2 Auth",
                    "headers\", so only each maker can read its own. The public activity feed",
                    "(`GET https://data-api.polymarket.com/v2/activity`, type `REWARD` or `MAKER_REBATE`, see",
                    "https://docs.polymarket.com/api-reference/data-api/overview) does return daily payments per wallet, but",
                    "every such row has an empty `condition_id`: payments cannot be attributed to a market. So rewards can",
                    "only be bounded here.", "",
                    f"**Method.** Break-even = the per-share payment that would make the mean realized spread zero. Upper "
                    f"bound = all REWARD + MAKER_REBATE payments received by the wallets covering {COVER:.0%} of the sample's "
                    "maker shares, during the sample window (first sample fill to last resolution), divided by those "
                    "wallets' maker shares in the sample, i.e. as if every payment came from sample markets. H2.2 / H2.3 are "
                    "then re-estimated with each fill's realized spread plus its wallet's upper-bound rate.", ""]
    for s in [x for x in SAMPLES if x in data]:
        mf = maker_fills(data[s])
        sh = mf.groupby("wallet")["size"].sum().sort_values(ascending=False)
        top = sh[(sh.cumsum() / sh.sum()).shift(fill_value=0) < COVER]
        start, end = mf["timestamp"].min(), mf["resolution_ts"].max()
        pay = {}
        if not sim:
            for i, w in enumerate(top.index, 1):
                pay[w] = {t: sum(x["usdc"] for x in fetch(w, t, start, end, cache, cfg["collection"]["sleep"])) for t in TYPES}
                if i % 250 == 0:
                    print(f"{s}: {i}/{len(top)} wallets")
        p = pd.DataFrame(pay).T.reindex(top.index).fillna(0.0) if pay else pd.DataFrame(0.0, index=top.index, columns=TYPES)
        rate = (p.sum(axis=1) / top).rename("rate")  # USDC per maker share, upper bound
        ub = p.sum().sum() / top.sum()
        need = {h: -dec[(dec["sample"] == s) & (dec["statistic"] == f"RS_{h}")]["mean"].iloc[0] for h in ["1h", "24h", "res"]}
        rows.append({"sample": s, "wallets queried": len(top), "maker shares covered": top.sum() / sh.sum(),
                     "REWARD USDC": p["REWARD"].sum(), "MAKER_REBATE USDC": p["MAKER_REBATE"].sum(),
                     "upper bound (cents/share)": 100 * ub,
                     "break-even RS_1h (cents/share)": 100 * max(need["1h"], 0),
                     "break-even RS_res (cents/share)": 100 * max(need["res"], 0)})
        mf = mf.merge(rate, left_on="wallet", right_index=True, how="left").fillna({"rate": 0.0})
        for h in ["1h", "res"]:
            mf[f"RSR_{h}"] = mf[f"RS_{h}_ph"] + mf["rate"]
        for hid, h in [("H2.2", "1h"), ("H2.3", "res")]:
            r0 = mean_stat(mf, f"RS_{h}_ph", "size")
            r1 = mean_stat(mf, f"RSR_{h}", "size")
            tab = finish([{"specification": "WP2 primary (no rewards)", "role": "primary", **r0},
                          {"specification": "with upper-bound rewards", "role": "robustness", **r1}], +1)
            S_ += [f"**{s}, {hid} (mean RS_{h}, dollars per share):**", "", fmt_specs(tab), ""]
    t = pd.DataFrame(rows).set_index("sample")
    t.to_csv(O / "table_20d_wp2_rewards.csv")
    S_ += ["**Bounds:**", "", md_table(t, "{:,.3f}"), "",
           "Reading: if the upper bound is below break-even, rewards cannot make makers whole. If it is above, the",
           "data cannot rule out that rewards compensate makers, because the bound attributes every payment to sample",
           "markets." + (" (Simulated run: no payments fetched.)" if sim else ""), ""]
    path = O / "wp2_makers.md"
    txt = path.read_text().split(MARK)[0].rstrip("\n")
    path.write_text(txt + "\n" + "\n".join(S_))
    print("\n".join(S_))


if __name__ == "__main__":
    main()
