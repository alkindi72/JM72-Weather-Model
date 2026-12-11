"""AI weather lab: verify AI and physics models against UAE observations,
and build a self-learning blended forecast.

Pure functions (no Streamlit).

Data
- Observations: routine METAR from the Iowa Environmental Mesonet archive
  (network AE__ASOS), temperature/dew point in °F and wind in knots.
- Forecasts: Open-Meteo Previous Runs API, the value each model predicted
  24 h before the valid time (``*_previous_day1``).
"""

from __future__ import annotations

import io
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

AIRPORTS = {
    # ICAO: (name_ar, name_en, lat, lon)
    "OMDB": ("مطار دبي الدولي", "Dubai Intl", 25.2539, 55.3656),
    "OMAA": ("مطار زايد الدولي", "Zayed Intl", 24.433, 54.6511),
    "OMAD": ("مطار البطين", "Al Bateen", 24.4283, 54.4581),
    "OMSJ": ("مطار الشارقة", "Sharjah Intl", 25.3286, 55.5172),
    "OMDW": ("مطار آل مكتوم", "Al Maktoum Intl", 24.897, 55.161),
    "OMRK": ("مطار رأس الخيمة", "Ras Al Khaimah Intl", 25.6135, 55.9388),
    "OMFJ": ("مطار الفجيرة", "Fujairah Intl", 25.1122, 56.324),
    "OMAL": ("مطار العين", "Al Ain Intl", 24.2617, 55.6092),
}

MODELS = {
    # id: (label, kind, colour)
    "ecmwf_aifs025_single": ("ECMWF AIFS", "ai", "#7c3aed"),
    "ecmwf_ifs025": ("ECMWF IFS", "physics", "#dc2626"),
    "gfs_seamless": ("NOAA GFS", "physics", "#2563eb"),
    "icon_seamless": ("DWD ICON", "physics", "#059669"),
}
VARS = {"temp": "temperature_2m", "dew": "dew_point_2m", "wind": "wind_speed_10m"}
VERIFY_HOURS = (0, 6, 12, 18)  # synoptic hours: AIFS is 6-hourly, so compare where every model has real output


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
def parse_iem(text: str) -> pd.DataFrame:
    """IEM asos.py CSV (format=onlycomma, missing=M) -> station, time(UTC hour), temp, dew (°C), wind (km/h)."""
    lines = [l for l in text.splitlines() if l and not l.startswith("#")]
    if len(lines) < 2:
        return pd.DataFrame(columns=["station", "time", "temp", "dew", "wind"])
    df = pd.read_csv(io.StringIO("\n".join(lines)), na_values=["M", "T"])
    df = df.rename(columns={"valid": "time"})
    df["time"] = pd.to_datetime(df["time"])
    out = pd.DataFrame({
        "station": df["station"],
        "time": df["time"],
        "temp": (pd.to_numeric(df.get("tmpf"), errors="coerce") - 32) * 5 / 9,
        "dew": (pd.to_numeric(df.get("dwpf"), errors="coerce") - 32) * 5 / 9,
        "wind": pd.to_numeric(df.get("sknt"), errors="coerce") * 1.852,
    })
    # keep the report closest to each whole hour
    out["hour"] = out["time"].dt.round("h")
    out["gap"] = (out["time"] - out["hour"]).abs()
    out = out[out["gap"] <= pd.Timedelta(minutes=20)].sort_values("gap")
    out = out.drop_duplicates(["station", "hour"]).drop(columns=["time", "gap"]).rename(columns={"hour": "time"})
    return out.sort_values(["station", "time"]).reset_index(drop=True)


def parse_open_meteo(blocks: List[Dict], stations: List[str], suffix: str = "") -> pd.DataFrame:
    """Open-Meteo multi-location hourly JSON -> station, time, temp, dew, wind.

    ``suffix`` is appended to every variable name (e.g. '_previous_day1')."""
    frames = []
    for code, b in zip(stations, blocks):
        h = (b or {}).get("hourly") or {}
        if not h.get("time"):
            continue
        frame = {"station": code, "time": pd.to_datetime(h["time"])}
        for key, var in VARS.items():
            frame[key] = pd.to_numeric(pd.Series(h.get(var + suffix) or [None] * len(h["time"])), errors="coerce")
        frames.append(pd.DataFrame(frame))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["station", "time", *VARS])


