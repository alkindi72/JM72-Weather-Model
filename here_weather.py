"""Weather at the visitor's own place: now and the next six hours, from the site's own forecast table.

The phone's browser gives the position (geo_here component, only after the visitor allows it), or the visitor picks
a place. The card then reads the 71WM forecast point nearest to that place, the same rows the warnings and the
home cards use, so what it shows always matches the site's warnings. "Now" takes the fresh airport report for wind,
humidity and dust the same way the home card does (dashboard_ai.city_payload); warnings still come from the forecast
alone. Pure functions (no Streamlit), except the component wrapper at the end.

Privacy: the browser rounds the position to 0.01° (about 1 km) before sending it; the position is never written to
a log, a file, the URL or a cache, and lives only in the visitor's own session.
"""

from __future__ import annotations

import math
import os
from html import escape
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd

import dashboard_ai
import warnings_ai

UAE_BOX = (22.40, 26.40, 51.40, 56.60)    # lat min, lat max, lon min, lon max (with a margin over the sea)
MAX_KM = 40.0                             # a forecast point farther than this does not speak for the place
HOURS_AHEAD = 6
EAST_COAST = "الساحل الشرقي"

# places to choose from when the browser gives no position: key, ar, en, lat, lon
PLACES: List[Tuple[str, str, str, float, float]] = [
    (k, ar, en, la, lo) for k, ar, en, la, lo, _ in dashboard_ai.CITIES
] + [
    ("ajm", "عجمان", "Ajman", 25.41, 55.45),
    ("uaq", "أم القيوين", "Umm Al Quwain", 25.56, 55.55),
    ("kfk", "خورفكان", "Khor Fakkan", 25.34, 56.35),
    ("klb", "كلباء", "Kalba", 25.05, 56.35),
    ("dba", "دبا", "Dibba", 25.62, 56.27),
    ("hta", "حتا", "Hatta", 24.80, 56.12),
    ("msf", "مسافي", "Masafi", 25.32, 56.16),
    ("dhd", "الذيد", "Al Dhaid", 25.29, 55.88),
    ("swh", "سويحان", "Sweihan", 24.47, 55.33),
    ("mdz", "مدينة زايد", "Madinat Zayed", 23.68, 53.70),
    ("rws", "الرويس", "Ruwais", 24.11, 52.73),
    ("gyt", "غياثي", "Ghayathi", 23.84, 52.81),
]

TXT = {
    "ar": {"title": "طقس موقعك", "near": "أقرب نقطة تنبؤ", "km": "كم", "feels": "الإحساس", "hum": "الرطوبة",
           "wind": "الرياح", "gust": "الهبات", "kmh": "كم/س", "now": "الآن", "next": "الساعات الست القادمة",
           "rain": "مطر", "obs": "الرياح والرطوبة الآن من رصد {name} الساعة {time}",
           "warn": "التحذيرات السارية لمنطقتك", "nowarn": "لا تحذيرات سارية أو قادمة لمنطقتك ({area}) ضمن مهلة النشر.",
           "src_gps": "حسب موقع هاتفك", "src_pick": "حسب المكان الذي اخترته",
           "calm": "هادئة", "clear": "سماء صافية", "clearN": "ليلة صافية", "pc": "غائم جزئياً", "rainT": "أمطار متفرقة",
           "storm": "عواصف رعدية", "fog": "ضباب", "mist": "شبورة", "dust": "غبار ورياح نشطة", "haze": "غبار عالق",
           "kous": "سحب منخفضة رطبة"},
    "en": {"title": "Weather where you are", "near": "Nearest forecast point", "km": "km", "feels": "Feels like",
           "hum": "Humidity", "wind": "Wind", "gust": "Gusts", "kmh": "km/h", "now": "Now", "next": "Next six hours",
           "rain": "rain", "obs": "Wind and humidity now from {name}, {time}",
           "warn": "Warnings for your area", "nowarn": "No warnings in force or coming up for your area ({area}).",
           "src_gps": "From your phone's location", "src_pick": "For the place you picked",
           "calm": "calm", "clear": "Clear sky", "clearN": "Clear night", "pc": "Partly cloudy", "rainT": "Scattered rain",
           "storm": "Thunderstorms", "fog": "Fog", "mist": "Mist", "dust": "Dust & fresh winds", "haze": "Suspended dust",
           "kous": "Low moist cloud"},
}


