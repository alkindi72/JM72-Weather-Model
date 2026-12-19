"""
71wm weather alert service (WhatsApp).

Every hour (GitHub Actions):
  1. Fetch ECMWF, GFS and ICON for representative points in 8 UAE warning regions.
  2. Run the same terrain-aware, observation-calibrated engine the site uses (terrain_ai.forecast_point).
  3. Require agreement: a level counts only when at least two models reach it, and for two hours in a row.
  4. Build one event per region and phenomenon (start, peak, end, level, physical reason).
  5. Compare with what each recipient was already told and send only what changed:
     new alert, upgrade, downgrade, re-timing, early end or cancellation. Never the same message twice.
  6. Send through the official WhatsApp Cloud API (approved template), retry on transient errors,
     record delivery per recipient, and write a report to the GitHub job summary.

Secrets (environment only, never in the repository):
  WHATSAPP_TOKEN        permanent System User token from Meta Business
  WHATSAPP_PHONE_ID     the sending number's Phone Number ID
  ALERT_WHATSAPP_TO     recipients, international format without + or 00 (comma/newline separated)
Optional:
  WHATSAPP_TEMPLATE     approved template name (default weather_alert_ar)
  WHATSAPP_LANG         template language code (default ar)
  WHATSAPP_MODE         template (default) | text  (text works only inside the 24 h customer window)
  WHATSAPP_API_VERSION  default v25.0
  ALERT_DRY_RUN         1 = compute and report what would be sent, send nothing
  OPEN_METEO_API_KEY    commercial Open-Meteo endpoint
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests

import terrain_ai

STATE_PATH = Path(os.environ.get("ALERT_STATE_PATH", "alert_state.json"))
CAL_PATH = Path(__file__).with_name("calibration.json")

HORIZON_H = 36          # look-ahead for orange/red
YELLOW_LEAD_H = 24      # yellow is only announced within 24 h of its start
MERGE_GAP_H = 2         # hours that may separate two pieces of one event
RETIME_H = 3            # start/end shift that justifies a timing update
QUIET = (23, 6)         # local hours when yellow-level news waits until morning
DAILY_CAP = 10          # messages per recipient per day (red is never held back)
MODELS = ("ecmwf_ifs", "gfs_seamless", "icon_seamless")

# ---------------------------------------------------------------------------
# Warning regions and their representative points (name, lat, lon, type, elevation hint m)
# ---------------------------------------------------------------------------
REGIONS: List[Tuple[str, str, List[Tuple[str, float, float, str, Optional[float]]]]] = [
    ("abudhabi", "أبوظبي والساحل الغربي", [
        ("أبوظبي", 24.4760, 54.3290, "Coast", None), ("الرويس", 24.0915, 52.6242, "Coast", None),
        ("غياثي", 23.8350, 52.8100, "Desert", None)]),
    ("dhafra", "الظفرة والمناطق الداخلية", [
        ("مدينة زايد", 23.6836, 53.6995, "Desert", None), ("ليوا", 23.1300, 53.7700, "Desert", None),
        ("سويحان", 24.4670, 55.3300, "Desert", None)]),
    ("alain", "العين", [
        ("العين", 24.2617, 55.6092, "Inland", None), ("جبل حفيت", 24.0600, 55.7800, "Mountains", 1240.0),
        ("القوع", 23.5300, 55.4800, "Desert", None)]),
    ("dubai", "دبي والشارقة وعجمان", [
        ("دبي", 25.2528, 55.3644, "Coast", None), ("الشارقة", 25.3286, 55.5172, "Inland", None),
        ("عجمان", 25.4236, 55.4447, "Coast", None)]),
    ("north", "أم القيوين ورأس الخيمة", [
        ("أم القيوين", 25.5301, 55.6548, "Coast", None), ("رأس الخيمة", 25.7716, 55.9392, "Coast", None)]),
    ("central", "المنطقة الوسطى", [
        ("الذيد", 25.2371, 55.8179, "Inland", None), ("مليحة", 25.1200, 55.8800, "Inland", None)]),
    ("mountains", "الجبال الشرقية", [
        ("جبل جيس", 25.9508, 56.1674, "Mountains", 1934.0), ("حتا", 24.8121, 56.1396, "Mountains", 330.0),
        ("مسافي", 25.3000, 56.1700, "Mountains", 500.0)]),
    ("east", "الساحل الشرقي", [
        ("الفجيرة", 25.1122, 56.3240, "Coast", None), ("خورفكان", 25.3578, 56.3618, "Coast", None),
        ("كلباء", 25.0430, 56.3640, "Coast", None), ("دبا", 25.6200, 56.2700, "Coast", None)]),
]
REGION_NAME = {k: ar for k, ar, _ in REGIONS}

# ---------------------------------------------------------------------------
# Levels. Calibrated probability (%) needed for yellow / orange / red. None = level not issued.
# ---------------------------------------------------------------------------
LEVELS: Dict[str, Tuple[Optional[float], Optional[float], Optional[float]]] = {
    "storm": (40, 60, 80),
    "rain":  (60, 80, None),     # rain alone is not dangerous; heavy convective rain comes as a storm alert
    "fog":   (45, 65, 85),
    "dust":  (45, 65, 85),
    "kous":  (55, 75, None),
}
PHEN = {
    "storm": ("⛈️", "عواصف رعدية وأمطار متفاوتة الشدة"),
    "rain":  ("🌧️", "أمطار"),
    "fog":   ("🌫️", "ضباب وتدنٍّ في مدى الرؤية"),
    "dust":  ("🌪️", "رياح نشطة مثيرة للغبار والأتربة"),
    "kous":  ("☁️", "رياح الكوس الرطبة مع سحب منخفضة"),
}
WHY_KEYS = {"storm": ("storm",), "rain": ("storm", "kous"), "fog": ("fog",), "dust": ("shamal",), "kous": ("kous",)}
LEVEL_TXT = {1: "🟡 أصفر — كن على علم", 2: "🟠 برتقالي — استعد", 3: "🔴 أحمر — اتخذ الإجراءات"}
DOT = {1: "🟡", 2: "🟠", 3: "🔴"}
KIND_TXT = {"new": "تنبيه جديد", "upgrade": "رفع المستوى", "downgrade": "خفض المستوى", "retime": "تحديث التوقيت",
            "end": "انتهى", "cancel": "أُلغي"}
ADVICE = {
    "storm": {1: "تابع التحديثات وتجنب الأودية ومجاري السيول عند تكوّن السحب.",
              2: "ابتعد عن الأودية والمناطق المنخفضة، وتجنب الأنشطة الخارجية والبحرية وقت الذروة، وثبّت الأشياء القابلة للتطاير.",
              3: "ابقَ في مكان آمن، ولا تعبر الأودية أو الطرق المغمورة إطلاقاً، وأجّل التنقل غير الضروري واتبع تعليمات الجهات الرسمية."},
    "rain":  {1: "قد تكون الطرق زلقة؛ خفّف السرعة واترك مسافة أمان.",
              2: "تجنب المناطق المنخفضة وتجمعات المياه، وخفّف السرعة وأضئ المصابيح."},
    "fog":   {1: "قد تنخفض الرؤية أفقياً؛ خفّف السرعة واترك مسافة أمان.",
              2: "خفّف السرعة كثيراً، واستخدم المصابيح المنخفضة، ولا تتجاوز، وتجنب التنقل غير الضروري وقت الذروة.",
              3: "رؤية شبه معدومة: أجّل السفر حتى تتحسن الرؤية، وإن اضطررت فالتزم بأقصى درجات الحذر."},
    "dust":  {1: "قد تنخفض الرؤية بسبب الغبار؛ يُنصح مرضى الحساسية والربو بالحذر.",
              2: "أغلق النوافذ، وارتدِ كمامة عند الخروج، وخفّف السرعة، وتجنب الأنشطة البحرية لاضطراب البحر.",
              3: "ابقَ في الداخل قدر الإمكان، وأجّل التنقل والأنشطة البحرية، وثبّت الأشياء القابلة للتطاير."},
    "kous":  {1: "أجواء رطبة مع احتمال رذاذ خفيف؛ قد يكون البحر مضطرباً على الساحل الشرقي.",
              2: "احذر اضطراب البحر على الساحل الشرقي وتجنب الأنشطة البحرية، مع احتمال رذاذ وطرق زلقة."},
}
CODE = {"storm": "TS", "rain": "RA", "fog": "FG", "dust": "DU", "kous": "KS"}
SERIES_AR = {"storm": "العواصف الرعدية", "rain": "الأمطار", "fog": "الضباب", "dust": "الغبار", "kous": "الكوس"}
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def uae_now() -> datetime:
    return (datetime.now(timezone.utc) + timedelta(hours=4)).replace(tzinfo=None, minute=0, second=0, microsecond=0)


def level_of(ph: str, p: float) -> int:
    lv = 0
    for i, thr in enumerate(LEVELS[ph], start=1):
        if thr is not None and p >= thr:
            lv = i
    return lv


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
CORE = ("temperature_2m,relative_humidity_2m,dew_point_2m,cape,winddirection_10m,windspeed_10m,windgusts_10m,"
        "relative_humidity_850hPa,relative_humidity_700hPa,relative_humidity_500hPa,temperature_850hPa,temperature_500hPa,"
        "cloudcover_low,precipitation_probability,visibility")
EXTRA = ("lifted_index,convective_inhibition,boundary_layer_height,total_column_integrated_water_vapour,"
         "windspeed_925hPa,winddirection_925hPa,windspeed_850hPa,winddirection_850hPa,windspeed_700hPa,"
         "winddirection_700hPa,relative_humidity_925hPa,cloudcover_mid,soil_moisture_0_to_1cm,"
         "temperature_925hPa,temperature_700hPa")


def all_points() -> List[Tuple[str, str, float, float, str, Optional[float]]]:
    return [(rk, n, la, lo, ty, el) for rk, _, pts in REGIONS for n, la, lo, ty, el in pts]


def fetch_models(get: Callable, points) -> Dict[str, List[dict]]:
    key = os.environ.get("OPEN_METEO_API_KEY", "").strip()
    url = "https://customer-api.open-meteo.com/v1/forecast" if key else "https://api.open-meteo.com/v1/forecast"
    out = {}
    for model in MODELS:
        params = {"latitude": ",".join(str(p[2]) for p in points), "longitude": ",".join(str(p[3]) for p in points),
                  "hourly": CORE + "," + EXTRA, "models": model, "forecast_days": 3, "timezone": "Asia/Dubai"}
        if key:
            params["apikey"] = key
        for attempt in range(3):
            try:
                r = get(url, params=params, timeout=60)
                if r.status_code == 400 and params["hourly"] != CORE:
                    params["hourly"] = CORE
                    continue
                if r.status_code == 200:
                    data = r.json()
                    data = data if isinstance(data, list) else [data]
                    if len(data) == len(points) and all(isinstance(d, dict) and d.get("hourly") for d in data):
                        out[model] = data
                    break
            except Exception:
                pass
            time.sleep(3 * (attempt + 1))
    return out


def fetch_cams(get: Callable, points) -> List[Dict[str, float]]:
    """CAMS surface dust per point (time -> µg/m³); empty dicts when unavailable (wind-only dust then)."""
    key = os.environ.get("OPEN_METEO_API_KEY", "").strip()
    url = ("https://customer-air-quality-api.open-meteo.com/v1/air-quality" if key
           else "https://air-quality-api.open-meteo.com/v1/air-quality")
    params = {"latitude": ",".join(str(p[2]) for p in points), "longitude": ",".join(str(p[3]) for p in points),
              "hourly": "dust", "forecast_days": 3, "timezone": "Asia/Dubai"}
    if key:
        params["apikey"] = key
    try:
        r = get(url, params=params, timeout=60)
        if r.status_code == 200:
            data = r.json()
            data = data if isinstance(data, list) else [data]
            if len(data) == len(points):
                return [{t: float(v) for t, v in zip((b.get("hourly") or {}).get("time") or [], (b.get("hourly") or {}).get("dust") or [])
                         if v is not None} for b in data]
    except Exception:
        pass
    return [{} for _ in points]


# ---------------------------------------------------------------------------
# Probabilities -> consensus -> levels -> regional events
# ---------------------------------------------------------------------------
def point_hours(block: dict, fp: dict, lat: float, lon: float, cal, now: datetime, cams: Optional[Dict[str, float]] = None) -> Dict[datetime, dict]:
    h = block["hourly"]
    out = {}
    for i, stamp in enumerate(h.get("time") or []):
        try:
            dt = datetime.fromisoformat(stamp)
        except ValueError:
            continue
        if dt < now or dt > now + timedelta(hours=HORIZON_H):
            continue

        def g(k, default=None, _i=i):
            arr = h.get(k)
            if not arr or _i >= len(arr) or arr[_i] is None:
                return default
            try:
                x = float(arr[_i])
                return default if x != x else x
            except (TypeError, ValueError):
                return default
        out[dt] = terrain_ai.forecast_point(g, fp, dt, lat, lon, cal, dust_ext=(cams or {}).get(dt.strftime("%Y-%m-%dT%H:00")))
    return out


def consensus(per_model: List[dict]) -> Tuple[float, List[str], int]:
    """Probability that at least two models support (second highest), its reasons, and how many models were used."""
    ranked = sorted(per_model, key=lambda x: x[0], reverse=True)
    pick = ranked[1] if len(ranked) >= 2 else ranked[0]
    return pick[0], pick[1], len(ranked)


def smooth(levels: List[int]) -> List[int]:
    """A level must last two consecutive hours: isolated hours drop to their neighbours' level."""
    out = []
    for i, lv in enumerate(levels):
        # the first hour is "now": its past is not in the window, so it is not judged isolated
        nb = max(levels[i - 1] if i > 0 else lv, levels[i + 1] if i + 1 < len(levels) else 0)
        out.append(min(lv, nb))
    return out


