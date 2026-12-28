"""Home "command center" intelligence: decision cards for everyday activities,
a 48-hour hazard ribbon, sector pulse summaries and the payload for the
animated digital-twin map. Pure functions (no Streamlit).
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

import dust as dustlib

# Index column -> its observation-calibrated chance (calibration.json through terrain_ai). The warnings are issued
# on the calibrated chance (warnings_ai.chance_of), so everything the home page shows uses it too; where a hazard
# has no calibration in use the index itself stands in, exactly as warnings_ai.chance_of does.
CAL_COLS = {"Storm Probability": "Storm Real", "Fog Probability": "Fog Real", "Drizzle Prob": "Rain Real",
            "Shamal Index": "Dust Real", "AlKous Prob": "Kous Real"}
KIND_OF = {"Storm Probability": "storm", "Fog Probability": "fog", "Drizzle Prob": "rain", "Shamal Index": "dust"}
LINE_KIND = {**KIND_OF, "AlKous Prob": "kous"}   # Al-Kous has no warning of its own: the general issue line
WIND_WARN_KMH = 45.0                             # warnings_ai.HAZARDS["wind"] threshold (mean wind, km/h)


def calibrated_view(df: pd.DataFrame) -> pd.DataFrame:
    """Copy of the table with each hazard index replaced by its calibrated chance where one exists.
    For display only: the warnings and the published feed keep working on the raw table."""
    if df is None or df.empty:
        return df
    out = df.copy()
    for raw, cal in CAL_COLS.items():
        if raw in out and cal in out:
            out[raw] = pd.to_numeric(out[cal], errors="coerce").fillna(out[raw])
    return out


def issue_line(kind: str) -> float:
    import warnings_ai                    # lazy: the warnings module's own issue line per type
    return warnings_ai.min_chance_for(kind)


def header_risk(now_cal: pd.DataFrame) -> Tuple[int, int]:
    """(chance %, level) for the header chip from the calibrated table at this hour.
    level 0 = stable (no hazard above its warning issue line), 1 = watch, 2 = critical (also >= 70%)."""
    if now_cal is None or now_cal.empty:
        return 0, 0
    risk, level = 0.0, 0
    for col, kind in KIND_OF.items():
        if col not in now_cal or now_cal[col].isna().all():
            continue
        v = float(now_cal[col].max())
        risk = max(risk, v)
        if v > issue_line(kind):
            level = max(level, 2 if v >= 70 else 1)
    return int(round(min(risk, 100))), level


def fog_vis_line() -> float:
    return issue_line("fog")


def visibility_at(fog_chance, fog_vis_m, dust_chance, dust_ugm3) -> Optional[float]:
    """Expected visibility (km) at one place and hour, from the forecast only, on the same rule as the home page:
    fog physics ("Fog Vis", m) counts only where the calibrated fog chance is above the fog warning's issue line, and
    CAMS surface dust (dust.visibility_km) only where the calibrated dust chance is above the dust warning's line.
    CAMS alone over-reads the UAE background, so it never lowers the visibility by itself. None = over 10 km."""
    def ok(x) -> bool:
        try:
            return x is not None and not isinstance(x, bool) and math.isfinite(float(x))
        except (TypeError, ValueError):
            return False
    vals = []
    if ok(fog_chance) and ok(fog_vis_m) and float(fog_chance) > fog_vis_line():
        vals.append(float(fog_vis_m) / 1000)
    if ok(dust_chance) and ok(dust_ugm3) and float(dust_chance) > issue_line("dust"):
        v = dustlib.visibility_km(float(dust_ugm3))
        if v is not None:
            vals.append(v)
    vals = [v for v in vals if v < 10]
    return round(min(vals), 1) if vals else None


def row_visibility(r) -> Optional[float]:
    """visibility_at for one row of the raw forecast table (the published file is built from it): the calibrated
    chance where one exists ("Fog Real", "Dust Real"), else the index, exactly as calibrated_view does."""
    def pick(cal: str, raw: str):
        v = r.get(cal)
        if v is None or (isinstance(v, float) and math.isnan(v)):
            v = r.get(raw)
        return v
    return visibility_at(pick("Fog Real", "Fog Probability"), r.get("Fog Vis"),
                         pick("Dust Real", "Shamal Index"), r.get("CAMS Dust"))


def visibility_now(first: pd.DataFrame) -> Optional[float]:
    """Lowest expected visibility (km) over a region's stations this hour (pass the calibrated table), on the rule
    of visibility_at. None = over 10 km."""
    if first is None or first.empty:
        return None
    vals = []
    for _, r in first.iterrows():
        v = visibility_at(r.get("Fog Probability"), r.get("Fog Vis"), r.get("Shamal Index"), r.get("CAMS Dust"))
        if v is not None:
            vals.append(v)
    return min(vals) if vals else None


def dust_now(df: pd.DataFrame, now: pd.Timestamp, label=None) -> Dict:
    """Suspended dust this hour for the home tile. Pass the calibrated table (calibrated_view).

    The level comes from CAMS surface dust (µg/m³, dust.LEVELS) only at points where the calibrated dust chance
    ("Shamal Index" in the calibrated table, the value the dust warning is issued on) passes its issue line;
    elsewhere the air counts as clear. CAMS alone over-reads the UAE background (400-490 µg/m³ inland on 27 Dec
    under a clear sky, which its scale calls heavy dust), so it never raises the level by itself.
    Returns max (µg/m³), at (station), level (0-4) and chance (highest calibrated dust chance, %)."""
    label = label or (lambda s: s)
    w = _window(df, now, 1)
    if w.empty or "CAMS Dust" not in w or w["CAMS Dust"].isna().all():
        return {}
    chance = float(w["Shamal Index"].max()) if "Shamal Index" in w and w["Shamal Index"].notna().any() else 0.0
    dusty = w[(w["Shamal Index"] > issue_line("dust")) & w["CAMS Dust"].notna()] if "Shamal Index" in w else w.iloc[0:0]
    if dusty.empty:
        return {"max": None, "at": None, "level": 0, "chance": chance}
    top = dusty.loc[dusty["CAMS Dust"].idxmax()]
    lv = max(1, dustlib.level(float(top["CAMS Dust"])))
    return {"max": float(top["CAMS Dust"]), "at": label(top["Station"]), "level": lv, "chance": chance}


HAZ_COLS = [
    # column, ar, en, icon, colour
    ("Storm Probability", "عواصف رعدية", "Thunderstorms", "⛈️", "#7c3aed"),
    ("Drizzle Prob", "أمطار", "Rain", "🌧️", "#0284c7"),
    ("Fog Probability", "ضباب", "Fog", "🌫️", "#64748b"),
    ("Shamal Index", "غبار ورياح", "Dust & wind", "🌪️", "#d97706"),
    ("AlKous Prob", "سحب الكوس", "Al-Kous", "☁️", "#0d9488"),
]

LEVELS = {  # level -> (ar, en, colour)
    0: ("مناسب", "Good", "#16a34a"),
    1: ("بحذر", "Caution", "#f59e0b"),
    2: ("غير مناسب", "Avoid", "#dc2626"),
}

# rough outline of the UAE (lon, lat) for the schematic map — stylised, not a legal boundary
UAE_OUTLINE: List[Tuple[float, float]] = [
    (51.58, 24.26), (51.80, 24.05), (52.10, 23.98), (52.60, 24.20), (53.10, 24.12), (53.60, 24.05),
    (54.05, 24.22), (54.30, 24.48), (54.50, 24.55), (54.68, 24.72), (54.90, 24.92), (55.12, 25.06), (55.30, 25.27),
    (55.52, 25.47), (55.75, 25.63), (55.96, 25.83), (56.08, 26.06), (56.20, 25.95), (56.16, 25.70),
    (56.27, 25.62), (56.36, 25.36), (56.37, 25.12), (56.37, 24.97), (56.20, 24.88), (56.05, 24.80),
    (55.95, 24.60), (55.80, 24.30), (55.95, 24.10), (55.70, 23.95), (55.48, 23.60), (55.22, 23.10),
    (55.20, 22.70), (54.20, 22.70), (52.58, 22.94), (51.58, 24.26),
]


def _window(df: pd.DataFrame, now: pd.Timestamp, hours: int) -> pd.DataFrame:
    if df is None or df.empty or "TS" not in df:
        return pd.DataFrame()
    return df[(df["TS"] >= now.floor("h")) & (df["TS"] < now.floor("h") + pd.Timedelta(hours=hours))]


def _when(ts: pd.Timestamp, now: pd.Timestamp, lang: str) -> str:
    d = (ts.normalize() - now.normalize()).days
    if lang == "ar":
        day = "اليوم" if d == 0 else "غداً" if d == 1 else "بعد غد"
        return f"{day} نحو {ts:%H:00}"
    day = "today" if d == 0 else "tomorrow" if d == 1 else "in two days"
    return f"{day} around {ts:%H:00}"


def _peak(w: pd.DataFrame, col: str) -> Optional[pd.Series]:
    if w.empty or col not in w or w[col].isna().all():
        return None
    return w.loc[w[col].idxmax()]


def decisions(df: pd.DataFrame, now: pd.Timestamp, lang: str, label=None,
              wave_max: Optional[float] = None) -> List[Dict]:
    """Traffic-light advice for everyday activities over the next 12 hours."""
    ar = lang == "ar"
    label = label or (lambda s: s)
    w = _window(df, now, 12)
    if w.empty:
        return []
    out = []

    # driving: visibility from fog and dust
    vis = w.assign(_v=np.maximum(w["Fog Probability"], w["Shamal Index"] * 0.85))
    r = vis.loc[vis["_v"].idxmax()]
    v = float(r["_v"])
    lvl = 2 if v >= 70 else 1 if v >= 40 else 0
    cause = ("ضباب" if r["Fog Probability"] >= r["Shamal Index"] * 0.85 else "غبار") if ar else \
        ("fog" if r["Fog Probability"] >= r["Shamal Index"] * 0.85 else "dust")
    out.append({"key": "drive", "icon": "🚗", "title": "القيادة على الطرق" if ar else "Driving", "level": lvl, "score": v,
                "text": (f"خطر تدني الرؤية بسبب {cause} {v:.0f}٪ في {label(r['Station'])} {_when(r['TS'], now, lang)}."
                         if lvl else "الرؤية جيدة على الطرق خلال الساعات القادمة.") if ar else
                        (f"Low-visibility risk from {cause} {v:.0f}% at {label(r['Station'])} {_when(r['TS'], now, lang)}."
                         if lvl else "Good visibility on the roads over the coming hours.")})

    # sea: gusts on the coast + wave height
    coast = w[(w["Longitude"] < 55.6) & (w["Latitude"] > 24.0) | (w["Longitude"] > 56.2)]
    g = _peak(coast if not coast.empty else w, "Gust")
    gust = float(g["Gust"]) if g is not None else 0.0
    wave = wave_max if wave_max is not None else 0.0
    lvl = 2 if gust >= 45 or wave >= 2.0 else 1 if gust >= 30 or wave >= 1.2 else 0
    out.append({"key": "sea", "icon": "🚤", "title": "الرحلات البحرية" if ar else "Sea trips", "level": lvl,
                "score": max(gust / 60 * 100, wave / 2.5 * 100),
                "text": (f"هبات حتى {gust:.0f} كم/س" + (f" وموج حتى {max(1, round(wave * 3.28084))} قدم" if wave_max is not None else "")
                         + (". يُنصح بتأجيل الرحلات الصغيرة." if lvl == 2 else ". تحلَّ بالحذر للقوارب الصغيرة." if lvl == 1 else ". البحر مناسب للأنشطة."))
                if ar else (f"Gusts up to {gust:.0f} km/h" + (f", waves up to {max(1, round(wave * 3.28084))} ft" if wave_max is not None else "")
                            + (". Postpone small-boat trips." if lvl == 2 else ". Small craft take care." if lvl == 1 else ". Fine for marine activities."))})

    # outdoor exercise: coolest apparent hour in the next 12 h (national median)
    hourly = w.groupby("TS")["Apparent Temp"].median()
    if not hourly.empty:
        best_ts = hourly.idxmin()
        worst = float(hourly.max())
        lvl = 2 if hourly.min() >= 40 else 1 if worst >= 38 else 0
        out.append({"key": "sport", "icon": "🏃", "title": "الرياضة في الهواء الطلق" if ar else "Outdoor exercise",
                    "level": lvl, "score": min(100, max(0, (worst - 25) * 5)),
                    "text": (f"أفضل وقت {_when(best_ts, now, lang)} (إحساس {hourly.min():.0f}°)، وأعلى إحساس بالحرارة {worst:.0f}°."
                             if ar else f"Best time {_when(best_ts, now, lang)} (feels {hourly.min():.0f}°); peak feels-like {worst:.0f}°.")})

    # camping / desert: night wind, rain and cold inland
    inland = w[(w["Longitude"].between(53.0, 56.0)) & (w["Latitude"] < 24.6)]
    inland = inland if not inland.empty else w
    wind_pk = float(inland["Gust"].max())
    rain_pk = float(inland[["Drizzle Prob", "Storm Probability"]].max(axis=1).max())
    tmin = float(inland["Temperature"].min())
    lvl = 2 if wind_pk >= 45 or rain_pk >= 60 else 1 if wind_pk >= 30 or rain_pk >= 35 or tmin <= 10 else 0
    out.append({"key": "camp", "icon": "⛺", "title": "التخييم والبر" if ar else "Camping & desert", "level": lvl,
                "score": max(wind_pk / 60 * 100, rain_pk),
                "text": (f"أدنى حرارة في البر {tmin:.0f}°، وهبات حتى {wind_pk:.0f} كم/س، وفرصة هطول {rain_pk:.0f}٪."
                         if ar else f"Inland low {tmin:.0f}°, gusts to {wind_pk:.0f} km/h, rain chance {rain_pk:.0f}%.")})

    # allergies / asthma: dust index
    d = _peak(w, "Shamal Index")
    dv = float(d["Shamal Index"]) if d is not None else 0.0
    lvl = 2 if dv >= 65 else 1 if dv >= 35 else 0
    out.append({"key": "health", "icon": "🫁", "title": "الحساسية والربو" if ar else "Allergy & asthma", "level": lvl, "score": dv,
                "text": (f"مؤشر الغبار يبلغ {dv:.0f} في {label(d['Station'])} {_when(d['TS'], now, lang)}." if lvl and d is not None
                         else "مستويات الغبار منخفضة، والهواء مناسب لأصحاب الحساسية.") if ar else
                        (f"Dust index reaches {dv:.0f} at {label(d['Station'])} {_when(d['TS'], now, lang)}." if lvl and d is not None
                         else "Low dust levels; good air for allergy sufferers.")})
    return out


def ribbon(df: pd.DataFrame, now: pd.Timestamp, hours: int = 48) -> Tuple[List[pd.Timestamp], Dict[str, List[float]]]:
    """National maximum of every hazard for each of the next N hours."""
    w = _window(df, now, hours)
    if w.empty:
        return [], {}
    g = w.groupby("TS")
    times = list(g.size().index)
    return times, {c: [float(x) for x in g[c].max().reindex(times).fillna(0)] for c, *_ in HAZ_COLS if c in w}


def sector_pulse(df: pd.DataFrame, now: pd.Timestamp, lang: str, sector_en: Dict[str, str]) -> List[Dict]:
    """Per sector: temperature now, 24 h range, hourly sparkline, wind now, and the lead hazard with its peak time."""
    w = _window(df, now, 24)
    if w.empty or "Sector" not in w:
        return []
    out = []
    for sector, part in w.groupby("Sector"):
        if sector == "متفرقة":
            continue
        hourly = part.groupby("TS")["Temperature"].mean()
        first = part[part["TS"] == part["TS"].min()]
        haz = {c: float(part[c].max()) for c, *_ in HAZ_COLS if c in part}
        # the badge names a hazard only when its calibrated chance passes that hazard's own warning issue line, so
        # «لا تحذيرات خلال 24 ساعة» is true whenever no hazard is named; strong wind uses the wind warning's threshold
        above = {c: v for c, v in haz.items() if v > issue_line(LINE_KIND.get(c, c))}
        lead_c = max(above, key=above.get) if above else None
        lead = next((h for h in HAZ_COLS if h[0] == lead_c), None)
        wind_pk = float(part["Wind"].max()) if "Wind" in part and part["Wind"].notna().any() else 0.0
        wind_lead = lead is None and wind_pk >= WIND_WARN_KMH
        lead_at = None
        if lead_c or wind_lead:
            col_ = lead_c or "Wind"
            peak_ts = pd.Timestamp(part.loc[part[col_].idxmax(), "TS"])
            lead_at = ("الآن" if lang == "ar" else "now") if peak_ts <= now.floor("h") else _when(peak_ts, now, lang)
        haz_now = {c: float(first[c].max()) for c, *_ in HAZ_COLS if c in first}
        if "Wind Dir" in first and first["Wind Dir"].notna().any():
            rad = np.radians(first["Wind Dir"].dropna())
            wdir = float(np.degrees(np.arctan2(np.sin(rad).mean(), np.cos(rad).mean())) % 360)
        else:
            wdir = None
        out.append({
            "sector": sector if lang == "ar" else sector_en.get(sector, sector),
            "now": float(first["Temperature"].mean()), "feels": float(first["Apparent Temp"].mean()),
            "min": float(hourly.min()), "max": float(hourly.max()), "spark": [float(x) for x in hourly.values],
            "wind": float(first["Wind"].mean()), "hum": float(first["Humidity"].mean()) if "Humidity" in first else None,
            "lead": ((lead[1] if lang == "ar" else lead[2]) if lead
                     else (("رياح نشطة" if lang == "ar" else "Strong wind") if wind_lead else None)),
            "lead_icon": lead[3] if lead else ("💨" if wind_lead else "✅"),
            "lead_val": haz[lead_c] if lead else (wind_pk if wind_lead else 0.0),
            "lead_unit": "%" if lead else ("kmh" if wind_lead else "%"),
            "lead_col": lead[4] if lead else ("#0369a1" if wind_lead else "#16a34a"),
            "lead_at": lead_at,
            "gust": float(first["Gust"].max()) if "Gust" in first else None,
            "wind_dir": wdir,
            "haz_now": haz_now,
            "hour": int(pd.Timestamp(part["TS"].min()).hour),
            "vis": visibility_now(first),
        })
    return sorted(out, key=lambda r: (r["lead"] is None, -r["lead_val"]))


def twin_payload(df: pd.DataFrame, now: pd.Timestamp, label=None, hours: int = 24) -> Dict:
    """Compact per-station, per-hour arrays for the client-side animated map."""
    label = label or (lambda s: s)
    w = _window(df, now, hours)
    if w.empty:
        return {"times": [], "stations": []}
    times = sorted(w["TS"].unique())
    w = w.assign(Hazard=w[[c for c, *_ in HAZ_COLS if c in w]].max(axis=1))
    stations = []
    for name, part in w.groupby("Station"):
        part = part.set_index("TS").reindex(times)
        if part["Temperature"].isna().all():
            continue

        def arr(col, nd=0):
            return [None if pd.isna(v) else round(float(v), nd) for v in part[col]] if col in part else []

        stations.append({"n": label(name), "lat": float(part["Latitude"].dropna().iloc[0]),
                         "lon": float(part["Longitude"].dropna().iloc[0]),
                         "t": arr("Temperature", 1), "f": arr("Apparent Temp"), "w": arr("Wind"), "g": arr("Gust"),
                         "d": arr("Wind Dir"), "h": arr("Humidity"), "z": arr("Hazard"),
                         "s": arr("Storm Probability"), "r": arr("Drizzle Prob"), "fo": arr("Fog Probability"),
                         "du": arr("Shamal Index")})
    return {"times": [pd.Timestamp(t).strftime("%H:00") for t in times],
            "days": [int((pd.Timestamp(t).normalize() - now.normalize()).days) for t in times],
            "stations": stations}


def national_now(df: pd.DataFrame, now: pd.Timestamp, label=None) -> Dict:
    label = label or (lambda s: s)
    w = _window(df, now, 1)
    if w.empty:
        return {}
    hi, lo = w.loc[w["Temperature"].idxmax()], w.loc[w["Temperature"].idxmin()]
    gu = w.loc[w["Gust"].idxmax()]
    return {"tmax": float(hi["Temperature"]), "tmax_at": label(hi["Station"]),
            "tmin": float(lo["Temperature"]), "tmin_at": label(lo["Station"]),
            "gust": float(gu["Gust"]), "gust_at": label(gu["Station"]),
            "hum": float(w["Humidity"].mean()) if "Humidity" in w else float("nan"),
            "models": int(w["ModelsUsed"].max()) if "ModelsUsed" in w else 0,
            "learned": float((w["Learned"].astype(str).str.len() > 0).mean() * 100) if "Learned" in w else 0.0,
            "stations": int(w["Station"].nunique())}


def overall_score(dec: List[Dict]) -> Tuple[int, str]:
    """0–100 'weather friendliness' from the decision cards (100 = everything fine)."""
    if not dec:
        return 0, "#64748b"
    penalty = sum({0: 0, 1: 12, 2: 26}[d["level"]] for d in dec)
    s = max(0, 100 - penalty)
    return s, ("#16a34a" if s >= 75 else "#f59e0b" if s >= 45 else "#dc2626")


# cities for the "living sky" hero: key, ar, en, lat, lon, scenery
CITIES = [
    ("auh", "أبوظبي", "Abu Dhabi", 24.45, 54.38, "city"),
    ("dxb", "دبي", "Dubai", 25.20, 55.27, "city"),
    ("shj", "الشارقة", "Sharjah", 25.35, 55.42, "city"),
    ("rak", "رأس الخيمة", "Ras Al Khaimah", 25.79, 55.94, "coastmtn"),
    ("fuj", "الفجيرة", "Fujairah", 25.12, 56.33, "coastmtn"),
    ("ain", "العين", "Al Ain", 24.21, 55.74, "oasis"),
    ("liwa", "ليوا", "Liwa", 23.13, 53.77, "desert"),
    ("jais", "جبل جيس", "Jebel Jais", 25.95, 56.16, "mountain"),
]


# ---------------------------------------------------------------------------
# "Now" from the airport: the hero card's first hour is what is happening, so where an airport report is fresh it
# replaces the model's wind, humidity and dust for that hour. Fujairah, 18 Dec 2026 14:00: the models had a
# southerly 12 km/h and CAMS 400-500 µg/m³ (dust index 82, "dust and fresh winds"), the airport reported an
# easterly 8 kt sea breeze, CAVOK and 66 % humidity.
# ---------------------------------------------------------------------------
OBS_AIRPORTS = {   # same eight as learner.AIRPORTS
    "OMDB": (25.2539, 55.3656, "مطار دبي", "Dubai airport"),
    "OMAA": (24.433, 54.6511, "مطار زايد", "Zayed airport"),
    "OMAD": (24.4283, 54.4581, "مطار البطين", "Al Bateen airport"),
    "OMSJ": (25.3286, 55.5172, "مطار الشارقة", "Sharjah airport"),
    "OMDW": (24.897, 55.161, "مطار آل مكتوم", "Al Maktoum airport"),
    "OMRK": (25.6135, 55.9388, "مطار رأس الخيمة", "Ras Al Khaimah airport"),
    "OMFJ": (25.1122, 56.324, "مطار الفجيرة", "Fujairah airport"),
    "OMAL": (24.2617, 55.6092, "مطار العين", "Al Ain airport"),
}
OBS_MAX_KM = 25.0          # an airport farther than this from the city does not speak for it (Jebel Jais, Liwa)
OBS_MAX_AGE_MIN = 90       # reports are half-hourly or hourly; older than this is not "now"
DUST_WX = ("DU", "SA", "DS", "SS", "PO")     # METAR weather that is dust or sand (BLDU/BLSA/DRDU contain DU/SA)
DUST_CLEAR_MAX = 20        # dust index kept at or below this when the airport sees no dust and 8 km or more
DUST_SEEN_THICK = 65       # dust reported with visibility under 5 km: shown as dust
DUST_SEEN_LIGHT = 45       # dust reported, 5 km or more (or haze under 8 km): shown as suspended dust


def _km(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    dy = (a[0] - b[0]) * 111.2
    dx = (a[1] - b[1]) * 111.2 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


def _rh(t: float, td: float) -> float:
    """Relative humidity (%) from temperature and dew point (Magnus)."""
    f = lambda x: math.exp(17.625 * x / (243.04 + x))
    return max(1.0, min(100.0, 100.0 * f(min(td, t)) / f(t)))


def observed_now(rec: Optional[Dict], now: pd.Timestamp) -> Optional[Dict]:
    """One parsed airport report (obs_archive.parse) -> the values that replace the model's first hour.

    Returns None when the report is missing or too old. Only what the report actually says is returned:
    a variable wind (VRB) keeps the model's direction, a report without visibility keeps the model's dust."""
    if not rec or not rec.get("obs_time"):
        return None
    try:
        t_obs = pd.Timestamp(rec["obs_time"]).tz_convert("Asia/Dubai").tz_localize(None)
    except Exception:
        return None
    age = (pd.Timestamp(now) - t_obs).total_seconds() / 60
    if age > OBS_MAX_AGE_MIN or age < -30:
        return None
    out: Dict = {"time": t_obs.strftime("%H:%M")}
    if isinstance(rec.get("wind_dir_deg"), (int, float)):
        out["d"] = float(rec["wind_dir_deg"]) % 360
    if isinstance(rec.get("wind_kt"), (int, float)):
        out["w"] = round(rec["wind_kt"] * 1.852)
        out["g"] = round(rec["gust_kt"] * 1.852) if isinstance(rec.get("gust_kt"), (int, float)) else out["w"]
    t, td = rec.get("temp_c"), rec.get("dew_c")
    if isinstance(t, (int, float)) and isinstance(td, (int, float)):
        out["h"] = round(_rh(float(t), float(td)))
    vis, wx = rec.get("visibility_km"), (rec.get("wx") or "").upper()
    dust_seen = any(code in wx for code in DUST_WX)
    if vis is not None:
        out["vis"] = vis
        out["dust_seen"] = dust_seen or ("HZ" in wx and vis < 8)
    if dust_seen:
        out["dust_set"] = DUST_SEEN_THICK if (vis is not None and vis < 5) else DUST_SEEN_LIGHT
    elif "HZ" in wx and vis is not None and vis < 8:
        out["dust_set"] = DUST_SEEN_LIGHT
    elif vis is not None and vis >= 8:
        out["dust_cap"] = DUST_CLEAR_MAX
    return out


def city_payload(df: pd.DataFrame, now: pd.Timestamp, lang: str, label=None, hours: int = 24,
                 obs: Optional[Dict[str, Dict]] = None, cities: Optional[List[Tuple]] = None) -> Dict:
    """Hourly series at the forecast point nearest to each showcase city.

    obs: latest parsed report per airport (ICAO -> obs_archive.parse record). Where one is fresh and the airport is
    near the city, the first hour ("now") takes the observed wind, humidity and dust instead of the model's.
    cities: (key, ar, en, lat, lon, scene) entries in place of CITIES (here_weather.py passes the visitor's place)."""
    label = label or (lambda s: s)
    w = _window(df, now, hours)
    if w.empty:
        return {"times": [], "cities": []}
    times = sorted(w["TS"].unique())
    pts = w.groupby("Station")[["Latitude", "Longitude"]].first()
    out = []
    for key, ar, en, la, lo, scene in (cities or CITIES):
        d2 = (pts["Latitude"] - la) ** 2 + ((pts["Longitude"] - lo) * math.cos(math.radians(la))) ** 2
        st = d2.idxmin()
        if d2[st] > 0.6 ** 2:
            continue
        part = w[w["Station"] == st].set_index("TS").reindex(times)

        def a(col, nd=0):
            return [None if pd.isna(v) else round(float(v), nd) for v in part[col]] if col in part else [0] * len(times)

        city = {"key": key, "name": ar if lang == "ar" else en, "station": label(st), "station_id": st, "lat": la, "lon": lo, "scene": scene,
                "t": a("Temperature", 1), "f": a("Apparent Temp"), "w": a("Wind"), "g": a("Gust"), "d": a("Wind Dir"),
                "h": a("Humidity"), "storm": a("Storm Probability"), "rain": a("Drizzle Prob"),
                "fog": a("Fog Probability"), "dust": a("Shamal Index"), "kous": a("AlKous Prob")}
        if obs and times and pd.Timestamp(times[0]) == pd.Timestamp(now).floor("h"):
            near = [(c_, _km((la, lo), OBS_AIRPORTS[c_][:2])) for c_ in obs if c_ in OBS_AIRPORTS]
            near = [x for x in near if x[1] <= OBS_MAX_KM]
            if near:
                code = min(near, key=lambda x: x[1])[0]
                o = observed_now(obs.get(code), now)
                if o:
                    for k_ in ("d", "w", "g", "h"):
                        if k_ in o:
                            city[k_][0] = o[k_]
                    if "dust_set" in o:
                        city["dust"][0] = o["dust_set"]
                    elif "dust_cap" in o and city["dust"][0] is not None:
                        city["dust"][0] = min(city["dust"][0], o["dust_cap"])
                    city["obs"] = {"code": code, "time": o["time"], "vis": o.get("vis"), "dust": o.get("dust_seen"),
                                   "name": OBS_AIRPORTS[code][2] if lang == "ar" else OBS_AIRPORTS[code][3]}
        out.append(city)
    return {"times": [pd.Timestamp(t).strftime("%H:00") for t in times],
            "iso": [pd.Timestamp(t).strftime("%Y-%m-%dT%H:00:00") for t in times],
            "days": [int((pd.Timestamp(t).normalize() - now.normalize()).days) for t in times],
            "cities": out}
