"""Step 13 - Design 2 data: pre-period markets for out-of-period skill.

Design 2 was specified after seeing the Milestone II results. Skill is
estimated on markets that resolved BEFORE the main sample (2026-01-01 to
2026-04-30) and tested on all 134 sample markets.

Same s01 filters as the main sample (topics, exclusions, binary, clean
resolution, 3-day minimum lifetime, scheduled resolution, volume bounds,
max 3 markets per event), with two differences:
  * end-date window Jan 1 - Apr 30, 2026, and resolution_ts must also fall in
    it (so no market overlaps the main sample, whose end dates start May 1)
  * no max_markets / max_per_topic cap: every qualifying market is kept

Usage:
  python src/s13_collect_pre.py              query Gamma, filter, pull trades
  python src/s13_collect_pre.py --from-raw   re-filter the saved pre-period pull, pull trades

Outputs (existing files are never touched):
  data/raw/markets_raw_pre.jsonl     Gamma response, untouched
  data/interim/markets_pre.csv       the pre-period markets
  data/interim/sample_log_pre.md     filter funnel
  data/raw/trades/<cid>__*.jsonl     trades (same folder as s02; restartable)
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from common import load_config, write_table
from s01_collect_markets import apply_filters, fetch_closed_markets, to_row
from s02_collect_trades import pull

PRE_MIN, PRE_MAX = "2026-01-01T00:00:00Z", "2026-04-30T23:59:59Z"


def main():
    cfg = load_config()
    s = cfg["sample"]
    s["end_date_min"], s["end_date_max"] = PRE_MIN, PRE_MAX
    raw_path = cfg["paths"]["raw"] / "markets_raw_pre.jsonl"
    I = cfg["paths"]["interim"]

    if "--from-raw" in sys.argv:
        markets = [json.loads(l) for l in open(raw_path) if l.strip()]
        print(f"Re-filtering {len(markets)} saved pre-period markets")
    else:
        print(f"Querying Gamma for closed markets ending {PRE_MIN} to {PRE_MAX}...")
        markets = fetch_closed_markets(cfg, raw_path)

    df = pd.DataFrame([r for r in (to_row(m) for m in markets) if r]).drop_duplicates("condition_id")
    df = apply_filters(df, cfg)
    lo, hi = pd.Timestamp(PRE_MIN).timestamp(), pd.Timestamp(PRE_MAX).timestamp()
    out_window = ~df["resolution_ts"].between(lo, hi)
    df.loc[(df["drop_reason"] == "") & out_window, "drop_reason"] = "resolved outside Jan-Apr 2026"
    main_ids = set(pd.read_csv(I / "markets.csv")["condition_id"])
    df.loc[(df["drop_reason"] == "") & df["condition_id"].isin(main_ids), "drop_reason"] = "in main sample"

    # Same seeded shuffle and per-event cap as s01; no topic or overall cap.
    pool = df[df["drop_reason"] == ""].sample(frac=1, random_state=s["seed"])
    cap_e = s.get("max_per_event")
    if cap_e:
        ev = pool["event_slug"].fillna(pool["condition_id"])
        over = ev.groupby(ev).cumcount() >= cap_e
        df.loc[pool.index[over.to_numpy()], "drop_reason"] = f"not drawn (over {cap_e} per event)"
    kept = df[df["drop_reason"] == ""].sort_values("resolution_ts").reset_index(drop=True)
    kept["winning_index"] = kept["winning_index"].astype(int)
    write_table(kept.drop(columns=["drop_reason"]), I / "markets_pre.csv")

    funnel = df["drop_reason"].replace("", "KEPT").value_counts()
    log = ["# Pre-period sample (Design 2)", "",
           f"Gamma query: closed markets, end date {PRE_MIN} to {PRE_MAX}, volume "
           f"{s['volume_min']:,}-{s['volume_max']:,} USDC -> {len(markets)} markets ({len(df)} parseable).", "",
           "| outcome | markets |", "|---|---|"] + [f"| {k} | {v} |" for k, v in funnel.items()]
    log += ["", "Kept, by topic:", ""] + [f"- {k}: {v}" for k, v in kept["topic"].value_counts().items()]
    (I / "sample_log_pre.md").write_text("\n".join(log) + "\n")
    print("\n".join(log))

    # Trades: same calls and folder as s02; finished markets are skipped.
    out = cfg["paths"]["raw"] / "trades"
    out.mkdir(parents=True, exist_ok=True)
    for i, cid in enumerate(kept["condition_id"], 1):
        done = out / f"{cid}.done"
        if done.exists():
            continue
        try:
            nt = pull(cid, True, out / f"{cid}__taker.jsonl", cfg["collection"]["sleep"])
            na = pull(cid, False, out / f"{cid}__all.jsonl", cfg["collection"]["sleep"])
        except Exception as e:
            print(f"[{i}/{len(kept)}] {cid[:10]}... FAILED: {e} (rerun to retry)", file=sys.stderr)
            continue
        done.touch()
        print(f"[{i}/{len(kept)}] {cid[:10]}...  taker rows={nt:,}  all rows={na:,}")


if __name__ == "__main__":
    main()
