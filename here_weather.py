"""Weather at the visitor's own position: now and the next six hours.

The phone's browser gives the position (geo_here component, only after the visitor allows it). The site's three
models (ECMWF, GFS, ICON) are then computed at that exact point with the same steps as every station (learned
bias, terrain physics from the point's own elevation, learned blend; app.here_point_forecast), and the sky "now"
comes from the geostationary satellites: the sunlight that reached the ground in the last hour against a clear sky
(satellite_now; by day only). Wind and humidity "now" take a fresh airport report within 25 km, as the home card
does. Warnings are the site's own, from the forecast, for the place's area. When the point cannot be computed
(Open-Meteo refused, or the daily allowance is near its end) the card falls back to the nearest forecast point.

Privacy: the browser rounds the position to 0.01° (about 1 km) before sending it; the position is never written to
a log, a file, the URL or a shared cache, and lives only in the visitor's own session.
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

TXT = {
    "ar": {"title": "طقس موقعك", "near": "أقرب نقطة تنبؤ", "km": "كم", "feels": "الإحساس", "hum": "الرطوبة",
           "wind": "الرياح", "gust": "الهبات", "kmh": "كم/س", "now": "الآن", "next": "الساعات الست القادمة",
           "rain": "مطر", "obs": "الرياح والرطوبة الآن من رصد {name} الساعة {time}",
           "warn": "التحذيرات السارية لمنطقتك", "nowarn": "لا تحذيرات سارية أو قادمة لمنطقتك ({area}) ضمن مهلة النشر.",
           "src_gps": "حسب موقع هاتفك",
           "exact": "محسوب لموقعك من نماذج ECMWF وGFS وICON", "elev": "الارتفاع {m} م",
           "sat": "السماء الآن من القمر الصناعي (قراءة {time}): {sky}",
           "sat_night": "القمر الصناعي يقيس السماء في النهار فقط، فحالة الآن من النماذج.",
           "sat_none": "قراءة القمر الصناعي غير متاحة الآن، فحالة الآن من النماذج.",
           "cloudy": "غائم", "overcast": "غائم كلياً", "sat_haze": "صافية مع غبار عالق",
           "calm": "هادئة", "clear": "سماء صافية", "clearN": "ليلة صافية", "pc": "غائم جزئياً", "rainT": "أمطار متفرقة",
           "storm": "عواصف رعدية", "fog": "ضباب", "mist": "شبورة", "dust": "غبار ورياح نشطة", "haze": "غبار عالق",
           "kous": "سحب منخفضة رطبة"},
    "en": {"title": "Weather where you are", "near": "Nearest forecast point", "km": "km", "feels": "Feels like",
           "hum": "Humidity", "wind": "Wind", "gust": "Gusts", "kmh": "km/h", "now": "Now", "next": "Next six hours",
           "rain": "rain", "obs": "Wind and humidity now from {name}, {time}",
           "warn": "Warnings for your area", "nowarn": "No warnings in force or coming up for your area ({area}).",
           "src_gps": "From your phone's location",
           "exact": "Computed for your position from ECMWF, GFS and ICON", "elev": "elevation {m} m",
           "sat": "Sky now from the satellite ({time} reading): {sky}",
           "sat_night": "The satellite reads the sky by day only, so now comes from the models.",
           "sat_none": "No satellite reading right now, so now comes from the models.",
           "cloudy": "Cloudy", "overcast": "Overcast", "sat_haze": "Clear with suspended dust",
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


SAT_MIN_SUN = 12.0          # below this sun elevation the clear-sky ratio is not reliable: no satellite reading
SAT_MAX_AGE_H = 3           # an hourly value older than this is not "now"
SAT_CLEAR, SAT_PART, SAT_CLOUDY = 0.80, 0.55, 0.30   # clear-sky index lines (measured / clear-sky sunlight)
SAT_HAZE_DIFFUSE = 0.40     # clear-sky index high but this share of the light scattered: suspended dust / haze


def clear_sky_ghi(sun_el: float) -> float:
    """Haurwitz clear-sky global irradiance (W/m²) for a sun elevation in degrees."""
    cz = math.sin(math.radians(sun_el))
    return 0.0 if cz <= 0 else 1098.0 * cz * math.exp(-0.057 / cz)


def satellite_now(payload: Dict, lat: float, lon: float, now: pd.Timestamp) -> Optional[Dict]:
    """Open-Meteo satellite radiation answer (hourly mean of the hour before each time, local time) -> the sky in
    the last hour: {"time", "k", "diffuse", "sky"} with sky one of clear / haze / pc / cloudy / overcast, or
    {"night": True} when the sun is too low, or None when there is no usable value."""
    h = (payload or {}).get("hourly") or {}
    times, ghi = h.get("time") or [], h.get("shortwave_radiation") or []
    dhi = h.get("diffuse_radiation") or [None] * len(ghi)
    now = pd.Timestamp(now)
    best = None
    for i, t in enumerate(times):
        try:
            ts = pd.Timestamp(t)
        except Exception:
            continue
        if ts > now or (now - ts) > pd.Timedelta(hours=SAT_MAX_AGE_H) or i >= len(ghi) or ghi[i] is None:
            continue
        if best is None or ts > best[0]:
            best = (ts, float(ghi[i]), (None if i >= len(dhi) or dhi[i] is None else float(dhi[i])))
    sun_now = sun_elevation(lat, lon, now - pd.Timedelta(hours=4))
    if best is None:
        return {"night": True} if sun_now < SAT_MIN_SUN else None
    ts, g, d = best
    # the value is the mean of the hour before ts: compare with the clear-sky mean of that same hour
    mids = [ts - pd.Timedelta(minutes=m) for m in range(5, 60, 10)]
    els = [sun_elevation(lat, lon, m - pd.Timedelta(hours=4)) for m in mids]
    if min(els) < SAT_MIN_SUN:
        return {"night": True}
    cs = sum(clear_sky_ghi(e) for e in els) / len(els)
    if cs < 150:
        return {"night": True}
    k = max(0.0, g / cs)
    frac = (d / g) if (d is not None and g > 1) else None
    if k >= SAT_CLEAR:
        sky = "haze" if (frac is not None and frac >= SAT_HAZE_DIFFUSE) else "clear"
    elif k >= SAT_PART:
        sky = "pc"
    elif k >= SAT_CLOUDY:
        sky = "cloudy"
    else:
        sky = "overcast"
    return {"time": ts.strftime("%H:%M"), "k": round(k, 2), "diffuse": (round(frac, 2) if frac is not None else None),
            "sky": sky}


SAT_ICON = {"clear": "☀️", "haze": "🌤️", "pc": "⛅", "cloudy": "☁️", "overcast": "☁️"}
SAT_WORD = {"clear": "clear", "haze": "sat_haze", "pc": "pc", "cloudy": "cloudy", "overcast": "overcast"}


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


def _nearest_station(df: pd.DataFrame, lat: float, lon: float) -> Tuple[Optional[str], float]:
    pts = df.groupby("Station")[["Latitude", "Longitude"]].first()
    if pts.empty:
        return None, float("inf")
    d = pts.apply(lambda r: dashboard_ai._km((lat, lon), (float(r["Latitude"]), float(r["Longitude"]))), axis=1)
    sid = d.idxmin()
    return sid, float(d[sid])


def point_payload(df: pd.DataFrame, now: pd.Timestamp, lat: float, lon: float, lang: str,
                  label: Optional[Callable[[str], str]] = None, obs: Optional[Dict[str, Dict]] = None,
                  stations: Optional[Dict[str, Dict]] = None, point: Optional[Dict] = None,
                  sat: Optional[Dict] = None) -> Optional[Dict]:
    """Now and the next HOURS_AHEAD hours at (lat, lon).

    point: the models computed at the exact position (app.here_point_forecast: lists t, f, w, g, d, h, storm, rain,
    fog, dust, kous, times, iso). Without it, the nearest forecast point of the site's table is used.
    sat: satellite_now() for the sky now. Returns None outside the UAE or with no forecast point within MAX_KM."""
    if df is None or df.empty or not in_uae(lat, lon):
        return None
    label = label or (lambda x: x)
    sid, dist = _nearest_station(df, lat, lon)
    if sid is None or dist > MAX_KM:
        return None
    keys = ("t", "f", "w", "g", "d", "h", "storm", "rain", "fog", "dust", "kous")
    if point and point.get("times"):
        c = {k: list(point[k]) for k in keys}
        times, isos = point["times"], point["iso"]
        # the temperature nudge toward the latest airport report (app.py, next 6 h) of the nearest forecast point
        if "Nudge" in df and "TS" in df:
            nd = df[df["Station"] == sid].set_index("TS")["Nudge"]
            for i, iso in enumerate(isos):
                v = nd.get(pd.Timestamp(iso))
                if v is not None and not pd.isna(v) and c["t"][i] is not None:
                    c["t"][i] = round(c["t"][i] + float(v), 1)
                    c["f"][i] = round(c["f"][i] + float(v), 1) if c["f"][i] is not None else None
        o_meta = None
        if obs and times:                                   # wind and humidity now from a near, fresh airport report
            near = [(c_, dashboard_ai._km((lat, lon), dashboard_ai.OBS_AIRPORTS[c_][:2])) for c_ in obs
                    if c_ in dashboard_ai.OBS_AIRPORTS]
            near = [x for x in near if x[1] <= dashboard_ai.OBS_MAX_KM]
            if near:
                code = min(near, key=lambda x: x[1])[0]
                o = dashboard_ai.observed_now(obs.get(code), now)
                if o:
                    for k_ in ("d", "w", "g", "h"):
                        if k_ in o:
                            c[k_][0] = o[k_]
                    if "dust_set" in o:
                        c["dust"][0] = o["dust_set"]
                    elif "dust_cap" in o and c["dust"][0] is not None:
                        c["dust"][0] = min(c["dust"][0], o["dust_cap"])
                    o_meta = {"code": code, "time": o["time"],
                              "name": dashboard_ai.OBS_AIRPORTS[code][2 if lang == "ar" else 3]}
        exact = True
    else:
        p = dashboard_ai.city_payload(df, now, lang, label, hours=HOURS_AHEAD + 1, obs=obs,
                                      cities=[("here", "موقعك", "Your place", lat, lon, "city")])
        if not p.get("cities"):
            return None
        c0 = p["cities"][0]
        c = {k: c0[k] for k in keys}
        times, isos, o_meta, exact = p["times"], p["iso"], c0.get("obs"), False
    hours = []
    for i, (hh, iso) in enumerate(zip(times, isos)):
        s = {k: (c[k][i] if i < len(c[k]) else None) for k in keys}
        night = sun_elevation(lat, lon, pd.Timestamp(iso) - pd.Timedelta(hours=4)) < -4
        s["icon"], s["cond"] = condition(s, night, lang)
        s["hour"] = hh
        hours.append(s)
    if not hours:
        return None
    t = TXT["ar" if lang == "ar" else "en"]
    if sat and sat.get("sky"):                              # the sky now: what the satellite saw in the last hour
        n = hours[0]
        model_icon, model_cond = n["icon"], n["cond"]
        if model_icon not in ("⛈️", "🌧️", "🌫️", "🌪️"):     # a forecast hazard keeps its own icon and words
            n["icon"], n["cond"] = SAT_ICON[sat["sky"]], t[SAT_WORD[sat["sky"]]]
    return {"station": sid, "station_label": label(sid), "km": round(dist, 1), "now": hours[0],
            "next": hours[1:HOURS_AHEAD + 1], "obs": o_meta, "exact": exact, "sat": sat,
            "models": (point or {}).get("models"), "elev": (point or {}).get("elev"),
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


def card_html(p: Dict, warns: List[Dict], sector: Optional[str], lang: str,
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
    sat = p.get("sat")
    if sat and sat.get("sky"):
        sat_line = t["sat"].format(time=sat["time"], sky=t[SAT_WORD[sat["sky"]]])
    elif sat and sat.get("night"):
        sat_line = t["sat_night"]
    else:
        sat_line = t["sat_none"]
    obs += f"<div class='ob'>🛰️ {escape(sat_line)}</div>"
    if p.get("exact"):
        src = t["exact"] + (" · " + t["elev"].format(m=p["elev"]) if p.get("elev") is not None else "")
    else:
        src = f"{t['near']}: {p['station_label']} ({p['km']:.0f} {t['km']})"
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
            + f"<div class='hw'><div class='hd'>📍 {t['title']}<span class='src'>{t['src_gps']}</span></div>"
            f"<div class='nr'>{escape(src)}</div>"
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
