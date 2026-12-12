"""Smart forecast analysis for the Forecast tab.

Turns the station/hour table into ranked weather events, a confidence level
from how far the three models disagree, a plain-language reason for each
event, day cards and calm windows. Pure functions, no Streamlit.

Expected columns: TS (timestamp), Station, Region, Latitude, Longitude,
Temperature, Humidity, Wind, Gust, Wind Dir, the hazard columns below,
their spread columns, CAPE and Moisture.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd

from bulletin import DIR_AR, DIR_EN, ORDER, places, wind_direction

WEEKDAYS_AR = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


@dataclass(frozen=True)
class Hazard:
    key: str
    col: str
    spread: Optional[str]
    ar: str
    en: str
    icon: str
    color: str
    threshold: float


HAZARDS: List[Hazard] = [
    Hazard("storm", "Storm Probability", "Storm Spread", "أمطار رعدية", "Thunderstorms", "⛈️", "#dc2626", 45),
    Hazard("rain", "Drizzle Prob", "Rain Spread", "أمطار", "Rain", "🌧️", "#2563eb", 40),
    Hazard("fog", "Fog Probability", "Fog Spread", "ضباب", "Fog", "🌫️", "#64748b", 45),
    Hazard("dust", "Shamal Index", "Dust Spread", "رياح مثيرة للغبار", "Blowing dust", "💨", "#d97706", 45),
    Hazard("kous", "AlKous Prob", None, "سحب الكوس", "Al-Kous clouds", "☁️", "#7c3aed", 45),
]
HAZARD_BY_KEY = {h.key: h for h in HAZARDS}


def hz_name(h: Hazard, lang: str) -> str:
    return h.ar if lang == "ar" else h.en


# --------------------------------------------------------------------------
# Time wording
# --------------------------------------------------------------------------
def part_of_day(hour: int, lang: str) -> str:
    if lang == "ar":
        return ("فجراً" if hour < 6 else "صباحاً" if hour < 12 else "بعد الظهر" if hour < 17
                else "مساءً" if hour < 21 else "ليلاً")
    return ("early morning" if hour < 6 else "morning" if hour < 12 else "afternoon" if hour < 17
            else "evening" if hour < 21 else "night")


def day_word(ts: pd.Timestamp, now: pd.Timestamp, lang: str) -> str:
    days = (ts.normalize() - now.normalize()).days
    if lang == "ar":
        return "اليوم" if days == 0 else "غداً" if days == 1 else f"يوم {WEEKDAYS_AR[ts.weekday()]}"
    return "today" if days == 0 else "tomorrow" if days == 1 else ts.strftime("%A")


def when(ts: pd.Timestamp, now: pd.Timestamp, lang: str) -> str:
    return f"{day_word(ts, now, lang)} {part_of_day(ts.hour, lang)}"


def span_text(start: pd.Timestamp, end: pd.Timestamp, now: pd.Timestamp, lang: str) -> str:
    if start == end:
        return when(start, now, lang)
    if start.normalize() == end.normalize():
        if lang == "ar":
            return f"{day_word(start, now, lang)} من {start:%H:00} إلى {end:%H:00}"
        return f"{day_word(start, now, lang)} {start:%H:00}–{end:%H:00}"
    return (f"من {when(start, now, lang)} حتى {when(end, now, lang)}" if lang == "ar"
            else f"from {when(start, now, lang)} to {when(end, now, lang)}")


# --------------------------------------------------------------------------
# Confidence
# --------------------------------------------------------------------------
def confidence(spread: Optional[float], lang: str) -> Tuple[int, str]:
    """0 = low, 1 = medium, 2 = high, from mean model spread (percentage points)."""
    if spread is None or pd.isna(spread):
        return 1, ("متوسطة" if lang == "ar" else "medium")
    if spread <= 15:
        return 2, ("عالية" if lang == "ar" else "high")
    if spread <= 35:
        return 1, ("متوسطة" if lang == "ar" else "medium")
    return 0, ("منخفضة" if lang == "ar" else "low")


CONF_COLOR = {0: "#dc2626", 1: "#d97706", 2: "#16a34a"}


# --------------------------------------------------------------------------
# Events
# --------------------------------------------------------------------------
@dataclass
class Event:
    hazard: Hazard
    start: pd.Timestamp
    end: pd.Timestamp
    peak: float
    peak_time: pd.Timestamp
    peak_station: str
    regions: List[str]
    extent: float  # share of stations affected
    hours: int
    spread: Optional[float]
    score: float
    drivers: Dict[str, float] = field(default_factory=dict)
    repeats: int = 1  # how many separate periods of the same hazard


def _runs(times: List[pd.Timestamp], gap_hours: int = 2) -> List[Tuple[pd.Timestamp, pd.Timestamp]]:
    """Group sorted timestamps into runs, merging gaps of up to gap_hours."""
    runs: List[Tuple[pd.Timestamp, pd.Timestamp]] = []
    for t in times:
        if runs and (t - runs[-1][1]) <= pd.Timedelta(hours=gap_hours + 1):
            runs[-1] = (runs[-1][0], t)
        else:
            runs.append((t, t))
    return runs


def find_events(df: pd.DataFrame) -> List[Event]:
    if df.empty:
        return []
    n_stations = max(1, df["Station"].nunique())
    events: List[Event] = []
    for h in HAZARDS:
        if h.col not in df:
            continue
        hot = df[df[h.col] >= h.threshold]
        if hot.empty:
            continue
        for start, end in _runs(sorted(hot["TS"].unique())):
            rows = hot[(hot["TS"] >= start) & (hot["TS"] <= end)]
            peak_row = rows.loc[rows[h.col].idxmax()]
            regions = sorted(set(rows["Region"]), key=ORDER.index)
            extent = rows["Station"].nunique() / n_stations
            hours = rows["TS"].nunique()
            spread = float(rows[h.spread].mean()) if h.spread and h.spread in rows else None
            peak = float(peak_row[h.col])
            score = peak * 0.55 + extent * 100 * 0.25 + min(hours, 12) / 12 * 100 * 0.20
            drivers = {
                "cape": float(rows["CAPE"].max()) if "CAPE" in rows else 0.0,
                "moisture": float(rows["Moisture"].mean()) if "Moisture" in rows else 0.0,
                "rh": float(rows["Humidity"].mean()),
                "wind": float(rows["Wind"].mean()),
                "gust": float(rows["Gust"].max()),
            }
            why_col = {"storm": "Why Storm", "rain": "Why Storm", "fog": "Why Fog", "dust": "Why Dust", "kous": "Why Kous"}.get(h.key)
            if why_col and why_col in rows:
                keys = [k for w in rows.loc[rows[h.col] >= h.threshold, why_col].dropna() for k in str(w).split(",") if k]
                drivers["why"] = [k for k, _ in __import__("collections").Counter(keys).most_common(3)]
            idx, steady = wind_direction(rows["Wind Dir"].tolist(), rows["Wind"].tolist())
            drivers["dir"] = float(idx) if idx is not None and steady > 0.3 else -1.0
            events.append(Event(h, pd.Timestamp(start), pd.Timestamp(end), peak, pd.Timestamp(peak_row["TS"]),
                                str(peak_row["Station"]), regions, extent, hours, spread, score, drivers))
    return sorted(events, key=lambda e: e.score, reverse=True)


def group_events(events: List[Event]) -> List[Event]:
    """One entry per hazard (its strongest period), counting how often it recurs."""
    best: Dict[str, Event] = {}
    count: Dict[str, int] = {}
    regions: Dict[str, set] = {}
    for e in events:
        k = e.hazard.key
        count[k] = count.get(k, 0) + 1
        regions.setdefault(k, set()).update(e.regions)
        if k not in best or e.score > best[k].score:
            best[k] = e
    out = []
    for k, e in best.items():
        e.repeats = count[k]
        out.append(e)
    return sorted(out, key=lambda e: e.score, reverse=True)


def periods_ar(n: int) -> str:
    return "فترتين" if n == 2 else (f"{n} فترات" if n <= 10 else f"{n} فترة")


def reason(e: Event, lang: str) -> str:
    """Plain-language 'why' from the physical drivers behind the event."""
    ar = lang == "ar"
    d = e.drivers
    dir_txt = ""
    if d.get("dir", -1) >= 0:
        dir_txt = (DIR_AR if ar else DIR_EN)[int(d["dir"])]
    k = e.hazard.key
    phys = ""
    if d.get("why"):
        try:
            import terrain_ai
            phys = terrain_ai.explain([w for w in d["why"] if not (k in ("storm", "rain") and w == "instability")], lang)
        except Exception:
            phys = ""
    if phys:
        lead = "العوامل: " if ar else "Drivers: "
        if k in ("storm", "rain"):
            return lead + phys + (f"؛ طاقة عدم الاستقرار حتى {d['cape']:.0f} جول/كغ." if ar else f"; instability up to {d['cape']:.0f} J/kg.")
        return lead + phys + ("." if ar else ".")
    if k == "storm":
        return (f"طاقة عدم استقرار (CAPE) تصل إلى {d['cape']:.0f} جول/كغ مع رطوبة في طبقات الجو المتوسطة نحو {d['moisture']:.0f}٪."
                if ar else f"Instability (CAPE) up to {d['cape']:.0f} J/kg with mid-level humidity near {d['moisture']:.0f}%.")
    if k == "rain":
        return (f"رطوبة عالية في طبقات الجو (نحو {d['moisture']:.0f}٪) تكفي لتكوّن سحب ممطرة."
                if ar else f"Deep moisture (around {d['moisture']:.0f}%) is enough for rain-bearing cloud.")
    if k == "fog":
        return (f"رطوبة نسبية مرتفعة قرب السطح (نحو {d['rh']:.0f}٪) مع رياح خفيفة ({d['wind']:.0f} كم/س) تساعد على تكاثف بخار الماء."
                if ar else f"Near-surface humidity around {d['rh']:.0f}% with light winds ({d['wind']:.0f} km/h) favours condensation.")
    if k == "dust":
        return (f"رياح {dir_txt + ' ' if dir_txt else ''}تصل هباتها إلى {d['gust']:.0f} كم/س فوق مناطق رملية مكشوفة."
                if ar else f"{(dir_txt + ' ') if dir_txt else ''}winds gusting to {d['gust']:.0f} km/h over open sandy ground.".capitalize())
    if k == "kous":
        return (f"رياح {dir_txt + ' ' if dir_txt else ''}رطبة قادمة من بحر عُمان (رطوبة نحو {d['rh']:.0f}٪) تدفع السحب المنخفضة نحو الجبال."
                if ar else f"Humid {dir_txt + ' ' if dir_txt else ''}flow from the Sea of Oman (humidity near {d['rh']:.0f}%) pushes low cloud onto the mountains.")
    return ""


def event_sentence(e: Event, now: pd.Timestamp, lang: str) -> str:
    ar = lang == "ar"
    where = places(e.regions, lang)
    span = span_text(e.start, e.end, now, lang)
    if ar:
        text = (f"{e.hazard.ar} على {where} {span}، والذروة {when(e.peak_time, now, lang)} "
                f"بنسبة {e.peak:.0f}٪ في {e.peak_station}")
        if e.repeats > 1:
            text += f"، وتتكرر في {periods_ar(e.repeats)} خلال الأيام الخمسة"
        return text + "."
    text = (f"{e.hazard.en} over {where} {span}, peaking {when(e.peak_time, now, lang)} "
            f"at {e.peak:.0f}% ({e.peak_station})")
    if e.repeats > 1:
        text += f"; recurs in {e.repeats} periods over the five days"
    return text + "."


# --------------------------------------------------------------------------
# Day cards, temperatures, calm windows
# --------------------------------------------------------------------------
def day_cards(df: pd.DataFrame, events: List[Event]) -> List[Dict]:
    cards = []
    for day, rows in df.groupby(df["TS"].dt.normalize()):
        top: Optional[Tuple[Hazard, float, Optional[float]]] = None
        for h in HAZARDS:
            if h.col not in rows:
                continue
            peak = float(rows[h.col].max())
            if peak >= h.threshold and (top is None or peak > top[1]):
                spread = float(rows.loc[rows[h.col] >= h.threshold, h.spread].mean()) if h.spread and h.spread in rows else None
                top = (h, peak, spread)
        idx, steady = wind_direction(rows["Wind Dir"].tolist(), rows["Wind"].tolist())
        cards.append({
            "day": pd.Timestamp(day),
            "tmax": float(rows["Temperature"].max()),
            "tmin": float(rows["Temperature"].min()),
            "gust": float(rows["Gust"].max()),
            "rh": float(rows["Humidity"].max()),
            "dir": idx if steady > 0.3 else None,
            "top": top,
            "hours": rows["TS"].nunique(),
        })
    return cards


def temperature_facts(df: pd.DataFrame, now: pd.Timestamp, lang: str) -> List[str]:
    ar = lang == "ar"
    out = []
    hot = df.loc[df["Temperature"].idxmax()]
    cold = df.loc[df["Temperature"].idxmin()]
    out.append(
        f"أعلى حرارة متوقعة {hot['Temperature']:.0f}° في {hot['Station']} {when(hot['TS'], now, lang)}، "
        f"وأدناها {cold['Temperature']:.0f}° في {cold['Station']} {when(cold['TS'], now, lang)}."
        if ar else
        f"Highest temperature {hot['Temperature']:.0f}° at {hot['Station']} {when(hot['TS'], now, lang)}; "
        f"lowest {cold['Temperature']:.0f}° at {cold['Station']} {when(cold['TS'], now, lang)}."
    )
    daily = df.groupby(df["TS"].dt.normalize())["Temperature"].max()
    full = daily.iloc[1:] if len(daily) > 2 else daily  # first day is often partial
    if len(full) >= 2:
        change = full.diff().dropna()
        big = change.abs().idxmax()
        delta = float(change[big])
        if abs(delta) >= 2:
            out.append(
                f"أكبر تغيّر في العظمى {'انخفاض' if delta < 0 else 'ارتفاع'} بنحو {abs(delta):.0f}° {day_word(pd.Timestamp(big), now, lang)}."
                if ar else
                f"Largest change in daily maximum: {'a drop' if delta < 0 else 'a rise'} of about {abs(delta):.0f}° {day_word(pd.Timestamp(big), now, lang)}."
            )
    return out


def calm_windows(df: pd.DataFrame, min_hours: int = 6) -> List[Tuple[pd.Timestamp, pd.Timestamp]]:
    """Daytime periods (06–18) when every hazard stays low and gusts stay under 30 km/h."""
    cols = [h.col for h in HAZARDS if h.col in df]
    nat = df.groupby("TS").agg({**{c: "max" for c in cols}, "Gust": "max"})
    ok = nat[(nat[cols].max(axis=1) < 25) & (nat["Gust"] < 30)]
    ok = ok[(ok.index.hour >= 6) & (ok.index.hour <= 18)]
    windows = [(s, e) for s, e in _runs(sorted(ok.index), gap_hours=0)
               if (e - s) >= pd.Timedelta(hours=min_hours - 1)]
    return sorted(windows, key=lambda w: w[1] - w[0], reverse=True)


# --------------------------------------------------------------------------
# Brief
# --------------------------------------------------------------------------
def brief(df: pd.DataFrame, now: pd.Timestamp, lang: str) -> Dict:
    ar = lang == "ar"
    events = group_events(find_events(df))
    if events:
        top = events[0]
        conf_lv, conf_lbl = confidence(top.spread, lang)
        headline = (
            f"أبرز ما في الأيام الخمسة: {event_sentence(top, now, lang)}"
            if ar else f"Main feature of the next five days: {event_sentence(top, now, lang)}"
        )
    else:
        conf_lv, conf_lbl = 2, ("عالية" if ar else "high")
        headline = ("لا تُظهر النماذج ظواهر جوية مؤثرة خلال الأيام الخمسة القادمة، والطقس مستقر بوجه عام."
                    if ar else "Models show no significant weather over the next five days; generally settled.")
    bullets = [event_sentence(e, now, lang) for e in events[1:4]]
    bullets += temperature_facts(df, now, lang)
    windows = calm_windows(df)
    if windows:
        s, e = windows[0]
        bullets.append(
            f"أفضل فترة للأنشطة الخارجية والبحرية: {span_text(s, e, now, lang)}، بلا ظواهر مؤثرة ورياح هادئة."
            if ar else f"Best window for outdoor and marine activity: {span_text(s, e, now, lang)} — no hazards, light winds."
        )
    return {"headline": headline, "bullets": bullets, "events": events,
            "conf_level": conf_lv, "conf_label": conf_lbl}


def region_time_matrix(df: pd.DataFrame, col: str, step_hours: int = 3) -> pd.DataFrame:
    """Max of ``col`` per region (rows) and time bucket (columns)."""
    if df.empty or col not in df:
        return pd.DataFrame()
    bucket = df["TS"].dt.floor(f"{step_hours}h")
    m = df.assign(bucket=bucket).pivot_table(index="Region", columns="bucket", values=col, aggfunc="max")
    return m.reindex([k for k in ORDER if k in m.index])


def station_brief(rows: pd.DataFrame, station: str, now: pd.Timestamp, lang: str) -> str:
    """Two-sentence outlook for one station."""
    ar = lang == "ar"
    tmax, tmin = rows["Temperature"].max(), rows["Temperature"].min()
    parts = [
        f"تتراوح الحرارة في {station} بين {tmin:.0f}° و{tmax:.0f}° خلال الأيام الخمسة، وتصل الهبات إلى {rows['Gust'].max():.0f} كم/س."
        if ar else
        f"{station} ranges from {tmin:.0f}° to {tmax:.0f}° over five days, with gusts up to {rows['Gust'].max():.0f} km/h."
    ]
    found = []
    for h in HAZARDS:
        if h.col not in rows:
            continue
        hot = rows[rows[h.col] >= h.threshold]
        if hot.empty:
            continue
        pk = hot.loc[hot[h.col].idxmax()]
        found.append(f"{hz_name(h, lang)} {when(pk['TS'], now, lang)} ({pk[h.col]:.0f}٪)" if ar
                     else f"{hz_name(h, lang).lower()} {when(pk['TS'], now, lang)} ({pk[h.col]:.0f}%)")
    if found:
        parts.append(("أبرز الظواهر: " if ar else "Watch for: ") + ("، ".join(found) if ar else ", ".join(found)) + ".")
    else:
        parts.append("لا ظواهر مؤثرة متوقعة." if ar else "No significant weather expected.")
    return " ".join(parts)