# --------------------------------------------------------------------------
# Verification
# --------------------------------------------------------------------------
def pair(obs: pd.DataFrame, fc: Dict[str, pd.DataFrame], var: str = "temp") -> pd.DataFrame:
    """Wide table: station, time, obs, one column per model (only synoptic hours, all present)."""
    base = obs[["station", "time", var]].rename(columns={var: "obs"})
    for m, f in fc.items():
        if f is None or f.empty:
            continue
        base = base.merge(f[["station", "time", var]].rename(columns={var: m}), on=["station", "time"], how="inner")
    base = base[base["time"].dt.hour.isin(VERIFY_HOURS)].dropna()
    return base.reset_index(drop=True)


def scores(p: pd.DataFrame, models: List[str]) -> pd.DataFrame:
    rows = []
    for m in models:
        if m not in p:
            continue
        e = p[m] - p["obs"]
        rows.append({"model": m, "mae": float(e.abs().mean()), "bias": float(e.mean()),
                     "rmse": float(np.sqrt((e ** 2).mean())), "n": int(e.size)})
    return pd.DataFrame(rows).sort_values("mae").reset_index(drop=True)


def daily_mae(p: pd.DataFrame, models: List[str]) -> pd.DataFrame:
    d = p.assign(day=p["time"].dt.normalize())
    out = {}
    for m in models:
        if m in p:
            out[m] = (d[m] - d["obs"]).abs().groupby(d["day"]).mean()
    return pd.DataFrame(out)


def station_winners(p: pd.DataFrame, models: List[str]) -> pd.DataFrame:
    rows = []
    for st, part in p.groupby("station"):
        maes = {m: float((part[m] - part["obs"]).abs().mean()) for m in models if m in part}
        if not maes:
            continue
        best = min(maes, key=maes.get)
        rows.append({"station": st, "best": best, **{f"mae_{m}": v for m, v in maes.items()}})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Self-learning blend
# --------------------------------------------------------------------------
def fit_weights(train: pd.DataFrame, models: List[str], shrink: float = 0.3) -> Tuple[Dict[str, float], Dict[str, float]]:
    """Inverse-MSE weights after removing each model's bias. ``shrink`` pulls weights
    toward equal so one lucky week does not dominate."""
    models = [m for m in models if m in train]
    bias, mse = {}, {}
    for m in models:
        e = train[m] - train["obs"]
        bias[m] = float(e.mean()) if len(e) else 0.0
        mse[m] = float(((e - bias[m]) ** 2).mean()) if len(e) else 1.0
    inv = {m: 1 / max(mse[m], 0.05) for m in models}
    tot = sum(inv.values()) or 1
    raw = {m: inv[m] / tot for m in models}
    eq = 1 / max(len(models), 1)
    w = {m: (1 - shrink) * raw[m] + shrink * eq for m in models}
    return w, bias


def apply_blend(row_or_df, weights: Dict[str, float], bias: Dict[str, float]):
    return sum(weights[m] * (row_or_df[m] - bias.get(m, 0.0)) for m in weights)


def walk_forward(p: pd.DataFrame, models: List[str], train_days: int = 14, min_train: int = 7) -> pd.DataFrame:
    """For every day with enough history, learn per-station weights from the
    previous ``train_days`` days only, then forecast that day. Returns rows with
    the blended prediction so it can be scored like any model."""
    p = p.assign(day=p["time"].dt.normalize())
    days = sorted(p["day"].unique())
    out = []
    for i, d in enumerate(days):
        past = [x for x in days[max(0, i - train_days):i]]
        if len(past) < min_train:
            continue
        test = p[p["day"] == d]
        train_all = p[p["day"].isin(past)]
        for st, part in test.groupby("station"):
            tr = train_all[train_all["station"] == st]
            if len(tr) < 8:
                tr = train_all  # not enough local history: national weights
            w, b = fit_weights(tr, models)
            out.append(part.assign(blend=apply_blend(part, w, b)))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def current_weights(p: pd.DataFrame, models: List[str], train_days: int = 14) -> Dict[str, Tuple[Dict[str, float], Dict[str, float]]]:
    """Weights per station from the most recent ``train_days`` days (plus '_all')."""
    if p.empty:
        return {}
    cutoff = p["time"].max().normalize() - pd.Timedelta(days=train_days - 1)
    recent = p[p["time"] >= cutoff]
    out = {"_all": fit_weights(recent, models)}
    for st, part in recent.groupby("station"):
        if len(part) >= 8:
            out[st] = fit_weights(part, models)
    return out


