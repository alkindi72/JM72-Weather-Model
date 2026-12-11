"""«اسأل 71wm» — weather questions answered from the site's own data.

Two modes:
- Rules engine (free, always on): understands place, day, part of day and
  activity in Arabic or English, and answers from the station/hour table and
  the marine forecast.
- Language model (optional): if an Anthropic API key is configured, the same
  facts plus the site's national summaries are sent to Claude, which writes a
  conversational answer restricted to that data.
"""

from __future__ import annotations

import math
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests

from bulletin import DIR_AR, DIR_EN, sea_state, wave_range, wind_direction

# --------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------
_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي", "ـ": ""})
_DIACRITICS = re.compile(r"[ً-ْ]")


def norm(text: str) -> str:
    t = _DIACRITICS.sub("", str(text)).translate(_AR_MAP).lower()
    return re.sub(r"\s+", " ", t).strip()


def _strip_al(word: str) -> str:
    return word[2:] if word.startswith("ال") and len(word) > 4 else word


# --------------------------------------------------------------------------
# Places
# --------------------------------------------------------------------------
CITIES: Dict[str, Tuple[float, float, str, str]] = {
    # alias (normalised): (lat, lon, display_ar, display_en)
    "دبي": (25.20, 55.27, "دبي", "Dubai"), "dubai": (25.20, 55.27, "دبي", "Dubai"),
    "ابوظبي": (24.45, 54.38, "أبوظبي", "Abu Dhabi"), "ابو ظبي": (24.45, 54.38, "أبوظبي", "Abu Dhabi"),
    "abu dhabi": (24.45, 54.38, "أبوظبي", "Abu Dhabi"),
    "الشارقه": (25.35, 55.40, "الشارقة", "Sharjah"), "sharjah": (25.35, 55.40, "الشارقة", "Sharjah"),
    "عجمان": (25.40, 55.45, "عجمان", "Ajman"), "ajman": (25.40, 55.45, "عجمان", "Ajman"),
    "ام القيوين": (25.55, 55.55, "أم القيوين", "Umm Al Quwain"), "umm al quwain": (25.55, 55.55, "أم القيوين", "Umm Al Quwain"),
    "راس الخيمه": (25.79, 55.94, "رأس الخيمة", "Ras Al Khaimah"), "ras al khaimah": (25.79, 55.94, "رأس الخيمة", "Ras Al Khaimah"),
    "الفجيره": (25.12, 56.33, "الفجيرة", "Fujairah"), "fujairah": (25.12, 56.33, "الفجيرة", "Fujairah"),
    "العين": (24.21, 55.74, "العين", "Al Ain"), "al ain": (24.21, 55.74, "العين", "Al Ain"),
    "خورفكان": (25.34, 56.35, "خورفكان", "Khor Fakkan"), "khor fakkan": (25.34, 56.35, "خورفكان", "Khor Fakkan"),
    "كلباء": (25.05, 56.35, "كلباء", "Kalba"), "kalba": (25.05, 56.35, "كلباء", "Kalba"),
    "دبا": (25.62, 56.27, "دبا", "Dibba"), "dibba": (25.62, 56.27, "دبا", "Dibba"),
    "حتا": (24.80, 56.12, "حتا", "Hatta"), "hatta": (24.80, 56.12, "حتا", "Hatta"),
    "ليوا": (23.13, 53.77, "ليوا", "Liwa"), "liwa": (23.13, 53.77, "ليوا", "Liwa"),
    "الرويس": (24.11, 52.73, "الرويس", "Ruwais"), "ruwais": (24.11, 52.73, "الرويس", "Ruwais"),
    "مدينه زايد": (23.65, 53.70, "مدينة زايد", "Madinat Zayed"), "madinat zayed": (23.65, 53.70, "مدينة زايد", "Madinat Zayed"),
    "جبل جيس": (25.95, 56.17, "جبل جيس", "Jebel Jais"), "jebel jais": (25.95, 56.17, "جبل جيس", "Jebel Jais"),
    "jais": (25.95, 56.17, "جبل جيس", "Jebel Jais"), "جيس": (25.95, 56.17, "جبل جيس", "Jebel Jais"),
    "جبل حفيت": (24.06, 55.78, "جبل حفيت", "Jebel Hafeet"), "hafeet": (24.06, 55.78, "جبل حفيت", "Jebel Hafeet"),
    "مسافي": (25.32, 56.16, "مسافي", "Masafi"), "masafi": (25.32, 56.16, "مسافي", "Masafi"),
    "الذيد": (25.29, 55.88, "الذيد", "Al Dhaid"), "dhaid": (25.29, 55.88, "الذيد", "Al Dhaid"),
    "سويحان": (24.47, 55.33, "سويحان", "Sweihan"), "sweihan": (24.47, 55.33, "سويحان", "Sweihan"),
    "دلما": (24.50, 52.30, "دلما", "Dalma"), "dalma": (24.50, 52.30, "دلما", "Dalma"),
    "الظفره": (23.70, 53.70, "الظفرة", "Al Dhafra"), "dhafra": (23.70, 53.70, "الظفرة", "Al Dhafra"),
    "الرحبه": (25.80, 56.10, "الرحبة", "Al Rahba"), "المدام": (24.95, 55.78, "المدام", "Al Madam"),
    "الخوانيج": (25.22, 55.50, "الخوانيج", "Al Khawaneej"), "مليحه": (25.13, 55.89, "مليحة", "Mleiha"),
    "mleiha": (25.13, 55.89, "مليحة", "Mleiha"), "الفايه": (25.03, 55.85, "الفاية", "Al Faya"),
    "البطائح": (25.11, 55.72, "البطائح", "Al Bataeh"), "مزيرعه": (23.14, 53.79, "مزيرعة", "Mezairaa"),
    "الختم": (24.38, 54.98, "الختم", "Al Khatim"), "الوثبه": (24.26, 54.61, "الوثبة", "Al Wathba"),
}


