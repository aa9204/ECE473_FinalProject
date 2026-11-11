"""WP4 event times -> data/interim/event_times.csv (one row per event x sample).

Built from public schedules BEFORE any WP4 result was computed (PREREGISTRATION.md
WP4 and Addendum 1). Every time below was read from the cited page during this
project; nothing is filled from memory except time-zone membership of places.

US
  * Election dates: FEC, "Congressional pre-election reporting dates (2026)" (official).
    Texas, Oklahoma and South Carolina markets resolve on the RUNOFF, so the runoff date
    is used. The Maine "nominee on July 27" market resolves on a party convention
    (FEC footnote: Maine Democratic Party Senate Convention, 07/25/2026), which has no
    poll-closing time: excluded.
  * Poll closing (local): Smart Politics (U. Minnesota), "Which States Have the Longest
    and Shortest Election Day Voting Hours?" (2014), compiled from state election
    statutes. SECONDARY and dated: Ballotpedia's current table refused automated access.
    event time = last polls close statewide (latest time zone); R1 = first close.
  * CPI: BLS release pages, 08:30 ET (official). FOMC: Fed press releases, 14:00 ET (official).
Non-US (Addendum 1 rule)
  * Included only where a closing / announcement time was read on a fetched page.
    Events whose time could not be verified, internal party votes, "snap election
    called" markets and multi-day voting are excluded, with the reason recorded.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from common import load_config, write_table

FEC = "https://www.fec.gov/help-candidates-and-committees/dates-and-deadlines/2026-reporting-dates/congressional-pre-election-reporting-dates-2026/"
SP = "https://smartpolitics.lib.umn.edu/?p=424902"
NY, CHI, DEN, LA, PHX, HNL = ("America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
                              "America/Phoenix", "Pacific/Honolulu")

# state: (date, local close, latest zone, earliest zone, note)
STATES = {
    "OH": ("2026-05-05", "19:30", NY, NY, ""), "NE": ("2026-05-12", "20:00", CHI, CHI, "Mountain-time counties close 19:00 MT, the same instant"),
    "WV": ("2026-05-12", "19:30", NY, NY, ""), "KY": ("2026-05-19", "18:00", CHI, NY, "Eastern and Central zones"),
    "PA": ("2026-05-19", "20:00", NY, NY, ""), "GA": ("2026-05-19", "19:00", NY, NY, ""),
    "OR": ("2026-05-19", "20:00", LA, LA, "source: times are Pacific"),
    "TX": ("2026-05-26", "19:00", DEN, CHI, "runoff (primary 2026-03-03); Central and Mountain zones"),
    "NJ": ("2026-06-02", "20:00", NY, NY, ""), "NM": ("2026-06-02", "19:00", DEN, DEN, ""),
    "IA": ("2026-06-02", "21:00", CHI, CHI, ""), "ME": ("2026-06-09", "20:00", NY, NY, ""),
    "NY": ("2026-06-23", "21:00", NY, NY, ""), "MD": ("2026-06-23", "20:00", NY, NY, ""),
    "UT": ("2026-06-23", "20:00", DEN, DEN, ""), "CO": ("2026-06-30", "19:00", DEN, DEN, ""),
    "AZ": ("2026-07-21", "19:00", PHX, PHX, "date moved from 08/04 (FEC footnote)"),
    "MO": ("2026-08-04", "19:00", CHI, CHI, ""), "MI": ("2026-08-04", "20:00", CHI, NY, "Eastern and Central zones"),
    "KS": ("2026-08-04", "19:00", DEN, CHI, "Central and Mountain zones; clerks may close later"),
    "TN": ("2026-08-06", "20:00", NY, NY, "source: 8 PM EST / 7 PM CST, the same instant"),
    "HI": ("2026-08-08", "18:00", HNL, HNL, ""), "MN": ("2026-08-11", "20:00", CHI, CHI, ""),
    "WI": ("2026-08-11", "20:00", CHI, CHI, ""), "VT": ("2026-08-11", "19:00", NY, NY, ""),
    "FL": ("2026-08-18", "19:00", CHI, NY, "Eastern and Central zones"), "WY": ("2026-08-18", "19:00", DEN, DEN, ""),
    "SC": ("2026-08-25", "19:00", NY, NY, "special Senate primary runoff (special primary 2026-08-11)"),
    "OK": ("2026-08-25", "19:00", CHI, CHI, "runoff (primary 2026-06-16)"),
    "MA": ("2026-09-01", "20:00", NY, NY, ""), "NH": ("2026-09-08", "19:00", NY, NY, "source gives one value; opening varies by town"),
    "RI": ("2026-09-09", "20:00", NY, NY, "date moved from 09/08 (FEC footnote)"), "DE": ("2026-09-15", "20:00", NY, NY, ""),
}
PREFIX = [("ohio", "OH"), ("nebraska", "NE"), ("west-virginia", "WV"), ("ky-", "KY"), ("kentucky", "KY"), ("pa-", "PA"),
          ("georgia", "GA"), ("oregon", "OR"), ("tx-", "TX"), ("texas", "TX"), ("new-jersey", "NJ"), ("new-mexico", "NM"),
          ("iowa", "IA"), ("maine-democratic-senate-primary", "ME"), ("who-will-be-the-democratic-nominee-for-ny", "NY"),
          ("ny-", "NY"), ("md-", "MD"), ("maryland", "MD"), ("ut-", "UT"), ("co-", "CO"), ("colorado", "CO"),
          ("arizona", "AZ"), ("mo-", "MO"), ("michigan", "MI"), ("mi-", "MI"), ("kansas", "KS"), ("tennessee", "TN"),
          ("tn-", "TN"), ("hi-", "HI"), ("who-will-be-the-democratic-nominee-for-mn", "MN"), ("minnesota", "MN"),
          ("mn-", "MN"), ("wisconsin", "WI"), ("vermont", "VT"), ("fl-", "FL"), ("florida", "FL"),
          ("republican-nominee-for-florida", "FL"), ("wyoming", "WY"), ("wy-", "WY"), ("south-carolina", "SC"),
          ("oklahoma", "OK"), ("ma-", "MA"), ("massachusetts", "MA"), ("nh-", "NH"), ("new-hampshire", "NH"),
          ("who-will-win-the-democratic-nomination-for-providence", "RI"), ("rhode-island", "RI"), ("delaware", "DE")]
CPI = {"april-inflation-us-annual": ("2026-05-12", "https://www.bls.gov/news.release/archives/cpi_05122026.htm"),
       "may-inflation-us-annual": ("2026-06-10", "https://www.bls.gov/news.release/archives/cpi_06102026.htm"),
       "june-inflation-us-annual": ("2026-07-14", "https://www.bls.gov/news.release/archives/cpi_07142026.htm"),
       "july-inflation-us": ("2026-08-12", "https://www.bls.gov/news.release/archives/cpi_08122026.htm"),
       "core-cpi-mom-july-2026": ("2026-08-12", "https://www.bls.gov/news.release/archives/cpi_08122026.htm")}
FOMC = {"how-many-dissent-at-the-july-fed-meeting": ("2026-07-29", "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260729a.htm"),
        "how-many-dissent-at-the-september-fed-meeting": ("2026-09-16", "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm")}

WIKI = "https://en.wikipedia.org/wiki/"
BOC = "https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/"
# non-US included: slug prefix -> (date, local time, UTC offset hours, source, url, type, note)
NONUS_IN = {
    "bank-of-russia-decision-in-february": ("2026-02-13", "13:30", 3, "Bank of Russia key-rate calendar", "https://cbr.ru/eng/dkp/cal_mp/", "official", ""),
    "bank-of-russia-decision-in-april": ("2026-04-24", "13:30", 3, "Bank of Russia key-rate calendar", "https://cbr.ru/eng/dkp/cal_mp/", "official", ""),
    "bank-of-canada-decision-in-january": ("2026-01-28", "09:45", -5, "Bank of Canada schedule", BOC, "official", "09:45 ET shown on the page for the 9 Dec announcement; same schedule assumed"),
    "bank-of-canada-decision-in-march": ("2026-03-18", "09:45", -4, "Bank of Canada schedule", BOC, "official", "09:45 ET shown on the page for the 9 Dec announcement; same schedule assumed"),
    "bank-of-canada-decision-in-april": ("2026-04-29", "09:45", -4, "Bank of Canada schedule", BOC, "official", "09:45 ET shown on the page for the 9 Dec announcement; same schedule assumed"),
    "croydon-mayoral-election-winner": ("2026-05-07", "22:00", 1, "Wikipedia, 2026 Croydon London Borough Council election", WIKI + "2026_Croydon_London_Borough_Council_election", "secondary", "same-day council and mayoral poll"),
    "clacton-by-election": ("2026-08-13", "22:00", 1, "Wikipedia, 2026 Clacton by-election (cites Tendring District Council)", WIKI + "2026_Clacton_by-election", "secondary", ""),
    "secret-harbour-state-by-election": ("2026-08-29", "18:00", 8, "Wikipedia, 2026 Secret Harbour state by-election (cites WA Electoral Commission)", WIKI + "2026_Secret_Harbour_state_by-election", "secondary", ""),
    "kazakhstan-kurultai-election": ("2026-08-23", "20:00", 5, "Wikipedia, 2026 Kazakh legislative election", WIKI + "2026_Kazakh_legislative_election", "secondary", "single national time zone UTC+5"),
    "aragon-regional-election": ("2026-02-08", "20:00", 1, "Wikipedia, 2026 Aragonese regional election", WIKI + "2026_Aragonese_regional_election", "secondary", ""),
    "andalusia-regional-election": ("2026-05-17", "20:00", 2, "Wikipedia, 2026 Andalusian regional election", WIKI + "2026_Andalusian_regional_election", "secondary", ""),
    "costa-rica-presidential-election": ("2026-02-01", "18:00", -6, "Wikipedia, 2026 Costa Rican general election (cites Tico Times)", WIKI + "2026_Costa_Rican_general_election", "secondary", ""),
    "turnout-in-2026-costa-rica": ("2026-02-01", "18:00", -6, "Wikipedia, 2026 Costa Rican general election (cites Tico Times)", WIKI + "2026_Costa_Rican_general_election", "secondary", ""),
}
KOREA = ("2026-06-03", "18:00", 9, "Wikipedia, 2026 South Korean local elections (cites Yonhap)", WIKI + "2026_South_Korean_local_elections", "secondary", "")
EXCL = [  # slug substring -> reason
    ("vietnam-communist-party", "party-internal vote, no public poll time"),
    ("spain-snap-election-called", "not a scheduled event"),
    ("bc-conservative-party-leadership", "party leadership contest, no public poll time"),
    ("russia-parliamentary", "voting over three days (18-20 Sep)"), ("how-many-seats-will-united-russia", "voting over three days (18-20 Sep)"),
    ("malta-parliamentary", "voting over four days per source"),
    ("bank-of-japan", "no fixed decision-release time on the BoJ schedule page"),
]


def utc(date, hhmm, zone=None, offset=None):
    d = datetime.strptime(f"{date} {hhmm}", "%Y-%m-%d %H:%M")
    if zone:
        return d.replace(tzinfo=ZoneInfo(zone)).astimezone(timezone.utc)
    return (d - timedelta(hours=offset)).replace(tzinfo=timezone.utc)


def main():
    P = load_config()["paths"]
    rows = []
    us = pd.read_csv(P["interim"] / "markets.csv").groupby("event_slug").first().reset_index()
    for slug in us["event_slug"]:
        r = {"sample": "US", "event": slug}
        cpi = next((v for k, v in CPI.items() if slug.startswith(k)), None)
        fomc = next((v for k, v in FOMC.items() if slug.startswith(k)), None)
        if "maine-senate" in slug:
            r.update(include=0, reason="resolves on a party convention (FEC footnote), no poll-closing time", event_type="primary")
        elif cpi:
            e = utc(cpi[0], "08:30", NY)
            r.update(include=1, event_type="CPI release", jurisdiction="US", date=cpi[0], local_time="08:30", zone=NY,
                     source="BLS CPI release", url=cpi[1], source_type="official", event_utc=e, first_utc=e)
        elif fomc:
            e = utc(fomc[0], "14:00", NY)
            r.update(include=1, event_type="FOMC statement", jurisdiction="US", date=fomc[0], local_time="14:00", zone=NY,
                     source="Federal Reserve press release", url=fomc[1], source_type="official", event_utc=e, first_utc=e)
        else:
            st = next(s for p, s in PREFIX if slug.startswith(p))
            d, t, last, first, note = STATES[st]
            r.update(include=1, event_type="primary", jurisdiction=st, date=d, local_time=t, zone=last,
                     source="date: FEC; close: Smart Politics (2014) compilation of state statutes", url=f"{FEC} ; {SP}",
                     source_type="official date / secondary time", event_utc=utc(d, t, last), first_utc=utc(d, t, first),
                     note=note)
        rows.append(r)
    nu = pd.read_csv(P["interim"] / "markets_nonus.csv").groupby("event_slug").first().reset_index()
    korea = ["mayoral-election", "gubernatorial", "governor-election", "south-korean-local", "daegu", "seoul", "busan",
             "incheon", "gangwon", "gyeong", "chungcheong"]
    for slug, q in zip(nu["event_slug"], nu["question"]):
        r = {"sample": "Non-US", "event": slug, "question": q}
        inc = next((v for k, v in NONUS_IN.items() if slug.startswith(k)), None)
        if inc is None and any(k in slug for k in korea) and "croydon" not in slug and "greater-manchester" not in slug \
                and "venice" not in slug and "marseille" not in slug and "santa-cruz" not in slug:
            inc = KOREA
        exc = next((why for k, why in EXCL if k in slug), None)
        if inc and not exc:
            d, t, off, src, url, typ, note = inc
            e = utc(d, t, offset=off)
            r.update(include=1, event_type="central bank" if "bank-of" in slug else "election", date=d, local_time=t,
                     zone=f"UTC{off:+d}", source=src, url=url, source_type=typ, event_utc=e, first_utc=e, note=note)
        else:
            r.update(include=0, reason=exc or "closing / announcement time not verified on a fetched official or "
                                               "reference page (Addendum 1 rule)")
        rows.append(r)
    t = pd.DataFrame(rows)
    for c in ["event_utc", "first_utc"]:
        t[c] = pd.to_datetime(t[c], utc=True).dt.strftime("%Y-%m-%d %H:%M UTC")
    cols = ["sample", "event", "include", "event_type", "jurisdiction", "date", "local_time", "zone", "event_utc",
            "first_utc", "source_type", "source", "url", "note", "reason", "question"]
    t = t.reindex(columns=cols)
    write_table(t, P["interim"] / "event_times.csv")
    print(t.groupby(["sample", "include"]).size().to_string())
    print(t[(t["sample"] == "Non-US") & (t["include"] == 1)][["event", "date", "local_time", "zone", "event_utc"]].to_string())


if __name__ == "__main__":
    main()
