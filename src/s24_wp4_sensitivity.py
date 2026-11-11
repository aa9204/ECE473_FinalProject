"""Step 24 - POST HOC DIAGNOSTIC: WP4 restricted to officially sourced event times.

Not pre-registered; appended to output/wp4_events.md without changing its results.
Reruns H4.1-H4.3 (same measures, specs, rule) using only events whose time in
data/interim/event_times.csv has source_type == "official" (US: BLS CPI releases and
FOMC statements; non-US: Bank of Russia and Bank of Canada decisions). Primaries
(official date, secondary poll-closing time) and non-US rows from reference pages drop out.
"""
from __future__ import annotations

import pandas as pd

from common import load_config
from s09_descriptives import md_table
from s20_wp4_events import event_stats, specs, vwap_series
from wp_common import SAMPLES, load_samples, loo_event, mean_stat, summary_row, verdict

MARK = "\n## Post hoc diagnostic: officially sourced event times only"


def main():
    cfg = load_config()
    P, O = cfg["paths"], cfg["paths"]["output"]
    path = P["interim"] / "event_times.csv"
    if not path.exists():
        print("no event table (simulated data): nothing to do")
        return
    et = pd.read_csv(path)
    data = load_samples(cfg, need=("ex", "prices"))
    S_ = ["", MARK.strip(), "",
          "**Post hoc diagnostic, not pre-registered.** The WP4 verdicts above are unchanged. Same measures, specs and",
          "rule, restricted to events whose time in `event_times.csv` comes from an official source (`source_type` =",
          "official): BLS CPI releases (08:30 ET) and FOMC statements (14:00 ET) in the US; Bank of Russia and Bank of",
          "Canada decisions in the non-US sample. US primaries (official date, poll-closing time from a secondary",
          "compilation) and non-US elections (reference pages) are excluded.", ""]
    summ, counts = [], []
    for s in [x for x in SAMPLES if x in data]:
        S = data[s]
        e = et[(et["sample"] == s) & (et["include"] == 1) & (et["source_type"] == "official")]
        mk = S["markets"].copy()
        to_ts = lambda c: pd.to_datetime(e[c].str.replace(" UTC", ""), utc=True).map(lambda x: x.timestamp())
        mk["e_last"] = mk["event"].map(dict(zip(e["event"], to_ts("event_utc"))))
        mk["e_first"] = mk["event"].map(dict(zip(e["event"], to_ts("first_utc"))))
        base = event_stats(mk, S["prices"], S["ex"], "e_last")
        r1 = event_stats(mk, S["prices"], S["ex"], "e_first")
        r2 = event_stats(mk, vwap_series(S["ex"]), S["ex"], "e_last")
        counts.append({"sample": s, "official events in table": len(e), "markets used": len(base),
                       "events used": base["event"].nunique(), "dates": base["res_date"].nunique(),
                       "event types": ", ".join(sorted(e["event_type"].unique()))})
        for hid, stat, what in [("H4.1", "H41", "most of the information arrives at the event"),
                                ("H4.2", "L", "information leaks before the event"),
                                ("H4.3", "V", "trading jumps at the event")]:
            if base["event"].nunique() < 2:
                summ.append({"sample": s, "hypothesis": f"{hid} {what}", "verdict": "not estimable (< 2 events)"})
                continue
            tab = specs(base, r1, r2, stat)
            v = verdict(tab, +1)
            loo = loo_event(base, lambda d: (mean_stat(d, stat) or {}).get("coef"))
            summ.append(summary_row(s, f"{hid} {what}", v, loo))
    S_ += ["Counts:", "", md_table(pd.DataFrame(counts).set_index("sample")), "",
           "Results (primary statistic, event- and date-clustered t, robustness, MDE, leave-one-event-out, verdict):", "",
           md_table(pd.DataFrame(summ).set_index("sample"), "{:,.4f}"), "",
           "With so few events these estimates rest on a handful of clusters; read them as a check on direction, not",
           "as tests with the power of the main WP4 sample.", ""]
    out = O / "wp4_events.md"
    txt = out.read_text().split(MARK)[0].rstrip("\n")
    out.write_text(txt + "\n" + "\n".join(S_))
    pd.DataFrame(summ).to_csv(O / "table_22e_wp4_official_only.csv", index=False)
    print("\n".join(S_))


if __name__ == "__main__":
    main()
