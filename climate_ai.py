"""Ocean and climate observatory: ENSO (RONI/ONI), Indian Ocean Dipole,
regional sea temperatures, tropical cyclones and their link to UAE rainfall.

Pure functions (no Streamlit). Parsers accept the raw text of the public
NOAA / ERDDAP / GDACS files so they can be tested offline.
"""

from __future__ import annotations

import io
import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

SEASONS = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]
SEASON_AR = {
    "DJF": "ديسمبر–فبراير", "JFM": "يناير–مارس", "FMA": "فبراير–أبريل", "MAM": "مارس–مايو",
    "AMJ": "أبريل–يونيو", "MJJ": "مايو–يوليو", "JJA": "يونيو–أغسطس", "JAS": "يوليو–سبتمبر",
    "ASO": "أغسطس–أكتوبر", "SON": "سبتمبر–نوفمبر", "OND": "أكتوبر–ديسمبر", "NDJ": "نوفمبر–يناير",
}


# --------------------------------------------------------------------------
# Parsers
# --------------------------------------------------------------------------
def parse_seasonal_index(text: str) -> pd.DataFrame:
    """CPC RONI.ascii.txt ('SEAS YR ANOM') or oni.ascii.txt ('SEAS YR TOTAL ANOM')."""
    rows = []
    tokens = text.split()
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t in SEASONS and i + 2 < len(tokens) and re.fullmatch(r"\d{4}", tokens[i + 1]):
            # take the last number before the next season token as the anomaly
            j = i + 2
            nums = []
            while j < len(tokens) and tokens[j] not in SEASONS and re.fullmatch(r"-?\d+(\.\d+)?", tokens[j]):
                nums.append(float(tokens[j]))
                j += 1
            if nums and abs(nums[-1]) < 9:
                rows.append({"season": t, "year": int(tokens[i + 1]), "anom": nums[-1]})
            i = j
        else:
            i += 1
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["idx"] = df["season"].map(SEASONS.index)
    # centre month of the 3-month season: DJF -> Jan
    df["date"] = pd.to_datetime(dict(year=df["year"], month=df["idx"] + 1, day=15))
    return df.sort_values("date").reset_index(drop=True)


def parse_weekly(text: str) -> pd.DataFrame:
    """CPC wksst9120.for: week, then SST/SSTA for Niño1+2, 3, 3.4, 4."""
    rows = []
    for line in text.splitlines():
        m = re.match(r"\s*(\d{2}[A-Z]{3}\d{4})\s+(.*)", line)
        if not m:
            continue
        nums = [float(x) for x in re.findall(r"-?\d+\.\d", m.group(2))]
        if len(nums) < 8:
            continue
        rows.append({"date": pd.to_datetime(m.group(1), format="%d%b%Y"),
                     "n12": nums[1], "n3": nums[3], "n34": nums[5], "n4": nums[7], "n34_sst": nums[4]})
    return pd.DataFrame(rows)


def parse_psl_monthly(text: str, missing: float = -9999.0) -> pd.DataFrame:
    """NOAA PSL monthly table: 'year v1 ... v12' rows (e.g. dmi.had.long.data)."""
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 13 or not re.fullmatch(r"\d{4}", parts[0]):
            continue
        year = int(parts[0])
        for m, v in enumerate(parts[1:], start=1):
            try:
                val = float(v)
            except ValueError:
                continue
            if val <= missing + 1 or abs(val) > 50:
                continue
            rows.append({"date": pd.Timestamp(year, m, 15), "value": val})
    return pd.DataFrame(rows)


def parse_erddap_csv(text: str) -> pd.DataFrame:
    """ERDDAP griddap .csv: header row, units row, data rows."""
    lines = text.strip().splitlines()
    if len(lines) < 3:
        return pd.DataFrame()
    body = "\n".join([lines[0]] + lines[2:])
    df = pd.read_csv(io.StringIO(body))
    if "time" in df:
        df["time"] = pd.to_datetime(df["time"]).dt.tz_localize(None)
    for c in df.columns:
        if c != "time":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def erddap_url(dataset: str, start: str, lat: Tuple[float, float], lon: Tuple[float, float],
               stride: int = 1, variables: Sequence[str] = ("sst", "anom"), end: str = "last") -> str:
    t = f"[({start}):1:({end})]"
    z = "[(0.0)]"
    la = f"[({lat[0]}):{stride}:({lat[1]})]"
    lo = f"[({lon[0]}):{stride}:({lon[1]})]"
    q = ",".join(f"{v}{t}{z}{la}{lo}" for v in variables)
    return f"https://coastwatch.pfeg.noaa.gov/erddap/griddap/{dataset}.csv?{q}"