def build_events(models: Dict[str, List[dict]], profiles: Dict[str, dict], cal, now: datetime, cams: Optional[List[Dict[str, float]]] = None) -> Dict[str, dict]:
    pts = all_points()
    hours = [now + timedelta(hours=k) for k in range(HORIZON_H + 1)]
    per_point = []   # (region, name, {ph: [(prob, why)] per hour})
    for j, (rk, name, la, lo, _, _) in enumerate(pts):
        fp = profiles[name]
        model_hours = [point_hours(models[m][j], fp, la, lo, cal, now, (cams or [{}] * len(pts))[j]) for m in models]
        series = {}
        for ph in LEVELS:
            lv, pr, wy = [], [], []
            for dt in hours:
                cands = [(mh[dt][ph], [k for wk in WHY_KEYS[ph] for k in mh[dt]["why"].get(wk, [])]) for mh in model_hours if dt in mh]
                if not cands:
                    lv.append(0); pr.append(0.0); wy.append([])
                    continue
                p, why, _ = consensus(cands)
                lv.append(level_of(ph, p)); pr.append(round(p)); wy.append(why)
            series[ph] = (smooth(lv), pr, wy)
        per_point.append((rk, name, series))

    events = {}
    for rk, _, _ in REGIONS:
        members = [(n, s) for r, n, s in per_point if r == rk]
        for ph in LEVELS:
            reg = []
            for k in range(len(hours)):
                best = max(members, key=lambda m: (m[1][ph][0][k], m[1][ph][1][k]))
                reg.append((best[1][ph][0][k], best[1][ph][1][k], best[1][ph][2][k],
                            [n for n, s in members if s[ph][0][k] >= 1]))
            # first event: contiguous level>=1, gaps up to MERGE_GAP_H merged
            idx = [k for k, r in enumerate(reg) if r[0] >= 1]
            if not idx:
                continue
            block = [idx[0]]
            for k in idx[1:]:
                if k - block[-1] <= MERGE_GAP_H + 1:
                    block.append(k)
                else:
                    break
            peak = max(block, key=lambda k: (reg[k][0], reg[k][1]))
            why = Counter(w for k in block if reg[k][0] == reg[peak][0] for w in reg[k][2])
            places = []
            for k in block:
                for n in reg[k][3]:
                    if n not in places:
                        places.append(n)
            events[f"{rk}|{ph}"] = {
                "region": rk, "ph": ph, "level": reg[peak][0], "prob": reg[peak][1],
                "start": hours[block[0]].isoformat(), "end": (hours[block[-1]] + timedelta(hours=1)).isoformat(),
                "peak": hours[peak].isoformat(), "why": [w for w, _ in why.most_common(3)], "places": places[:4],
            }
    return events


