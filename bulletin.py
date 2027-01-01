"""Professional five-day UAE weather bulletin (Arabic / English).

Pure functions with no Streamlit dependency, so the wording can be tested on
its own. The app passes the station/hour table and the marine data in and
renders what comes back.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

# --------------------------------------------------------------------------
# Regions (the UAE split the way national bulletins usually describe it)
# --------------------------------------------------------------------------
REGIONS: List[Tuple[str, str, str]] = [
    ("coast", "المناطق الساحلية", "Coastal areas"),
    ("inland", "المناطق الداخلية", "Internal areas"),
    ("west", "المناطق الغربية (الظفرة)", "Western region (Al Dhafra)"),
    ("mountains", "المناطق الجبلية", "Mountains"),
    ("east", "الساحل الشرقي", "East coast"),
    ("islands", "الجزر", "Islands"),
]
REGION_AR = {k: ar for k, ar, _ in REGIONS}
REGION_EN = {k: en for k, _, en in REGIONS}
# short forms used inside sentences ("على المناطق الشرقية ...")
REGION_IN_AR = {
    "coast": "المناطق الساحلية",
    "inland": "المناطق الداخلية",
    "west": "المناطق الغربية",
    "mountains": "المرتفعات الجبلية",
    "east": "الساحل الشرقي",
    "islands": "الجزر",
}
REGION_IN_EN = {
    "coast": "coastal areas",
    "inland": "internal areas",
    "west": "western areas",
    "mountains": "the mountains",
    "east": "the east coast",
    "islands": "the islands",
}

ISLANDS = {"DAS", "Sir Bu Nair", "Sir Bani Yas", "Dalma", "Abu Al Abyad", "Abu Al Bukhoosh"}
COASTAL_INLAND_TYPED = {
    "Dubai Int'l Airport", "Sharjah Int'l Airport", "Zayed Int'l Airport",
    "Al Maktoum Int'l Airport", "Ras Al Khaimah Int'l Airport",
}


def region_of(name: str, lat: float, lon: float, kind: str, elevation: float = 0.0) -> str:
    """Assign a station to one bulletin region from its name, position and type."""
    if name in ISLANDS:
        return "islands"
    if kind == "Mountains" or elevation >= 400:
        return "mountains"
    if lon >= 56.2:
        return "east"
    if lon < 54.0:
        return "west"
    if kind == "Coast" or name in COASTAL_INLAND_TYPED:
        return "coast"
    return "inland"


# --------------------------------------------------------------------------
# Wording helpers
# --------------------------------------------------------------------------
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
             "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
WEEKDAYS_AR = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

DIR_AR = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية",
          "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"]
DIR_EN = ["northerly", "northeasterly", "easterly", "southeasterly",
          "southerly", "southwesterly", "westerly", "northwesterly"]


def date_title(dt, lang: str) -> str:
    if lang == "ar":
        return f"{WEEKDAYS_AR[dt.weekday()]} {dt.day} {MONTHS_AR[dt.month - 1]} {dt.year}"
    return dt.strftime("%A %d %B %Y")


def join_list(items: Sequence[str], lang: str) -> str:
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if lang == "ar":
        return " و".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def wind_direction(directions: Sequence[float], speeds: Sequence[float]) -> Tuple[Optional[int], float]:
    """Speed-weighted circular mean. Returns (sector index 0-7 or None, steadiness 0-1)."""
    sx = sy = total = 0.0
    for d, s in zip(directions, speeds):
        if d is None or s is None or (isinstance(d, float) and math.isnan(d)):
            continue
        w = max(float(s), 0.5)
        sx += w * math.sin(math.radians(d))
        sy += w * math.cos(math.radians(d))
        total += w
    if total == 0:
        return None, 0.0
    steadiness = math.hypot(sx, sy) / total
    mean = (math.degrees(math.atan2(sx, sy)) + 360) % 360
    return int(((mean + 22.5) % 360) // 45), steadiness


def wind_force(p90: float, lang: str) -> str:
    if lang == "ar":
        if p90 < 15:
            return "خفيفة السرعة"
        if p90 < 25:
            return "خفيفة إلى معتدلة السرعة"
        if p90 < 35:
            return "معتدلة السرعة تنشط أحياناً"
        if p90 < 45:
            return "نشطة السرعة"
        return "قوية"
    if p90 < 15:
        return "light"
    if p90 < 25:
        return "light to moderate"
    if p90 < 35:
        return "moderate, freshening at times"
    if p90 < 45:
        return "fresh"
    return "strong"


AREA_ADJ_AR = {"coast": "الساحلية", "inland": "الداخلية", "west": "الغربية"}
ORDER = [k for k, _, _ in REGIONS]


def places(keys: Sequence[str], lang: str) -> str:
    """'المناطق الساحلية والداخلية والمرتفعات الجبلية' — natural grouping of region names."""
    keys = sorted(set(keys), key=ORDER.index)
    if lang != "ar":
        return join_list([REGION_IN_EN[k] for k in keys], lang)
    adj = [AREA_ADJ_AR[k] for k in keys if k in AREA_ADJ_AR]
    parts = []
    if adj:
        parts.append("المناطق " + " و".join(adj))
    parts += [REGION_IN_AR[k] for k in keys if k not in AREA_ADJ_AR]
    return join_list(parts, lang)


def round5(v: float) -> int:
    return int(max(5, 5 * round(v / 5)))


# WMO / Douglas sea-state scale (significant wave height, metres)
SEA_SCALE = [
    (0.5, "هادئ", "calm"),
    (1.25, "خفيف الموج", "slight"),
    (2.5, "متوسط الموج", "moderate"),
    (4.0, "مضطرب", "rough"),
    (99.0, "مضطرب جداً", "very rough"),
]


def sea_class(h: float) -> int:
    for i, (limit, _, _) in enumerate(SEA_SCALE):
        if h < limit:
            return i
    return len(SEA_SCALE) - 1


# the same scale in whole feet, as the bulletin shows the heights (≤1 / 2–4 / 5–8 / 9–13 / 14+ ft)
SEA_FEET = [(1, 0), (4, 1), (8, 2), (13, 3)]


def wave_feet(lo_m: float, hi_m: float) -> Tuple[int, int]:
    """(lowest, highest) wave height in whole feet, exactly as wave_range writes them."""
    lo = max(1, round(lo_m * 3.28084))
    return lo, max(lo + 1, round(hi_m * 3.28084))


def sea_class_ft(ft: int) -> int:
    for limit, cls in SEA_FEET:
        if ft <= limit:
            return cls
    return 4


def sea_state(lo: float, hi: float, lang: str) -> str:
    """Sea state from the highest wave of the day, in the feet the bulletin shows: one word that matches the
    number next to it (7 ft is «متوسط الموج», never «خفيف»)."""
    idx = 1 if lang == "ar" else 2
    return SEA_SCALE[sea_class_ft(wave_feet(lo, hi)[1])][idx]


def feet_ar(n: int) -> str:
    if n <= 1:
        return "قدم"
    if n == 2:
        return "قدمين"
    if n <= 10:
        return f"{n} أقدام"
    return f"{n} قدماً"


def wave_range(lo_m: float, hi_m: float, lang: str) -> str:
    lo, hi = wave_feet(lo_m, hi_m)
    if lang == "ar":
        if lo >= 3 and hi <= 10:
            return f"من {lo} إلى {hi} أقدام"
        return f"من {feet_ar(lo)} إلى {feet_ar(hi)}"
    return f"{lo} to {hi} ft"


# --------------------------------------------------------------------------
# Per-region and national assessment
# --------------------------------------------------------------------------
SKY_LEVELS_AR = ["صحو", "صحو إلى غائم جزئياً", "غائم جزئياً", "غائم جزئياً إلى غائم أحياناً"]
# accusative forms, used after «يكون»
SKY_ACC_AR = ["صحواً", "صحواً إلى غائم جزئياً", "غائماً جزئياً", "غائماً جزئياً إلى غائم أحياناً"]
SKY_LEVELS_EN = ["fair", "fair to partly cloudy", "partly cloudy", "partly cloudy to cloudy at times"]


def _line(kind: str) -> float:
    """The warning issue line (calibrated chance, %) of one hazard: the bulletin names a phenomenon on the same
    calibrated chance the warnings are issued on, so the two never disagree. app.py passes calibrated rows."""
    import warnings_ai                    # lazy: keeps this module importable on its own
    return warnings_ai.min_chance_for(kind)


def sky_level(storm: float, rain: float, kous: float, cloud: float = 0.0) -> int:
    """Sky wording level 0-3: the larger of what the rain/storm chances imply and the forecast cloud cover."""
    if storm >= 55 or rain >= 55:
        lvl = 3
    elif storm >= 35 or rain >= 35 or kous >= 50:
        lvl = 2
    elif storm >= 20 or rain >= 20 or kous >= 30:
        lvl = 1
    else:
        lvl = 0
    return max(lvl, cloud_level(cloud))


def cloud_level(cloud: float) -> int:
    """Daytime effective cloud cover (%) to the sky level (okta-like steps: fair <2/8, partly 2-5/8, cloudy beyond)."""
    if cloud >= 65:
        return 3
    if cloud >= 40:
        return 2
    if cloud >= 20:
        return 1
    return 0


def effective_cloud(rows: pd.DataFrame) -> Tuple[float, float, float]:
    """(effective cover %, high cloud %, low+middle cover %) over 07-17 h. Low and middle layers combine as random overlap; high cloud
    (mostly thin cirrus over the UAE in winter) counts at half weight. Frames without cloud columns give (0, 0, 0)."""
    if rows.empty or "Cloud Low" not in rows:
        return 0.0, 0.0, 0.0
    day = rows[(rows["Hour"] >= 7) & (rows["Hour"] <= 17)] if "Hour" in rows else rows
    if day.empty:
        day = rows
    lo = pd.to_numeric(day["Cloud Low"], errors="coerce").fillna(0).clip(0, 100) / 100
    mi = pd.to_numeric(day.get("Cloud Mid", 0), errors="coerce").fillna(0).clip(0, 100) / 100
    hi = pd.to_numeric(day.get("Cloud High", 0), errors="coerce").fillna(0).clip(0, 100) / 100
    lm = 1 - (1 - lo) * (1 - mi)
    eff = 1 - (1 - lm) * (1 - 0.5 * hi)
    return float(eff.mean() * 100), float(hi.mean() * 100), float(lm.mean() * 100)


def assess_region(rows: pd.DataFrame, night: pd.DataFrame) -> Dict:
    def peak(col):
        return float(rows[col].max()) if col in rows and not rows.empty else 0.0

    cloud, high, low_mid = effective_cloud(rows)
    return {
        "cloud": cloud,
        "high": high,
        "low_mid": low_mid,
        "storm": peak("Storm Probability"),
        "rain": peak("Drizzle Prob"),
        "kous": peak("AlKous Prob"),
        "fog": float(night["Fog Probability"].max()) if not night.empty else peak("Fog Probability"),
        "dust": peak("Shamal Index"),
        "tmax": peak("Temperature"),
        # None when the night is not covered by the models (the last day): no minimum is better than a wrong one
        "tmin": float(night["Temperature"].min()) if not night.empty else None,
        "rh_min": float(rows["Humidity"].min()),
        "rh_max": float(max(rows["Humidity"].max(), night["Humidity"].max() if not night.empty else 0)),
        "rh_night": float(night["Humidity"].max()) if not night.empty else None,
        "gust": peak("Gust"),
    }


def region_line(a: Dict, lang: str) -> Tuple[str, List[str]]:
    """Sky wording and phenomena list for one region."""
    lvl = sky_level(a["storm"], a["rain"], a["kous"], a.get("cloud", 0.0))
    sky = SKY_LEVELS_AR[lvl] if lang == "ar" else SKY_LEVELS_EN[lvl]
    if lvl in (1, 2) and a.get("high", 0) >= 45 and a.get("low_mid", 0) < 20:
        sky += " بسحب عالية" if lang == "ar" else " with high cloud"
    phen: List[str] = []
    if a["storm"] >= 55:
        phen.append("أمطار رعدية محتملة" if lang == "ar" else "thundery rain possible")
    elif max(a["storm"], a["rain"]) >= 35:
        phen.append("فرصة أمطار خفيفة" if lang == "ar" else "chance of light rain")
    if a["fog"] > _line("fog"):
        phen.append("ضباب" if lang == "ar" else "fog")
    elif a["fog"] > _line("fog") / 2:
        phen.append("ضباب خفيف محتمل" if lang == "ar" else "possible mist")
    if a["dust"] > _line("dust"):
        phen.append("غبار مثار" if lang == "ar" else "blowing dust")
    elif a["dust"] > _line("dust") / 2:
        phen.append("أجواء مغبرة" if lang == "ar" else "dusty at times")
    return sky, phen


def build_day(
    day_rows: pd.DataFrame,
    night_rows: pd.DataFrame,
    seas: Dict[str, Optional[Tuple[float, float]]],
    lang: str,
    prev=None,
    night_complete: bool = True,
) -> Dict:
    """Return the bulletin for one day as structured parts.

    day_rows / night_rows need a ``Region`` column and an integer ``Hour`` column.
    seas: {"gulf": (min_m, max_m) or None, "oman": (...)}
    prev: the ``summary`` of the previous day's build_day (or, as before, its national maximum as a number), so
    the day is described by what changes, not by the same words again.
    night_complete: False when the night runs past the end of the model data; the minimum is then left out.
    """
    ar = lang == "ar"
    present = [k for k, _, _ in REGIONS if k in set(day_rows["Region"])]
    assess = {}
    for key in present:
        r = day_rows[day_rows["Region"] == key]
        n = night_rows[night_rows["Region"] == key] if (night_complete and not night_rows.empty) else night_rows.iloc[0:0]
        assess[key] = assess_region(r, n)

    # ---- general situation -------------------------------------------
    levels = {k: sky_level(v["storm"], v["rain"], v["kous"], v["cloud"]) for k, v in assess.items()}
    # «بوجه عام» is what most regions get (ties: the fairer word); the rest are named, better or worse
    counts: Dict[int, int] = {}
    for lv in levels.values():
        counts[lv] = counts.get(lv, 0) + 1
    base = max(sorted(counts), key=lambda lv: counts[lv]) if counts else 0
    general_parts: List[str] = []
    sky_words = SKY_LEVELS_AR if ar else SKY_LEVELS_EN
    high_only = [k for k, v in assess.items() if levels[k] >= 1 and v["high"] >= 45 and v["low_mid"] < 20]
    if ar:
        general_parts.append(f"الطقس {sky_words[base]} بوجه عام" + (" مع ظهور سحب عالية" if base >= 1 and len(high_only) * 2 >= len(levels) else ""))
    else:
        general_parts.append(f"Weather {sky_words[base]} in general" + (" with high cloud" if base >= 1 and len(high_only) * 2 >= len(levels) else ""))
    other: Dict[int, List[str]] = {}
    for k, lv in levels.items():
        if lv != base:
            other.setdefault(lv, []).append(k)
    for lv in sorted(other, reverse=True):
        where = places(other[lv], lang)
        if ar:
            general_parts.append(f"ويكون {SKY_ACC_AR[lv]} على {where}")
        else:
            general_parts.append(f"{'becoming' if lv > base else 'but'} {sky_words[lv]} over {where}")
    rain_regions = [k for k, v in assess.items() if max(v["storm"], v["rain"]) >= 35]
    if rain_regions:
        thundery = any(assess[k]["storm"] >= 55 for k in rain_regions)
        where = places(rain_regions, lang)
        if ar:
            general_parts.append(
                f"مع فرصة لسقوط أمطار {'تكون رعدية أحياناً ' if thundery else 'متفرقة '}على {where}".replace("  ", " ")
            )
        else:
            general_parts.append(f"with a chance of {'thundery' if thundery else 'scattered'} rain over {where}")
    general = ("، ".join(general_parts) if ar else ", ".join(general_parts)) + "."

    # humidity / fog sentence: fog on the calibrated chance (the warnings' line); a humid night on the forecast
    # relative humidity itself, so a damp night is described even when fog stays below the warning line
    fog_regions = [k for k, v in assess.items() if v["fog"] > _line("fog") / 2]
    damp_regions = [k for k, v in assess.items() if v["rh_night"] is not None and v["rh_night"] >= 85 and k not in fog_regions]
    humid = ""
    if fog_regions:
        where = places(fog_regions, lang)
        dense = any(assess[k]["fog"] > 2 * _line("fog") for k in fog_regions)
        if ar:
            humid = (
                f"ويكون الجو رطباً ليلاً وصباح اليوم التالي على {'بعض ' if where.startswith('المناطق') else ''}{where} "
                f"مع احتمال تكوّن {'الضباب الذي قد يكون كثيفاً أحياناً' if dense else 'الضباب أو الضباب الخفيف'}."
            )
        else:
            humid = (
                f"Humid by night and into the following morning over some {where}, with "
                f"{'fog that may become dense at times' if dense else 'a chance of fog or mist'}."
            )
    elif damp_regions:
        where = places(damp_regions, lang)
        humid = (f"ويكون الجو رطباً ليلاً وصباح اليوم التالي على {'بعض ' if where.startswith('المناطق') else ''}{where}."
                 if ar else f"Humid by night and into the following morning over some {where}.")

    # ---- wind ----------------------------------------------------------
    w = day_rows
    day_part = w[(w["Hour"] >= 10) & (w["Hour"] <= 17)]
    nite_part = pd.concat([w[w["Hour"] < 9], night_rows]) if not night_rows.empty else w[w["Hour"] < 9]
    d_idx, d_steady = wind_direction(day_part["Wind Dir"].tolist(), day_part["Wind"].tolist())
    n_idx, n_steady = wind_direction(nite_part["Wind Dir"].tolist(), nite_part["Wind"].tolist())
    dirs = DIR_AR if ar else DIR_EN
    if d_idx is None and n_idx is None:
        direction = "متغيرة الاتجاه" if ar else "variable"
    elif n_idx is not None and d_idx is not None and n_idx != d_idx and n_steady > 0.35 and d_steady > 0.35:
        direction = (f"{dirs[n_idx]} تتحول إلى {dirs[d_idx]}،" if ar
                     else f"{dirs[n_idx]} becoming {dirs[d_idx]}")
    else:
        idx = d_idx if d_idx is not None else n_idx
        steady = d_steady if d_idx is not None else n_steady
        direction = dirs[idx] if steady > 0.25 else ("متغيرة الاتجاه" if ar else "variable")
    speeds = w["Wind"].astype(float)
    lo = round5(speeds.quantile(0.25))
    hi = max(lo + 5, round5(speeds.quantile(0.75)))
    gust = round5(max(float(w["Gust"].quantile(0.95)), speeds.quantile(0.95), hi + 5))
    force = wind_force(float(speeds.quantile(0.9)), lang)
    dust_regions = [k for k, v in assess.items() if v["dust"] > _line("dust")]
    # sea breeze: the afternoon wind on the Gulf coast often turns onshore while the interior keeps the gradient wind
    breeze = ""
    shore = w[w["Region"].isin(["coast", "west", "islands"]) & (w["Hour"] >= 12) & (w["Hour"] <= 17)]
    s_idx, s_steady = wind_direction(shore["Wind Dir"].tolist(), shore["Wind"].tolist())
    if s_idx in (6, 7, 0) and s_steady > 0.5 and d_idx is not None and s_idx != d_idx:
        breeze = (f"، وتتحول إلى {dirs[s_idx]} على المناطق الساحلية بعد الظهر" if ar
                  else f", turning {dirs[s_idx]} on the coast in the afternoon")
    if ar:
        wind = f"{direction} {force}، سرعتها {lo} – {hi} تصل إلى {gust} كم/س{breeze}"
        if dust_regions:
            wind += f"، مثيرة للغبار والأتربة على {places(dust_regions, lang)}"
        wind += "."
    else:
        wind = f"{direction.capitalize()}, {force}, {lo}–{hi} km/h reaching {gust} km/h{breeze}"
        if dust_regions:
            wind += f", raising dust over {places(dust_regions, lang)}"
        wind += "."

    # ---- what changes from the previous day ------------------------------
    flat = [k for k in assess if k != "mountains"] or list(assess)
    tmins = [assess[k]["tmin"] for k in flat if assess[k]["tmin"] is not None]
    rh_n = [assess[k]["rh_night"] for k in flat if assess[k]["rh_night"] is not None]
    summary = {
        "tmax": float(sum(assess[k]["tmax"] for k in flat) / len(flat)) if flat else None,
        "tmin": float(sum(tmins) / len(tmins)) if tmins and night_complete else None,
        "rh_night": float(max(rh_n)) if rh_n and night_complete else None,
        "wind": float(speeds.quantile(0.9)),
        "cloud": float(sum(assess[k]["cloud"] for k in flat) / len(flat)) if flat else 0.0,
        "rain": bool(rain_regions),
        "storm": any(assess[k]["storm"] >= 55 for k in rain_regions),
        "fog": bool(fog_regions),
        "dust": bool(dust_regions),
        "base": base,
        "lo": min(tmins) if tmins and night_complete else None,
        "hi": max((assess[k]["tmax"] for k in flat), default=None),
        "tmax_national": max((v["tmax"] for v in assess.values()), default=0.0),
    }
    if isinstance(prev, (int, float)):
        prev = None                       # an old-style national maximum: not comparable with the regional mean
    trend, changes = describe_change(summary, prev, lang)

    # ---- sea -----------------------------------------------------------
    sea_lines: List[Tuple[str, str]] = []
    for key, ar_name, en_name in (("gulf", "الخليج العربي", "Arabian Gulf"), ("oman", "بحر عُمان", "Sea of Oman")):
        rng = seas.get(key)
        if not rng:
            continue
        lo_m, hi_m = rng
        state = sea_state(lo_m, hi_m, lang)
        waves = wave_range(lo_m, hi_m, lang)
        if ar:
            sea_lines.append((ar_name, f"{state}، ارتفاع الموج {waves}."))
        else:
            sea_lines.append((en_name, f"{state.capitalize()}, waves {waves}."))

    # ---- regional table ------------------------------------------------
    table = []
    for key in present:
        a = assess[key]
        sky, phen = region_line(a, lang)
        table.append({
            "key": key,
            "region": REGION_AR[key] if ar else REGION_EN[key],
            "sky": sky,
            "phenomena": "، ".join(phen) if ar else ", ".join(phen),
            "tmax": round(a["tmax"]),
            "tmin": round(a["tmin"]) if a["tmin"] is not None else None,
            "rh": (lambda lo, hi: f"{lo}%" if lo == hi else f"{lo} – {hi}%")(
                int(round(a["rh_min"] / 5) * 5), int(round(a["rh_max"] / 5) * 5)),
        })

    # ---- warnings ------------------------------------------------------
    warnings: List[str] = []
    fog_adv = [k for k, v in assess.items() if v["fog"] > _line("fog")]
    if fog_adv:
        where = places(fog_adv, lang)
        thick = any(assess[k]["fog"] > 2 * _line("fog") for k in fog_adv)
        warnings.append(
            f"يُحتمل تكوّن ضباب{' كثيف' if thick else ''} قد يحجب الرؤية الأفقية فجراً على {where}."
            if ar else f"{'Dense fog' if thick else 'Fog'} may reduce horizontal visibility at dawn over {where}."
        )
    storms = [k for k, v in assess.items() if v["storm"] >= 60]
    if storms:
        where = places(storms, lang)
        warnings.append(
            f"يُحتمل تكوّن سحب ركامية رعدية على {where}، قد يصاحبها هطول غزير ورياح هابطة نشطة."
            if ar else f"Convective clouds possible over {where}, with heavy downpours and gusty downdrafts."
        )
    if gust >= 45:
        warnings.append(
            f"رياح نشطة قد تصل سرعتها إلى {gust} كم/س، مع تدنٍّ في مدى الرؤية بسبب الغبار على المناطق المكشوفة."
            if ar else f"Fresh winds may gust to {gust} km/h, lowering visibility in dust over open areas."
        )
    for key, ar_name, en_name in (("gulf", "الخليج العربي", "Arabian Gulf"), ("oman", "بحر عُمان", "Sea of Oman")):
        rng = seas.get(key)
        if rng and sea_class_ft(wave_feet(*rng)[1]) >= 3:     # rough, the same word the sea line uses
            warnings.append(
                f"يكون البحر مضطرباً في {ar_name}، ويصل ارتفاع الموج إلى {feet_ar(round(rng[1] * 3.28084))}."
                if ar else f"Rough sea in the {en_name}, waves up to {round(rng[1] * 3.28084)} ft."
            )

    return {
        "general": general,
        "humidity": humid,
        "trend": trend,
        "wind": wind,
        "sea": sea_lines,
        "table": table,
        "warnings": warnings,
        "tmax_national": summary["tmax_national"],
        "summary": summary,
        "changes": changes,
        "levels": levels,
    }


def degrees_ar(n: int) -> str:
    if n == 1:
        return "درجة"
    if n == 2:
        return "درجتين"
    if n <= 10:
        return f"{n} درجات"
    return f"{n} درجة"


def describe_change(cur: Dict, prev: Optional[Dict], lang: str) -> Tuple[str, List[str]]:
    """Sentence on how the day differs from the one before, and short labels of the same changes.

    The weather over the UAE often stays the same for days; the bulletin then says so once in plain words
    instead of repeating the whole description as if it were news."""
    ar = lang == "ar"
    if not prev:
        return "", []
    parts: List[str] = []
    chips: List[str] = []

    def diff(key):
        a, b = cur.get(key), prev.get(key)
        return None if a is None or b is None else a - b

    dmax, dmin = diff("tmax"), diff("tmin")
    if dmax is not None and abs(dmax) >= 1:
        n = int(round(abs(dmax)))
        if ar:
            verb = "تنخفض" if dmax < 0 else "ترتفع"
            parts.append(f"{verb} درجات الحرارة العظمى {'قليلاً' if n <= 1 else 'بنحو ' + degrees_ar(n)}")
            chips.append(("أبرد" if dmax < 0 else "أدفأ") + f" نهاراً {n}°")
        else:
            parts.append(f"daytime maxima {'fall' if dmax < 0 else 'rise'} {'slightly' if n <= 1 else f'by about {n}°'}")
            chips.append(f"{'cooler' if dmax < 0 else 'warmer'} by day {n}°")
    if dmin is not None and abs(dmin) >= 1.5:
        n = int(round(abs(dmin)))
        if ar:
            parts.append(f"وتكون الليلة {'أبرد' if dmin < 0 else 'أدفأ'} بنحو {degrees_ar(n)}")
            chips.append(f"ليلة {'أبرد' if dmin < 0 else 'أدفأ'} {n}°")
        else:
            parts.append(f"the night {'colder' if dmin < 0 else 'milder'} by about {n}°")
            chips.append(f"{'colder' if dmin < 0 else 'milder'} night {n}°")
    drh = diff("rh_night")
    if drh is not None and abs(drh) >= 10 and max(cur["rh_night"], prev["rh_night"]) >= 70:
        if drh > 0 and cur["rh_night"] >= 80:
            chips.append("رطب ليلاً" if ar else "humid night")
        elif drh < 0:
            chips.append("رطوبة أقل ليلاً" if ar else "drier night")
    dw = diff("wind")
    if dw is not None and abs(dw) >= 7 and max(cur["wind"], prev["wind"]) >= 15:
        if ar:
            parts.append(f"وتكون الرياح {'أنشط' if dw > 0 else 'أهدأ'} من اليوم السابق")
            chips.append("رياح أنشط" if dw > 0 else "رياح أهدأ")
        else:
            parts.append(f"winds {'fresher' if dw > 0 else 'lighter'} than the day before")
            chips.append("fresher wind" if dw > 0 else "lighter wind")
    dc = diff("cloud")
    if dc is not None and abs(dc) >= 15:
        chips.append(("سحب أكثر" if dc > 0 else "سماء أصفى") if ar else ("more cloud" if dc > 0 else "clearer sky"))
    if cur.get("rain") and not prev.get("rain"):
        chips.append("فرصة أمطار" if ar else "chance of rain")
    if cur.get("fog") and not prev.get("fog"):
        chips.append("ضباب محتمل" if ar else "fog possible")
    if not parts:
        sentence = ("وتبقى درجات الحرارة قريبة من اليوم السابق." if ar else "Temperatures stay close to the day before.")
    else:
        if ar:
            first = parts[0] if parts[0].startswith("و") else "و" + parts[0]
            sentence = first + ("، " + "، ".join(parts[1:]) if parts[1:] else "") + "."
        else:
            sentence = (", ".join(parts) + ".").capitalize()
    if not chips:
        chips.append("مشابه لليوم السابق" if ar else "similar to the day before")
    return sentence, chips


HEAD_SKY_AR = ["صحو ومستقر", "صحو إلى غائم جزئياً", "غائم جزئياً", "غائم أحياناً"]
HEAD_SKY_EN = ["fair and settled", "fair to partly cloudy", "partly cloudy", "cloudy at times"]


def day_state(summary: Dict) -> Tuple[str, int]:
    """(kind, sky level) of one day for the five-day headline: the hazard that marks the day, else its sky."""
    if summary.get("storm"):
        return "storm", 3
    if summary.get("rain"):
        return "rain", 3
    if summary.get("dust"):
        return "dust", int(summary.get("base", 0))
    if summary.get("fog"):
        return "fog", int(summary.get("base", 0))
    return "sky", int(summary.get("base", 0))


def _state_words(kind: str, lvl: int, ar: bool) -> str:
    if kind == "storm":
        return "سحب رعدية وفرصة أمطار" if ar else "thundery cloud and a chance of rain"
    if kind == "rain":
        return "سحب وفرصة أمطار" if ar else "cloud and a chance of rain"
    if kind == "dust":
        return "رياح مثيرة للغبار" if ar else "winds raising dust"
    if kind == "fog":
        return "ضباب محتمل ليلاً وصباحاً" if ar else "fog possible at night and in the morning"
    return HEAD_SKY_AR[lvl] if ar else HEAD_SKY_EN[lvl]


def period_headline(days: Sequence[Tuple[str, Dict]], lang: str) -> str:
    """One line for the whole bulletin, e.g. «صحو ومستقر حتى الخميس، ثم سحب وفرصة أمطار يوم الجمعة».

    days: (weekday name, summary) in order; the first name may be «اليوم». Consecutive days in the same state are
    one span, so a quiet spell reads once instead of five times."""
    ar = lang == "ar"
    spans: List[List] = []
    for name, summ in days:
        key = day_state(summ)
        if spans and spans[-1][0] == key:
            spans[-1][2] = name
            spans[-1][3] += 1
        else:
            spans.append([key, name, name, 1])
    if not spans:
        return ""
    if len(spans) == 1:
        (kind, lvl), _, _, _ = spans[0]
        words = _state_words(kind, lvl, ar)
        line = f"{words} طوال أيام النشرة" if ar else f"{words.capitalize()} throughout the bulletin"
    else:
        parts = []
        for i, ((kind, lvl), first, last, n) in enumerate(spans[:3]):
            words = _state_words(kind, lvl, ar)
            today = first in ("اليوم", "Today")
            if n > 1:
                when = (f"حتى {last}" if today else f"من {first} إلى {last}") if ar else \
                       (f"until {last}" if today else f"from {first} to {last}")
            else:
                when = ("اليوم" if today else f"يوم {first}") if ar else ("today" if today else f"on {first}")
            parts.append(f"{'' if i == 0 else ('ثم ' if ar else 'then ')}{words} {when}")
        line = ("، ".join(parts)) if ar else ", ".join(parts)
        line = line[0].upper() + line[1:] if not ar else line
    # a clear trend in the daytime maxima over the period
    his = [s.get("tmax") for _, s in days if s.get("tmax") is not None]
    if len(his) >= 3 and abs(his[-1] - his[1 if len(his) > 3 else 0]) >= 3:
        down = his[-1] < his[1 if len(his) > 3 else 0]
        line += ("، مع انخفاض درجات الحرارة نحو نهاية الفترة" if down else "، مع ارتفاع درجات الحرارة نحو نهاية الفترة") if ar \
            else (", turning cooler towards the end" if down else ", turning warmer towards the end")
    return line


def as_text(title: str, day: Dict, lang: str) -> str:
    """Plain-text version of one day, for copying or download."""
    ar = lang == "ar"
    out = [title, ""]
    out.append(("الحالة العامة: " if ar else "General: ") + " ".join(p for p in (day["general"], day["humidity"], day["trend"]) if p))
    out.append(("الرياح: " if ar else "Wind: ") + day["wind"])
    for sea_name, line in day["sea"]:
        out.append(f"{'البحر في ' if ar else 'Sea, '}{sea_name}: {line}")
    out.append("")
    for row in day["table"]:
        extra = f" — {row['phenomena']}" if row["phenomena"] else ""
        out.append(
            f"{row['region']}: {row['sky']}{extra}. "
            + (f"العظمى {row['tmax']}°{'' if row['tmin'] is None else ' والصغرى ' + str(row['tmin']) + '°'}، الرطوبة {row['rh']}."
               if ar else f"Max {row['tmax']}°{'' if row['tmin'] is None else ', min ' + str(row['tmin']) + '°'}, humidity {row['rh']}.")
        )
    if day["warnings"]:
        out.append("")
        out.append("تنبيهات:" if ar else "Advisories:")
        out.extend(f"• {w}" for w in day["warnings"])
    return "\n".join(out)
