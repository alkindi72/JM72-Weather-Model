"""
Fog observed at UAE airports (METAR / SPECI), for 71wm's fog warnings.

The model's fog chance can be low while an airport is already in fog (Al Bateen, 16 Dec 2026: 30% raw, 8%
calibrated, while OMAD reported 400-800 m in FG from 07:28 to 09:30). This module reads the airport reports
and says, for each warning area of the site, whether fog is observed there now, so the warning is issued from
the observation itself, whatever the model chance, and is withdrawn once the airports clear.

Fog here means a report whose prevailing visibility is below 1000 m from water droplets: the FG group (which by
the ICAO rules is only reported below 1000 m), or visibility below 1000 m with no dust, sand, haze or smoke
group. Shallow, patchy or nearby fog (MIFG, BCFG, PRFG, VCFG) and mist (BR) count only when the visibility
itself is below 1000 m. A report older than MAX_AGE_MIN says nothing about now.

Standard library only (it reuses obs_archive.parse for the visibility reading), so it can be tested offline:

    python airport_fog.py --input forecast/observed/2026-12-16.jsonl --at 2026-12-16T08:23
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional

import obs_archive

UAE = obs_archive.UAE

# ICAO -> (warning area of the site, Arabic name, English name). The areas are the keys of app.SECTOR_MAP.
AIRPORTS: Dict[str, tuple] = {
    "OMAA": ("أبوظبي", "مطار زايد الدولي", "Zayed Int'l Airport"),
    "OMAD": ("أبوظبي", "مطار البطين", "Al Bateen Executive Airport"),
    "OMAL": ("العين", "مطار العين الدولي", "Al Ain Int'l Airport"),
    "OMDB": ("دبي", "مطار دبي الدولي", "Dubai Int'l Airport"),
    "OMDW": ("دبي", "مطار آل مكتوم الدولي", "Al Maktoum Int'l Airport"),
    "OMSJ": ("الشارقة وعجمان وأم القيوين", "مطار الشارقة الدولي", "Sharjah Int'l Airport"),
    "OMRK": ("رأس الخيمة", "مطار رأس الخيمة الدولي", "Ras Al Khaimah Int'l Airport"),
    "OMFJ": ("الساحل الشرقي", "مطار الفجيرة الدولي", "Fujairah Int'l Airport"),
}
FOG_VIS_KM = 1.0          # below this, with no dust or haze group, the report is fog
MAX_AGE_MIN = 90          # UAE airports report every 30 min; an older report is not "now"
CLEARED_WITHIN_H = 3      # an area whose airports had fog this recently and are now clear is "cleared"
LOOKBACK_H = 4            # how far back the site asks for reports (onset time and clearing)

_WX = re.compile(r"^(?:\+|-|VC|RE)?(?:MI|BC|PR|DR|BL|SH|TS|FZ)?(?:DZ|RA|SN|SG|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ|PO|SQ|FC|SS|DS)+$")
_RVR = re.compile(r"^R\d{2}[LCR]?/([PM]?)(\d{4})(?:V[PM]?\d{4})?(?:FT)?[UDN]?$")
DRY = ("DU", "SA", "HZ", "FU", "SS", "DS", "VA")   # lithometeors: low visibility from these is not fog


def _body(raw: str) -> List[str]:
    """Report groups after the station and time, up to the trend or remarks."""
    out = []
    for tok in (raw or "").upper().split()[2:]:
        if tok in ("RMK", "TEMPO", "BECMG", "NOSIG"):
            break
        out.append(tok)
    return out


def weather_groups(raw: str) -> List[str]:
    return [t for t in _body(raw) if _WX.match(t)]


def rvr_min_m(raw: str) -> Optional[int]:
    """Lowest runway visual range in the report, in metres (R31/0150N -> 150)."""
    vals = [int(m.group(2)) for m in (_RVR.match(t) for t in _body(raw)) if m]
    return min(vals) if vals else None


def is_fog(rec: Dict) -> bool:
    """rec: one obs_archive record (raw, visibility_km)."""
    wx = weather_groups(rec.get("raw") or "")
    vis = rec.get("visibility_km")
    fog_group = any(g.lstrip("+-") in ("FG", "FZFG") for g in wx)
    if fog_group:
        return vis is None or vis < FOG_VIS_KM
    if vis is None or vis >= FOG_VIS_KM:
        return False
    return not any(d in g for g in wx for d in DRY)


def _local(rec: Dict) -> datetime:
    return datetime.fromtimestamp(int(rec["obs_utc"]), tz=UAE).replace(tzinfo=None)


def records(items: Iterable[Dict]) -> List[Dict]:
    """aviationweather.gov JSON items (or records already parsed by obs_archive) -> records of our airports."""
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        rec = it if "obs_utc" in it and "raw" in it else obs_archive.parse(it)
        if rec and rec.get("icao") in AIRPORTS and isinstance(rec.get("obs_utc"), (int, float)):
            out.append(rec)
    return out


def _summary(icao: str, rec: Dict, onset: Optional[Dict]) -> Dict:
    sector, name_ar, name_en = AIRPORTS[icao]
    vis = rec.get("visibility_km")
    return {"icao": icao, "sector": sector, "name_ar": name_ar, "name_en": name_en,
            "obs_time": _local(rec).strftime("%Y-%m-%dT%H:%M"),
            "onset": _local(onset).strftime("%Y-%m-%dT%H:%M") if onset else None,
            "vis_m": None if vis is None else int(round(vis * 1000)), "rvr_m": rvr_min_m(rec.get("raw") or ""),
            "wind_kt": rec.get("wind_kt"), "wx": " ".join(weather_groups(rec.get("raw") or "")) or None,
            "raw": rec.get("raw")}


def status(items: Iterable[Dict], now: datetime) -> Dict[str, Dict[str, Dict]]:
    """Fog now, per warning area, from the airport reports. now: naive UAE local time.

    Returns {"fog": {area: worst airport now in fog}, "cleared": {area: latest clear report}}.
    "fog": the airport's latest report (not older than MAX_AGE_MIN) is fog; "onset" is the first report of
    the unbroken run of fog reports that ends with it. When several airports of an area are in fog, the one
    with the lowest visibility stands for the area. "cleared": every airport of the area that reported fog in
    the last CLEARED_WITHIN_H hours now reports clear, and none is in fog."""
    by_icao: Dict[str, List[Dict]] = {}
    for r in records(items):
        if _local(r) <= now:
            by_icao.setdefault(r["icao"], []).append(r)
    fog: Dict[str, Dict] = {}
    cleared: Dict[str, Dict] = {}
    for icao, rs in by_icao.items():
        rs.sort(key=lambda r: r["obs_utc"])
        last = rs[-1]
        if now - _local(last) > timedelta(minutes=MAX_AGE_MIN):
            continue                                   # no fresh report: nothing to say about now
        area = AIRPORTS[icao][0]
        if is_fog(last):
            onset = last
            for r in reversed(rs):
                if not is_fog(r):
                    break
                onset = r
            s = _summary(icao, last, onset)
            cur = fog.get(area)
            if cur is None or (s["vis_m"] if s["vis_m"] is not None else 0) < (cur["vis_m"] if cur["vis_m"] is not None else 0):
                fog[area] = s
        elif any(is_fog(r) and now - _local(r) <= timedelta(hours=CLEARED_WITHIN_H) for r in rs):
            cleared[area] = _summary(icao, last, None)
    for area in fog:
        cleared.pop(area, None)
    return {"fog": fog, "cleared": cleared}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Fog observed at UAE airports, per warning area")
    ap.add_argument("--input", required=True, help="obs_archive day file (.jsonl) or a saved aviationweather.gov JSON")
    ap.add_argument("--at", required=True, help="UAE local time, e.g. 2026-12-16T08:23")
    a = ap.parse_args(argv)
    with open(a.input, encoding="utf-8") as f:
        text = f.read()
    items = json.loads(text) if text.lstrip().startswith("[") else [json.loads(l) for l in text.splitlines() if l.strip()]
    print(json.dumps(status(items, datetime.fromisoformat(a.at)), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