# ---------------------------------------------------------------------------
# What each recipient needs to hear
# ---------------------------------------------------------------------------
def _t(s: str) -> datetime:
    return datetime.fromisoformat(s)


def decide(known: Dict[str, dict], events: Dict[str, dict], now: datetime) -> List[dict]:
    """Compare current events with the snapshot last sent to this recipient. Returns change items."""
    items = []
    for key in sorted(set(known) | set(events)):
        w, p = events.get(key), known.get(key)
        if p and w and _t(w["start"]) > _t(p["end"]) + timedelta(hours=MERGE_GAP_H):
            if _t(p["end"]) > now:
                continue                            # a separate later event; announced once the current one is over
            items.append({"key": key, "kind": "clear", "prev": p, "ev": None})   # old event over; the new one is separate
            p = None
        if w and p and _t(p["start"]) <= now:
            w = dict(w, start=p["start"])          # ongoing: the look-ahead starts now, the event started earlier
        if w is None:
            if p:
                kind = ("cancel" if now < _t(p["start"]) else "end") if p["level"] >= 2 else "clear"
                items.append({"key": key, "kind": kind, "prev": p, "ev": None})
            continue
        lead = (_t(w["start"]) - now).total_seconds() / 3600
        eligible = lead <= (YELLOW_LEAD_H if w["level"] == 1 else HORIZON_H)
        if p is None:
            if eligible:
                items.append({"key": key, "kind": "new", "prev": None, "ev": w})
            continue
        if w["level"] > p["level"]:
            if eligible:
                items.append({"key": key, "kind": "upgrade", "prev": p, "ev": w})
        elif w["level"] < p["level"]:
            if p["level"] >= 2:
                items.append({"key": key, "kind": "downgrade", "prev": p, "ev": w})
        elif w["level"] >= 2 and (abs((_t(w["start"]) - _t(p["start"])).total_seconds()) >= RETIME_H * 3600
                                  or (_t(w["end"]) - _t(p["end"])).total_seconds() >= RETIME_H * 3600):
            items.append({"key": key, "kind": "retime", "prev": p, "ev": w})
    return items


