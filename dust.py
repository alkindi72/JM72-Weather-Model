"""Dust analysis for the UAE: levels, visibility estimate, regional outlook.

Pure functions (no Streamlit). Input is a long table with one row per site
and hour, built in app.py from the Open-Meteo air-quality API (CAMS) and the
forecast API (wind).
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import pandas as pd

from bulletin import DIR_AR, DIR_EN, ORDER, REGION_AR, REGION_EN, places, wind_direction

# Sites sampled for dust, grouped into the bulletin regions
SITES: Dict[str, Tuple[float, float, str, str]] = {
    # name_ar: (lat, lon, region, name_en)
    "السلع": (24.08, 51.76, "west", "Sila"),
    "الرويس": (24.09, 52.73, "west", "Al Ruwais"),
    "غياثي": (23.84, 52.81, "west", "Ghayathi"),
    "مدينة زايد": (23.68, 53.70, "west", "Madinat Zayed"),
    "ليوا": (23.13, 53.77, "west", "Liwa"),
    "أبوظبي": (24.45, 54.38, "coast", "Abu Dhabi"),
    "دبي": (25.20, 55.27, "coast", "Dubai"),
    "الشارقة": (25.35, 55.39, "coast", "Sharjah"),
    "رأس الخيمة": (25.79, 55.94, "coast", "Ras Al Khaimah"),
    "سويحان": (24.47, 55.33, "inland", "Sweihan"),
    "العين": (24.21, 55.74, "inland", "Al Ain"),
    "الذيد": (25.24, 55.82, "inland", "Al Dhaid"),
    "القوع": (23.40, 55.42, "inland", "Al Qua'a"),
    "جبل جيس": (25.95, 56.17, "mountains", "Jebel Jais"),
    "حتا": (24.81, 56.13, "mountains", "Hatta"),
    "الفجيرة": (25.12, 56.33, "east", "Fujairah"),
    "كلباء": (25.04, 56.35, "east", "Kalba"),
    "دبا": (25.62, 56.27, "east", "Dibba"),
    "جزيرة داس": (25.15, 52.87, "islands", "Das Island"),
    "صير بني ياس": (24.32, 52.60, "islands", "Sir Bani Yas"),
}

# Surface dust concentration (µg/m³) categories
LEVELS = [
    # upper bound, ar, en, colour, advice_ar, advice_en
    (50, "صافٍ", "Clear", "#16a34a",
     "لا قيود.", "No restrictions."),
    (150, "غبار خفيف", "Light dust", "#ca8a04",
     "أجواء مغبرة قليلاً؛ قد يتأثر أصحاب الحساسية والربو.",
     "Slightly dusty; people with allergies or asthma may notice it."),
    (400, "غبار متوسط", "Moderate dust", "#ea580c",
     "يُنصح أصحاب الأمراض التنفسية بتقليل الوجود في الخارج، ومراعاة تدني الرؤية على الطرق.",
     "People with respiratory conditions should limit time outdoors; watch for lower visibility on roads."),
    (1000, "غبار كثيف", "Heavy dust", "#dc2626",
     "تجنّب الأنشطة الخارجية، واستخدام الكمامات، والقيادة بحذر مع إشعال الأنوار المنخفضة.",
     "Avoid outdoor activity, wear masks, drive carefully with dipped headlights."),
    (float("inf"), "عاصفة غبارية", "Dust storm", "#7f1d1d",
     "رؤية متدنية جداً؛ تجنّب القيادة والإبحار ما أمكن، وتابع تحذيرات الجهات الرسمية.",
     "Very low visibility; avoid driving and sailing where possible and follow official warnings."),
]


def level(c: Optional[float]) -> int:
    c = 0.0 if c is None or (isinstance(c, float) and math.isnan(c)) else c
    for i, row in enumerate(LEVELS):
        if c < row[0]:
            return i
    return len(LEVELS) - 1


def level_name(i: int, lang: str) -> str:
    return LEVELS[i][1] if lang == "ar" else LEVELS[i][2]


def level_color(i: int) -> str:
    return LEVELS[i][3]


def advice(i: int, lang: str) -> str:
    return LEVELS[i][4] if lang == "ar" else LEVELS[i][5]


def visibility_km(c: Optional[float]) -> Optional[float]:
    """Rough horizontal visibility from dust concentration.

    D'Almeida (1986): C = 914.06 · V^-0.73 + 19.03 (C in µg/m³, V in km),
    inverted. Returns None when the estimate is above 10 km (no restriction).
    """
    if c is None or c <= 19.03 + 1:
        return None
    v = ((c - 19.03) / 914.06) ** (-1 / 0.73)
    return None if v > 10 else round(v, 1)


def visibility_text(v: Optional[float], lang: str) -> str:
    if v is None:
        return "أكثر من 10 كم" if lang == "ar" else "over 10 km"
    if v < 1:
        return (f"نحو {int(round(v * 1000, -2))} م" if lang == "ar" else f"about {int(round(v * 1000, -2))} m")
    return (f"نحو {v:.0f} كم" if lang == "ar" else f"about {v:.0f} km")


def mechanism(gust: float, lang: str) -> str:
    """Raised locally by wind, or suspended dust carried from far sources."""
    if gust >= 35:
        return "مثار محلياً بفعل الرياح" if lang == "ar" else "raised locally by wind"
    return "عالق منقول من مصادر بعيدة" if lang == "ar" else "suspended, transported"


CLEAR_CAP = LEVELS[0][0] - 1     # 49 µg/m³: the top of «صافٍ»


def gate(frame: pd.DataFrame, line: float) -> pd.DataFrame:
    """Hold CAMS to the calibrated dust chance, the value the dust warning is issued on.

    CAMS surface dust over-reads the UAE background (400-490 µg/m³ inland on 27 Dec 2026 under a clear sky, which
    LEVELS calls heavy dust). frame needs "dust" (CAMS) and "chance" (calibrated dust chance %, NaN = unknown).
    Returns a copy with the CAMS value kept in "cams" and "dust" capped at the top of «صافٍ» wherever the chance is
    known and not above the issue line, so every level, map colour and visibility built on "dust" agrees with the
    warnings. Where the chance is unknown the CAMS value stands."""
    out = frame.copy()
    out["cams"] = out["dust"]
    if "chance" in out:
        calm = out["chance"].notna() & (out["chance"] <= line)
        out.loc[calm, "dust"] = out.loc[calm, "dust"].clip(upper=CLEAR_CAP)
    return out


# --------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------
def region_hourly(frame: pd.DataFrame) -> pd.DataFrame:
    """Max dust per region and hour (columns = region keys)."""
    if frame.empty:
        return pd.DataFrame()
    pivot = frame.pivot_table(index="time", columns="region", values="dust", aggfunc="max")
    return pivot[[k for k in ORDER if k in pivot.columns]]


def daily_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    """Peak dust per region (rows) and day (columns)."""
    if frame.empty:
        return pd.DataFrame()
    f = frame.assign(day=frame["time"].dt.normalize())
    m = f.pivot_table(index="region", columns="day", values="dust", aggfunc="max")
    return m.reindex([k for k in ORDER if k in m.index])


def site_summary(frame: pd.DataFrame, lang: str) -> pd.DataFrame:
    rows = []
    for site, part in frame.groupby("site", sort=False):
        part = part.dropna(subset=["dust"])
        if part.empty:
            continue
        peak = part.loc[part["dust"].idxmax()]
        idx, steady = wind_direction(part["wdir"].tolist(), part["wind"].tolist())
        wdir = (DIR_AR if lang == "ar" else DIR_EN)[idx] if idx is not None and steady > 0.25 else (
            "متغيرة" if lang == "ar" else "variable")
        rows.append({
            "site": site,
            "region": peak["region"],
            "peak": float(peak["dust"]),
            "peak_time": peak["time"],
            "pm10": float(part["pm10"].max()),
            "pm25": float(part["pm25"].max()),
            "aod": float(part["aod"].max()) if part["aod"].notna().any() else float("nan"),
            "gust": float(part["gust"].max()),
            "gust_at_peak": float(peak["gust"]) if not math.isnan(peak["gust"]) else 0.0,
            "wdir": wdir,
            "level": level(float(peak["dust"])),
        })
    return pd.DataFrame(rows)


WEEKDAYS_AR = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def when_text(ts: pd.Timestamp, now: pd.Timestamp, lang: str) -> str:
    days = (ts.normalize() - now.normalize()).days
    h = ts.hour
    if lang == "ar":
        part = "فجراً" if h < 6 else ("صباحاً" if h < 12 else ("بعد الظهر" if h < 17 else ("مساءً" if h < 21 else "ليلاً")))
        day = "اليوم" if days == 0 else ("غداً" if days == 1 else f"يوم {WEEKDAYS_AR[ts.weekday()]}")
        return f"{day} {part} (نحو {h:02d}:00)"
    part = "early morning" if h < 6 else ("morning" if h < 12 else ("afternoon" if h < 17 else ("evening" if h < 21 else "night")))
    day = "today" if days == 0 else ("tomorrow" if days == 1 else ts.strftime("%A"))
    return f"{day} {part} (around {h:02d}:00)"


def headline(frame: pd.DataFrame, now: pd.Timestamp, lang: str) -> Tuple[int, str]:
    """National outlook sentence for the next 48 hours, plus its level."""
    ar = lang == "ar"
    window = frame[(frame["time"] >= now.floor("h")) & (frame["time"] < now.floor("h") + pd.Timedelta(hours=48))]
    window = window.dropna(subset=["dust"])
    if window.empty:
        return 0, ("لا تتوفر بيانات الغبار الآن." if ar else "No dust data available now.")
    peak = window.loc[window["dust"].idxmax()]
    lv = level(float(peak["dust"]))
    if lv == 0:
        return 0, ("لا يُتوقع غبار مؤثر خلال اليومين القادمين، والأجواء صافية بوجه عام."
                   if ar else "No significant dust expected over the next two days; generally clear air.")
    # group regions by their own peak level: "heavy over X, light over Y"
    by_level: Dict[int, List[str]] = {}
    for reg, val in window.groupby("region")["dust"].max().items():
        lv_r = level(float(val))
        if lv_r > 0:
            by_level.setdefault(lv_r, []).append(reg)
    groups = []
    for lv_r in sorted(by_level, reverse=True):
        regs = sorted(by_level[lv_r], key=ORDER.index)
        groups.append(f"{level_name(lv_r, lang)} {'على' if ar else 'over'} {places(regs, lang)}")
    top = window[window["region"] == peak["region"]]
    idx, steady = wind_direction(top["wdir"].tolist(), top["wind"].tolist())
    wind_part = ""
    if idx is not None and steady > 0.3:
        gust = round(float(top["gust"].max()))
        wind_part = (f"، مع رياح {DIR_AR[idx]} تصل هباتها إلى {gust} كم/س"
                     if ar else f", with {DIR_EN[idx]} winds gusting to {gust} km/h")
    vis = visibility_text(visibility_km(float(peak["dust"])), lang)
    where_peak = places([peak["region"]], lang)
    when = when_text(peak["time"], now, lang)
    mech = mechanism(float(peak["gust"] or 0), lang)
    if ar:
        text = (f"يُتوقع خلال الساعات الثماني والأربعين القادمة {'، و'.join(groups)}، "
                f"وتبلغ الذروة على {where_peak} {when}{wind_part}. "
                f"الغبار في الذروة {mech}، وقد تنخفض الرؤية الأفقية إلى {vis}.")
    else:
        text = (f"Next 48 hours: {'; '.join(groups)}, "
                f"peaking over {where_peak} {when}{wind_part}. "
                f"At the peak the dust is {mech}; horizontal visibility may fall to {vis}.")
    return lv, text


def region_label(key: str, lang: str) -> str:
    return REGION_AR[key] if lang == "ar" else REGION_EN[key]