# --------------------------------------------------------------------------
# Phases
# --------------------------------------------------------------------------
def enso_phase(v: Optional[float], lang: str) -> Tuple[str, str, str]:
    """(label, strength, colour) from a RONI/ONI value."""
    ar = lang == "ar"
    if v is None or pd.isna(v):
        return ("غير متاح" if ar else "n/a"), "", "#64748b"
    a = abs(v)
    strength = ("" if a < 0.5 else
                ("ضعيف" if ar else "weak") if a < 1.0 else
                ("متوسط" if ar else "moderate") if a < 1.5 else
                ("قوي" if ar else "strong") if a < 2.0 else
                ("قوي جداً" if ar else "very strong"))
    if v >= 0.5:
        return ("النينيو" if ar else "El Niño"), strength, "#dc2626"
    if v <= -0.5:
        return ("النينيا" if ar else "La Niña"), strength, "#2563eb"
    return ("محايد" if ar else "Neutral"), "", "#64748b"


def iod_phase(v: Optional[float], lang: str) -> Tuple[str, str]:
    ar = lang == "ar"
    if v is None or pd.isna(v):
        return ("غير متاح" if ar else "n/a"), "#64748b"
    if v >= 0.4:
        return ("موجب" if ar else "Positive"), "#ea580c"
    if v <= -0.4:
        return ("سالب" if ar else "Negative"), "#0891b2"
    return ("محايد" if ar else "Neutral"), "#64748b"


# --------------------------------------------------------------------------
# Analog forecast (nearest historical trajectories)
# --------------------------------------------------------------------------
def analog_forecast(series: pd.DataFrame, window: int = 6, lead: int = 9, k: int = 8,
                    exclude_recent_years: int = 2) -> Dict:
    """Find the k past periods whose last `window` seasons look most like now,
    and return what followed them (a statistical plume, not a dynamical model)."""
    s = series["anom"].to_numpy()
    dates = series["date"].to_list()
    n = len(s)
    if n < window + lead + 24:
        return {}
    target = s[-window:]
    weights = np.linspace(0.5, 1.5, window)  # recent seasons matter more
    cands = []
    for end in range(window, n - lead - 12 * exclude_recent_years):
        past = s[end - window:end]
        # same time of year only (keeps the seasonal cycle of ENSO)
        if (end - 1) % 12 != (n - 1) % 12:
            continue
        d = float(np.sqrt(np.sum(weights * (past - target) ** 2) / weights.sum()))
        cands.append((d, end))
    cands.sort()
    chosen = cands[:k]
    if not chosen:
        return {}
    paths = np.array([s[e:e + lead] for _, e in chosen])
    dist = np.array([d for d, _ in chosen])
    w = 1 / (dist + 0.05)
    mean = (paths * w[:, None]).sum(0) / w.sum()
    future_dates = [dates[-1] + pd.DateOffset(months=i + 1) for i in range(lead)]
    probs = []
    for j in range(lead):
        col = paths[:, j]
        probs.append({
            "nino": float((w * (col >= 0.5)).sum() / w.sum()),
            "nina": float((w * (col <= -0.5)).sum() / w.sum()),
        })
        probs[-1]["neutral"] = max(0.0, 1 - probs[-1]["nino"] - probs[-1]["nina"])
    return {
        "dates": future_dates, "mean": mean, "paths": paths,
        "p10": np.percentile(paths, 10, axis=0), "p90": np.percentile(paths, 90, axis=0),
        "analog_years": [dates[e - 1].year for _, e in chosen], "distance": dist, "probs": probs,
    }


