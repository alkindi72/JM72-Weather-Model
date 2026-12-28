"""
Public forecast file for 71wm (machine-readable JSON).

The site page is built with JavaScript, so other programs cannot read its forecast from the page. Every three
hours the site writes the forecast it shows to one static file on the warnings-archive branch, next to the
warnings feed, so it never triggers a redeploy of the site:

    https://raw.githubusercontent.com/alkindi72/JM72-Weather-Model/warnings-archive/forecast/latest.json

It lets the owner (or any tool he chooses) read 71wm's own forecast, compare it with what was observed to check
its calibration, and see that the site is running: "published_at" moves every three hours, so a file older than
"stale_after_hours" means the site has stopped. Each update is a commit, so the branch history keeps every
issued forecast for later verification.

What goes in: per forecast location, every three hours over five days, the values of the public forecast table
(temperature, humidity, wind, rain, thunderstorm, fog, dust and Al-Kous chances, dust, and the visibility the
home page would show) and the calibrated chance where calibration is in use. Nothing from the AI lab or the admin pages is
read, and no extra Open-Meteo request is made: the file is built from the table the page already computed.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

UAE = timezone(timedelta(hours=4))
PATH = "forecast/latest.json"
FILE_URL = "https://raw.githubusercontent.com/alkindi72/JM72-Weather-Model/warnings-archive/" + PATH
STEP_H = 3                    # one value every 3 hours, at 00, 03, 06 ... UAE time
EVERY_H = 3                   # the file is rewritten once per 3-hour slot
STALE_AFTER_H = 4             # older than this: the site has stopped publishing
SCHEMA = 1
_BARE_GULF = re.compile(r"الخليج(?!\s*العربي)")

# output field: (column of the forecast table, decimals, description)
FIELDS: Dict[str, tuple] = {
    "temp_c": ("Temperature", 1, "air temperature at 2 m, °C"),
    "feels_like_c": ("Apparent Temp", 1, "apparent (feels-like) temperature, °C"),
    "rh_pct": ("Humidity", 0, "relative humidity, %"),
    "wind_kmh": ("Wind", 1, "mean wind at 10 m, km/h"),
    "gust_kmh": ("Gust", 1, "wind gusts at 10 m, km/h"),
    "wind_dir_deg": ("Wind Dir", 0, "wind direction, degrees (from)"),
    "rain_mm": ("Rain mm", 1, "rain in the hour ending at this time, mm (mean of the models)"),
    "rain_chance": ("Drizzle Prob", 0, "chance of rain, % (site index)"),
    "storm_chance": ("Storm Probability", 0, "chance of thunderstorms, % (site index)"),
    "fog_chance": ("Fog Probability", 0, "chance of fog, % (site index)"),
    "dust_index": ("Shamal Index", 0, "wind-raised dust index, 0-100"),
    "kous_chance": ("AlKous Prob", 0, "chance of Al-Kous wind, % (site index)"),
    "dust_ugm3": ("CAMS Dust", 0, "surface dust concentration (CAMS), µg/m³"),
    "visibility_km": (None, 1, "expected visibility, km, on the home page's rule: fog where the calibrated fog chance "
                               "passes the fog warning's line, dust where the calibrated dust chance passes the dust "
                               "warning's line; null = over 10 km"),
    "rain_cal": ("Rain Real", 0, "calibrated chance of rain within 6 h, %; null = no calibration in use"),
    "storm_cal": ("Storm Real", 0, "calibrated chance of thunderstorms within 6 h, %; null = no calibration in use"),
    "fog_cal": ("Fog Real", 0, "calibrated chance of fog within 6 h, %; null = no calibration in use"),
    "dust_cal": ("Dust Real", 0, "calibrated chance of dust within 6 h, %; null = no calibration in use"),
    "kous_cal": ("Kous Real", 0, "calibrated chance of Al-Kous within 6 h, %; null = no calibration in use"),
    "models": ("ModelsUsed", 0, "number of models behind the value"),
}


def _gulf(text: str) -> str:
    """The sea is always «الخليج العربي», never the bare word."""
    return _BARE_GULF.sub("الخليج العربي", text)


def _num(v: Any, nd: int) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return int(round(f)) if nd == 0 else round(f, nd)


def _local(ts) -> datetime:
    d = ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else ts
    return d.replace(tzinfo=UAE) if d.tzinfo is None else d.astimezone(UAE)


def slot_of(base: datetime) -> str:
    """The 3-hour slot a forecast issued at `base` (UAE time) belongs to."""
    b = _local(base)
    return b.replace(hour=b.hour - b.hour % EVERY_H, minute=0, second=0, microsecond=0).isoformat()


def build_doc(df, base: datetime, cycle: str, stations: Dict[str, Dict[str, Any]],
              names_ar: Optional[Dict[str, str]] = None, visibility: Optional[Callable] = None,
              now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    """Turn the page's forecast table (one row per location and hour, column "TS" = local time) into the file.

    `visibility` takes one row of the table and returns the expected visibility in km, or None for over 10 km
    (dashboard_ai.row_visibility: the same rule as the home page, so raw CAMS dust never lowers it by itself)."""
    if df is None or df.empty or "TS" not in df.columns or "Station" not in df.columns:
        return None
    names_ar = names_ar or {}
    now = (now or datetime.now(UAE)).astimezone(UAE)
    d = df[df["TS"].map(lambda t: t is not None and t == t and _local(t).hour % STEP_H == 0)]
    if d.empty:
        return None
    times = sorted({_local(t) for t in d["TS"]})
    index = {t: i for i, t in enumerate(times)}
    locations: List[Dict[str, Any]] = []
    for name, rows in d.groupby("Station", sort=False):
        c = stations.get(name) or {}
        first = rows.iloc[0]
        loc: Dict[str, Any] = {
            "id": name,
            "name_ar": _gulf(str(names_ar.get(name, name))),
            "lat": c.get("lat", _num(first.get("Latitude"), 4)),
            "lon": c.get("lon", _num(first.get("Longitude"), 4)),
            "type": c.get("type"),
            "sector": _gulf(str(first.get("Sector", ""))),
            "region": first.get("Region") if isinstance(first.get("Region"), str) else None,
        }
        series = {k: [None] * len(times) for k in FIELDS}
        for _, r in rows.iterrows():
            i = index[_local(r["TS"])]
            for key, (col, nd, _) in FIELDS.items():
                if col is not None and col in r.index:
                    series[key][i] = _num(r[col], nd)
            if visibility is not None:
                try:
                    series["visibility_km"][i] = _num(visibility(r), 1)
                except Exception:
                    pass
        # drop fields that are empty for this location (keeps the file small); readers treat a missing field as null
        loc.update({k: v for k, v in series.items() if any(x is not None for x in v)})
        locations.append(loc)
    return {
        "site": "71WM",
        "schema": SCHEMA,
        "published_at": now.isoformat(timespec="seconds"),
        "issued_at": _local(base).isoformat(timespec="minutes"),
        "model_cycle": cycle,
        "update_every_hours": EVERY_H,
        "stale_after_hours": STALE_AFTER_H,
        "timezone": "Asia/Dubai (+04:00)",
        "file_url": FILE_URL,
        "fields": {k: v[2] for k, v in FIELDS.items()},
        "times": [t.isoformat(timespec="minutes") for t in times],
        "locations": locations,
    }


def to_text(doc: Dict[str, Any]) -> str:
    """Compact JSON: one line for the header keys, one line per location, so diffs stay readable."""
    head = {k: v for k, v in doc.items() if k != "locations"}
    body = json.dumps(head, ensure_ascii=False, separators=(",", ":"))[:-1]
    locs = ",\n".join(json.dumps(loc, ensure_ascii=False, separators=(",", ":")) for loc in doc["locations"])
    return body + ',"locations":[\n' + locs + "\n]}\n"


# ---------------------------------------------------------------------------
# Publishing: once per 3-hour slot per server process, in the background so the page never waits
# ---------------------------------------------------------------------------
STATE: Dict[str, Any] = {"slot": None, "ok": None, "at": None, "busy": False, "error": None}
_LOCK = threading.Lock()


RETRY_AFTER_S = 3600          # a failed write is tried again after an hour, not on every rerun


def due(base: datetime, now_s: Optional[float] = None) -> bool:
    if STATE["busy"]:
        return False
    if STATE["slot"] != slot_of(base):
        return True
    return STATE["ok"] is False and ((now_s or time.time()) - (STATE["at"] or 0)) > RETRY_AFTER_S


def publish(doc: Dict[str, Any], store, slot: str) -> bool:
    put = getattr(store, "put_file", None)
    if put is None:              # no WARN_ARCHIVE_TOKEN: the register uses local files, nothing to publish to
        STATE.update(ok=False, error="no GitHub token")
        return False
    ok = bool(put(PATH, to_text(doc), f"71wm forecast {doc['issued_at']}"))
    STATE.update(ok=ok, at=time.time(), error=None if ok else "GitHub refused the write")
    return ok


def maybe_publish(df, base: datetime, cycle: str, stations: Dict[str, Dict[str, Any]], store_factory: Callable,
                  names_ar: Optional[Dict[str, str]] = None, visibility: Optional[Callable] = None,
                  background: bool = True) -> bool:
    """Build and write the file if this 3-hour slot has not been published yet. Returns True when started."""
    with _LOCK:
        if not due(base):
            return False
        doc = build_doc(df, base, cycle, stations, names_ar, visibility)
        if doc is None:
            return False
        slot = slot_of(base)
        STATE.update(slot=slot, busy=True)       # claimed now, so other visitors' reruns do not publish again

    def run():
        try:
            publish(doc, store_factory(), slot)
        except Exception as exc:                 # never break the page; try again in the next slot
            STATE.update(ok=False, error=str(exc)[:200], at=time.time())
        finally:
            STATE["busy"] = False

    if background:
        threading.Thread(target=run, name="71wm-forecast-feed", daemon=True).start()
    else:
        run()
    return True
