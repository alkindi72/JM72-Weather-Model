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


def sea_state(lo: float, hi: float, lang: str) -> str:
    a, b = sea_class(lo), sea_class(hi)
    idx = 1 if lang == "ar" else 2
    if a == b:
        return SEA_SCALE[a][idx]
    first, second = SEA_SCALE[a][idx], SEA_SCALE[b][idx]
    if lang == "ar":
        # "خفيف إلى متوسط الموج" rather than "خفيف الموج إلى متوسط الموج"
        first = first.replace(" الموج", "")
        return f"{first} إلى {second}"
    return f"{first} to {second}"


def feet_ar(n: int) -> str:
    if n <= 1:
        return "قدم"
    if n == 2:
        return "قدمين"
    if n <= 10:
        return f"{n} أقدام"
    return f"{n} قدماً"


def wave_range(lo_m: float, hi_m: float, lang: str) -> str:
    lo = max(1, round(lo_m * 3.28084))
    hi = max(lo + 1, round(hi_m * 3.28084))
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


def sky_level(storm: float, rain: float, kous: float) -> int:
    if storm >= 55 or rain >= 55:
        return 3
    if storm >= 35 or rain >= 35 or kous >= 50:
        return 2
    if storm >= 20 or rain >= 20 or kous >= 30:
        return 1
    return 0


def assess_region(rows: pd.DataFrame, night: pd.DataFrame) -> Dict:
    def peak(col):
        return float(rows[col].max()) if col in rows and not rows.empty else 0.0

    temps_night = night["Temperature"] if not night.empty else rows["Temperature"]
    return {
        "storm": peak("Storm Probability"),
        "rain": peak("Drizzle Prob"),
        "kous": peak("AlKous Prob"),
        "fog": float(night["Fog Probability"].max()) if not night.empty else peak("Fog Probability"),
        "dust": peak("Shamal Index"),
        "tmax": peak("Temperature"),
        "tmin": float(temps_night.min()),
        "rh_min": float(rows["Humidity"].min()),
        "rh_max": float(max(rows["Humidity"].max(), night["Humidity"].max() if not night.empty else 0)),
        "gust": peak("Gust"),
    }


def region_line(a: Dict, lang: str) -> Tuple[str, List[str]]:
    """Sky wording and phenomena list for one region."""
    lvl = sky_level(a["storm"], a["rain"], a["kous"])
    sky = SKY_LEVELS_AR[lvl] if lang == "ar" else SKY_LEVELS_EN[lvl]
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
    prev_tmax: Optional[float] = None,
) -> Dict:
    """Return the bulletin for one day as structured parts.

    day_rows / night_rows need a ``Region`` column and an integer ``Hour`` column.
    seas: {"gulf": (min_m, max_m) or None, "oman": (...)}
    """
    ar = lang == "ar"
    present = [k for k, _, _ in REGIONS if k in set(day_rows["Region"])]
    assess = {}
    for key in present:
        r = day_rows[day_rows["Region"] == key]
        n = night_rows[night_rows["Region"] == key] if not night_rows.empty else night_rows
        assess[key] = assess_region(r, n)

    # ---- general situation -------------------------------------------
    levels = {k: sky_level(v["storm"], v["rain"], v["kous"]) for k, v in assess.items()}
    base = min(levels.values()) if levels else 0
    general_parts: List[str] = []
    sky_words = SKY_LEVELS_AR if ar else SKY_LEVELS_EN
    if ar:
        general_parts.append(f"الطقس {sky_words[base]} بوجه عام")
    else:
        general_parts.append(f"Weather {sky_words[base]} in general")
    worse: Dict[int, List[str]] = {}
    for k, lv in levels.items():
        if lv > base:
            worse.setdefault(lv, []).append(k)
    for lv in sorted(worse, reverse=True):
        where = places(worse[lv], lang)
        general_parts.append(
            f"ويكون {SKY_ACC_AR[lv]} على {where}" if ar else f"becoming {sky_words[lv]} over {where}"
        )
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

    # humidity / fog sentence
    fog_regions = [k for k, v in assess.items() if v["fog"] > _line("fog") / 2]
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

    # temperature trend
    tmax_nat = max((v["tmax"] for v in assess.values()), default=0.0)
    trend = ""
    if prev_tmax is not None:
        diff = tmax_nat - prev_tmax
        if diff <= -2:
            trend = "وتنخفض درجات الحرارة انخفاضاً ملموساً." if ar else "Temperatures fall noticeably."
        elif diff <= -1:
            trend = "وتنخفض درجات الحرارة قليلاً." if ar else "Temperatures fall slightly."
        elif diff >= 2:
            trend = "وترتفع درجات الحرارة ارتفاعاً ملموساً." if ar else "Temperatures rise noticeably."
        elif diff >= 1:
            trend = "وترتفع درجات الحرارة قليلاً." if ar else "Temperatures rise slightly."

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
    if ar:
        wind = f"{direction} {force}، سرعتها {lo} – {hi} تصل إلى {gust} كم/س"
        if dust_regions:
            wind += f"، مثيرة للغبار والأتربة على {places(dust_regions, lang)}"
        wind += "."
    else:
        wind = f"{direction.capitalize()}, {force}, {lo}–{hi} km/h reaching {gust} km/h"
        if dust_regions:
            wind += f", raising dust over {places(dust_regions, lang)}"
        wind += "."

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
            "tmin": round(a["tmin"]),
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
        if rng and rng[1] >= 2.5:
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
        "tmax_national": tmax_nat,
    }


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
            + (f"العظمى {row['tmax']}° والصغرى {row['tmin']}°، الرطوبة {row['rh']}."
               if ar else f"Max {row['tmax']}°, min {row['tmin']}°, humidity {row['rh']}.")
        )
    if day["warnings"]:
        out.append("")
        out.append("تنبيهات:" if ar else "Advisories:")
        out.extend(f"• {w}" for w in day["warnings"])
    return "\n".join(out)