def hold_back(items: List[dict], now: datetime, sent_today: int) -> Tuple[List[dict], List[dict]]:
    """Quiet hours and the daily cap. Held items are simply not recorded, so they are re-evaluated next hour."""
    quiet = now.hour >= QUIET[0] or now.hour < QUIET[1]
    send, held = [], []
    for it in items:
        if it["kind"] == "clear":
            send.append(it)
            continue
        lv = it["ev"]["level"] if it["ev"] else 0
        urgent = it["kind"] in ("new", "upgrade", "retime") and lv >= 2
        if quiet and not urgent:
            held.append(it)
        else:
            send.append(it)
    groups = {it["key"].split("|")[1] for it in send if it["kind"] != "clear"}
    if sent_today + len(groups) > DAILY_CAP:
        keep = [it for it in send if it["kind"] == "clear" or (it["ev"] and it["ev"]["level"] == 3)]
        held += [it for it in send if it not in keep]
        send = keep
    return send, held


# ---------------------------------------------------------------------------
# Message text
# ---------------------------------------------------------------------------
def _when(dt: datetime) -> str:
    return f"{DAYS_AR[dt.weekday()]} {dt.day}"


def _span(start: datetime, end: datetime, peak: datetime) -> str:
    if start.date() == end.date() or (end - start) <= timedelta(hours=1):
        s = f"{_when(start)} من {start:%H:%M} إلى {end:%H:%M}"
    else:
        s = f"من {_when(start)} الساعة {start:%H:%M} إلى {_when(end)} الساعة {end:%H:%M}"
    return s + f"، والذروة نحو {peak:%H:%M}"


