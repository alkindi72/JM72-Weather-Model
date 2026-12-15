"""
71wm warnings in a professional format.

Each warning carries what a forecast office states: the hazard and its level, the affected areas,
the validity period (start and end), the measurable characteristics (wave height, visibility, rain
intensity, wind direction, speed and gusts) and safety advice. The same structure feeds the site
card and the plain-text push message.
"""

from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Set

import pandas as pd

DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
DAYS_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DIR_AR = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"]
DIR_EN = ["northerly", "north-easterly", "easterly", "south-easterly", "southerly", "south-westerly", "westerly", "north-westerly"]

# A warning is issued only when its observation-calibrated chance of happening is ABOVE this value (percent).
# At or below it the warning is not issued, and one already issued is withdrawn. Change it here, or set the
# environment variable WARN_MIN_CHANCE on the server, to move the line for every warning type at once.
WARN_MIN_CHANCE = float(os.getenv("WARN_MIN_CHANCE", "40"))

LEVEL = {1: ("🟡", "أصفر", "Yellow", "#ca8a04"), 2: ("🟠", "برتقالي", "Orange", "#ea580c"), 3: ("🔴", "أحمر", "Red", "#dc2626")}

# hazard: column, threshold, lead hours (the window must start within it), titles, icon
HAZARDS = {
    "fog": ("Fog Probability", 60, 3, "تحذير ضباب", "Fog warning", "🌫️"),
    "storm": ("Storm Probability", 78, 3, "تحذير عواصف رعدية", "Thunderstorm warning", "⛈️"),
    "rain": ("Drizzle Prob", 65, 6, "تحذير أمطار", "Rain warning", "🌧️"),
    "dust": ("Shamal Index", 48, 6, "تحذير غبار", "Dust warning", "🌪️"),
    "wind": ("Wind", 45, 6, "تحذير رياح نشطة", "Strong wind warning", "💨"),
}
# observation-calibrated chance (0-100) of each hazard, from calibration.json through terrain_ai.forecast_point
REAL_COL = {"fog": "Fog Real", "storm": "Storm Real", "rain": "Rain Real", "dust": "Dust Real"}
# fog forms more readily in the interior and over coastal sabkhas
FOG_SECTOR_THRESHOLD = {"الظفرة": 58, "المنطقة الوسطى": 52, "العين": 52, "دبي": 65, "الشارقة وعجمان وأم القيوين": 65}

SEA_POINTS = {
    "gulf_ad": ("الخليج العربي قرب سواحل أبوظبي", "Arabian Gulf off Abu Dhabi", 24.50, 54.35),
    "gulf_off": ("عرض الخليج العربي", "Arabian Gulf offshore", 25.20, 53.40),
    "oman_fuj": ("بحر عُمان قرب سواحل الفجيرة", "Sea of Oman off Fujairah", 25.15, 56.45),
    "oman_off": ("عرض بحر عُمان", "Sea of Oman offshore", 25.00, 57.20),
}
SEA_MIN_M = 1.2          # 4 ft: moderate to rough
# marine warnings are published up to 12 hours ahead (land hazards keep their own lead in HAZARDS): fishermen
# and boat owners decide on the evening before, and sea state changes more slowly than the land hazards
SEA_LEAD_H = 12
ADVICE = {
    "fog": ("خفّف السرعة، واستخدم الأنوار المنخفضة، واترك مسافة أمان كافية، وتجنّب التجاوز.",
            "Slow down, use dipped headlights, keep a safe distance and do not overtake."),
    "storm": ("ابتعد عن الأودية ومجاري السيول والمناطق المنخفضة، وتجنّب الأماكن المكشوفة وقت البرق.",
              "Keep away from wadis, flood channels and low ground, and avoid open areas during lightning."),
    "rain": ("قد تكون الطرق زلقة؛ خفّف السرعة وتجنّب تجمعات المياه.", "Roads may be slippery; slow down and avoid standing water."),
    "dust": ("أغلق النوافذ، واستخدم الكمامة عند الخروج، ويُنصح أصحاب الأمراض التنفسية بالبقاء في الداخل.",
             "Close windows, wear a mask outdoors; people with respiratory conditions should stay inside."),
    "wind": ("ثبّت الأشياء القابلة للتطاير، وتوخَّ الحذر عند القيادة خاصة للمركبات المرتفعة.",
             "Secure loose objects and drive carefully, especially high-sided vehicles."),
    "sea": ("يُنصح بعدم الإبحار للقوارب الصغيرة وتجنّب الأنشطة البحرية والسباحة.",
            "Small craft should not sail; avoid marine activities and swimming."),
}


