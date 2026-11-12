"""Step 25 - WP6 data: November 3, 2026 general-election markets (PREREGISTRATION.md Addendum 2).

s01 filters on a new Gamma query (closed, end date 2026-11-01 to 2026-11-30, volume
$50k-$50M), topic = race-level US House / Senate / governor general-election markets
(a US state or district named together with House, Senate, governor or a district code;
primaries, nominations, chamber control, national aggregates, multi-race combinations and
redistricting markets excluded), same seeded
draw and caps as s01. Trades via s02.pull(), prices via s03.fetch_window(), new files.

Usage:  python src/s25_wp6_collect.py [--from-raw] [--list-only]
        python src/s25_wp6_collect.py --statewide   POST HOC (deviation from Addendum 2): the
            race-level markets dropped ONLY by s01's by-date phrase rule (e.g. "... in 2026?")
            that closed on schedule -> data/interim/markets_ge_statewide.csv, same draw caps
Output: data/raw/markets_raw_ge.jsonl, data/interim/markets_ge.csv, funnel_ge.csv,
        data/raw/trades/<cid>__*.jsonl, data/raw/prices_ge.csv
"""
from __future__ import annotations

import json
import re
import sys

import pandas as pd

from common import load_config, write_table
from s01_collect_markets import apply_filters, fetch_closed_markets, to_row
from s02_collect_trades import pull
from s03_collect_prices import fetch_window

STATES = ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware", "Florida",
          "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine",
          "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska",
          "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Ohio",
          "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas",
          "Utah", "Vermont", "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming"]
ABBR = ["AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
        "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA",
        "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"]
STATE_RE = r"\b(" + "|".join(STATES) + r")\b"
DISTRICT_RE = r"\b(" + "|".join(ABBR) + r")-(\d{2}|AL)\b"
OFFICE_RE = r"\b(House|Senate|Senator|Governor|gubernatorial|congressional|district)\b"
EXCLUDE_RE = (r"\b(primary|primaries|nominee|nomination|control|majority|seats|popular vote|balance of power|"
              r"flip|margin|turnout|recount|concede|called|by \w+ \d+|sweep|map)\b|\band\b.*\bwin\b")
LO, HI = "2026-11-01T00:00:00Z", "2026-11-30T23:59:59Z"


def state_of(q):
    m = re.search(DISTRICT_RE, q)
    if m:
        return STATES[ABBR.index(m.group(1))]
    m = re.search(STATE_RE, q)
    return m.group(1) if m else None


def is_ge_race(q):
    return bool((re.search(DISTRICT_RE, q) or (re.search(STATE_RE, q) and re.search(OFFICE_RE, q, re.I)))
                and not re.search(EXCLUDE_RE, q, re.I))