def _clean(s: str, limit: int = 300) -> str:
    s = re.sub(r"\s+", " ", str(s)).strip()       # template parameters may not contain new lines or long spaces
    return (s[: limit - 1] + "…") if len(s) > limit else (s or "—")


def situation(ph: str, why: List[str], level: int) -> str:
    """A plain-language description of the weather situation, built from the engine's physical drivers."""
    w = set(why)
    if ph == "storm":
        if "synoptic" in w:
            s = "حالة من عدم الاستقرار الجوي بتأثير منخفض جوي في طبقات الجو العليا، مع تكوّن سحب ركامية رعدية"
        elif w & {"orographic", "drift"}:
            s = "حالة من عدم الاستقرار الجوي مع تكوّن سحب ركامية رعدية فوق الجبال بفعل تسخين السفوح"
            if "drift" in w:
                s += "، قد تمتد نحو المناطق الداخلية"
        elif "seabreeze" in w:
            s = "حالة من عدم الاستقرار الجوي مع تكوّن سحب ركامية في المناطق الداخلية عند التقاء نسيم البحر"
        else:
            s = "حالة من عدم الاستقرار الجوي مع تكوّن سحب ركامية رعدية"
        s += ("، يصاحبها أمطار متفاوتة الشدة قد تكون غزيرة مع برق ورعد ورياح هابطة نشطة" if level >= 2
              else "، قد يصاحبها أمطار خفيفة إلى متوسطة")
    elif ph == "rain":
        if "synoptic" in w:
            s = "تأثر الدولة بمنخفض جوي يصاحبه تزايد في السحب الماطرة"
        elif w & {"drizzle", "se_flow"}:
            s = "سحب منخفضة رطبة قادمة من بحر عُمان قد تتساقط منها أمطار خفيفة ورذاذ"
        else:
            s = "تزايد في كميات السحب مع فرصة لسقوط أمطار"
    elif ph == "fog":
        s = "ارتفاع في الرطوبة مع هدوء الرياح ليلاً يؤدي إلى تشكّل الضباب"
        if "basin" in w:
            s += "، خاصة في المناطق الداخلية المنخفضة"
        elif "sabkha" in w:
            s += "، خاصة في المناطق القريبة من السبخات والساحل"
        if "advected_moisture" in w:
            s += " بعد دخول الرطوبة مع نسيم البحر"
        s += "، وقد تنعدم الرؤية الأفقية أحياناً" if level >= 2 else "، مع تدنٍّ في الرؤية الأفقية"
    elif ph == "dust":
        if "nw_flow" in w:
            s = "نشاط الرياح الشمالية الغربية (الشمال) المثيرة للغبار والأتربة"
        elif "southerly" in w:
            s = "رياح جنوبية إلى جنوبية شرقية نشطة مثيرة للغبار والأتربة في المناطق الداخلية"
        else:
            s = "رياح نشطة مثيرة للغبار والأتربة"
        if "jet_mixdown" in w:
            s += "، وتشتد خلال النهار"
        s += "، مع تدنٍّ في مدى الرؤية الأفقية واضطراب البحر" if level >= 2 else "، مع تدنٍّ في مدى الرؤية الأفقية أحياناً"
    else:
        s = "هبوب رياح الكوس الجنوبية الشرقية الرطبة من بحر عُمان مع سحب منخفضة"
        if "drizzle" in w:
            s += " قد يتساقط منها رذاذ"
        if "upslope" in w:
            s += "، خاصة على السفوح الشرقية للجبال"
        if level >= 2:
            s += "، مع اضطراب البحر على الساحل الشرقي"
    return s