def _cardinal(deg: float, lang: str) -> str:
    i = int(((deg % 360) + 22.5) // 45) % 8
    return DIR_AR[i] if lang == "ar" else DIR_EN[i]


def _circ_mean(degs) -> float:
    s = sum(math.sin(math.radians(d)) for d in degs)
    c = sum(math.cos(math.radians(d)) for d in degs)
    return (math.degrees(math.atan2(s, c)) + 360) % 360


def when(ts: pd.Timestamp, lang: str) -> str:
    if lang == "ar":
        return f"{DAYS_AR[ts.weekday()]} {ts.day} {MONTHS_AR[ts.month - 1]} الساعة {ts:%H:%M}"
    return f"{DAYS_EN[ts.weekday()]} {ts.day} {ts:%b} at {ts:%H:%M}"


def period_text(start: pd.Timestamp, end: pd.Timestamp, now: pd.Timestamp, lang: str) -> str:
    if start <= now:
        return (f"سارٍ الآن حتى {when(end, lang)}" if lang == "ar" else f"In force now until {when(end, lang)}")
    return (f"من {when(start, lang)} حتى {when(end, lang)}" if lang == "ar" else f"From {when(start, lang)} until {when(end, lang)}")


def _window(series: pd.Series, thr: float, now: pd.Timestamp, lead_h: int):
    """First run of consecutive hours at/above thr starting within lead_h; returns (start, last_hour) or None."""
    hot = series[series >= thr].sort_index()
    if hot.empty:
        return None
    start = hot.index[0]
    if start > now + pd.Timedelta(hours=lead_h):
        return None
    last = start
    for t in hot.index[1:]:
        if t - last <= pd.Timedelta(hours=1):
            last = t
        else:
            break
    return start, last


def chance_of(kind: str, w: pd.DataFrame, peak: float) -> Optional[float]:
    """Chance (%) that the hazard happens in this window.

    The observation-calibrated value when calibration.json is in use for the hazard. When it is not (no
    calibration yet, or dust inputs that differ from the training), the risk index itself, the same
    fallback calibrate.apply uses. None for hazards that have no probability at all (wind, sea)."""
    col = REAL_COL.get(kind)
    if col is None:
        return None
    if col in w and w[col].notna().any():
        return float(w[col].max())
    return float(peak)


def _wind_text(w: pd.DataFrame, lang: str) -> Optional[str]:
    if w.empty or "Wind" not in w:
        return None
    lo, hi = float(w["Wind"].quantile(0.25)), float(w["Wind"].max())
    lo = min(lo, hi)
    gust = float(w["Gust"].max()) if "Gust" in w else hi
    d = _cardinal(_circ_mean(w["Wind Dir"].dropna().tolist() or [0]), lang) if "Wind Dir" in w else ""
    lo5, hi5 = int(round(lo / 5) * 5), int(max(round(hi / 5) * 5, round(lo / 5) * 5 + 5))
    if lang == "ar":
        return f"الرياح: {d} بسرعة {lo5}–{hi5} كم/س" + (f"، تصل على شكل هبات إلى {int(round(gust))} كم/س" if gust >= hi + 8 else "")
    return f"Wind: {d} {lo5}–{hi5} km/h" + (f", gusting to {int(round(gust))} km/h" if gust >= hi + 8 else "")


def _rain_rate_words(mm_h: float, lang: str) -> str:
    """AMS: light < 2.5 mm/h, moderate 2.5–7.6, heavy > 7.6."""
    if mm_h > 7.6:
        return "غزيرة" if lang == "ar" else "heavy"
    if mm_h >= 2.5:
        return "متوسطة" if lang == "ar" else "moderate"
    return "خفيفة" if lang == "ar" else "light"


def land_warnings(df: pd.DataFrame, sector_map: Dict[str, List[str]], sector_en: Dict[str, str], now: pd.Timestamp,
                  lang: str, observed_storm: bool = False, fog_now_sectors: Optional[Set[str]] = None,
                  vis_from_dust=None, min_chance: Optional[float] = None,
                  withdrawn: Optional[List[Dict]] = None) -> List[Dict]:
    """df needs TS (hourly timestamps), Station, Sector and the hazard columns.

    A sector is warned only when the hazard's chance there is above min_chance (WARN_MIN_CHANCE by default);
    fog already observed in the sector counts as certain. Sectors left out for a low chance are appended to
    `withdrawn` (one entry per hazard), so the register can cancel a warning that was issued earlier."""
    min_chance = WARN_MIN_CHANCE if min_chance is None else float(min_chance)
    out = []
    if df is None or df.empty or "TS" not in df:
        return out
    base = df[df["Agreement"] >= 2] if "Agreement" in df else df
    base = base[base["TS"] >= now.floor("h")]
    for kind, (col, thr, lead, t_ar, t_en, icon) in HAZARDS.items():
        if col not in base:
            continue
        areas, keys, starts, ends, peaks, rows, chances = [], [], [], [], [], [], []
        low_keys, low_starts, low_ends, low_chances = [], [], [], []
        now_flag = False
        for sector in sector_map:
            part = base[base["Sector"] == sector]
            if part.empty:
                continue
            s_thr = FOG_SECTOR_THRESHOLD.get(sector, thr) if kind == "fog" else thr
            series = part.groupby("TS")[col].max()
            win = _window(series, s_thr, now, lead)
            if not win:
                continue
            start, last = win
            if kind == "storm" and start.hour < 11 and not observed_storm:
                continue                      # convection rarely starts before late morning
            w = part[(part["TS"] >= start) & (part["TS"] <= last)]
            s_peak = float(series.loc[start:last].max())
            seen = bool(kind == "fog" and fog_now_sectors and sector in fog_now_sectors and start <= now)
            ch = chance_of(kind, w, s_peak)
            if ch is not None and ch <= min_chance and not seen:
                low_keys.append(sector)
                low_starts.append(start)
                low_ends.append(last + pd.Timedelta(hours=1))
                low_chances.append(ch)
                continue                      # chance too low: no warning for this sector
            areas.append(sector if lang == "ar" else sector_en.get(sector, sector))
            keys.append(sector)
            starts.append(start)
            ends.append(last + pd.Timedelta(hours=1))
            peaks.append(s_peak)
            rows.append(w)
            chances.append(100.0 if seen else ch)
            if seen:
                now_flag = True
        if low_keys and withdrawn is not None:
            withdrawn.append({"kind": kind, "keys": low_keys, "start": min(low_starts), "end": max(low_ends),
                              "chance": int(round(max(low_chances))), "min_chance": min_chance})
        if not areas:
            continue
        w = pd.concat(rows)
        peak = max(peaks)
        details: List[str] = []
        ar = lang == "ar"
        if kind == "fog":
            level = 3 if peak >= 80 else (2 if peak >= 65 else 1)
            vis = {3: ("أقل من 200 م (ضباب كثيف)", "below 200 m (dense fog)"), 2: ("200 إلى 500 م", "200 to 500 m"),
                   1: ("500 م إلى 1 كم", "500 m to 1 km")}[level]
            details.append(("مدى الرؤية الأفقية: قد ينخفض إلى " + vis[0]) if ar else ("Horizontal visibility: may fall to " + vis[1]))
            details.append("الرياح: خفيفة متغيرة الاتجاه" if ar else "Wind: light and variable")
        elif kind == "storm":
            level = 3 if peak >= 90 else (2 if peak >= 84 else 1)
            mm = float(w["Rain mm"].max()) if "Rain mm" in w and w["Rain mm"].notna().any() else None
            words = _rain_rate_words(mm, lang) if mm is not None else ("متفاوتة الشدة" if ar else "variable")
            details.append((f"الأمطار: {words}" + (f" (حتى {mm:.0f} مم/ساعة)" if mm and mm >= 1 else "") + "، مصحوبة بالبرق والرعد") if ar
                           else (f"Rain: {words}" + (f" (up to {mm:.0f} mm/h)" if mm and mm >= 1 else "") + ", with thunder and lightning"))
            if "CAPE" in w and float(w["CAPE"].max()) >= 2000 and peak >= 85:
                details.append("احتمال تساقط حبات البَرَد" if ar else "Hail possible")
            details.append("مدى الرؤية الأفقية: قد ينخفض إلى 2–3 كم أثناء الهطول" if ar else "Visibility: may drop to 2–3 km in showers")
        elif kind == "rain":
            mm = float(w["Rain mm"].max()) if "Rain mm" in w and w["Rain mm"].notna().any() else None
            if mm is not None:
                level = 2 if mm > 7.6 else 1
                details.append((f"الشدة: {_rain_rate_words(mm, lang)}" + (f" (حتى {mm:.1f} مم/ساعة)" if mm >= 0.5 else "")) if ar
                               else (f"Intensity: {_rain_rate_words(mm, lang)}" + (f" (up to {mm:.1f} mm/h)" if mm >= 0.5 else "")))
            else:
                level = 2 if peak >= 80 else 1
                details.append(("الشدة: " + ("متوسطة إلى غزيرة أحياناً" if peak >= 80 else "خفيفة إلى متوسطة")) if ar
                               else ("Intensity: " + ("moderate, heavy at times" if peak >= 80 else "light to moderate")))
        elif kind == "dust":
            conc = float(w["CAMS Dust"].max()) if "CAMS Dust" in w and w["CAMS Dust"].notna().any() else None
            vkm = vis_from_dust(conc) if (vis_from_dust and conc) else None
            if vkm is None:
                vkm = 0.8 if peak >= 75 else (2.0 if peak >= 60 else 4.0)
            level = 3 if vkm < 1 else (2 if vkm < 3 else 1)
            vtxt = (f"أقل من 1 كم" if vkm < 1 else f"نحو {vkm:.0f} كم") if ar else ("below 1 km" if vkm < 1 else f"about {vkm:.0f} km")
            details.append(("مدى الرؤية الأفقية: قد ينخفض إلى " + vtxt) if ar else ("Horizontal visibility: may fall to " + vtxt))
            if conc:
                details.append((f"تركيز الغبار قرب السطح حتى {conc:.0f} ميكروغرام/م³") if ar else (f"Surface dust up to {conc:.0f} µg/m³"))
        else:
            level = 3 if peak >= 60 else (2 if peak >= 50 else 1)
            if "Shamal Index" in w and float(w["Shamal Index"].max()) >= 30:
                details.append("قد تثير الغبار والأتربة وتخفض مدى الرؤية" if ar else "May raise dust and reduce visibility")
        wt = _wind_text(w, lang)
        if wt and kind != "fog":
            details.insert(0 if kind == "wind" else len(details), wt)
        real_col = REAL_COL.get(kind)
        if real_col and real_col in w and w[real_col].notna().any():
            pr = int(round(float(w[real_col].max())))
            details.append((f"الاحتمال الفعلي المعاير بسجل الرصد لحدوثها خلال 6 ساعات: نحو {pr}٪") if ar
                           else (f"Observation-calibrated chance of occurrence within 6 h: about {pr}%"))
        start, end = min(starts), max(ends)
        out.append({"kind": kind, "icon": icon, "title": t_ar if ar else t_en, "level": level, "areas": areas, "keys": keys,
                    "start": start, "end": end, "now": start <= now or now_flag, "observed": now_flag,
                    "period": period_text(start, end, now, lang), "details": details,
                    "chance": (int(round(max(c for c in chances if c is not None)))
                               if any(c is not None for c in chances) else None),
                    "advice": ADVICE[kind][0 if ar else 1]})
    return out


def sea_warnings(points: Dict[str, Dict], now: pd.Timestamp, lang: str, lead_h: int = SEA_LEAD_H) -> List[Dict]:
    """points: key -> {"time": [...], "wave": [...], "wave_dir": [...], "period": [...], "wind": [...], "gust": [...], "wind_dir": [...]}"""
    ar = lang == "ar"
    out = []
    for key, d in points.items():
        name_ar, name_en = SEA_POINTS[key][:2]
        t = pd.to_datetime(pd.Series(d.get("time") or []))
        if t.empty:
            continue
        wave = pd.Series(d.get("wave") or [None] * len(t), index=t, dtype=float)
        win = _window(wave[wave.index >= now.floor("h")], SEA_MIN_M, now, lead_h)
        if not win:
            continue
        start, last = win
        seg = wave.loc[start:last]
        lo, hi = float(seg.min()), float(seg.max())
        level = 3 if hi >= 2.7 else (2 if hi >= 1.8 else 1)
        state = {3: ("بحر مضطرب جداً", "very rough sea"), 2: ("بحر مضطرب", "rough sea"), 1: ("بحر متوسط الموج إلى مضطرب أحياناً", "moderate to rough sea")}[level]
        ft_lo, ft_hi = int(round(lo * 3.28084)), int(round(hi * 3.28084))
        ft_lo = min(ft_lo, ft_hi - 1) if ft_hi > ft_lo else ft_lo
        details = [(f"ارتفاع الموج: {ft_lo}–{ft_hi} قدم ({lo:.1f}–{hi:.1f} م)" if ft_hi > ft_lo else f"ارتفاع الموج: نحو {ft_hi} قدم ({hi:.1f} م)") if ar
                   else (f"Wave height: {ft_lo}–{ft_hi} ft ({lo:.1f}–{hi:.1f} m)" if ft_hi > ft_lo else f"Wave height: about {ft_hi} ft ({hi:.1f} m)")]
        per = pd.Series(d.get("period") or [None] * len(t), index=t, dtype=float).loc[start:last].dropna()
        per = per[per >= 1]
        if not per.empty:
            details.append((f"فترة الموج: {per.max():.0f} ثوانٍ") if ar else (f"Wave period: {per.max():.0f} s"))
        wind = pd.Series(d.get("wind") or [None] * len(t), index=t, dtype=float).loc[start:last].dropna()
        if not wind.empty:
            gust = pd.Series(d.get("gust") or [None] * len(t), index=t, dtype=float).loc[start:last].dropna()
            wdir = pd.Series(d.get("wind_dir") or [None] * len(t), index=t, dtype=float).loc[start:last].dropna()
            w = pd.DataFrame({"Wind": wind, "Gust": gust.reindex(wind.index) if not gust.empty else wind,
                              "Wind Dir": wdir.reindex(wind.index) if not wdir.empty else 0})
            wt = _wind_text(w, lang)
            if wt:
                details.append(wt)
        end = last + pd.Timedelta(hours=1)
        out.append({"kind": "sea", "icon": "🌊", "title": ("تحذير اضطراب بحر — " + state[0]) if ar else ("Marine warning — " + state[1]),
                    "level": level, "areas": [name_ar if ar else name_en], "keys": [key], "start": start, "end": end, "now": start <= now,
                    "observed": False, "period": period_text(start, end, now, lang), "details": details,
                    "advice": ADVICE["sea"][0 if ar else 1]})
    # one marine warning per sea, listing both points of the same sea
    merged: Dict[str, Dict] = {}
    for w in out:
        sea = "gulf" if ("الخليج العربي" in w["areas"][0] or "Gulf" in w["areas"][0]) else "oman"
        if sea not in merged:
            merged[sea] = w
            continue
        m = merged[sea]
        if w["level"] > m["level"]:
            w["areas"] = m["areas"] + w["areas"]
            w["keys"] = m["keys"] + w["keys"]
            w["start"], w["end"] = min(w["start"], m["start"]), max(w["end"], m["end"])
            w["period"] = period_text(w["start"], w["end"], now, lang)
            merged[sea] = w
        else:
            m["areas"] = m["areas"] + w["areas"]
            m["keys"] = m["keys"] + w["keys"]
            m["start"], m["end"] = min(w["start"], m["start"]), max(w["end"], m["end"])
            m["period"] = period_text(m["start"], m["end"], now, lang)
    return list(merged.values())


def titled(w: Dict) -> str:
    """'تحذير ضباب (3)': the monthly serial of this warning type, when assigned."""
    if not w.get("serial"):
        return w["title"]
    head, sep_, tail = w["title"].partition(" — ")
    return f"{head} ({w['serial']}){sep_}{tail}"


def to_text(w: Dict, lang: str) -> str:
    ar = lang == "ar"
    lv = LEVEL[w["level"]]
    sep = "، " if ar else ", "
    lines = [f"{lv[0]} {titled(w)} — {lv[1] if ar else lv[2]}",
             ("المناطق: " if ar else "Areas: ") + sep.join(w["areas"]),
             ("الفترة: " if ar else "Period: ") + w["period"]]
    lines += [f"• {d}" for d in w["details"]]
    lines.append(("الإرشادات: " if ar else "Advice: ") + w["advice"])
    return "\n".join(lines)


def card_html(w: Dict, lang: str) -> str:
    ar = lang == "ar"
    lv = LEVEL[w["level"]]
    sep = "، " if ar else ", "
    now_tag = ((" <span class='wn-now'>" + ("رُصد الآن" if ar else "observed now") + "</span>") if w.get("observed")
               else ((" <span class='wn-now'>" + ("سارٍ الآن" if ar else "in force") + "</span>") if w.get("now") else ""))
    items = "".join(f"<li>{d}</li>" for d in w["details"])
    return (f"<div class='wn-card' style='--lv:{lv[3]}'>"
            f"<div class='wn-hd'><span class='wn-ic'>{w['icon']}</span><b>{titled(w)}</b>"
            f"<span class='wn-lv'>{lv[0]} {lv[1] if ar else lv[2]}</span>{now_tag}</div>"
            f"<div class='wn-row'><span>{'المناطق' if ar else 'Areas'}</span>{sep.join(w['areas'])}</div>"
            f"<div class='wn-row'><span>{'الفترة' if ar else 'Period'}</span>{w['period']}</div>"
            f"<ul class='wn-dt'>{items}</ul>"
            f"<div class='wn-adv'>💡 {w['advice']}</div></div>")