def main():
    cfg = load_config()
    P, s = cfg["paths"], cfg["sample"]
    s.update(end_date_min=LO, end_date_max=HI, volume_max=50_000_000, topics={}, require_any_tags=[])
    raw = P["raw"] / "markets_raw_ge.jsonl"
    if "--from-raw" in sys.argv:
        markets = [json.loads(l) for l in open(raw) if l.strip()]
    else:
        markets = fetch_closed_markets(cfg, raw)
    df = pd.DataFrame([r for r in (to_row(m) for m in markets) if r]).drop_duplicates("condition_id")
    df = apply_filters(df, cfg)  # no topics configured: topic is assigned below
    df["topic"] = "general_election"
    ge = df["question"].map(is_ge_race)
    df.loc[df["drop_reason"] == "no topic match", "drop_reason"] = ""
    df.loc[(df["drop_reason"] == "") & ~ge, "drop_reason"] = "not a race-level US House/Senate/governor market"
    pool = df[df["drop_reason"] == ""].sample(frac=1, random_state=s["seed"])
    ev = pool["event_slug"].fillna(pool["condition_id"])
    over = ev.groupby(ev).cumcount() >= s["max_per_event"]
    df.loc[pool.index[over.to_numpy()], "drop_reason"] = f"not drawn (over {s['max_per_event']} per event)"
    pool = pool[~over.to_numpy()]
    over_t = pd.Series(range(len(pool)), index=pool.index) >= s["max_per_topic"]
    df.loc[over_t[over_t].index, "drop_reason"] = f"not drawn (over {s['max_per_topic']} per topic)"
    if "--statewide" in sys.argv:
        early = df["closed_hours_early"].abs()
        sw = df[(df["drop_reason"] == "not scheduled") & (df["by_date_phrase"] == 1) & (early.isna() | (early <= 48))
                & df["question"].map(is_ge_race)].copy()
        pool = sw.sample(frac=1, random_state=s["seed"])
        ev = pool["event_slug"].fillna(pool["condition_id"])
        kept = pool[(ev.groupby(ev).cumcount() < s["max_per_event"]).to_numpy()].sort_values("resolution_ts")
        kept = kept.reset_index(drop=True)
        kept["winning_index"] = kept["winning_index"].astype(int)
        kept["state"] = kept["question"].map(state_of)
        write_table(kept.drop(columns=["drop_reason"]), P["interim"] / "markets_ge_statewide.csv")
        print(f"{len(sw)} phrase-rule-only exclusions; {len(kept)} kept after the 3-per-event cap")
        print(kept[["state", "question", "volume_gamma"]].to_string())
        price_file = "prices_ge_statewide.csv"
    else:
        price_file = "prices_ge.csv"
    if "--statewide" in sys.argv and "--list-only" in sys.argv:
        return
    if "--statewide" in sys.argv:
        return download(cfg, kept, price_file)
    kept = df[df["drop_reason"] == ""].sort_values("resolution_ts").reset_index(drop=True)
    kept["winning_index"] = kept["winning_index"].astype(int)
    kept["state"] = kept["question"].map(state_of)
    write_table(kept.drop(columns=["drop_reason"]), P["interim"] / "markets_ge.csv")
    funnel = df["drop_reason"].replace("", "KEPT").value_counts().rename_axis("outcome").rename("markets")
    funnel.to_csv(P["interim"] / "funnel_ge.csv")
    print(funnel.to_string())
    print(kept[["state", "question", "volume_gamma"]].to_string())
    if "--list-only" in sys.argv:
        return

    download(cfg, kept, price_file)


def download(cfg, kept, price_file):
    P = cfg["paths"]
    out = P["raw"] / "trades"
    for i, cid in enumerate(kept["condition_id"], 1):
        if (out / f"{cid}.done").exists():
            continue
        try:
            nt = pull(cid, True, out / f"{cid}__taker.jsonl", cfg["collection"]["sleep"])
            na = pull(cid, False, out / f"{cid}__all.jsonl", cfg["collection"]["sleep"])
        except Exception as e:
            print(f"[{i}] {cid[:10]} trades FAILED: {e} (rerun to retry)", file=sys.stderr)
            continue
        (out / f"{cid}.done").touch()
        print(f"[{i}/{len(kept)}] {cid[:10]} taker={nt:,} all={na:,}", flush=True)
    ppath = P["raw"] / price_file
    have = pd.read_csv(ppath) if ppath.exists() else pd.DataFrame(columns=["condition_id", "t", "p"])
    C = cfg["collection"]
    chunk = int(C.get("price_chunk_days", 7) * 86400)
    new = []
    for m in kept[~kept["condition_id"].isin(have["condition_id"])].itertuples():
        end = int(m.resolution_ts) + 3600
        try:
            h = []
            for a in range(int(m.start_ts), end, chunk):
                h += fetch_window(str(m.token_0), a, min(a + chunk, end), C["price_fidelity_min"], C["sleep"])
        except Exception as e:
            print(f"{m.condition_id[:10]} prices FAILED: {e} (rerun to retry)", file=sys.stderr)
            continue
        h = pd.DataFrame(h)
        if len(h):
            new.append(h.assign(condition_id=m.condition_id)[["condition_id", "t", "p"]].drop_duplicates("t"))
    allp = pd.concat([have] + new, ignore_index=True).sort_values(["condition_id", "t"])
    write_table(allp, ppath)
    print(f"prices for {allp['condition_id'].nunique()} of {len(kept)} markets")


if __name__ == "__main__":
    main()