def serial(state: dict, ph: str, now: datetime) -> str:
    """Monthly serial per phenomenon. One number per episode: its updates, upgrades and end keep it."""
    ep = state.setdefault("episodes", {}).get(ph)
    if not ep:
        ym = now.strftime("%Y-%m")
        cnt = state.setdefault("counters", {})
        cnt[f"{ph}|{ym}"] = cnt.get(f"{ph}|{ym}", 0) + 1
        ep = state["episodes"][ph] = {"no": cnt[f"{ph}|{ym}"], "y": now.year, "m": now.month, "opened": now.isoformat()}
    return (f"{CODE[ph]}-{ep['y']}-{ep['m']:02d}-{ep['no']:02d} "
            f"({SERIES_AR[ph]} رقم {ep['no']} لشهر {MONTHS_AR[ep['m'] - 1]} {ep['y']})")


def close_episodes(state: dict, events: Dict[str, dict]) -> None:
    """An episode closes when nothing of that phenomenon is forecast and nobody still holds an open alert for it."""
    live = {e["ph"] for e in events.values()}
    held = {k.split("|")[1] for r in state.get("recipients", {}).values() for k in r.get("events", {})}
    for ph in list(state.get("episodes", {})):
        if ph not in live and ph not in held:
            del state["episodes"][ph]


def compose(ph: str, group: List[dict], number: str = "—") -> Tuple[List[str], str]:
    """One message per phenomenon. Returns the seven template parameters and the plain-text rendering."""
    emoji, name = PHEN[ph]
    active = [it for it in group if it["ev"]]
    closed = [it for it in group if not it["ev"]]
    regions = []
    for it in sorted(active, key=lambda i: -i["ev"]["level"]):
        regions.append(f"{REGION_NAME[it['ev']['region']]} {DOT[it['ev']['level']]} ({KIND_TXT[it['kind']]})")
    for it in closed:
        regions.append(f"{REGION_NAME[it['prev']['region']]} ✅ ({KIND_TXT[it['kind']]})")
    if active:
        top = max(active, key=lambda i: (i["ev"]["level"], i["ev"]["prob"]))["ev"]
        lv = top["level"]
        kinds = {it["kind"] for it in active}
        tag = "تنبيه جديد" if kinds == {"new"} else ("رفع المستوى" if "upgrade" in kinds else "تحديث")
        p1 = f"{LEVEL_TXT[lv]} ({tag})"
        start = min(_t(it["ev"]["start"]) for it in active)
        end = max(_t(it["ev"]["end"]) for it in active)
        p4 = _span(start, end, _t(top["peak"]))
        places = "، ".join(top["places"][:3])
        desc = situation(ph, top["why"], lv)
        p5 = f"{desc}، وتتأثر بها بشكل أكبر: {places}" if places else desc
        p6 = ADVICE[ph][min(lv, max(k for k in ADVICE[ph]))]
    else:
        p1 = "✅ رُفع التنبيه"
        p4 = "انتهت الظاهرة" if any(it["kind"] == "end" for it in closed) else "لم تعد الظاهرة متوقعة"
        p5 = "تحسّن في الحالة الجوية وتراجع المؤشرات دون مستوى التنبيه"
        p6 = "يمكن العودة إلى الأنشطة المعتادة مع متابعة التحديثات."
    params = [_clean(number, 90), _clean(p1, 80), _clean(f"{emoji} {name}", 80), _clean("، ".join(regions), 400),
              _clean(p4, 160), _clean(p5, 300), _clean(p6, 300)]
    text = render(params)
    return params, text