# --------------------------------------------------------------------------
# UAE rainfall link
# --------------------------------------------------------------------------
def winter_totals(daily: pd.DataFrame) -> pd.DataFrame:
    """Nov–Apr rainfall per winter (labelled by the year it ends), averaged over points."""
    d = daily.copy()
    d["date"] = pd.to_datetime(d["date"])
    d = d[d["date"].dt.month.isin([11, 12, 1, 2, 3, 4])]
    d["winter"] = d["date"].dt.year + (d["date"].dt.month >= 11).astype(int)
    per_point = d.groupby(["winter", "point"])["rain"].sum().reset_index()
    tot = per_point.groupby("winter")["rain"].mean().rename("rain").reset_index()
    counts = d.groupby("winter")["date"].nunique()
    full = counts[counts >= 170].index  # complete winters only
    return tot[tot["winter"].isin(full)].reset_index(drop=True)


def winter_totals_monthly(monthly: pd.DataFrame) -> pd.DataFrame:
    """Nov–Apr rainfall per winter from monthly totals (columns: time, latitude, longitude, precip)."""
    m = monthly.dropna(subset=["precip"]).copy()
    m["time"] = pd.to_datetime(m["time"])
    m = m[m["time"].dt.month.isin([11, 12, 1, 2, 3, 4])]
    m["winter"] = m["time"].dt.year + (m["time"].dt.month >= 11).astype(int)
    m["point"] = m["latitude"].round(3).astype(str) + "," + m["longitude"].round(3).astype(str)
    per_point = m.groupby(["winter", "point"]).agg(rain=("precip", "sum"), months=("precip", "size")).reset_index()
    per_point = per_point[per_point["months"] == 6]  # complete winters only
    return per_point.groupby("winter")["rain"].mean().rename("rain").reset_index()


def winter_index(series: pd.DataFrame, winter: int, season: str = "NDJ") -> Optional[float]:
    """Index value for the season that defines a winter (NDJ of winter-1)."""
    year = winter - 1 if season in ("SON", "OND", "NDJ") else winter
    hit = series[(series["season"] == season) & (series["year"] == year)]
    return float(hit["anom"].iloc[0]) if not hit.empty else None


def dmi_autumn(dmi: pd.DataFrame, winter: int) -> Optional[float]:
    """Mean Sep–Nov dipole index before a winter."""
    y = winter - 1
    sel = dmi[(dmi["date"].dt.year == y) & (dmi["date"].dt.month.isin([9, 10, 11]))]
    return float(sel["value"].mean()) if len(sel) == 3 else None


def link_table(winters: pd.DataFrame, enso: pd.DataFrame, dmi: Optional[pd.DataFrame]) -> pd.DataFrame:
    w = winters.copy()
    w["enso"] = w["winter"].map(lambda y: winter_index(enso, y))
    if dmi is not None and not dmi.empty:
        w["iod"] = w["winter"].map(lambda y: dmi_autumn(dmi, y))
    else:
        w["iod"] = np.nan
    w = w.dropna(subset=["enso"])
    w["phase"] = np.where(w["enso"] >= 0.5, "nino", np.where(w["enso"] <= -0.5, "nina", "neutral"))
    med = w["rain"].median()
    w["above_median"] = w["rain"] > med
    w["anom_pct"] = (w["rain"] / w["rain"].mean() - 1) * 100
    return w


def link_stats(t: pd.DataFrame) -> Dict:
    if len(t) < 8:
        return {}
    r_enso = float(np.corrcoef(t["enso"], t["rain"])[0, 1])
    sub = t.dropna(subset=["iod"])
    r_iod = float(np.corrcoef(sub["iod"], sub["rain"])[0, 1]) if len(sub) >= 8 else None
    comp = t.groupby("phase").agg(rain=("rain", "mean"), n=("rain", "size"), above=("above_median", "mean"),
                                  anom=("anom_pct", "mean"))
    strong = t[t["enso"] >= 1.5]
    return {
        "n": len(t), "r_enso": r_enso, "r_iod": r_iod, "comp": comp, "median": float(t["rain"].median()),
        "strong_n": len(strong), "strong_above": int(strong["above_median"].sum()),
        "strong_years": strong["winter"].tolist(),
        # rough significance: |r| > 2/sqrt(n) ~ 95% for large n
        "sig_enso": abs(r_enso) > 2 / math.sqrt(len(t)),
    }


