"""Hourly reports of the National Center of Meteorology's automatic weather stations (SYNOP), away from the airports.

The NCM publishes the hourly SYNOP reports of its surface stations on the WMO Information System (WIS2) as "core"
data, which WMO members exchange free and unrestricted (WMO Unified Data Policy, Resolution 1 of 2021). The WIS2
global cache keeps them for about a day in a public bucket that needs no account:
    https://wis2globalcache.s3.amazonaws.com/data/ae-ncm/data/core/weather/surface-based-observations/synop/
(AWS open data registry "WIS2 Global Cache": no restrictions on use, attribution of the source requested.)
Each file is one station's report in BUFR (sequence 307080), about 230 bytes, published ~10 minutes after the hour.

The inland stations listed in STATIONS report temperature, dew point, wind, pressure and rain, but no visibility
and no present weather, so they cannot show fog itself. They show the air going saturated under calm wind, which is
how radiation fog starts in the desert and in Al Ain and Al Dhafra, where no airport reports. is_precursor() is
therefore stricter than the airport rule (airport_fog.is_precursor), which also has the visibility.

NCM_SYNOP=0 on the server turns these stations off.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional

import airport_fog

BUCKET = "https://wis2globalcache.s3.amazonaws.com"
PREFIX = "data/ae-ncm/data/core/weather/surface-based-observations/synop/"
ON = os.getenv("NCM_SYNOP", "1").strip() != "0"

# WMO index -> (warning area of the site, Arabic name, English name). The areas are the keys of app.SECTOR_MAP.
STATIONS: Dict[int, tuple] = {
    41230: ("المنطقة الوسطى", "محطة الذيد", "Al Dhaid station"),
    41231: ("الظفرة", "محطة الجزيرة (ليوا)", "Al Jazeera (Liwa) station"),
    41232: ("العين", "محطة العراد", "Al Arad station"),
    41233: ("الظفرة", "محطة الغويفات", "Al Ghuwaifat station"),
    41234: ("المنطقة الوسطى", "محطة الخزنة", "Al Khaznah station"),
    41235: ("الظفرة", "محطة الرويس", "Al Ruwais station"),
    41236: ("أبوظبي", "محطة الشعاب", "Ashaab station"),
    41237: ("الظفرة", "محطة مدينة زايد", "Madinat Zayed station"),
    41239: ("العين", "محطة أم الزمول", "Um Al Zumoul station"),
}
LOOKBACK_H = 3            # reports read per station: the latest and the ones before it
MAX_AGE_MIN = 90          # hourly reports; an older one is not "now"

# Fog about to form at a station without visibility: in the latest report, between PRE_FROM_H and PRE_TO_H local
# time, dew-point depression PRE_DD_C or less and wind PRE_WIND_KT or less, and in the report an hour before it
# a depression of PRE_DD_PREV_C or less (the air has stayed close to saturation, not one passing reading).
PRE_DD_C = 0.5
PRE_DD_PREV_C = 1.0
PRE_WIND_KT = 4
PRE_FROM_H, PRE_TO_H = airport_fog.PRE_FROM_H, airport_fog.PRE_TO_H

_KEY_TIME = re.compile(r"_C_[A-Z]{4}_(\d{14})")


def list_keys(get, now_utc: datetime, hours: int = LOOKBACK_H + 1) -> List[str]:
    """Keys of the files the NCM published in the last `hours` hours. get: requests.get or the like."""
    keys: List[str] = []
    token: Optional[str] = None
    since = (now_utc - timedelta(hours=hours)).strftime("%Y%m%d%H%M%S")
    for _ in range(10):
        params = {"list-type": "2", "prefix": PREFIX, "max-keys": "1000"}
        if token:
            params["continuation-token"] = token
        r = get(BUCKET + "/", params=params, timeout=20)
        if r.status_code != 200:
            break
        text = r.text
        for k in re.findall(r"<Key>([^<]+)</Key>", text):
            m = _KEY_TIME.search(k)
            if m and m.group(1) >= since:
                keys.append(k)
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", text)
        if not m or "<IsTruncated>true</IsTruncated>" not in text:
            break
        token = m.group(1)
    return keys


def decode(data: bytes) -> Optional[Dict]:
    """One BUFR SYNOP message -> {wmo, obs_utc, temp_c, dew_c, wind_kt, wind_dir, rain_mm}, or None."""
    from pybufrkit.decoder import Decoder
    from pybufrkit.dataquery import DataQuerent, NodePathParser
    try:
        msg = Decoder().process(data)
    except Exception:
        return None
    q = DataQuerent(NodePathParser())

    def val(path: str):
        try:
            r = q.query(msg, path).all_values(flat=True)
            return r[0][0] if r and r[0] else None
        except Exception:
            return None

    block, num = val("001001"), val("001002")
    y, mo, d, h, mi = (val(p) for p in ("004001", "004002", "004003", "004004", "004005"))
    if block is None or num is None or None in (y, mo, d, h):
        return None
    t, td = val("012101"), val("012103")
    ws, wd = val("011002"), val("011001")
    msl = val("010051")
    try:
        obs = datetime(int(y), int(mo), int(d), int(h), int(mi or 0), tzinfo=timezone.utc)
    except ValueError:
        return None
    return {"wmo": int(block) * 1000 + int(num), "obs_utc": int(obs.timestamp()),
            "temp_c": None if t is None else round(float(t) - 273.15, 1),
            "dew_c": None if td is None else round(float(td) - 273.15, 1),
            "wind_kt": None if ws is None else round(float(ws) * 1.943844, 1),
            "wind_dir": wd, "rain_mm": val("013011"),
            "pres_hpa": None if msl is None else round(float(msl) / 100, 1)}


def fetch(get, now_utc: datetime) -> List[Dict]:
    """Recent reports of the STATIONS from the WIS2 global cache. Errors give an empty list."""
    out: List[Dict] = []
    if not ON:
        return out
    try:
        keys = newest_per_station(list_keys(get, now_utc))
    except Exception:
        return out

    def one(k: str) -> Optional[Dict]:
        try:
            r = get(f"{BUCKET}/{k}", timeout=15)
            return decode(r.content) if r.status_code == 200 else None
        except Exception:
            return None

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as ex:
        for rec in ex.map(one, keys):
            if rec and rec["wmo"] in STATIONS:
                out.append(rec)
    return out


_KEY_STATION = re.compile(r"/A_IS[A-Z]{2}\d{2}([A-Z]{4})\d{6}_")


def newest_per_station(keys: List[str], n: int = 3) -> List[str]:
    """The n newest files of each station (the latest report and the ones before it, for is_precursor)."""
    by: Dict[str, List[str]] = {}
    for k in keys:
        m, t = _KEY_STATION.search(k), _KEY_TIME.search(k)
        if m and t:
            by.setdefault(m.group(1), []).append(k)
    out: List[str] = []
    for ks in by.values():
        out += sorted(ks, key=lambda k: _KEY_TIME.search(k).group(1), reverse=True)[:n]
    return out


def to_station_obs(rec: Dict) -> Dict:
    """A report in the form stations_ai.parse_synop gives (wind in km/h, time_utc naive UTC), for the station page."""
    t, td = rec.get("temp_c"), rec.get("dew_c")
    kt = rec.get("wind_kt")
    when = datetime.fromtimestamp(int(rec["obs_utc"]), tz=timezone.utc).replace(tzinfo=None)
    raw = (f"WIS2 SYNOP (BUFR) {rec['wmo']} {when:%Y-%m-%d %H:%M}Z: T {t} °C, Td {td} °C, "
           f"wind {rec.get('wind_dir')}° {kt} kt, MSL {rec.get('pres_hpa')} hPa")
    return {"wmo": rec["wmo"], "temp": t, "dew": td, "rh": airport_fog.rh_pct(t, td),
            "wind": None if kt is None else round(kt * 1.852, 1), "wdir": rec.get("wind_dir"),
            "pres": rec.get("pres_hpa"), "vis": None, "wx": None, "source": "SYNOP", "raw": raw, "time_utc": when}


def latest_station_obs(items: Iterable[Dict]) -> Dict[int, Dict]:
    """{wmo: latest report as to_station_obs} for every station in the reports."""
    best: Dict[int, Dict] = {}
    for r in items:
        if r.get("wmo") is None or r.get("temp_c") is None:
            continue
        if r["wmo"] not in best or r["obs_utc"] > best[r["wmo"]]["obs_utc"]:
            best[r["wmo"]] = r
    return {w: to_station_obs(r) for w, r in best.items()}


def _local(rec: Dict) -> datetime:
    return datetime.fromtimestamp(int(rec["obs_utc"]), tz=airport_fog.UAE).replace(tzinfo=None)


def _dd(rec: Dict) -> Optional[float]:
    t, td = rec.get("temp_c"), rec.get("dew_c")
    if not isinstance(t, (int, float)) or not isinstance(td, (int, float)):
        return None
    return t - td


def is_precursor(last: Dict, prev: Optional[Dict]) -> bool:
    """See PRE_* above. prev: the station's report about an hour before `last`."""
    h = _local(last).hour
    if not (h >= PRE_FROM_H or h <= PRE_TO_H):
        return False
    dd, wind = _dd(last), last.get("wind_kt")
    if dd is None or dd > PRE_DD_C or (isinstance(wind, (int, float)) and wind > PRE_WIND_KT):
        return False
    if prev is None or not (timedelta(minutes=30) <= _local(last) - _local(prev) <= timedelta(minutes=90)):
        return False
    dp = _dd(prev)
    return dp is not None and dp <= PRE_DD_PREV_C