def render(p: List[str]) -> str:
    """Plain-text rendering identical to the approved template body (see ALERTS_WHATSAPP.md)."""
    return ("تنبيه طقس من منصة 71wm\n"
            f"رقم التنبيه: {p[0]}\nالمستوى: {p[1]}\nالظاهرة: {p[2]}\nالمناطق: {p[3]}\nالموعد: {p[4]}\n"
            f"الحالة الجوية: {p[5]}\nالإرشادات: {p[6]}\n"
            "رسالة آلية من نماذج عددية معايرة بالرصد الفعلي. التفاصيل الكاملة على موقع 71wm.")


# ---------------------------------------------------------------------------
# WhatsApp Cloud API
# ---------------------------------------------------------------------------
class WhatsApp:
    def __init__(self, post: Callable = requests.post):
        self.post = post
        self.token = os.environ.get("WHATSAPP_TOKEN", "").strip()
        self.phone_id = os.environ.get("WHATSAPP_PHONE_ID", "").strip()
        self.template = (os.environ.get("WHATSAPP_TEMPLATE") or "weather_alert_ar").strip()
        self.lang = (os.environ.get("WHATSAPP_LANG") or "ar").strip()
        self.mode = (os.environ.get("WHATSAPP_MODE") or "template").strip().lower()
        self.version = (os.environ.get("WHATSAPP_API_VERSION") or "v25.0").strip()

    def ready(self) -> bool:
        return bool(self.token and self.phone_id)

    def send(self, to: str, params: List[str], text: str) -> Tuple[bool, str]:
        if self.mode == "text":
            body = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:4096]}}
        else:
            body = {"messaging_product": "whatsapp", "to": to, "type": "template",
                    "template": {"name": self.template, "language": {"code": self.lang},
                                 "components": [{"type": "body", "parameters": [{"type": "text", "text": x} for x in params]}]}}
        url = f"https://graph.facebook.com/{self.version}/{self.phone_id}/messages"
        last = ""
        for attempt in range(4):
            try:
                r = self.post(url, headers={"Authorization": f"Bearer {self.token}"}, json=body, timeout=30)
                if r.status_code == 200:
                    mid = ((r.json().get("messages") or [{}])[0]).get("id", "")
                    return True, mid
                try:
                    err = r.json().get("error", {})
                    last = f"HTTP {r.status_code} {err.get('code', '')}: {err.get('message', '')}"
                except Exception:
                    last = f"HTTP {r.status_code}"
                if r.status_code not in (429, 500, 502, 503, 504):
                    break          # a permanent error (bad token, unapproved template, number not allowed): do not hammer
            except Exception as exc:
                last = str(exc)
            time.sleep(2 ** attempt * 2)
        return False, last


# ---------------------------------------------------------------------------
# State and run
# ---------------------------------------------------------------------------
def load_state() -> dict:
    try:
        s = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return s if s.get("version") == 2 else {"version": 2, "recipients": {}, "log": []}
    except Exception:
        return {"version": 2, "recipients": {}, "log": []}


def recipients() -> List[str]:
    raw = os.environ.get("ALERT_WHATSAPP_TO", "")
    out = []
    for tok in re.split(r"[,;\n]+", raw):
        num = re.sub(r"\D", "", tok)
        if num.startswith("00"):
            num = num[2:]
        if 8 <= len(num) <= 15 and num not in out:
            out.append(num)
    return out


def mask(num: str) -> str:
    return num if num == "preview" else f"…{num[-4:]}"