def blend_forecast(fc_now: Dict[str, pd.DataFrame], weights: Dict, var: str = "temp") -> pd.DataFrame:
    """Apply today's learned weights to each model's current forecast."""
    wide = None
    for m, f in fc_now.items():
        if f is None or f.empty:
            continue
        part = f[["station", "time", var]].rename(columns={var: m})
        wide = part if wide is None else wide.merge(part, on=["station", "time"], how="inner")
    if wide is None or wide.empty:
        return pd.DataFrame()
    wide = wide.dropna()
    res = []
    for st, part in wide.groupby("station"):
        w, b = weights.get(st) or weights.get("_all") or ({}, {})
        w = {m: v for m, v in w.items() if m in part}
        if not w:
            continue
        tot = sum(w.values())
        w = {m: v / tot for m, v in w.items()}
        res.append(part.assign(blend=apply_blend(part, w, b)))
    return pd.concat(res, ignore_index=True) if res else pd.DataFrame()


def lab_summary(sc: pd.DataFrame, blend_mae: Optional[float], lang: str) -> Dict:
    ar = lang == "ar"
    if sc.empty:
        return {"headline": "لا تتوفر بيانات كافية للمقارنة." if ar else "Not enough data to compare.", "bullets": []}
    best = sc.iloc[0]
    label = MODELS[best["model"]][0]
    ai_row = sc[sc["model"] == "ecmwf_aifs025_single"]
    bullets = []
    if ar:
        head = f"أدق نموذج منفرد في الإمارات خلال الفترة: {label} بمتوسط خطأ {best['mae']:.2f}° في الحرارة."
    else:
        head = f"Most accurate single model in the UAE over the period: {label}, mean temperature error {best['mae']:.2f}°."
    if not ai_row.empty and best["model"] != "ecmwf_aifs025_single":
        r = ai_row.iloc[0]
        gap = r["mae"] - best["mae"]
        bullets.append(f"نموذج الذكاء الاصطناعي AIFS يأتي بعده بفارق {gap:.2f}° فقط." if ar
                       else f"The AI model AIFS trails by only {gap:.2f}°.")
    elif not ai_row.empty:
        bullets.append("نموذج الذكاء الاصطناعي AIFS يتصدر النماذج الفيزيائية التقليدية في الإمارات." if ar
                       else "The AI model AIFS beats the traditional physics models in the UAE.")
    for _, r in sc.iterrows():
        if abs(r["bias"]) >= 0.8:
            bullets.append(
                f"{MODELS[r['model']][0]} {'أدفأ' if r['bias'] > 0 else 'أبرد'} من الواقع بنحو {abs(r['bias']):.1f}° في المتوسط."
                if ar else f"{MODELS[r['model']][0]} runs {abs(r['bias']):.1f}° {'warm' if r['bias'] > 0 else 'cold'} on average."
            )
    if blend_mae is not None:
        gain = (best["mae"] - blend_mae) / best["mae"] * 100 if best["mae"] else 0
        if gain > 0:
            bullets.append(
                f"توقع 71wm ذاتي التعلم يخفض الخطأ إلى {blend_mae:.2f}°، أي أدق من أفضل نموذج منفرد بنحو {gain:.0f}٪ في اختبار على أيام لم يتعلم منها."
                if ar else f"The self-learning 71wm forecast cuts the error to {blend_mae:.2f}° — {gain:.0f}% better than the best single model on days it did not train on."
            )
        else:
            bullets.append(
                f"توقع 71wm ذاتي التعلم بمتوسط خطأ {blend_mae:.2f}°، قريب من أفضل نموذج ({best['mae']:.2f}°)، ويحتاج إلى أيام أكثر ليتفوق."
                if ar else f"The self-learning 71wm forecast averages {blend_mae:.2f}°, close to the best model ({best['mae']:.2f}°); it needs more days to pull ahead."
            )
    return {"headline": head, "bullets": bullets}