def summary(rec: Dict) -> Dict:
    """Same keys as airport_fog._summary, so warnings_ai can word it the same way."""
    sector, name_ar, name_en = STATIONS[rec["wmo"]]
    return {"icao": None, "wmo": rec["wmo"], "source": "synop", "sector": sector, "name_ar": name_ar, "name_en": name_en,
            "obs_time": _local(rec).strftime("%Y-%m-%dT%H:%M"), "onset": None, "vis_m": None, "rvr_m": None,
            "wind_kt": rec.get("wind_kt"), "wx": None, "temp_c": rec.get("temp_c"), "dew_c": rec.get("dew_c"),
            "rh": airport_fog.rh_pct(rec.get("temp_c"), rec.get("dew_c")), "raw": None}


def status(items: Iterable[Dict], now: datetime) -> Dict[str, Dict[str, Dict]]:
    """{"likely": {area: station whose reports show fog about to form}, "latest": {wmo: summary of latest report}}.
    now: naive UAE local time. Of several stations of one area, the one with the smallest depression stands for it."""
    by: Dict[int, List[Dict]] = {}
    for r in items:
        if r.get("wmo") in STATIONS and _local(r) <= now:
            by.setdefault(r["wmo"], []).append(r)
    likely: Dict[str, Dict] = {}
    latest: Dict[int, Dict] = {}
    for wmo, rs in by.items():
        rs = sorted({r["obs_utc"]: r for r in rs}.values(), key=lambda r: r["obs_utc"])
        last = rs[-1]
        if now - _local(last) > timedelta(minutes=MAX_AGE_MIN):
            continue
        latest[wmo] = summary(last)
        prev = rs[-2] if len(rs) > 1 else None
        if is_precursor(last, prev):
            s = summary(last)
            cur = likely.get(s["sector"])
            if cur is None or (_dd(last) or 0) < (cur["temp_c"] - cur["dew_c"]):
                likely[s["sector"]] = s
    return {"likely": likely, "latest": latest}