def in_uae(lat: float, lon: float) -> bool:
    return UAE_BOX[0] <= lat <= UAE_BOX[1] and UAE_BOX[2] <= lon <= UAE_BOX[3]


def valid_position(value) -> Optional[Tuple[float, float]]:
    """The component's answer -> (lat, lon) rounded to 0.01°, or None when there is no usable position."""
    if not isinstance(value, dict) or value.get("status") != "ok":
        return None
    try:
        lat, lon = float(value["lat"]), float(value["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return round(lat, 2), round(lon, 2)


def sun_elevation(lat: float, lon: float, ts_utc: pd.Timestamp) -> float:
    """Solar elevation in degrees (NOAA approximation, good to about half a degree)."""
    ts = pd.Timestamp(ts_utc)
    doy = ts.dayofyear
    hour = ts.hour + ts.minute / 60
    g = 2 * math.pi / 365 * (doy - 1 + (hour - 12) / 24)
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                    - 0.040849 * math.sin(2 * g))
    tst = hour * 60 + eqt + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cos_z = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    return 90 - math.degrees(math.acos(max(-1.0, min(1.0, cos_z))))


def condition(s: Dict, night: bool, lang: str) -> Tuple[str, str]:
    """Icon and words for one hour, the same rules as the home card (home_views.cond)."""
    t = TXT["ar" if lang == "ar" else "en"]
    g = lambda k: s.get(k) or 0
    windy = g("w") >= 25 or g("g") >= 40
    if g("storm") >= 55:
        return "⛈️", t["storm"]
    if g("rain") >= 50:
        return "🌧️", t["rainT"]
    if g("fog") >= 55:
        return "🌫️", t["fog"]
    if g("dust") >= 60 and windy:
        return "🌪️", t["dust"]
    if g("fog") >= 35:
        return "🌫️", t["mist"]
    if g("dust") >= 40:
        return "🌫️", t["haze"]
    if g("kous") >= 50:
        return "☁️", t["kous"]
    if g("h") >= 85 or g("rain") >= 30 or g("storm") >= 30:
        return ("☁️" if night else "⛅"), t["pc"]
    return ("🌙", t["clearN"]) if night else ("☀️", t["clear"])


def point_payload(df: pd.DataFrame, now: pd.Timestamp, lat: float, lon: float, lang: str,
                  label: Optional[Callable[[str], str]] = None, obs: Optional[Dict[str, Dict]] = None,
                  stations: Optional[Dict[str, Dict]] = None) -> Optional[Dict]:
    """Now and the next HOURS_AHEAD hours at the forecast point nearest (lat, lon).

    Returns None when the place is outside the UAE or no forecast point lies within MAX_KM."""
    if df is None or df.empty or not in_uae(lat, lon):
        return None
    ar, en = ("موقعك", "Your place")
    p = dashboard_ai.city_payload(df, now, lang, label, hours=HOURS_AHEAD + 1, obs=obs,
                                  cities=[("here", ar, en, lat, lon, "city")])
    if not p.get("cities"):
        return None
    c = p["cities"][0]
    sid = c["station_id"]
    pt = df[df["Station"] == sid][["Latitude", "Longitude"]].iloc[0]
    dist = dashboard_ai._km((lat, lon), (float(pt["Latitude"]), float(pt["Longitude"])))
    if dist > MAX_KM:
        return None
    hours = []
    for i, (hh, iso) in enumerate(zip(p["times"], p["iso"])):
        s = {k: (c[k][i] if i < len(c[k]) else None) for k in ("t", "f", "w", "g", "d", "h", "storm", "rain", "fog", "dust", "kous")}
        ts_utc = pd.Timestamp(iso) - pd.Timedelta(hours=4)
        night = sun_elevation(lat, lon, ts_utc) < -4
        s["icon"], s["cond"] = condition(s, night, lang)
        s["hour"] = hh
        hours.append(s)
    if not hours:
        return None
    return {"station": sid, "station_label": c["station"], "km": round(dist, 1), "now": hours[0],
            "next": hours[1:HOURS_AHEAD + 1], "obs": c.get("obs"),
            "type": ((stations or {}).get(sid) or {}).get("type")}


def warning_sector(lat: float, lon: float, sector_map: Dict[str, List[str]], stations: Dict[str, Dict]) -> Optional[str]:
    """The warning area of the place: the sector of the nearest forecast point that belongs to one."""
    best, best_km = None, None
    for sector, names in sector_map.items():
        for n in names:
            c = stations.get(n)
            if not c:
                continue
            d = dashboard_ai._km((lat, lon), (c["lat"], c["lon"]))
            if best_km is None or d < best_km:
                best, best_km = sector, d
    return best if best_km is not None and best_km <= MAX_KM else None


def matching_warnings(cards: List[Dict], sector: Optional[str], coastal: bool) -> List[Dict]:
    """The site's own forecast warnings that cover this place: land warnings for its sector and, on the coast,
    the marine warning for its sea. The observed-rain notice ("now" card) is left out."""
    out = []
    for w in cards or []:
        if w.get("observed") or w.get("kind") == "now":
            continue
        if w.get("kind") == "sea":
            if coastal and w.get("sea") == ("oman" if sector == EAST_COAST else "gulf"):
                out.append(w)
        elif sector and sector in (w.get("keys") or []):
            out.append(w)
    return out


def _num(v, nd=0, unit=""):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    return f"{round(float(v), nd):.{nd}f}{unit}"


CSS = """<style>
.hw{direction:%(dir)s;text-align:%(al)s;background:linear-gradient(135deg,#0c4a6e,#0f766e 70%%,#115e59);border-radius:22px;
 padding:16px 18px;margin:4px 0 14px;box-shadow:0 14px 34px rgba(12,74,110,.28)}
.hw *{color:#fff !important}
.hw .hd{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-weight:900;font-size:18px}
.hw .src{font-size:12.5px;opacity:.8;font-weight:700;background:rgba(255,255,255,.14);border-radius:99px;padding:2px 10px}
.hw .nr{font-size:13.5px;opacity:.85;margin-top:2px}
.hw .now{display:flex;align-items:center;gap:14px;margin:10px 0 6px;flex-wrap:wrap}
.hw .big{font-size:52px;line-height:1}
.hw .tmp{font-size:46px;font-weight:900;line-height:1}
.hw .cd{font-size:18px;font-weight:800}
.hw .kv{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:8px}
.hw .kv div{background:rgba(255,255,255,.1);border-radius:12px;padding:6px 10px}
.hw .kv small{display:block;font-size:12px;opacity:.75}
.hw .kv b{font-size:16px}
.hw .ob{font-size:12.5px;opacity:.75;margin-top:6px}
.hw .nx{font-size:14px;font-weight:800;margin:12px 0 6px;opacity:.9}
.hw .hrs{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px}
.hw .hr{background:rgba(255,255,255,.1);border-radius:12px;padding:6px 4px;text-align:center}
.hw .hr .h{font-size:13px;font-weight:800;opacity:.85}.hw .hr .i{font-size:24px}.hw .hr .t{font-size:17px;font-weight:900}
.hw .hr .w,.hw .hr .r{font-size:11.5px;opacity:.85}
.hw .wn{margin-top:12px}
.hw .ok{font-size:13.5px;background:rgba(34,197,94,.18);border:1px solid rgba(134,239,172,.5);border-radius:12px;padding:6px 12px;margin-top:12px}
@media(max-width:640px){.hw .kv{grid-template-columns:repeat(2,minmax(0,1fr))}.hw .hrs{grid-template-columns:repeat(3,minmax(0,1fr))}
 .hw .big{font-size:42px}.hw .tmp{font-size:38px}}
</style>"""


def card_html(p: Dict, warns: List[Dict], sector: Optional[str], lang: str, from_gps: bool,
              sector_en: Optional[Dict[str, str]] = None) -> str:
    ar = lang == "ar"
    t = TXT["ar" if ar else "en"]
    n = p["now"]
    wind_txt = t["calm"] if (n.get("w") or 0) < 3 else (
        (f"{warnings_ai._cardinal(n['d'], lang)} " if n.get("d") is not None else "") + f"{_num(n.get('w'))} {t['kmh']}")
    ltr = lambda v: f"<bdi dir='ltr'>{escape(v)}</bdi>"          # 26°, 50 %: keep the sign after the number in Arabic
    kv = [(t["feels"], ltr(_num(n.get("f"), 0, "°"))), (t["hum"], ltr(_num(n.get("h"), 0, "%"))),
          (t["wind"], escape(wind_txt)), (t["gust"], escape(f"{_num(n.get('g'))} {t['kmh']}"))]
    obs = ""
    if p.get("obs"):
        obs = f"<div class='ob'>📡 {escape(t['obs'].format(name=p['obs']['name'], time=p['obs']['time']))}</div>"
    hrs = []
    for s in p["next"]:
        wet = max(s.get("rain") or 0, s.get("storm") or 0)
        hrs.append(f"<div class='hr'><div class='h'>{escape(s['hour'][:5])}</div><div class='i' title='{escape(s['cond'])}'>{s['icon']}</div>"
                   f"<div class='t'>{ltr(_num(s.get('t'), 0, '°'))}</div><div class='w'>💨 {_num(s.get('w'))}</div>"
                   + (f"<div class='r'>💧 {ltr(f'{wet:.0f}%')}</div>" if wet >= 20 else "<div class='r'>&nbsp;</div>") + "</div>")
    area = (sector if ar else (sector_en or {}).get(sector, sector)) if sector else "—"
    if warns:
        wn = (f"<div class='wn'><div class='nx'>⚠️ {t['warn']}</div>"
              + "".join(warnings_ai.card_html(w, lang) for w in warns) + "</div>")
    else:
        wn = f"<div class='ok'>✅ {escape(t['nowarn'].format(area=area))}</div>"
    return (CSS % {"dir": "rtl" if ar else "ltr", "al": "right" if ar else "left"}
            + f"<div class='hw'><div class='hd'>📍 {t['title']}<span class='src'>{t['src_gps'] if from_gps else t['src_pick']}</span></div>"
            f"<div class='nr'>{t['near']}: {escape(p['station_label'])} (<bdi>{p['km']:.0f} {t['km']}</bdi>)</div>"
            f"<div class='now'><span class='big'>{n['icon']}</span><span class='tmp'>{ltr(_num(n.get('t'), 0, '°'))}</span>"
            f"<span class='cd'>{escape(n['cond'])}<br><small style='font-size:13px;opacity:.8'>{t['now']} {escape(n['hour'][:5])}</small></span></div>"
            f"<div class='kv'>" + "".join(f"<div><small>{k}</small><b>{v}</b></div>" for k, v in kv) + "</div>"
            + obs + f"<div class='nx'>🕒 {t['next']}</div><div class='hrs'>{''.join(hrs)}</div>" + wn + "</div>")


# ---------------------------------------------------------------------------
# Streamlit component: asks the browser for the position (only on a tap, or straight away when the visitor
# already allowed it before) and returns {"status": "ok", "lat", "lon"} or {"status": "denied"/"unavailable"/...}.
# ---------------------------------------------------------------------------
_COMPONENT = None


def locate(lang: str, key: str = "geo_here"):
    """Render the 'use my location' button; returns the component's last answer (None until the visitor acts)."""
    global _COMPONENT
    import streamlit.components.v1 as components
    if _COMPONENT is None:
        _COMPONENT = components.declare_component(
            "geo_here", path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "geo_component"))
    return _COMPONENT(lang=lang, key=key, default=None)