def run(now: datetime, events: Dict[str, dict], state: dict, targets: List[str], wa: Optional[WhatsApp]) -> List[dict]:
    """Decide, hold back, send and record, per recipient. Returns the delivery report."""
    report = []
    day = now.strftime("%Y-%m-%d")
    # an episode whose alerts are all over closes now, so a following one gets the next number
    still = {k.split("|")[1] for r in state.get("recipients", {}).values() for k, e in r.get("events", {}).items() if _t(e["end"]) > now}
    for ph in list(state.get("episodes", {})):
        if ph not in still and _t(state["episodes"][ph]["opened"]) < now:
            del state["episodes"][ph]
    for to in targets:
        rec = state["recipients"].setdefault(to, {"events": {}, "daily": {}})
        rec["daily"] = {d: n for d, n in rec["daily"].items() if d >= (now - timedelta(days=3)).strftime("%Y-%m-%d")}
        items = decide(rec["events"], events, now)
        send, held = hold_back(items, now, rec["daily"].get(day, 0))
        for it in send:
            if it["kind"] == "clear":
                rec["events"].pop(it["key"], None)
        by_ph: Dict[str, List[dict]] = {}
        for it in send:
            if it["kind"] != "clear":
                by_ph.setdefault(it["key"].split("|")[1], []).append(it)
        for ph, group in by_ph.items():
            params, text = compose(ph, group, serial(state, ph, now))
            ok, info = (True, "dry-run") if wa is None else wa.send(to, params, text)
            report.append({"to": mask(to), "ph": ph, "ok": ok, "info": info, "text": text,
                           "kinds": sorted({it["kind"] for it in group})})
            if ok:
                rec["daily"][day] = rec["daily"].get(day, 0) + 1
                for it in group:
                    if it["ev"]:
                        rec["events"][it["key"]] = it["ev"]
                    else:
                        rec["events"].pop(it["key"], None)
        for it in held:
            report.append({"to": mask(to), "ph": it["key"].split("|")[1], "ok": None, "info": "held (quiet hours / daily cap)",
                           "text": "", "kinds": [it["kind"]]})
    close_episodes(state, events)
    state["log"] = (state.get("log", []) + [{"at": now.isoformat(), **{k: r[k] for k in ("to", "ph", "ok", "info", "kinds")}}
                                            for r in report])[-300:]
    return report


def summary(now: datetime, events: Dict[str, dict], report: List[dict], dry: bool, models: List[str]) -> str:
    lines = [f"## 71wm alerts — {now:%Y-%m-%d %H:%M} (UAE){' — DRY RUN' if dry else ''}",
             f"Models: {', '.join(models) or 'none'}", "", "### Current events"]
    if not events:
        lines.append("No phenomenon reaches an alert level in the next 36 hours.")
    for ev in sorted(events.values(), key=lambda e: (-e["level"], e["start"])):
        lines.append(f"- {DOT[ev['level']]} {REGION_NAME[ev['region']]} — {PHEN[ev['ph']][1]} — {ev['start'][5:16]} → {ev['end'][5:16]} "
                     f"(peak {ev['peak'][11:16]}, {ev['prob']}%)")
    lines += ["", "### Messages"]
    if not report:
        lines.append("Nothing new to tell anyone: no message sent.")
    for r in report:
        st = "✅ sent" if r["ok"] else ("⏸ held" if r["ok"] is None else "❌ failed")
        lines.append(f"- {st} → {r['to']} · {r['ph']} · {', '.join(r['kinds'])} · {r['info']}")
        if r["text"]:
            lines.append("\n```\n" + r["text"] + "\n```")
    return "\n".join(lines)


def main(get: Callable = requests.get, post: Callable = requests.post, now: Optional[datetime] = None) -> int:
    now = now or uae_now()
    dry = os.environ.get("ALERT_DRY_RUN", "").strip().lower() in ("1", "true", "yes")
    wa = None if dry else WhatsApp(post)
    targets = ["preview"] if dry else recipients()
    if not dry and (not wa.ready() or not targets):
        print("WhatsApp is not configured (WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, ALERT_WHATSAPP_TO). Use ALERT_DRY_RUN=1 to preview.")
        return 1
    pts = all_points()
    models = fetch_models(get, pts)
    if not models:
        print("No model data: nothing decided, nothing sent (no false end/cancel messages).")
        return 1
    dem = terrain_ai.fetch_dem(lambda url, timeout=20: get(url, timeout=timeout))
    stations = {n: {"lat": la, "lon": lo, "type": ty} for _, n, la, lo, ty, _ in pts}
    profiles = terrain_ai.build_profiles(stations, {n: el for _, n, _, _, _, el in pts if el}, dem)
    try:
        cal = json.loads(CAL_PATH.read_text(encoding="utf-8"))
        cal = cal if cal.get("results") else None
    except Exception:
        cal = None
    cams = fetch_cams(get, pts)
    events = build_events(models, profiles, cal, now, cams)
    state = load_state()
    report = run(now, events, state, targets, wa)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    text = summary(now, events, report, dry, list(models))
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    return 0 if all(r["ok"] is not False for r in report) else 2


if __name__ == "__main__":
    sys.exit(main())
