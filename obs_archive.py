"""
Airport observations archive for 71wm (METAR), kept next to the forecast file.

The forecast the site shows is written every three hours to forecast/latest.json on the warnings-archive branch,
and each version stays in that branch's history (see forecast_feed.py). To check the forecast against what really
happened, the observations of the same hours have to be kept too: public METAR services only show the last day or
so. This module saves the METAR reports of the eight UAE airports the site already uses (learner.AIRPORTS) in one
file per day, on the same branch:

    forecast/observed/YYYY-MM-DD.jsonl     one report per line, the day in UAE time (+04:00)

Each line keeps the raw report and the values needed for verification: temperature, dew point, wind, gusts,
weather (haze, fog, dust...) and visibility_km (10.0 = 10 km or more), with obs_time in UAE time.

Each run asks aviationweather.gov for the last few hours and merges them into the day files, so a missed run is
covered by the next one and a report is never stored twice. Nothing on the site changes; no Open-Meteo request is
made. Standard library only, so the job needs no installs:

    python obs_archive.py --out <folder for the day files>
    python obs_archive.py --out <folder> --input saved.json     (merge a saved API answer instead of fetching)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional, Tuple

UAE = timezone(timedelta(hours=4))
AIRPORTS = ("OMAA", "OMAD", "OMAL", "OMDB", "OMDW", "OMFJ", "OMRK", "OMSJ")   # same eight as learner.AIRPORTS
API = "https://aviationweather.gov/api/data/metar"
HOURS = 6                                   # each run looks back this far, so runs can be missed without a gap
KEY_FIELDS = ("icao", "obs_utc", "raw")


def fetch(hours: int = HOURS, timeout: int = 30) -> List[Dict]:
    q = urllib.parse.urlencode({"ids": ",".join(AIRPORTS), "format": "json", "hours": hours})
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": "71wm-obs-archive"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8") or "[]")
    return data if isinstance(data, list) else []


def _num(v) -> Optional[float]:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    return None


def _vis_km(raw: str, api_vis) -> Optional[float]:
    """Prevailing visibility in km, 10.0 meaning 10 km or more. UAE airports report it in metres in the METAR itself
    (same reading as stations_ai.metar_visibility_km); the API's own value, in statute miles, is used only when the
    report has none, and not when it is a lower bound such as "6+"."""
    tokens = (raw or "").upper().split()
    if "CAVOK" in tokens:
        return 10.0
    for tok in tokens[2:]:
        if tok in ("RMK", "TEMPO", "BECMG"):
            break
        if re.fullmatch(r"\d{4}", tok):
            m = int(tok)
            return 10.0 if m >= 9999 else m / 1000
    s = str(api_vis).strip() if api_vis is not None else ""
    if not s or s.endswith("+"):
        return None
    try:
        return min(10.0, round(float(s) * 1.609344, 1))
    except ValueError:
        return None


def parse(item: Dict) -> Optional[Dict]:
    """One API item -> one stored report, or None when it is not one of our airports or has no time."""
    icao, ts = item.get("icaoId"), item.get("obsTime")
    if icao not in AIRPORTS or not isinstance(ts, (int, float)):
        return None
    t = datetime.fromtimestamp(int(ts), tz=timezone.utc)
    wdir = item.get("wdir")
    vis = item.get("visib")
    return {
        "icao": icao,
        "obs_time": t.astimezone(UAE).isoformat(timespec="minutes"),
        "obs_utc": int(ts),
        "type": item.get("metarType") or "METAR",
        "temp_c": _num(item.get("temp")),
        "dew_c": _num(item.get("dewp")),
        "wind_dir_deg": int(wdir) if isinstance(wdir, (int, float)) else (str(wdir) if wdir is not None else None),
        "wind_kt": _num(item.get("wspd")),
        "gust_kt": _num(item.get("wgst")),
        "visibility": None if vis is None else str(vis),
        "visibility_km": _vis_km(item.get("rawOb") or "", vis),
        "wx": item.get("wxString") or None,
        "raw": (item.get("rawOb") or "").strip(),
    }


def _key(rec: Dict) -> Tuple:
    return tuple(rec.get(k) for k in KEY_FIELDS)


def _day(rec: Dict) -> str:
    return rec["obs_time"][:10]


def read_day(path: str) -> List[Dict]:
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue                      # a damaged line is dropped, never the whole day
    return out


def merge(folder: str, records: Iterable[Dict]) -> Dict[str, int]:
    """Add new reports to their day files. Returns {day: reports added}; files are rewritten only when they change."""
    by_day: Dict[str, List[Dict]] = {}
    for r in records:
        by_day.setdefault(_day(r), []).append(r)
    os.makedirs(folder, exist_ok=True)
    added: Dict[str, int] = {}
    for day, new in sorted(by_day.items()):
        path = os.path.join(folder, f"{day}.jsonl")
        old = read_day(path)
        seen = {_key(r) for r in old}
        fresh = []
        for r in new:
            k = _key(r)
            if k not in seen:
                seen.add(k)
                fresh.append(r)
        if not fresh:
            continue
        rows = sorted(old + fresh, key=lambda r: (r.get("obs_utc") or 0, r.get("icao") or "", r.get("raw") or ""))
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
        os.replace(tmp, path)
        added[day] = len(fresh)
    return added


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--out", required=True, help="folder for the YYYY-MM-DD.jsonl files")
    ap.add_argument("--input", help="merge a saved aviationweather.gov JSON answer instead of fetching")
    ap.add_argument("--hours", type=int, default=HOURS)
    a = ap.parse_args(argv)
    if a.input:
        with open(a.input, encoding="utf-8") as f:
            items = json.load(f)
    else:
        try:
            items = fetch(a.hours)
        except Exception as exc:                  # the next run looks back far enough to fill the gap
            print(f"aviationweather.gov not reachable: {exc}", file=sys.stderr)
            return 0
    recs = [r for r in (parse(i) for i in items if isinstance(i, dict)) if r]
    added = merge(a.out, recs)
    print(f"{len(recs)} reports read, {sum(added.values())} new" + (f": {added}" if added else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