def records_by_phase(almanac: pd.DataFrame, enso: pd.DataFrame) -> pd.DataFrame:
    """Daily rainfall records (2003–2025) in winter months, by ENSO phase of that winter,
    normalised by how many winters of each phase the period had."""
    month_num = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                             "August", "September", "October", "November", "December"], start=1)}
    a = almanac.copy()
    a["m"] = a["month"].map(month_num)
    a = a[a["m"].isin([11, 12, 1, 2, 3, 4])].dropna(subset=["highest_rainfall_year"])
    a["year"] = pd.to_numeric(a["highest_rainfall_year"], errors="coerce")
    a = a.dropna(subset=["year"])
    a["winter"] = a["year"].astype(int) + (a["m"] >= 11).astype(int)
    a["enso"] = a["winter"].map(lambda y: winter_index(enso, y))
    a = a.dropna(subset=["enso"])
    a["phase"] = np.where(a["enso"] >= 0.5, "nino", np.where(a["enso"] <= -0.5, "nina", "neutral"))
    winters = pd.DataFrame({"winter": range(2004, 2026)})
    winters["enso"] = winters["winter"].map(lambda y: winter_index(enso, y))
    winters = winters.dropna()
    winters["phase"] = np.where(winters["enso"] >= 0.5, "nino", np.where(winters["enso"] <= -0.5, "nina", "neutral"))
    out = a.groupby("phase").size().rename("records").to_frame()
    out["winters"] = winters.groupby("phase").size()
    out["per_winter"] = out["records"] / out["winters"]
    return out.fillna(0)


# --------------------------------------------------------------------------
# Seas and cyclones
# --------------------------------------------------------------------------
def box_series(df: pd.DataFrame) -> pd.DataFrame:
    """Daily mean SST and anomaly over a lat/lon box (ignoring land cells)."""
    if df.empty:
        return df
    g = df.dropna(subset=["sst"]).groupby("time")[["sst", "anom"]].mean().reset_index()
    return g


def heatwave_days(anom: pd.Series, threshold: float = 1.0) -> int:
    """Length of the current run of days with anomaly above threshold (simplified marine heatwave)."""
    run = 0
    for v in reversed(anom.tolist()):
        if v is not None and not pd.isna(v) and v >= threshold:
            run += 1
        else:
            break
    return run


@dataclass(frozen=True)
class Cyclone:
    name: str
    name_ar: str
    year: int
    month: int
    note_ar: str
    note_en: str


CYCLONES = [
    Cyclone("Gonu", "جونو", 2007, 6, "إعصار فائق ضرب سواحل عُمان ثم إيران، وأثّر على الساحل الشرقي للدولة بالأمواج والأمطار.",
            "Super cyclone that struck Oman then Iran; swell and rain reached the UAE east coast."),
    Cyclone("Phet", "فيت", 2010, 6, "ضرب سواحل عُمان الشرقية قبل أن يتجه إلى باكستان.",
            "Hit eastern Oman before turning towards Pakistan."),
    Cyclone("Mekunu", "مكونو", 2018, 5, "ضرب ظفار وصلالة بأمطار غزيرة جداً.",
            "Struck Dhofar and Salalah with extreme rain."),
    Cyclone("Kyarr", "كيار", 2019, 10, "ثاني أقوى إعصار مسجل في بحر العرب، في عام ثنائي قطب موجب قياسي.",
            "Second-strongest Arabian Sea cyclone on record, during a record positive dipole."),
    Cyclone("Shaheen", "شاهين", 2021, 10, "وصل إلى ساحل الباطنة في عُمان، وامتدت أمطاره إلى العين والمناطق الشرقية في الدولة.",
            "Landfall on Oman's Al Batinah coast; its rain reached Al Ain and the eastern UAE."),
    Cyclone("Biparjoy", "بيبارجوي", 2023, 6, "إعصار طويل العمر في بحر العرب اتجه إلى سواحل الهند وباكستان.",
            "Long-lived Arabian Sea cyclone that tracked towards India and Pakistan."),
]

UAE_EVENTS = [
    (pd.Timestamp(2024, 4, 16), "أمطار أبريل 2024 الاستثنائية", "April 2024 extreme rainfall"),
    (pd.Timestamp(2016, 3, 9), "منخفض مارس 2016", "March 2016 storm"),
]


def index_at(series: pd.DataFrame, when: pd.Timestamp) -> Optional[float]:
    if series is None or series.empty:
        return None
    s = series.set_index("date")["anom" if "anom" in series else "value"]
    s = s[s.index <= when + pd.Timedelta(days=45)]
    return float(s.iloc[-1]) if len(s) else None


