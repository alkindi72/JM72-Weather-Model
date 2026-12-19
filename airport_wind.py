"""
Strong wind observed at UAE airports (METAR / SPECI), for 71WM's strong-wind warnings.

The wind warning from the models needs two of them to agree on a mean wind of 45 km/h or more. They can miss a
local wind that the airport measures (Fujairah, 19 Dec 2026: OMFJ 25-27 kt westerly, 46-50 km/h, with blowing dust
from 15:50 to 18:00 local time while the models gave about 29 km/h). As with fog (airport_fog.py), this module reads
the airport reports and says, for each warning area of the site, whether strong wind is observed there, so the
warning is issued from the observation itself, whatever the models say.

The rules, chosen so that one gusty report neither issues nor cancels a warning:
  issue  the latest report's mean wind is WIND_KMH (45 km/h) or more, AND the average of the mean winds reported
         in the last AVG_WINDOW_MIN minutes is WIND_KMH or more, over at least MIN_REPORTS reports. Gusts do not
         count (the 45 km/h line is a mean wind, as in the model warning); they are only quoted.
  hold   the warning stays in force to the end of the 3-hour block (00, 03, 06 ... local) of the last report that
         met the issue rule, plus HOLD_H hours: 3 to 6 hours past it. It is extended in 3-hour steps, so a wind
         that keeps blowing changes the warning (and sends an update to the phones) at most once every 3 hours.
  calm   once the latest report and the average of the last AVG_WINDOW_MIN minutes are both below CALM_KMH
         (37 km/h, 20 kt), over at least MIN_REPORTS reports, the area is "cleared" and the warning is withdrawn
         at once. Between 37 and 45 km/h the warning simply runs to its end.

Standard library only, so it can be tested offline on the airport archive:

    python airport_wind.py --input forecast/observed/2026-12-19.jsonl --at 2026-12-19T16:10
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional

import airport_fog

AIRPORTS = airport_fog.AIRPORTS
KT_KMH = 1.852
WIND_KMH = 45.0           # mean wind at or above this issues the warning (same line as HAZARDS["wind"])
CALM_KMH = 37.0           # below this (20 kt) the wind has eased: the warning is withdrawn
AVG_WINDOW_MIN = 60       # the reports of the last hour are averaged, so one report alone decides nothing
MIN_REPORTS = 2
BLOCK_H = 3               # the end of the warning moves in 3-hour steps
HOLD_H = 3                # and runs this long past the end of the block of the last strong report
MAX_AGE_MIN = airport_fog.MAX_AGE_MIN   # a latest report older than this cannot say that the wind has eased
LOOKBACK_H = 8            # longer than the longest hold (BLOCK_H + HOLD_H), so a held warning is still seen

DUST_WX = {"BLDU": ("غبار متطاير", "blowing dust"), "BLSA": ("رمال متطايرة", "blowing sand"),
           "DS": ("عاصفة ترابية", "duststorm"), "SS": ("عاصفة رملية", "sandstorm"),
           "DU": ("غبار عالق", "dust in suspension"), "SA": ("رمال", "sand")}


def kmh(rec: Dict) -> Optional[float]:
    kt = rec.get("wind_kt")
    return float(kt) * KT_KMH if isinstance(kt, (int, float)) else None


def _local(rec: Dict) -> datetime:
    return airport_fog._local(rec)


def _block_end(t: datetime) -> datetime:
    """End of the warning held from a strong report at t: end of its 3-hour block, plus HOLD_H."""
    start = t.replace(minute=0, second=0, microsecond=0, hour=t.hour - t.hour % BLOCK_H)
    return start + timedelta(hours=BLOCK_H + HOLD_H)


def _hour_mean(rs: List[Dict], i: int) -> tuple:
    """(average mean wind in km/h, number of reports) of the reports in the AVG_WINDOW_MIN minutes up to rs[i]."""
    t = _local(rs[i])
    vals = [kmh(r) for r in rs[: i + 1] if t - _local(r) < timedelta(minutes=AVG_WINDOW_MIN) and kmh(r) is not None]
    return (sum(vals) / len(vals) if vals else None), len(vals)


def is_strong(rs: List[Dict], i: int) -> bool:
    v = kmh(rs[i])
    m, n = _hour_mean(rs, i)
    return v is not None and v >= WIND_KMH and n >= MIN_REPORTS and m >= WIND_KMH


def is_calm(rs: List[Dict], i: int) -> bool:
    v = kmh(rs[i])
    m, n = _hour_mean(rs, i)
    return v is not None and v < CALM_KMH and n >= MIN_REPORTS and m < CALM_KMH


def dust_words(wx: Optional[str]) -> Optional[tuple]:
    """('غبار متطاير', 'blowing dust') for a report with BLDU, etc.; None without dust or sand."""
    for g in (wx or "").split():
        g = g.lstrip("+-")
        for code in ("BLDU", "BLSA", "DS", "SS", "DU", "SA"):
            if code in g:
                return DUST_WX[code]
    return None


def _summary(icao: str, rs: List[Dict], last_strong: int, onset: Dict, end: datetime, strong: List[int]) -> Dict:
    sector, name_ar, name_en = AIRPORTS[icao]
    last = rs[-1]
    ep = [r for r in rs if _local(r) >= _local(onset)]
    peak = max(ep, key=lambda r: kmh(r) or 0)
    gusts = [r.get("gust_kt") for r in ep if isinstance(r.get("gust_kt"), (int, float))]
    vis = last.get("visibility_km")
    wdir = last.get("wind_dir_deg")
    m, _n = _hour_mean(rs, len(rs) - 1)
    # strongest hour of the episode (average of an hour's reports): it sets the level, so one report cannot raise it
    means = [_hour_mean(rs, i)[0] for i in strong if _local(rs[i]) >= _local(onset)]
    dusty = [r for r in ep if any(dust_words(g) for g in airport_fog.weather_groups(r.get("raw") or ""))]
    dmin = min((r for r in dusty if r.get("visibility_km") is not None), key=lambda r: r["visibility_km"], default=None)
    return {"icao": icao, "sector": sector, "name_ar": name_ar, "name_en": name_en,
            "obs_time": _local(last).strftime("%Y-%m-%dT%H:%M"),
            "onset": _local(onset).strftime("%Y-%m-%dT%H:%M"),
            "last_strong": _local(rs[last_strong]).strftime("%Y-%m-%dT%H:%M"),
            "end": end.strftime("%Y-%m-%dT%H:%M"),
            "wind_kt": last.get("wind_kt"), "wind_kmh": None if kmh(last) is None else int(round(kmh(last))),
            "hour_mean_kmh": None if m is None else int(round(m)),
            "dir_deg": wdir if isinstance(wdir, int) else None,
            "gust_kmh": int(round(max(gusts) * KT_KMH)) if gusts else None,
            "peak_kmh": int(round(kmh(peak) or 0)),
            "level_kmh": int(round(max(means))) if means else int(round(kmh(peak) or 0)), "peak_kt": peak.get("wind_kt"),
            "peak_time": _local(peak).strftime("%Y-%m-%dT%H:%M"),
            "vis_m": None if vis is None else int(round(vis * 1000)),
            "wx": " ".join(airport_fog.weather_groups(last.get("raw") or "")) or None,
            "dust_wx": " ".join(sorted({g for r in dusty for g in airport_fog.weather_groups(r.get("raw") or "")
                                        if dust_words(g)})) or None,
            "dust_vis_m": None if dmin is None else int(round(dmin["visibility_km"] * 1000)),
            "dust_time": None if dmin is None else _local(dmin).strftime("%Y-%m-%dT%H:%M"),
            "raw": last.get("raw")}


def status(items: Iterable[Dict], now: datetime) -> Dict[str, Dict[str, Dict]]:
    """Strong wind per warning area, from the airport reports. now: naive UAE local time.

    Returns {"wind": {area: airport whose warning is in force now}, "cleared": {area: airport now calm}}.
    "wind": the airport had a strong report (is_strong) whose hold has not run out, and its latest report is not
    calm; "onset" is the first report of 45 km/h or more in the run (no calm report in between) that led to the
    first strong report of the episode, "end" is when the warning runs out, "level_kmh" the highest hourly
    average of the episode (it sets the warning level), "peak_kmh" the highest single report. When several airports of an area
    qualify, the one with the highest wind in the episode stands for the area. "cleared": every airport of the area
    that had a warning in force is now calm (is_calm), and none is still strong."""
    by_icao: Dict[str, List[Dict]] = {}
    seen = set()
    for r in airport_fog.records(items):
        if _local(r) <= now and now - _local(r) <= timedelta(hours=LOOKBACK_H) and (r["icao"], r["obs_utc"]) not in seen:
            seen.add((r["icao"], r["obs_utc"]))
            by_icao.setdefault(r["icao"], []).append(r)
    wind: Dict[str, Dict] = {}
    cleared: Dict[str, Dict] = {}
    for icao, rs in by_icao.items():
        rs.sort(key=lambda r: r["obs_utc"])
        strong = [i for i in range(len(rs)) if is_strong(rs, i)]
        if not strong:
            continue
        L = strong[-1]
        end = _block_end(_local(rs[L]))
        if now >= end:
            continue                                   # the hold has run out: the warning has ended
        # first strong report of the episode (strong reports whose holds overlap), then back to the first 45 km/h
        first = L
        for i in reversed(strong):
            if i < first and _block_end(_local(rs[i])) >= _local(rs[first]):
                first = i
        onset = rs[first]
        for j in range(first - 1, -1, -1):
            if is_calm(rs, j) or (kmh(rs[j]) or 0) < WIND_KMH:
                break
            onset = rs[j]
        area = AIRPORTS[icao][0]
        fresh = now - _local(rs[-1]) <= timedelta(minutes=MAX_AGE_MIN)
        s = _summary(icao, rs, L, onset, end, strong)
        if fresh and len(rs) - 1 > L and is_calm(rs, len(rs) - 1):
            cleared.setdefault(area, s)
            continue
        cur = wind.get(area)
        if cur is None or s["peak_kmh"] > cur["peak_kmh"]:
            wind[area] = s
    for area in wind:
        cleared.pop(area, None)
    return {"wind": wind, "cleared": cleared}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Strong wind observed at UAE airports, per warning area")
    ap.add_argument("--input", required=True, help="obs_archive day file (.jsonl) or a saved aviationweather.gov JSON")
    ap.add_argument("--at", required=True, help="UAE local time, e.g. 2026-12-19T16:10")
    a = ap.parse_args(argv)
    with open(a.input, encoding="utf-8") as f:
        text = f.read()
    items = json.loads(text) if text.lstrip().startswith("[") else [json.loads(l) for l in text.splitlines() if l.strip()]
    print(json.dumps(status(items, datetime.fromisoformat(a.at)), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
