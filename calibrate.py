"""Phase 2: learn from observations.

Trains the terrain-aware indices of terrain_ai.py against what UAE airports actually reported,
and verifies them honestly on a period the fit never saw.

Data
  * Observations: routine/special METARs of 8 airports from the Iowa Environmental Mesonet archive
    (present weather codes, visibility, cloud layers, wind).
  * Forecasts: the archived model forecasts for the same hours and places
    (Open-Meteo Historical Forecast API, same variables the live site uses).

Events (per airport-hour, local time)
  storm  thunderstorm (TS in the weather codes)
  rain   rain / drizzle / showers (RA, DZ, SH*)
  fog    fog (FG, not shallow/patches) or visibility < 1 km with mist
  dust   dust/sand (DU, SA, BLDU, BLSA, DS, SS, PO) or haze with visibility <= 5 km
  kous   broken/overcast/vertical-visibility layer at or below 2,500 ft with an E-SE wind (60-170°)

Method
  For each phenomenon, a regularised logistic calibration
      logit(p) = a + b * logit(index/100) + c_inland + c_east
  pulled toward the identity (a=0, b=1, no class offsets) when events are few, so rare events
  cannot produce wild coefficients. The fit uses the older 70 % of the record; the newest 30 %
  is held out to report Brier scores (raw index, calibrated, climatology), reliability and
  POD / FAR / CSI. The deployed coefficients are then refitted on the whole record.

Run:  python calibrate.py --years 4            (writes calibration.json)
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

import terrain_ai
import terrain_flow

AIRPORTS = {
    "OMAA": ("مطار أبوظبي", "Abu Dhabi", 24.433, 54.6511), "OMAD": ("مطار البطين", "Al Bateen", 24.4283, 54.4581),
    "OMDB": ("مطار دبي", "Dubai", 25.2539, 55.3656), "OMDW": ("مطار آل مكتوم", "Al Maktoum", 24.897, 55.161),
    "OMSJ": ("مطار الشارقة", "Sharjah", 25.3286, 55.5172), "OMRK": ("مطار رأس الخيمة", "Ras Al Khaimah", 25.6135, 55.9388),
    "OMFJ": ("مطار الفجيرة", "Fujairah", 25.1122, 56.324), "OMAL": ("مطار العين", "Al Ain", 24.2617, 55.6092),
}
KINDS = {"OMAA": "Coast", "OMAD": "Coast", "OMDB": "Coast", "OMDW": "Coast", "OMSJ": "Coast", "OMRK": "Coast",
         "OMFJ": "Coast", "OMAL": "Inland"}
PHENOMENA = ("storm", "rain", "fog", "dust", "kous")
CLASSES = ("coast", "inland", "east")
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
CORE = ("temperature_2m,apparent_temperature,relative_humidity_2m,dew_point_2m,cape,winddirection_10m,windspeed_10m,"
        "windgusts_10m,relative_humidity_850hPa,relative_humidity_700hPa,relative_humidity_500hPa,temperature_850hPa,"
        "temperature_500hPa,cloudcover_low,precipitation_probability,visibility")
EXTRA = ("lifted_index,convective_inhibition,boundary_layer_height,total_column_integrated_water_vapour,windspeed_925hPa,"
         "winddirection_925hPa,windspeed_850hPa,winddirection_850hPa,windspeed_700hPa,winddirection_700hPa,"
         "relative_humidity_925hPa,cloudcover_mid,soil_moisture_0_to_1cm,precipitation,temperature_925hPa,temperature_700hPa")


# ---------------------------------------------------------------------------
# Observations → events
# ---------------------------------------------------------------------------
def metar_url_params(code: str, start: date, end: date) -> List[Tuple[str, str]]:
    return [("station", code)] + [("data", d) for d in ("tmpf", "dwpf", "drct", "sknt", "vsby", "skyc1", "skyc2", "skyc3",
                                                          "skyl1", "skyl2", "skyl3", "wxcodes")] + [
        ("year1", str(start.year)), ("month1", str(start.month)), ("day1", str(start.day)),
        ("year2", str(end.year)), ("month2", str(end.month)), ("day2", str(end.day)),
        ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"), ("missing", "M"), ("trace", "T"),
        ("direct", "no"), ("report_type", "3"), ("report_type", "4")]




def _tokens(wx: str) -> List[str]:
    return [t for t in str(wx or "").replace("M", " ").split() if t]


def label_events(obs: pd.DataFrame) -> pd.DataFrame:
    """IEM CSV rows -> one row per station and local hour with 0/1 events."""
    df = obs.copy()
    df["valid"] = pd.to_datetime(df["valid"], utc=True)
    df["hour"] = (df["valid"].dt.tz_convert("Asia/Dubai").dt.tz_localize(None)).dt.floor("h")
    vs = pd.to_numeric(df.get("vsby"), errors="coerce")             # statute miles
    wx = df.get("wxcodes", pd.Series("", index=df.index)).fillna("").astype(str)
    drct = pd.to_numeric(df.get("drct"), errors="coerce")

    def has(row_wx: str, codes, exclude_prefix=()) -> bool:
        for t in _tokens(row_wx):
            core = t.lstrip("+-")
            if core.startswith("VC") and "TS" not in codes:
                continue
            if any(core.startswith(p) for p in exclude_prefix):
                continue
            if any(c in core for c in codes):
                return True
        return False

    df["storm"] = wx.map(lambda w: has(w, ("TS",)))
    df["rain"] = wx.map(lambda w: has(w, ("RA", "DZ")))
    fogcode = wx.map(lambda w: has(w, ("FG",), exclude_prefix=("MI", "BC", "PR", "VC")))
    mist = wx.map(lambda w: has(w, ("BR",)))
    df["fog"] = fogcode | ((vs < 0.62) & mist)
    dust = wx.map(lambda w: has(w, ("DU", "SA", "DS", "SS", "PO")))
    haze = wx.map(lambda w: has(w, ("HZ",)))
    nan_col = pd.Series(np.nan, index=df.index)
    tf = pd.to_numeric(df.get("tmpf", nan_col), errors="coerce")
    dfp = pd.to_numeric(df.get("dwpf", nan_col), errors="coerce")
    tc, dc = (tf - 32) / 1.8, (dfp - 32) / 1.8
    rh = 100 * np.exp(17.62 * dc / (243.12 + dc) - 17.62 * tc / (243.12 + tc))
    # HZ in a humid Gulf morning is moisture haze; only dry haze (RH < 55 %) with reduced visibility is dust
    df["dust"] = dust | (haze & (vs <= 3.1) & ((rh < 55) | rh.isna()))
    low = pd.Series(False, index=df.index)
    for i in (1, 2, 3):
        cov = df.get(f"skyc{i}", pd.Series("", index=df.index)).fillna("").astype(str)
        base = pd.to_numeric(df.get(f"skyl{i}"), errors="coerce")
        low |= cov.isin(["BKN", "OVC", "VV"]) & (base <= 2500)
    df["kous"] = low & drct.between(60, 170)
    out = df.groupby(["station", "hour"])[list(PHENOMENA)].max().astype(int).reset_index()
    return out


def precursor_skill(obs: pd.DataFrame, dd_max: float = 1.0, wind_max: float = 6.0, vis_km: float = 5.0,
                    from_h: int = 21, to_h: int = 9, ahead_h: float = 3.0, clear_h: float = 3.0) -> Dict:
    """How often the fog precursors of airport_fog.is_precursor were followed by fog, in the IEM METAR archive.

    alarm  = a run of precursor reports at one airport (gaps up to 90 min), not within clear_h hours after fog;
    hit    = fog (FG, or visibility below 1 km with no dust/haze group) at that airport within ahead_h hours of the
             run's first report; precision = hits / alarms.
    onset  = the first fog report after clear_h hours without fog, between 20:00 and 10:59; detected when an
             alarm started in the ahead_h hours before it; pod = detected / onsets, lead = minutes from alarm to fog."""
    if obs is None or obs.empty:
        return {}
    df = obs.copy()
    df["valid"] = pd.to_datetime(df["valid"], utc=True)
    df["local"] = df["valid"].dt.tz_convert("Asia/Dubai").dt.tz_localize(None)
    vs_km = pd.to_numeric(df.get("vsby"), errors="coerce") * 1.609
    wx = df.get("wxcodes", pd.Series("", index=df.index)).fillna("").astype(str)
    toks = wx.map(_tokens)
    shallow = toks.map(lambda ts: any(t.lstrip("+-") in ("MIFG", "BCFG", "PRFG", "VCFG") for t in ts))
    fg = toks.map(lambda ts: any(t.lstrip("+-") in ("FG", "FZFG") for t in ts))
    dry = toks.map(lambda ts: any(d in t for t in ts for d in ("DU", "SA", "HZ", "FU", "SS", "DS", "VA")))
    dryish = toks.map(lambda ts: any(d in t for t in ts for d in ("DU", "SA", "FU", "SS", "DS", "VA")))
    df["fog"] = (fg & ~(vs_km >= 1.0)) | ((vs_km < 1.0) & ~dry)
    dd = (pd.to_numeric(df.get("tmpf"), errors="coerce") - pd.to_numeric(df.get("dwpf"), errors="coerce")) / 1.8
    wind = pd.to_numeric(df.get("sknt"), errors="coerce")
    hr = df["local"].dt.hour
    night = (hr >= from_h) | (hr <= to_h)
    df["pre"] = (~df["fog"] & night & (dd <= dd_max + 0.05) & ~(wind > wind_max) & ~dryish
                 & (shallow | (vs_km < vis_km - 0.05)))
    alarms = hits = onsets = detected = 0
    leads: List[float] = []
    ahead, clear = pd.Timedelta(hours=ahead_h), pd.Timedelta(hours=clear_h)
    for _, g in df.sort_values("local").groupby("station"):
        t = g["local"].to_list()
        fog_l, pre_l = g["fog"].to_list(), g["pre"].to_list()
        fog_times = [ti for ti, f in zip(t, fog_l) if f]
        last_fog = None
        starts: List[pd.Timestamp] = []
        run_start, run_last = None, None
        for ti, f, p in zip(t, fog_l, pre_l):
            if f:
                if last_fog is None or ti - last_fog > clear:
                    if fog_hours_ok(ti.hour):
                        onsets += 1
                        prior = [s_ for s_ in starts if ti - ahead <= s_ < ti]
                        if prior:
                            detected += 1
                            leads.append((ti - min(prior)).total_seconds() / 60)
                last_fog = ti
                run_start = run_last = None
                continue
            if p and not (last_fog is not None and ti - last_fog <= clear):
                if run_last is None or ti - run_last > pd.Timedelta(minutes=90):
                    run_start = ti
                    starts.append(ti)
                    alarms += 1
                    if any(run_start < ft <= run_start + ahead for ft in fog_times):
                        hits += 1
                run_last = ti
            else:
                run_start = run_last = None
    return {"rule": {"dd_max_c": dd_max, "wind_max_kt": wind_max, "vis_below_km": vis_km, "hours": [from_h, to_h],
                     "ahead_h": ahead_h},
            "alarms": alarms, "hits": hits, "precision": round(hits / alarms, 3) if alarms else None,
            "far": round(1 - hits / alarms, 3) if alarms else None,
            "fog_onsets": onsets, "detected": detected, "pod": round(detected / onsets, 3) if onsets else None,
            "median_lead_min": round(float(np.median(leads))) if leads else None}


def fog_hours_ok(hour: int) -> bool:
    return hour >= 20 or hour <= 10


def fetch_raw_observations(get: Callable, start: date, end: date) -> pd.DataFrame:
    """The METAR/SPECI rows of the eight airports, as IEM gives them (UTC times)."""
    frames = []
    for code in AIRPORTS:
        y = start
        while y <= end:
            y2 = min(end, date(y.year, 12, 31))
            r = robust_get(get, IEM, metar_url_params(code, y, y2), timeout=150, label=f"METAR {code} {y.year}")
            if getattr(r, "status_code", 0) == 200 and r.text.strip():
                lines = [l for l in r.text.splitlines() if l and not l.startswith("#")]
                if len(lines) > 1:
                    frames.append(pd.read_csv(io.StringIO("\n".join(lines)), na_values=["M"], keep_default_na=False, dtype=str))
            y = y2 + timedelta(days=1)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def fetch_observations(get: Callable, start: date, end: date) -> pd.DataFrame:
    raw = fetch_raw_observations(get, start, end)
    return label_events(raw) if not raw.empty else raw


# ---------------------------------------------------------------------------
# Archived forecasts → physics indices
# ---------------------------------------------------------------------------
def robust_get(get: Callable, url: str, params, timeout: int = 120, tries: int = 6, label: str = ""):
    """GET with retries: network timeouts, 429 (rate limit: wait a minute) and 5xx are retried with back-off.
    Returns the last response, or None if every attempt failed at the network level."""
    import time
    last = None
    for attempt in range(tries):
        try:
            r = get(url, params=params, timeout=timeout)
            last = r
            code = getattr(r, "status_code", 0)
            if code == 429:
                print(f"  {label}: rate limited, waiting 65 s", flush=True)
                time.sleep(65)
                continue
            if code >= 500:
                raise RuntimeError(f"HTTP {code}")
            return r
        except Exception as exc:
            wait = min(120, 10 * 2 ** attempt)
            print(f"  {label}: attempt {attempt + 1}/{tries} failed ({type(exc).__name__}); retry in {wait} s", flush=True)
            time.sleep(wait)
    return last


CHUNK_DAYS = 31      # one month per request keeps each answer small and fast
PAUSE_S = 2.0


def hist_url() -> str:
    key = os.getenv("OPEN_METEO_API_KEY", "").strip()
    return ("https://customer-historical-forecast-api.open-meteo.com/v1/forecast" if key
            else "https://historical-forecast-api.open-meteo.com/v1/forecast")


def fetch_forecasts(get: Callable, start: date, end: date, model: str = "best_match") -> pd.DataFrame:
    codes = list(AIRPORTS)
    lats = ",".join(str(AIRPORTS[c][2]) for c in codes)
    lons = ",".join(str(AIRPORTS[c][3]) for c in codes)
    key = os.getenv("OPEN_METEO_API_KEY", "").strip()
    import time
    frames = []
    a = start
    chunks = ok = 0
    while a <= end:
        b = min(end, a + timedelta(days=CHUNK_DAYS - 1))
        chunks += 1
        params = {"latitude": lats, "longitude": lons, "hourly": CORE + "," + EXTRA, "models": model,
                  "start_date": a.isoformat(), "end_date": b.isoformat(), "timezone": "Asia/Dubai"}
        if key:
            params["apikey"] = key
        label = f"forecasts {a}→{b}"
        r = robust_get(get, hist_url(), params, timeout=150, label=label)
        if getattr(r, "status_code", 0) == 400:
            params["hourly"] = CORE
            r = robust_get(get, hist_url(), params, timeout=150, label=label + " (core)")
        if getattr(r, "status_code", 0) != 200:
            print(f"  {label}: skipped (HTTP {getattr(r, 'status_code', 'none')})", flush=True)
        else:
            ok += 1
            data = r.json()
            data = data if isinstance(data, list) else [data]
            for code, block in zip(codes, data):
                h = block.get("hourly") or {}
                if not h.get("time"):
                    continue
                f = pd.DataFrame(h)
                f["station"] = code
                frames.append(f)
        a = b + timedelta(days=1)
        time.sleep(PAUSE_S)        # stay well under the free API's per-minute limit
    print(f"forecast chunks: {ok}/{chunks} received", flush=True)
    if chunks and ok < chunks * 0.6:
        raise SystemExit(f"Too few forecast chunks received ({ok}/{chunks}); try again later or with fewer --years.")
    if not frames:
        return pd.DataFrame()
    f = pd.concat(frames, ignore_index=True)
    f["hour"] = pd.to_datetime(f["time"])
    return f.drop(columns=["time"])


def air_url() -> str:
    key = os.getenv("OPEN_METEO_API_KEY", "").strip()
    return ("https://customer-air-quality-api.open-meteo.com/v1/air-quality" if key
            else "https://air-quality-api.open-meteo.com/v1/air-quality")


def fetch_cams(get: Callable, start: date, end: date) -> pd.DataFrame:
    """CAMS global surface dust (µg/m³) and aerosol optical depth at the airports (archive from Aug 2022)."""
    import time
    codes = list(AIRPORTS)
    key = os.getenv("OPEN_METEO_API_KEY", "").strip()
    frames, a = [], max(start, date(2022, 8, 1))
    while a <= end:
        b = min(end, a + timedelta(days=CHUNK_DAYS * 3 - 1))      # two variables only: bigger chunks are fine
        params = {"latitude": ",".join(str(AIRPORTS[c][2]) for c in codes), "longitude": ",".join(str(AIRPORTS[c][3]) for c in codes),
                  "hourly": "dust,aerosol_optical_depth", "domains": "cams_global",
                  "start_date": a.isoformat(), "end_date": b.isoformat(), "timezone": "Asia/Dubai"}
        if key:
            params["apikey"] = key
        r = robust_get(get, air_url(), params, timeout=150, label=f"CAMS {a}→{b}")
        if getattr(r, "status_code", 0) == 200:
            data = r.json()
            data = data if isinstance(data, list) else [data]
            for code, block in zip(codes, data):
                h = block.get("hourly") or {}
                if h.get("time"):
                    f = pd.DataFrame({"hour": pd.to_datetime(h["time"]), "cams_dust": h.get("dust"), "cams_aod": h.get("aerosol_optical_depth")})
                    f["station"] = code
                    frames.append(f)
        a = b + timedelta(days=1)
        time.sleep(PAUSE_S)
    if not frames:
        return pd.DataFrame(columns=["station", "hour", "cams_dust", "cams_aod"])
    return pd.concat(frames, ignore_index=True)


def add_cams(idx: pd.DataFrame, cams: pd.DataFrame) -> Tuple[pd.DataFrame, str]:
    """dust_i becomes wind + CAMS; the two parts are kept so their skill can be compared."""
    if cams is None or cams.empty or cams["cams_dust"].notna().sum() == 0:
        return idx, "wind"
    d = idx.merge(cams, on=["station", "hour"], how="left")
    d["dust_wind_i"] = d["dust_i"]
    d["dust_cams_i"] = d["cams_dust"].map(lambda c: terrain_ai.cams_dust_index(None if pd.isna(c) else float(c)))
    has = d["cams_dust"].notna()
    ws = d["ws10"] if "ws10" in d else pd.Series(None, index=d.index)
    d.loc[has, "dust_i"] = [terrain_ai.dust_combined(float(l), float(c), None if pd.isna(w) else float(w))[0]
                            for l, c, w in zip(d.loc[has, "dust_wind_i"], d.loc[has, "cams_dust"], ws[has])]
    return d.drop(columns=["cams_dust", "cams_aod"]), "wind+cams"


def _num(x, d=None):
    try:
        x = float(x)
        return d if math.isnan(x) else x
    except (TypeError, ValueError):
        return d


def indices(fc: pd.DataFrame, profiles: Dict[str, Dict]) -> pd.DataFrame:
    """Run terrain_ai on every archived forecast hour."""
    rows = []
    for rec in fc.to_dict("records"):
        fp = profiles[rec["station"]]
        g = lambda k, d=None: _num(rec.get(k), d)
        t2, rh, ws, wd = g("temperature_2m", 30.0), g("relative_humidity_2m", 50.0), g("windspeed_10m", 0.0), g("winddirection_10m", 0.0)
        v = {"t2": t2, "td2": g("dew_point_2m"), "rh2": rh, "ws10": ws, "wd10": wd, "gust": g("windgusts_10m", ws),
             "cape": g("cape", 0.0), "cin": g("convective_inhibition", 0.0), "li": g("lifted_index"), "pbl": g("boundary_layer_height"),
             "tcwv": g("total_column_integrated_water_vapour"), "rh925": g("relative_humidity_925hPa", rh),
             "rh850": g("relative_humidity_850hPa", 50.0), "rh700": g("relative_humidity_700hPa", 50.0), "rh500": g("relative_humidity_500hPa", 50.0),
             "ws925": g("windspeed_925hPa", ws * 1.5), "wd925": g("winddirection_925hPa", wd), "ws850": g("windspeed_850hPa", ws * 1.6),
             "wd850": g("winddirection_850hPa", wd), "ws700": g("windspeed_700hPa", ws * 1.8), "wd700": g("winddirection_700hPa", wd),
             "cloud_low": g("cloudcover_low", 0.0), "cloud_mid": g("cloudcover_mid", 0.0), "vis": g("visibility"),
             "soil": g("soil_moisture_0_to_1cm"), "precip_prob": g("precipitation_probability", None)}
        if v["precip_prob"] is None:   # archived runs rarely keep the probability: derive a proxy from the amount
            pr = g("precipitation", 0.0)
            v["precip_prob"] = 0.0 if pr <= 0 else min(80.0, 25 + 40 * pr)
        # same mountain flow as the site (terrain_flow), so the calibration is trained on the index the site shows
        v.update({"t925": g("temperature_925hPa"), "t850": g("temperature_850hPa"), "t700": g("temperature_700hPa")})
        flow = terrain_flow.evaluate(fp, v)
        if flow["lee"].get("active"):
            v["ws10"], v["gust"], v["downslope"] = flow["lee"]["wind"], flow["lee"]["gust"], True
            ws = v["ws10"]
        v["lift"] = flow["lift"]
        hour = pd.Timestamp(rec["hour"])
        v["when"] = hour                  # season of the sea temperature for the fog physics (climatology here)
        res = terrain_ai.evaluate(fp, v, hour.hour, hour.month)
        rows.append({"station": rec["station"], "hour": hour, "storm_i": res["storm"],
                     "rain_i": terrain_ai.rain_prob(res["storm"], v["precip_prob"], res["kous_drizzle"], fp["lat"], fp["lon"]),
                     "fog_i": res["fog"], "dust_i": res["shamal"], "kous_i": res["kous"], "ws10": ws, "cls": terrain_ai.station_class(fp)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Calibration and verification
# ---------------------------------------------------------------------------
def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 0.005, 0.995)
    return np.log(p / (1 - p))


def design(index: np.ndarray, cls: np.ndarray) -> np.ndarray:
    x = _logit(np.asarray(index, float) / 100.0)
    return np.column_stack([np.ones_like(x), x, (cls == "inland").astype(float), (cls == "east").astype(float)])


def fit_logistic(X: np.ndarray, y: np.ndarray, prior: np.ndarray, lam: float, iters: int = 50) -> np.ndarray:
    """Penalised IRLS: maximise log-likelihood − lam/2 · ||w − prior||² (prior = identity mapping)."""
    w = prior.astype(float).copy()
    for _ in range(iters):
        z = X @ w
        p = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
        g = X.T @ (y - p) - lam * (w - prior)
        Hm = (X * (p * (1 - p))[:, None]).T @ X + lam * np.eye(len(w))
        step = np.linalg.solve(Hm, g)
        w += step
        if np.max(np.abs(step)) < 1e-6:
            break
    return w


def predict(w, index, cls) -> np.ndarray:
    z = design(index, cls) @ np.asarray(w, float)
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2)) if len(y) else float("nan")


def reliability(p: np.ndarray, y: np.ndarray, bins: int = 10) -> List[Dict]:
    out = []
    edges = np.linspace(0, 1, bins + 1)
    for a, b in zip(edges[:-1], edges[1:]):
        m = (p >= a) & (p < b if b < 1 else p <= b)
        if m.sum() >= 5:
            out.append({"p": round(float(p[m].mean()), 3), "obs": round(float(y[m].mean()), 3), "n": int(m.sum())})
    return out


def contingency(p: np.ndarray, y: np.ndarray, thr: float) -> Dict:
    f = p >= thr
    hits, miss, fa = int((f & (y == 1)).sum()), int((~f & (y == 1)).sum()), int((f & (y == 0)).sum())
    pod = hits / (hits + miss) if hits + miss else float("nan")
    far = fa / (hits + fa) if hits + fa else float("nan")
    csi = hits / (hits + miss + fa) if hits + miss + fa else float("nan")
    return {"pod": round(pod, 3), "far": round(far, 3), "csi": round(csi, 3)}


def best_threshold(p: np.ndarray, y: np.ndarray) -> float:
    cands = np.linspace(0.05, 0.8, 16)
    scores = [contingency(p, y, t)["csi"] for t in cands]
    scores = [-1 if s != s else s for s in scores]
    return float(cands[int(np.argmax(scores))])


def to_windows(data: pd.DataFrame, hours: int = 6) -> pd.DataFrame:
    """Event verification over time windows (00-06, 06-12, 12-18, 18-24 local), as forecast centres do for
    convective and visibility events: observed = the event happened at least once in the window,
    forecast = the highest index in the window. A storm forecast at 15:00 that arrives at 16:00 is a hit."""
    if hours <= 1:
        return data
    d = data.copy()
    d["hour"] = d["hour"].dt.floor(f"{hours}h")
    agg = {c: "max" for c in d.columns if c in PHENOMENA or c.endswith("_i")}
    agg["cls"] = "first"
    return d.groupby(["station", "hour"], as_index=False).agg(agg)


def auc(score: np.ndarray, y: np.ndarray) -> Optional[float]:
    """Area under the ROC curve: 0.5 = no discrimination, 1 = perfect (rank formulation, ties averaged)."""
    y = np.asarray(y, float)
    n1, n0 = int(y.sum()), int(len(y) - y.sum())
    if n1 == 0 or n0 == 0:
        return None
    r = pd.Series(np.asarray(score, float)).rank(method="average").to_numpy()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def best_lag(data: pd.DataFrame, ph: str, lags=range(-3, 4)) -> Dict:
    """Does the index discriminate best when shifted in time? A best lag far from 0 means a timing problem."""
    out = {}
    d = data.sort_values(["station", "hour"])
    for lag in lags:
        sh = d.groupby("station")[f"{ph}_i"].shift(lag)
        m = sh.notna() & d[ph].notna()
        a = auc(sh[m].to_numpy(), d.loc[m, ph].to_numpy())
        if a is not None:
            out[lag] = round(a, 3)
    lag = max(out, key=out.get) if out else 0
    return {"best": lag, "auc_by_lag": out}


USE_MIN_BSS = 0.02
CV_FOLDS = 5
USE_MIN_EVENTS = 30


def train(data: pd.DataFrame, split: float = 0.7, window_h: int = 1) -> Dict:
    """data: station, hour, cls, <ph>_i (index 0-100) and <ph> (0/1). window_h > 1 verifies over time windows."""
    lags = {ph: best_lag(data, ph) for ph in PHENOMENA} if window_h > 1 else {}
    data = to_windows(data, window_h)
    data = data.sort_values("hour").reset_index(drop=True)
    # Blocked cross-validation by calendar month: every month is predicted by a model that never saw it,
    # and every season (fog winters, storm summers) is tested, unlike a single cut in time.
    months = data["hour"].dt.year * 12 + data["hour"].dt.month
    fold = (months % CV_FOLDS).to_numpy()
    prior = np.array([0.0, 1.0, 0.0, 0.0])
    res = {}
    for ph in PHENOMENA:
        col, idx = ph, f"{ph}_i"
        ok_ = data[col].notna() & data[idx].notna()
        d = data[ok_]
        f_ = fold[ok_.to_numpy()]
        y = d[col].to_numpy(float)
        cls = d["cls"].to_numpy()
        oof, clim_v = np.zeros(len(d)), np.zeros(len(d))
        for k in range(CV_FOLDS):
            tr_, te_ = f_ != k, f_ == k
            if not te_.any():
                continue
            ev_k = int(y[tr_].sum())
            w_k = fit_logistic(design(d[idx][tr_], cls[tr_]), y[tr_], prior, 4.0 + 400.0 / max(ev_k, 1))
            oof[te_] = predict(w_k, d[idx][te_], cls[te_])
            clim_v[te_] = y[tr_].mean() if tr_.any() else 0.0
        raw = np.clip(d[idx].to_numpy(float) / 100, 0, 1)
        ev_all = int(y.sum())
        b_raw, b_cal, b_cli = brier(raw, y), brier(oof, y), brier(clim_v, y)
        bss_cal = round(1 - b_cal / b_cli, 3) if b_cli > 0 else None
        thr = best_threshold(oof, y) if ev_all >= 5 else 0.4
        w_all = fit_logistic(design(d[idx], cls), y, prior, 4.0 + 400.0 / max(ev_all, 1))
        a_ = auc(raw, y)
        res[ph] = {
            "coef": [round(float(x), 4) for x in w_all], "threshold": round(thr, 3),
            "n_train": int(len(y)), "n_test": int(len(y)), "events_train": ev_all, "events_test": ev_all,
            "events_total": ev_all, "base_rate": round(float(y.mean()) if len(y) else 0.0, 5),
            "auc": round(a_, 3) if a_ is not None else None,
            "lag": lags.get(ph),
            "auc_parts": ({k_: (round(auc(np.clip(d[c_].to_numpy(float) / 100, 0, 1), y), 3) if auc(np.clip(d[c_].to_numpy(float) / 100, 0, 1), y) is not None else None)
                           for k_, c_ in (("wind", "dust_wind_i"), ("cams", "dust_cams_i")) if c_ in d}
                          if ph == "dust" else None),
            # the site only uses a calibration that has proven itself on months it never saw
            "use": bool(bss_cal is not None and bss_cal >= USE_MIN_BSS and ev_all >= USE_MIN_EVENTS),
            "test": {
                "brier_raw": round(b_raw, 5), "brier_cal": round(b_cal, 5), "brier_clim": round(b_cli, 5),
                "bss_raw": round(1 - b_raw / b_cli, 3) if b_cli > 0 else None,
                "bss_cal": bss_cal,
                "raw": contingency(raw, y, 0.5), "cal": contingency(oof, y, thr),
                # what each issue line would give on the months the fit never saw (the site's WARN_MIN_CHANCE)
                "cal_by_line": {f"{int(round(t_ * 100))}": contingency(oof, y, t_)
                                for t_ in (0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5)},
                "reliability_raw": reliability(raw, y), "reliability_cal": reliability(oof, y),
            },
            "by_class": {c: {"events": int(y[cls == c].sum()), "hours": int((cls == c).sum())} for c in CLASSES},
        }
    return {"split_at": f"cv{CV_FOLDS}", "cv_folds": CV_FOLDS, "window_h": window_h, "results": res}


def usable(cal: Optional[Dict], ph: str) -> bool:
    try:
        r = cal["results"][ph]
    except (TypeError, KeyError):
        return False
    if ph == "fog" and cal.get("fog_index") != terrain_ai.FOG_INDEX_VERSION:
        return False              # trained on another fog index: its coefficients do not fit this one
    if "use" in r:
        return bool(r["use"])
    t = r.get("test", {})        # older files: same rule
    return (t.get("bss_cal") or -1) >= USE_MIN_BSS and r.get("events_test", 0) >= USE_MIN_EVENTS


def apply(cal: Optional[Dict], ph: str, index: float, cls: str) -> float:
    """Calibrated probability (0-100) for one value; identity when no calibration is available."""
    if not usable(cal, ph):
        return index
    w = cal["results"][ph]["coef"]
    return float(predict(w, np.array([index]), np.array([cls]))[0] * 100)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    import requests
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=float, default=4.0)
    ap.add_argument("--out", default="calibration.json")
    ap.add_argument("--model", default="best_match")
    ap.add_argument("--window", type=int, default=6, help="verification window in hours (1 = hour by hour)")
    a = ap.parse_args(argv)
    end = (datetime.now(timezone.utc) - timedelta(days=2)).date()
    start = max(date(2022, 1, 1), end - timedelta(days=int(365 * a.years)))
    print(f"period {start} → {end}", flush=True)
    raw_obs = fetch_raw_observations(requests.get, start, end)
    obs = label_events(raw_obs) if not raw_obs.empty else raw_obs
    print(f"observations: {len(obs)} airport-hours", flush=True)
    pre = precursor_skill(raw_obs)
    if pre:
        print(f"fog precursors: {pre['alarms']} alarms, precision {pre['precision']}, "
              f"fog onsets {pre['fog_onsets']} detected {pre['pod']}, median lead {pre['median_lead_min']} min", flush=True)
    fc = fetch_forecasts(requests.get, start, end, a.model)
    print(f"forecasts: {len(fc)} airport-hours", flush=True)
    if obs.empty or fc.empty:
        print("no data, calibration not written")
        return 1
    try:
        dem = terrain_ai.fetch_dem(lambda u, timeout=20: requests.get(u, timeout=timeout))
    except Exception:
        dem = None
    profiles = {c: terrain_ai.fingerprint(c, AIRPORTS[c][2], AIRPORTS[c][3], KINDS[c], None, dem) for c in AIRPORTS}
    idx = indices(fc, profiles)
    cams = fetch_cams(requests.get, start, end)
    print(f"CAMS dust: {cams['cams_dust'].notna().sum() if not cams.empty else 0} airport-hours", flush=True)
    idx, dust_inputs = add_cams(idx, cams)
    data = idx.merge(obs, on=["station", "hour"], how="inner")
    print(f"matched: {len(data)} airport-hours", flush=True)
    out = train(data, window_h=a.window)
    out["dust_inputs"] = dust_inputs
    out["fog_index"] = terrain_ai.FOG_INDEX_VERSION
    out["fog_precursor"] = pre
    out.update({"trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "period": [str(start), str(end)],
                "model": a.model, "airports": {c: AIRPORTS[c][:2] for c in AIRPORTS}, "dem": dem is not None,
                "classes": {c: terrain_ai.station_class(profiles[c]) for c in AIRPORTS}})
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    for ph, r in out["results"].items():
        t = r["test"]
        lag = (r.get("lag") or {}).get("best")
        if r.get("auc_parts"):
            print(f"       dust AUC by source: wind only {r['auc_parts'].get('wind')} · CAMS only {r['auc_parts'].get('cams')} · combined {r['auc']}")
        print(f"{ph:6s} windows with event {r['events_total']:5d}  AUC {r['auc']}  BSS raw {t['bss_raw']}  cal {t['bss_cal']}  "
              f"CSI {t['cal']['csi']}  best lag {lag} h  {'USED' if r['use'] else 'not used (skill too low)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