def gdacs_storms(payload: Dict, lat: Tuple[float, float] = (-5, 32), lon: Tuple[float, float] = (40, 100)) -> pd.DataFrame:
    rows = []
    for f in (payload or {}).get("features", []):
        p = f.get("properties") or {}
        g = (f.get("geometry") or {}).get("coordinates") or [None, None]
        try:
            x, y = float(g[0]), float(g[1])
        except (TypeError, ValueError, IndexError):
            continue
        if not (lat[0] <= y <= lat[1] and lon[0] <= x <= lon[1]):
            continue
        sev = (p.get("severitydata") or {}).get("severity")
        rows.append({
            "name": p.get("eventname") or p.get("name"), "lat": y, "lon": x,
            "alert": p.get("alertlevel"), "wind": float(sev) if sev is not None else None,
            "from": pd.to_datetime(p.get("fromdate"), errors="coerce"), "to": pd.to_datetime(p.get("todate"), errors="coerce"),
            "current": str(p.get("iscurrent")).lower() == "true", "country": p.get("country") or "",
            "url": ((p.get("url") or {}).get("report")) or "",
        })
    return pd.DataFrame(rows)


def basin_of(lon: float) -> str:
    return "arabian" if lon < 77 else "bengal"


# --------------------------------------------------------------------------
# Smart read
# --------------------------------------------------------------------------
def smart_read(lang: str, roni: Optional[float], roni_season: str, weekly: Optional[float],
               dmi_now: Optional[float], gulf: Optional[Tuple[float, float]], arabian: Optional[Tuple[float, float]],
               stats: Dict, month: int, active_arabian: int, rain_source: str = "ERA5") -> Dict:
    ar = lang == "ar"
    label, strength, _ = enso_phase(roni, lang)
    bullets: List[str] = []
    if ar:
        head = (f"المحيط الهادئ في حالة {label}{(' ' + strength) if strength else ''}"
                f" (المؤشر النسبي {roni:+.2f}° لموسم {SEASON_AR.get(roni_season, roni_season)})" if roni is not None else "تعذر قراءة المؤشر")
        if weekly is not None:
            head += f"، وآخر قراءة أسبوعية لنينيو 3.4 بلغت {weekly:+.1f}°."
        else:
            head += "."
    else:
        head = (f"The Pacific is in {label}{(' (' + strength + ')') if strength else ''}: relative index {roni:+.2f}° for {roni_season}"
                if roni is not None else "Index unavailable")
        head += f"; latest weekly Niño 3.4 {weekly:+.1f}°." if weekly is not None else "."
    winter = month in (10, 11, 12, 1, 2, 3, 4)
    if stats:
        comp = stats["comp"]
        if roni is not None and roni >= 0.5 and "nino" in comp.index:
            pct = comp.loc["nino", "anom"]
            n = int(comp.loc["nino", "n"])
            bullets.append(
                f"في {n} شتاءات نينيو منذ 1981 جاء متوسط أمطار الإمارات (نوفمبر–أبريل) {'أعلى' if pct >= 0 else 'أدنى'} من المعدل بنحو {abs(pct):.0f}٪ وفق بيانات {rain_source}."
                if ar else f"Across {n} El Niño winters since 1981, UAE Nov–Apr rainfall averaged {abs(pct):.0f}% {'above' if pct >= 0 else 'below'} normal ({rain_source})."
            )
            if roni >= 1.5 and stats.get("strong_n"):
                bullets.append(
                    f"في الشتاءات التي تجاوز فيها المؤشر +1.5° ({stats['strong_n']}) كانت الأمطار فوق الوسيط في {stats['strong_above']} منها."
                    if ar else f"In winters with the index above +1.5° ({stats['strong_n']}), rainfall was above the median in {stats['strong_above']}."
                )
        elif roni is not None and roni <= -0.5 and "nina" in comp.index:
            pct = comp.loc["nina", "anom"]
            bullets.append(
                f"شتاءات النينيا جاءت أمطارها {'أعلى' if pct >= 0 else 'أدنى'} من المعدل بنحو {abs(pct):.0f}٪ في المتوسط."
                if ar else f"La Niña winters averaged {abs(pct):.0f}% {'above' if pct >= 0 else 'below'} normal rainfall."
            )
        bullets.append(
            f"معامل الارتباط بين المؤشر وأمطار الشتاء في الإمارات r = {stats['r_enso']:+.2f} "
            f"({'دال إحصائياً' if stats['sig_enso'] else 'ضعيف وغير دال إحصائياً'})، أي أن النينيو يرجّح الاتجاه ولا يضمن المطر."
            if ar else f"Correlation between the index and UAE winter rain: r = {stats['r_enso']:+.2f} "
            f"({'statistically significant' if stats['sig_enso'] else 'weak, not significant'}) — it tilts the odds, it does not guarantee rain."
        )
    if dmi_now is not None:
        lab, _ = iod_phase(dmi_now, lang)
        bullets.append(
            f"ثنائي القطب في المحيط الهندي {lab} ({dmi_now:+.2f}°)" + ("، والموجب يدفئ غرب المحيط الهندي وبحر العرب ويزيد فرص الأعاصير." if dmi_now >= 0.4 else "." )
            if ar else f"Indian Ocean Dipole {lab.lower()} ({dmi_now:+.2f}°)" + ("; a positive dipole warms the western Indian Ocean and the Arabian Sea and raises cyclone odds." if dmi_now >= 0.4 else ".")
        )
    if gulf:
        sst, anom = gulf
        bullets.append(
            f"حرارة سطح الخليج العربي {sst:.1f}° ({anom:+.1f}° عن المعدل)." if ar else f"Arabian Gulf surface temperature {sst:.1f}° ({anom:+.1f}° vs normal)."
        )
    if arabian:
        sst, anom = arabian
        season = month in (4, 5, 6, 10, 11, 12)
        warm = sst >= 26.5
        txt_ar = f"بحر العرب {sst:.1f}° ({anom:+.1f}°)"
        txt_en = f"Arabian Sea {sst:.1f}° ({anom:+.1f}°)"
        if warm and season:
            txt_ar += "، وهي فوق عتبة 26.5° اللازمة لتكوّن الأعاصير ونحن في أحد موسميها."
            txt_en += ", above the 26.5° cyclone threshold, during one of its two cyclone seasons."
        elif warm:
            txt_ar += "، فوق عتبة 26.5° لكن خارج موسمي الأعاصير الرئيسيين (أبريل–يونيو وأكتوبر–ديسمبر)."
            txt_en += ", above the 26.5° threshold but outside the main cyclone seasons (Apr–Jun, Oct–Dec)."
        else:
            txt_ar += "."
            txt_en += "."
        bullets.append(txt_ar if ar else txt_en)
    if active_arabian:
        n_ar = ("نظام مداري نشط واحد" if active_arabian == 1 else "نظامان مداريان نشطان" if active_arabian == 2
                else f"{active_arabian} أنظمة مدارية نشطة")
        bullets.append(f"⚠️ يوجد {n_ar} في بحر العرب الآن." if ar
                       else f"⚠️ {active_arabian} active tropical system(s) in the Arabian Sea now.")
    phase_key = None if roni is None else ("nino" if roni >= 0.5 else "nina" if roni <= -0.5 else "neutral")
    if winter and stats and phase_key in stats["comp"].index:
        above = float(stats["comp"].loc[phase_key, "above"])
        n = int(stats["comp"].loc[phase_key, "n"])
        if above >= 0.6:
            tilt_ar, tilt_en = "ترتفع احتمالات شتاء أكثر مطراً من المعتاد", "the odds tilt towards a wetter-than-usual winter"
        elif above <= 0.4:
            tilt_ar, tilt_en = "تميل الاحتمالات إلى شتاء أقل مطراً من المعتاد", "the odds tilt towards a drier-than-usual winter"
        else:
            tilt_ar, tilt_en = "لا يرجّح السجل التاريخي اتجاهاً واضحاً للأمطار", "the historical record shows no clear tilt"
        bullets.append(
            f"الخلاصة للإمارات: {tilt_ar} ({above * 100:.0f}٪ من {n} شتاءات مشابهة كانت فوق الوسيط)، ويبقى كل منخفض جوي حدثاً منفصلاً يُتابَع في تبويب التنبؤ."
            if ar else f"Bottom line for the UAE: {tilt_en} ({above * 100:.0f}% of {n} similar winters were above the median); each rain event still needs its own forecast."
        )
    return {"headline": head, "bullets": bullets}