def haversine(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    (la1, lo1), (la2, lo2) = a, b
    p = math.pi / 180
    h = (math.sin((la2 - la1) * p / 2) ** 2
         + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def find_place(question: str, station_names: Dict[str, str]) -> Optional[Dict]:
    """station_names: english station name -> arabic name. Longest alias wins."""
    q = " " + norm(question) + " "
    best = None
    for alias, (lat, lon, ar, en) in CITIES.items():
        a = norm(alias)
        if f" {a} " in q or f" ب{a} " in q or f" في{a} " in q or f" لل{_strip_al(a)} " in q or (len(a) >= 5 and a in q):
            if best is None or len(a) > len(best[0]):
                best = (a, {"lat": lat, "lon": lon, "ar": ar, "en": en, "station": None})
    for en, ar in station_names.items():
        for alias in (norm(ar), norm(en)):
            if len(alias) >= 4 and alias in q and (best is None or len(alias) > len(best[0])):
                best = (alias, {"lat": None, "lon": None, "ar": ar, "en": en, "station": en})
    return best[1] if best else None


# --------------------------------------------------------------------------
# Time
# --------------------------------------------------------------------------
WEEKDAYS = {  # normalised name -> python weekday
    "الاثنين": 0, "اثنين": 0, "الثلاثاء": 1, "ثلاثاء": 1, "الاربعاء": 2, "اربعاء": 2, "الخميس": 3, "خميس": 3,
    "الجمعه": 4, "جمعه": 4, "السبت": 5, "سبت": 5, "الاحد": 6, "احد": 6,
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
}
PARTS = [  # (keywords, start hour, end hour inclusive, ar, en)
    (("فجر", "الفجر", "dawn"), 3, 6, "فجراً", "at dawn"),
    (("صباح", "الصباح", "الصبح", "صبح", "morning"), 6, 11, "صباحاً", "in the morning"),
    (("ظهر", "الظهر", "noon", "midday"), 11, 14, "ظهراً", "around midday"),
    (("عصر", "العصر", "afternoon"), 14, 17, "عصراً", "in the afternoon"),
    (("مغرب", "المغرب", "sunset"), 17, 19, "عند المغرب", "at sunset"),
    (("مساء", "المساء", "evening"), 17, 22, "مساءً", "in the evening"),
    (("ليل", "الليل", "night"), 20, 23, "ليلاً", "at night"),
]
WEEKDAYS_AR = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def find_time(question: str, now: pd.Timestamp) -> Dict:
    q = " " + norm(question) + " "
    words = set(re.findall(r"[\w]+", q))
    day = now.normalize()
    label_day = ("اليوم", "today")
    tonight = False
    weekday = next((wd for w, wd in WEEKDAYS.items() if w in words), None)
    if weekday is not None:
        delta = (weekday - now.weekday()) % 7
        day = day + pd.Timedelta(days=delta)
        label_day = ("اليوم" if delta == 0 else "غداً" if delta == 1 else f"يوم {WEEKDAYS_AR[weekday]}",
                     "today" if delta == 0 else "tomorrow" if delta == 1 else day.strftime("%A"))
    elif re.search(r"بعد (غد|غدا|بكره|بكرا|باكر|باجر)\b", q) or "day after tomorrow" in q:
        day, label_day = day + pd.Timedelta(days=2), ("بعد غد", "the day after tomorrow")
    elif words & {"غدا", "غد", "بكره", "باكر", "باجر", "بكرا", "tomorrow"}:
        day, label_day = day + pd.Timedelta(days=1), ("غداً", "tomorrow")
    elif words & {"الليله", "tonight"}:
        tonight = True
        label_day = ("الليلة", "tonight")
    part = None
    for keys, h0, h1, ar, en in PARTS:
        if any(k in words for k in keys):
            part = (h0, h1, ar, en)
            break
    hours_found = [int(h) for h in re.findall(r"(?:الساعه|ساعه|للساعه|الى|الي|لل|حتى|لين|لغايه|من|at|from|to|until)\s*(\d{1,2})", q)]
    hours_found += [int(h) for h in re.findall(r"\b(\d{1,2})\s*(?:pm|am|مساء|م|صباحا|ص|ليلا|الليل)\b", q)]
    hours_found = [h for h in hours_found if 0 <= h <= 24]
    evening = bool(words & {"مساء", "المساء", "ليلا", "الليل", "منتصف", "pm", "evening", "night", "الليله", "midnight",
                            "العصر", "عصرا", "عصر", "الظهر", "ظهرا", "المغرب", "مغرب", "afternoon"})
    morning = bool(words & {"صباحا", "الصبح", "الصباح", "am", "morning", "فجرا", "الفجر"})
    if hours_found:
        def to24(h):
            if h == 12 and ("منتصف" in words or "midnight" in words):
                return 24
            if evening and not morning and h < 12:
                return h + 12
            return h
        hs = [to24(h) for h in hours_found[:2]]
        h0 = hs[0]
        h1 = hs[1] if len(hs) > 1 else min(h0 + 3, 30)
        if h1 <= h0:
            h1 += 12 if h1 + 12 > h0 else 24
        start, end = day + pd.Timedelta(hours=h0), day + pd.Timedelta(hours=h1)
        lbl_ar = f"من {h0 % 24:02d}:00 إلى {'منتصف الليل' if h1 % 24 == 0 else f'{h1 % 24:02d}:00'}"
        part_lbl = (lbl_ar, f"{h0 % 24:02d}:00–{h1 % 24:02d}:00")
        start = max(start, now.floor("h"))
        return {"start": start, "end": end, "label_ar": f"{label_day[0]} {part_lbl[0]}".strip(),
                "label_en": f"{label_day[1]} {part_lbl[1]}".strip(), "explicit_part": True}
    if tonight:
        start, end = day + pd.Timedelta(hours=19), day + pd.Timedelta(hours=30)
        part_lbl = ("", "")
    elif part:
        start, end = day + pd.Timedelta(hours=part[0]), day + pd.Timedelta(hours=part[1])
        part_lbl = (part[2], part[3])
    else:
        start, end = day, day + pd.Timedelta(hours=23)
        part_lbl = ("", "")
    start = max(start, now.floor("h"))
    return {"start": start, "end": end, "label_ar": f"{label_day[0]} {part_lbl[0]}".strip(),
            "label_en": f"{label_day[1]} {part_lbl[1]}".strip(), "explicit_part": part is not None or tonight}


# --------------------------------------------------------------------------
# Activities
# --------------------------------------------------------------------------
ACTIVITIES = {
    "sea": ("بحر", "قارب", "طراد", "سباحه", "سباحة", "اسبح", "صيد", "غوص", "ابحار", "شاطي", "شاطئ", "يخت", "كاياك",
            "sea", "boat", "swim", "fishing", "dive", "beach", "kayak", "sail"),
    "desert": ("بر", "بريه", "تخييم", "اخيم", "نخيم", "يخيم", "خيمه", "كشته", "نكشت", "مخيم", "رحله بريه", "طعس", "كثبان",
               "camp", "camping", "desert", "dunes"),
    "drive": ("قياده", "طريق", "سفر", "سياره", "مشوار", "drive", "driving", "road", "trip"),
    "sport": ("جري", "رياضه", "مشي", "امشي", "نمشي", "تمشيه", "اركض", "دراجه", "تمرين", "ماراثون", "هايكنج", "تسلق", "run", "walk", "cycling", "exercise", "hike", "hiking"),
    "event": ("حفل", "عرس", "فعاليه", "شوي", "باربكيو", "نزهه", "حديقه", "picnic", "bbq", "event", "wedding", "park"),
}


PREFIXES = ("وبال", "فبال", "بال", "وال", "فال", "كال", "لل", "ال", "و", "ب", "ل", "ف")


def _stems(token: str) -> set:
    out = {token}
    for p in PREFIXES:
        if token.startswith(p) and len(token) - len(p) >= 2:
            out.add(token[len(p):])
    return out


def find_activity(question: str) -> Optional[str]:
    q = norm(question)
    tokens = re.findall(r"\w+", q)
    stems = set().union(*(_stems(t) for t in tokens)) if tokens else set()
    for key, words in ACTIVITIES.items():
        for w in words:
            w = norm(w)
            if " " in w:
                if w in q:
                    return key
            elif w in stems or (len(w) >= 4 and any(t.startswith(w) or w in t for t in stems)):
                return key
    return None


# --------------------------------------------------------------------------
# Facts and verdicts
# --------------------------------------------------------------------------
MOUNTAIN_WORDS = ("جبل", "jebel", "jabal", "jais", "جيس", "hafeet", "حفيت", "مسافي", "masafi", "حتا", "hatta", "الرحبه")


def nearest_station(fdf: pd.DataFrame, lat: float, lon: float, mountain: bool = False) -> str:
    cols = ["Station", "Latitude", "Longitude"] + (["Region"] if "Region" in fdf else [])
    st = fdf.drop_duplicates("Station")[cols]
    if "Region" in st and not mountain and (st["Region"] != "mountains").any():
        st = st[st["Region"] != "mountains"]
    d = st.apply(lambda r: haversine((lat, lon), (r["Latitude"], r["Longitude"])), axis=1)
    return str(st.loc[d.idxmin(), "Station"])


def sea_for(lon: float, marine: Optional[Dict], start: pd.Timestamp, end: pd.Timestamp) -> Optional[Tuple[str, float, float]]:
    if not marine:
        return None
    keys = ("oman_coast",) if lon >= 56.0 else ("gulf_coast",)
    vals = []
    for k in keys:
        h = (marine.get(k) or {}).get("hourly") or {}
        for t, v in zip(h.get("time") or [], h.get("wave_height") or []):
            ts = pd.Timestamp(t)
            if v is not None and start <= ts <= end + pd.Timedelta(hours=1):
                vals.append(float(v))
    if not vals:
        return None
    return ("oman" if lon >= 56.0 else "gulf", min(vals), max(vals))


def facts(fdf: pd.DataFrame, place: Dict, tm: Dict, marine: Optional[Dict]) -> Optional[Dict]:
    is_mountain = any(w in norm(place["ar"] + " " + place["en"]) for w in MOUNTAIN_WORDS)
    station = place["station"] or nearest_station(fdf, place["lat"], place["lon"], is_mountain)
    rows = fdf[(fdf["Station"] == station) & (fdf["TS"] >= tm["start"]) & (fdf["TS"] <= tm["end"])]
    if rows.empty:
        return None
    lat = place["lat"] if place["lat"] is not None else float(rows["Latitude"].iloc[0])
    lon = place["lon"] if place["lon"] is not None else float(rows["Longitude"].iloc[0])
    idx, steady = wind_direction(rows["Wind Dir"].tolist(), rows["Wind"].tolist())
    f = {
        "station": station, "rows": rows,
        "tmin": float(rows["Temperature"].min()), "tmax": float(rows["Temperature"].max()),
        "feels": float(rows["Apparent Temp"].max()) if "Apparent Temp" in rows else float(rows["Temperature"].max()),
        "rh_min": float(rows["Humidity"].min()), "rh_max": float(rows["Humidity"].max()),
        "wind_lo": float(rows["Wind"].min()), "wind_hi": float(rows["Wind"].max()), "gust": float(rows["Gust"].max()),
        "dir": idx if steady > 0.3 else None,
        "storm": float(rows["Storm Probability"].max()), "rain": float(rows["Drizzle Prob"].max()),
        "fog": float(rows["Fog Probability"].max()), "dust": float(rows["Shamal Index"].max()),
        "sea": sea_for(lon, marine, tm["start"], tm["end"]),
    }
    if f["fog"] >= 40:
        fog_rows = rows[rows["Fog Probability"] >= 40]
        f["fog_hours"] = (fog_rows["TS"].min(), fog_rows["TS"].max())
    return f


def best_window(rows: pd.DataFrame, activity: str, hours: int = 3) -> Optional[Tuple[pd.Timestamp, pd.Timestamp]]:
    r = rows.sort_values("TS").reset_index(drop=True)
    if len(r) < hours:
        return None
    day = r[(r["TS"].dt.hour >= 6) & (r["TS"].dt.hour <= 20)]
    r = day.reset_index(drop=True) if len(day) >= hours else r
    hazard = r[["Storm Probability", "Drizzle Prob", "Fog Probability", "Shamal Index"]].max(axis=1)
    if activity in ("sport", "event"):
        cost = (r["Apparent Temp"] - 24).clip(lower=0) * 2 + hazard
    elif activity == "sea":
        cost = r["Gust"] + hazard
    else:
        cost = r["Gust"] * 0.5 + hazard + (r["Apparent Temp"] - 30).clip(lower=0)
    roll = cost.rolling(hours).mean()
    if roll.dropna().empty:
        return None
    end_i = int(roll.idxmin())
    return r.loc[end_i - hours + 1, "TS"], r.loc[end_i, "TS"]


def verdict(f: Dict, activity: Optional[str], lang: str) -> Tuple[str, str, List[str]]:
    """(icon, short verdict, reasons)."""
    ar = lang == "ar"
    reasons: List[str] = []
    level = 0  # 0 ok, 1 caution, 2 not advised

    def flag(lv, txt_ar, txt_en):
        nonlocal level
        level = max(level, lv)
        reasons.append(txt_ar if ar else txt_en)

    if f["storm"] >= 50:
        flag(2, f"احتمال أمطار رعدية {f['storm']:.0f}٪", f"{f['storm']:.0f}% chance of thunderstorms")
    elif max(f["storm"], f["rain"]) >= 30:
        flag(1, f"احتمال أمطار {max(f['storm'], f['rain']):.0f}٪", f"{max(f['storm'], f['rain']):.0f}% chance of rain")
    if activity == "sea":
        if f["sea"]:
            hi = f["sea"][2]
            if hi >= 2.0:
                flag(2, f"البحر مضطرب والموج حتى {round(hi * 3.28)} أقدام", f"rough sea, waves up to {round(hi * 3.28)} ft")
            elif hi >= 1.25:
                flag(1, f"موج متوسط حتى {round(hi * 3.28)} أقدام", f"moderate waves up to {round(hi * 3.28)} ft")
        if f["gust"] >= 40:
            flag(2, f"هبات رياح حتى {f['gust']:.0f} كم/س", f"gusts up to {f['gust']:.0f} km/h")
        elif f["gust"] >= 28:
            flag(1, f"رياح نشطة أحياناً حتى {f['gust']:.0f} كم/س", f"fresh gusts to {f['gust']:.0f} km/h")
        if f["fog"] >= 50:
            flag(1, "ضباب محتمل يقلل الرؤية في البحر", "fog may reduce visibility at sea")
    elif activity == "desert":
        if f["dust"] >= 50 or f["gust"] >= 40:
            flag(2, "رياح نشطة مثيرة للغبار", "fresh winds raising dust")
        elif f["dust"] >= 30 or f["gust"] >= 30:
            flag(1, "أجواء مغبرة أحياناً", "dusty at times")
        if f["tmin"] <= 12:
            flag(0, f"ليل بارد تنخفض فيه الحرارة إلى {f['tmin']:.0f}°، فاصطحب ملابس دافئة", f"cold night down to {f['tmin']:.0f}° — bring warm layers")
    elif activity == "drive":
        if f["fog"] >= 60:
            flag(2, "ضباب كثيف محتمل يحجب الرؤية", "possible dense fog cutting visibility")
        elif f["fog"] >= 40:
            flag(1, "ضباب محتمل", "possible fog")
        if f["dust"] >= 50:
            flag(1, "غبار قد يقلل الرؤية على الطرق المكشوفة", "dust may lower visibility on open roads")
    elif activity in ("sport", "event"):
        if f["feels"] >= 40:
            flag(2, f"إجهاد حراري: الحرارة المحسوسة تصل إلى {f['feels']:.0f}°", f"heat stress: feels like {f['feels']:.0f}°")
        elif f["feels"] >= 33:
            flag(1, f"الحرارة المحسوسة تصل إلى {f['feels']:.0f}°، فاشرب الماء بانتظام", f"feels like {f['feels']:.0f}° — keep hydrated")
        if f["dust"] >= 40:
            flag(1, "غبار قد يزعج أصحاب الحساسية", "dust may bother people with allergies")
        if f["gust"] >= 40 and activity == "event":
            flag(1, f"هبات رياح حتى {f['gust']:.0f} كم/س قد تؤثر على الخيام والديكور", f"gusts to {f['gust']:.0f} km/h may affect tents")
    else:
        if f["fog"] >= 50:
            flag(1, "ضباب محتمل", "possible fog")
        if f["dust"] >= 50:
            flag(1, "غبار مثار", "blowing dust")
    icons = ["✅", "⚠️", "⛔"]
    if activity == "drive":
        words_ar = ["لا عوائق جوية على الطريق", "قُد بحذر", "حذر شديد على الطريق"]
        words_en = ["Clear roads", "Drive with care", "High caution on the road"]
    else:
        words_ar = ["مناسب", "مناسب مع الحذر", "غير مناسب"]
        words_en = ["Good to go", "OK with caution", "Not advised"]
    return icons[level], (words_ar if ar else words_en)[level], reasons


def answer_rules(question: str, fdf: pd.DataFrame, station_names: Dict[str, str], marine: Optional[Dict],
                 now: pd.Timestamp, lang: str) -> Dict:
    ar = lang == "ar"
    place = find_place(question, station_names) or {"lat": 25.20, "lon": 55.27, "ar": "دبي", "en": "Dubai", "station": None, "default": True}
    tm = find_time(question, now)
    activity = find_activity(question)
    f = facts(fdf, place, tm, marine)
    if f is None:
        return {"text": ("لا تتوفر بيانات لهذا الوقت؛ التوقعات تغطي الأيام الخمسة القادمة فقط." if ar
                         else "No data for that time; forecasts cover the next five days only."), "facts": None}
    icon, short, reasons = verdict(f, activity, lang)
    where = place["ar"] if ar else place["en"]
    when = tm["label_ar"] if ar else tm["label_en"]
    d = ("متغيرة الاتجاه" if ar else "variable") if f["dir"] is None else (DIR_AR if ar else DIR_EN)[f["dir"]]
    lines = []
    if activity:
        lines.append(f"**{icon} {short}** — {where}، {when}" if ar else f"**{icon} {short}** — {where}, {when}")
    else:
        lines.append(f"**{where}، {when}**" if ar else f"**{where}, {when}**")
    def rng(a, b, unit=""):
        a, b = round(a), round(b)
        return f"{a}{unit}" if a == b else f"{a}–{b}{unit}"

    if ar:
        t_txt = f"حوالي {f['tmax']:.0f}°" if round(f["tmin"]) == round(f["tmax"]) else f"بين {f['tmin']:.0f}° و{f['tmax']:.0f}°"
        lines.append(f"- 🌡️ الحرارة {t_txt}، والرطوبة {rng(f['rh_min'], f['rh_max'])}٪.")
        lines.append(f"- 🧭 الرياح {d} {rng(f['wind_lo'], f['wind_hi'])} كم/س، والهبات حتى {f['gust']:.0f} كم/س.")
    else:
        lines.append(f"- 🌡️ Temperature {rng(f['tmin'], f['tmax'], '°')}, humidity {rng(f['rh_min'], f['rh_max'], '%')}.")
        lines.append(f"- 🧭 Wind {d} {rng(f['wind_lo'], f['wind_hi'])} km/h, gusts to {f['gust']:.0f} km/h.")
    if f["sea"] and (activity == "sea" or activity is None):
        sea_name = ("بحر عُمان" if f["sea"][0] == "oman" else "الخليج العربي") if ar else ("Sea of Oman" if f["sea"][0] == "oman" else "Arabian Gulf")
        lines.append(f"- 🌊 {sea_name}: {sea_state(f['sea'][1], f['sea'][2], lang)}، الموج {wave_range(f['sea'][1], f['sea'][2], lang)}." if ar
                     else f"- 🌊 {sea_name}: {sea_state(f['sea'][1], f['sea'][2], lang)}, waves {wave_range(f['sea'][1], f['sea'][2], lang)}.")
    hz = []
    for key, ar_n, en_n in (("storm", "أمطار رعدية", "thunderstorms"), ("rain", "أمطار", "rain"), ("fog", "ضباب", "fog"), ("dust", "غبار", "dust")):
        if f[key] >= 25:
            hz.append(f"{ar_n} {f[key]:.0f}٪" if ar else f"{en_n} {f[key]:.0f}%")
    lines.append(("- ☁️ الظواهر: " + "، ".join(hz) + ".") if hz and ar else (("- ☁️ Watch for: " + ", ".join(hz) + ".") if hz else
                 ("- ☁️ لا ظواهر جوية مؤثرة متوقعة." if ar else "- ☁️ No significant weather expected.")))
    if f.get("fog_hours"):
        a, b = f["fog_hours"]
        lines.append(f"- 🌫️ الضباب محتمل بين {a:%H:00} و{b:%H:00}." if ar else f"- 🌫️ Fog possible {a:%H:00}–{b:%H:00}.")
    if reasons and activity:
        lines.append(("- 🔎 السبب: " + "، ".join(reasons) + ".") if ar else ("- 🔎 Why: " + "; ".join(reasons) + "."))
    if activity and not tm["explicit_part"]:
        win = best_window(f["rows"], activity)
        if win:
            lines.append(f"- ⏰ أنسب وقت: من {win[0]:%H:00} إلى {win[1] + pd.Timedelta(hours=1):%H:00}." if ar
                         else f"- ⏰ Best time: {win[0]:%H:00}–{win[1] + pd.Timedelta(hours=1):%H:00}.")
    if place.get("default"):
        lines.append("_لم أتعرّف على المكان، فاستخدمت دبي. اذكر اسم المدينة أو المنطقة لإجابة أدق._" if ar
                     else "_I did not recognise a place, so I used Dubai. Name a city for a sharper answer._")
    return {"text": "\n".join(lines), "facts": f, "place": place, "time": tm, "activity": activity}


# --------------------------------------------------------------------------
# Language-model mode
# --------------------------------------------------------------------------
SYSTEM_AR = """أنت «71wm»، مساعد الطقس في منصة 71wm للأرصاد في الإمارات.
- أجب فقط من البيانات المرفقة في <data>. لا تخترع أرقاماً ولا توقعات غير موجودة فيها.
- إذا لم تكفِ البيانات للإجابة فقل ذلك بوضوح واقترح ما يمكن معرفته.
- أجب بالعربية الفصحى المبسطة إذا كان السؤال بالعربية، وبالإنجليزية إذا كان بالإنجليزية.
- كن موجزاً: من 3 إلى 7 أسطر، وابدأ بالخلاصة (مناسب / مناسب مع الحذر / غير مناسب) إذا سُئلت عن نشاط.
- اذكر الأرقام المهمة (الحرارة، الرياح، الموج، الاحتمالات) والوقت الأنسب إن وُجد.
- عند أي خطر على السلامة ذكّر بمتابعة تحذيرات المركز الوطني للأرصاد، فهذه المنصة ليست جهة رسمية.
- لا تقدّم نصائح طبية أو قانونية."""


def build_context(rule: Dict, summaries: Dict[str, str]) -> str:
    parts = []
    if rule.get("facts"):
        parts.append("[إجابة محرك القواعد للمكان والوقت المطلوبين]\n" + rule["text"])
    for k, v in summaries.items():
        if v:
            parts.append(f"[{k}]\n{v}")
    return "\n\n".join(parts)


FALLBACK_MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-haiku-4-5")


def explain_error(status: int, body: str) -> str:
    """Short Arabic reason for an API failure (never includes the key)."""
    b = body.lower()
    if status == 401:
        return "المفتاح غير صحيح أو منسوخ ناقصاً (تأكد أنه يبدأ بـ sk-ant- ولا توجد مسافات قبله أو بعده)."
    if "credit balance" in b or status == 402 or "billing" in b:
        return "الرصيد غير كافٍ: اشحن رصيداً من Settings ← Billing في Claude Console."
    if status == 403:
        return "المفتاح لا يملك صلاحية على مساحة العمل (Workspace). جرّب إنشاء مفتاح مساحة عمل (Workspace key) أو أضف ANTHROPIC_WORKSPACE_ID."
    if status == 404 or "not_found" in b:
        return "اسم النموذج غير متاح لحسابك."
    if status == 429:
        return "تجاوزت حد الطلبات مؤقتاً، أعد المحاولة بعد دقيقة."
    if status in (500, 529):
        return "خدمة Claude مزدحمة الآن، أعد المحاولة لاحقاً."
    if status == 0:
        return "تعذر الوصول إلى خادم Claude من الموقع (اتصال الشبكة)."
    return f"خطأ {status}."


def _extract_text(data: dict) -> str:
    """Join every text block (ignoring thinking/tool blocks)."""
    out = []
    for blk in data.get("content") or []:
        if isinstance(blk, dict) and blk.get("type") == "text" and isinstance(blk.get("text"), str):
            out.append(blk["text"])
    return "".join(out).strip()


def ask_claude(question: str, context: str, api_key: str, model: str = "claude-haiku-5-5",
               timeout: int = 60, workspace_id: str = "", system: str = "",
               max_tokens: int = 700) -> Tuple[bool, str]:
    headers = {"x-api-key": api_key.strip(), "anthropic-version": "2023-06-01", "content-type": "application/json"}
    if workspace_id.strip():
        headers["anthropic-workspace-id"] = workspace_id.strip()
    messages = [{"role": "user", "content": f"<data>\n{context}\n</data>\n\nالسؤال: {question}"}]
    tried, notes = [], []
    for m in [model] + [x for x in FALLBACK_MODELS if x != model]:
        tried.append(m)
        # newer models may spend part of the budget reasoning before writing, so give room and retry bigger once
        for budget in (max(max_tokens, 1500), 4000):
            try:
                r = requests.post("https://api.anthropic.com/v1/messages", headers=headers, timeout=timeout,
                                  json={"model": m, "max_tokens": budget, "system": system or SYSTEM_AR,
                                        "messages": messages})
            except Exception:
                return False, explain_error(0, "")
            if r.status_code != 200:
                break
            try:
                data = r.json()
            except Exception:
                notes.append(f"{m}: رد غير مفهوم")
                break
            text = _extract_text(data)
            stop = data.get("stop_reason") or "?"
            if text and (stop != "max_tokens" or budget == 4000):
                return True, text
            if text:
                continue  # cut off mid-sentence: ask again with a bigger budget
            kinds = ",".join(sorted({str(b.get("type")) for b in data.get("content") or [] if isinstance(b, dict)})) or "لا شيء"
            notes.append(f"{m}: stop={stop}, blocks={kinds}")
            if stop == "refusal":
                return False, "اعتذر Claude عن الإجابة على هذا الطلب."
            if stop != "max_tokens":
                break  # a bigger budget will not help; try the next model
        else:
            continue
        if r.status_code == 200:
            continue
        body = r.text[:400]
        if r.status_code == 404 or ("not_found" in body and "model" in body.lower()):
            continue  # try the next model name
        return False, explain_error(r.status_code, body) + f" (HTTP {r.status_code})"
    if notes:
        return False, "إجابة فارغة من Claude (" + " | ".join(notes) + ")."
    return False, explain_error(404, "") + " جُرّبت: " + "، ".join(tried)
