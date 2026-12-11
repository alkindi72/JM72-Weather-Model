"""71wm learning engine: statistical post-processing of the forecast models.

What it learns, from the last ~45 days of observations at UAE airports:
- a bias for every model, variable (temperature, dew point, wind), lead time
  (day 1/2/3) and time of day (00/06/12/18 UTC, interpolated in between);
- how much to trust each model (blend weights), with recent days counting more
  (exponential decay);
- which blending method works best, chosen automatically by a fair
  walk-forward test: equal mean, inverse-error weights, or ridge regression.

It then corrects every station's forecast, transferring what it learned at
the airports to nearby stations with a distance-decayed weight, nudges the
first hours toward the latest observations, and turns a 51-member ensemble
into rain probabilities.

Pure functions, no Streamlit.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

AIRPORTS = {
    "OMDB": (25.2539, 55.3656), "OMAA": (24.433, 54.6511), "OMAD": (24.4283, 54.4581),
    "OMSJ": (25.3286, 55.5172), "OMDW": (24.897, 55.161), "OMRK": (25.6135, 55.9388),
    "OMFJ": (25.1122, 56.324), "OMAL": (24.2617, 55.6092),
}
MODELS = ("ecmwf_ifs", "gfs_seamless", "icon_seamless", "ecmwf_aifs025_single")
LEADS = (1, 2, 3)
BUCKETS = (0, 6, 12, 18)  # UTC
VARS = ("temp", "dew", "wind")
METHODS = ("mean", "invmse", "ridge")


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def km(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    p = math.pi / 180
    h = (math.sin((b[0] - a[0]) * p / 2) ** 2
         + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def rh_from(t, td):
    a, b = 17.625, 243.04
    return np.clip(100 * np.exp(a * td / (b + td) - a * t / (b + t)), 1, 100)


def dew_from(t, rh):
    a, b = 17.625, 243.04
    rh = np.clip(rh, 1, 100)
    g = np.log(rh / 100) + a * t / (b + t)
    return b * g / (a - g)


def bucket_profile(values: Dict[int, float]) -> List[float]:
    """Bias per synoptic bucket, filling gaps with the mean."""
    known = [v for v in values.values() if v is not None and not np.isnan(v)]
    fill = float(np.mean(known)) if known else 0.0
    return [float(values.get(b, fill)) if values.get(b) is not None and not np.isnan(values.get(b, np.nan)) else fill
            for b in BUCKETS]


def interp_bucket(profile: Sequence[float], hour_utc: float) -> float:
    """Circular linear interpolation between the four synoptic buckets."""
    pos = (hour_utc % 24) / 6.0
    i = int(pos) % 4
    f = pos - int(pos)
    return (1 - f) * profile[i] + f * profile[(i + 1) % 4]


def decay_weights(times: pd.Series, half_life_days: float = 10.0) -> np.ndarray:
    age = (times.max() - times).dt.total_seconds() / 86400.0
    return np.power(0.5, age.to_numpy() / half_life_days)


# --------------------------------------------------------------------------
# Training data
# --------------------------------------------------------------------------
def training_table(obs: pd.DataFrame, prev: Dict[Tuple[str, int], pd.DataFrame], var: str, lead: int) -> pd.DataFrame:
    """Wide table at synoptic hours: station, time, obs, one column per model."""
    base = obs[["station", "time", var]].rename(columns={var: "obs"}).dropna()
    models = []
    for (m, l), f in prev.items():
        if l != lead or f is None or f.empty or var not in f:
            continue
        part = f[["station", "time", var]].rename(columns={var: m}).dropna()
        base = base.merge(part, on=["station", "time"], how="left")
        models.append(m)
    base = base[base["time"].dt.hour.isin(BUCKETS)]
    keep = [m for m in models if base[m].notna().mean() > 0.6]
    base = base.dropna(subset=keep)
    return base[["station", "time", "obs", *keep]].reset_index(drop=True)


# --------------------------------------------------------------------------
# Fitting
# --------------------------------------------------------------------------
def fit_one(t: pd.DataFrame, models: List[str], method: str, half_life: float = 10.0,
            shrink: float = 0.25, ridge_lambda: float = 4.0) -> Dict:
    """Fit bias profiles and blend for one station (or the national pool)."""
    w_time = decay_weights(t["time"], half_life)
    hours = t["time"].dt.hour.to_numpy()
    bias = {}
    for m in models:
        e = (t[m] - t["obs"]).to_numpy()
        prof = {}
        for b in BUCKETS:
            sel = hours == b
            prof[b] = float(np.average(e[sel], weights=w_time[sel])) if sel.sum() >= 3 else None
        bias[m] = bucket_profile(prof)
    corrected = np.column_stack([
        t[m].to_numpy() - np.array([interp_bucket(bias[m], h) for h in hours]) for m in models
    ])
    y = t["obs"].to_numpy()
    if method == "mean":
        return {"method": method, "bias": bias, "weights": {m: 1 / len(models) for m in models}, "intercept": 0.0}
    if method == "invmse":
        mse = np.average((corrected - y[:, None]) ** 2, axis=0, weights=w_time)
        inv = 1 / np.maximum(mse, 0.05)
        w = inv / inv.sum()
        w = (1 - shrink) * w + shrink / len(models)
        return {"method": method, "bias": bias, "weights": dict(zip(models, map(float, w))), "intercept": 0.0}
    # ridge: y = c + sum b_m * corrected_m, shrunk toward the equal-weight mean
    X = corrected
    mu_x, mu_y = np.average(X, axis=0, weights=w_time), np.average(y, weights=w_time)
    Xc, yc = X - mu_x, y - mu_y
    W = np.diag(w_time)
    prior = np.full(len(models), 1 / len(models))
    A = Xc.T @ W @ Xc + ridge_lambda * np.eye(len(models))
    rhs = Xc.T @ W @ yc + ridge_lambda * prior
    beta = np.linalg.solve(A, rhs)
    c = float(mu_y - mu_x @ beta)
    return {"method": method, "bias": bias, "weights": dict(zip(models, map(float, beta))), "intercept": c}


def predict(fit: Dict, frame: pd.DataFrame) -> np.ndarray:
    hours = frame["time"].dt.hour.to_numpy()
    out = np.full(len(frame), fit["intercept"], dtype=float)
    for m, w in fit["weights"].items():
        corr = np.array([interp_bucket(fit["bias"][m], h) for h in hours])
        out += w * (frame[m].to_numpy() - corr)
    return out


def fit_all(t: pd.DataFrame, method: str, half_life: float = 10.0, min_rows: int = 24) -> Dict[str, Dict]:
    models = [c for c in t.columns if c not in ("station", "time", "obs")]
    if not models or len(t) < min_rows:
        return {}
    fits = {"_all": fit_one(t, models, method, half_life)}
    for st, part in t.groupby("station"):
        if len(part) >= min_rows:
            fits[st] = fit_one(part.reset_index(drop=True), models, method, half_life)
    return fits


# --------------------------------------------------------------------------
# Fair evaluation and automatic method choice
# --------------------------------------------------------------------------
def walk_forward(t: pd.DataFrame, method: str, test_days: int = 14, train_days: int = 30) -> pd.Series:
    """Errors of `method` on each of the last `test_days`, trained only on earlier days."""
    if t.empty:
        return pd.Series(dtype=float)
    t = t.assign(day=t["time"].dt.normalize())
    days = sorted(t["day"].unique())
    errs = []
    for d in days[-test_days:]:
        train = t[(t["day"] < d) & (t["day"] >= d - pd.Timedelta(days=train_days))].drop(columns="day")
        test = t[t["day"] == d].drop(columns="day")
        fits = fit_all(train, method)
        if not fits:
            continue
        for st, part in test.groupby("station"):
            fit = fits.get(st) or fits["_all"]
            errs.append(pd.Series(predict(fit, part) - part["obs"].to_numpy(), index=part.index))
    return pd.concat(errs) if errs else pd.Series(dtype=float)


def evaluate(t: pd.DataFrame) -> Dict:
    """MAE of every raw model and every method on the same test rows."""
    models = [c for c in t.columns if c not in ("station", "time", "obs")]
    res = {"raw": {}, "methods": {}}
    errs = {m: walk_forward(t, m) for m in METHODS}
    idx = None
    for e in errs.values():
        idx = e.index if idx is None else idx.intersection(e.index)
    if idx is None or len(idx) == 0:
        return res
    for m in models:
        res["raw"][m] = float((t.loc[idx, m] - t.loc[idx, "obs"]).abs().mean())
    for name, e in errs.items():
        res["methods"][name] = float(e.loc[idx].abs().mean())
    res["n"] = int(len(idx))
    res["best_method"] = min(res["methods"], key=res["methods"].get)
    res["best_raw"] = min(res["raw"], key=res["raw"].get) if res["raw"] else None
    return res


def learn(obs: pd.DataFrame, prev: Dict[Tuple[str, int], pd.DataFrame]) -> Dict:
    """Train everything. Returns {var: {lead: {"fits":..., "eval":..., "method":...}}}."""
    out: Dict = {}
    for var in VARS:
        out[var] = {}
        for lead in LEADS:
            t = training_table(obs, prev, var, lead)
            if t.empty or len(t) < 48:
                continue
            ev = evaluate(t) if lead == 1 else {}
            method = ev.get("best_method") or out[var].get(1, {}).get("method") or "invmse"
            fits = fit_all(t[t["time"] >= t["time"].max() - pd.Timedelta(days=30)], method)
            if fits:
                out[var][lead] = {"fits": fits, "eval": ev, "method": method, "models": list(fits["_all"]["weights"])}
    return out


# --------------------------------------------------------------------------
# Applying what was learned
# --------------------------------------------------------------------------
def _blend_fit(fits: Dict, lat: float, lon: float, scale_km: float = 60.0) -> Tuple[Dict, float, str]:
    """Nearest airport's fit and how much to trust it at this distance (rest: national)."""
    best, dist = None, 1e9
    for code, pos in AIRPORTS.items():
        if code in fits:
            d = km((lat, lon), pos)
            if d < dist:
                best, dist = code, d
    if best is None:
        return fits["_all"], 0.0, "_all"
    return fits[best], math.exp(-dist / scale_km), best


def correction(learned: Dict, var: str, lead: int, lat: float, lon: float, hour_utc: float) -> Optional[Dict]:
    """Per-model bias, blend weights and intercept for one place and time."""
    node = learned.get(var, {}).get(min(max(lead, 1), 3)) or learned.get(var, {}).get(1)
    if not node:
        return None
    fits = node["fits"]
    local, w_local, _ = _blend_fit(fits, lat, lon)
    nat = fits["_all"]
    models = [m for m in nat["weights"] if m in local["weights"]]
    bias = {m: w_local * interp_bucket(local["bias"][m], hour_utc) + (1 - w_local) * interp_bucket(nat["bias"][m], hour_utc)
            for m in models}
    weights = {m: w_local * local["weights"][m] + (1 - w_local) * nat["weights"][m] for m in models}
    intercept = w_local * local["intercept"] + (1 - w_local) * nat["intercept"]
    return {"bias": bias, "weights": weights, "intercept": intercept, "method": node["method"]}


def blend_values(values: Dict[str, float], corr: Optional[Dict]) -> Optional[float]:
    """Corrected blend of the models that are present; falls back to the plain mean."""
    vals = {m: v for m, v in values.items() if v is not None and not (isinstance(v, float) and math.isnan(v))}
    if not vals:
        return None
    if not corr:
        return float(np.mean(list(vals.values())))
    present = [m for m in vals if m in corr["weights"]]
    if not present:
        return float(np.mean(list(vals.values())))
    w = np.array([corr["weights"][m] for m in present])
    if corr["method"] != "ridge" or len(present) < len(corr["weights"]):
        # renormalise when a model is missing (ridge weights are only valid as a full set)
        w = np.abs(w) / max(np.abs(w).sum(), 1e-6)
        icpt = 0.0
    else:
        icpt = corr["intercept"]
    return float(icpt + sum(wi * (vals[m] - corr["bias"].get(m, 0.0)) for wi, m in zip(w, present)))


def nudge(value: float, residual: Optional[float], hours_ahead: float, dist_km: float, horizon_h: float = 6.0,
          scale_km: float = 50.0) -> float:
    """Pull the first hours toward the latest observation (fades with time and distance)."""
    if residual is None or hours_ahead > horizon_h or hours_ahead < -1:
        return value
    return value + residual * max(0.0, 1 - max(hours_ahead, 0) / horizon_h) * math.exp(-dist_km / scale_km)


# --------------------------------------------------------------------------
# Ensemble rain probability
# --------------------------------------------------------------------------
def ensemble_rain_prob(hourly: Dict, threshold_mm: float = 0.2, window_h: int = 3) -> pd.DataFrame:
    """Share of members (in %) with at least `threshold_mm` in a `window_h`-hour window."""
    times = pd.to_datetime(hourly.get("time") or [])
    keys = [k for k in hourly if k.startswith("precipitation")]
    if not len(times) or not keys:
        return pd.DataFrame(columns=["time", "prob", "members"])
    arr = np.array([[v if v is not None else 0.0 for v in hourly[k]] for k in keys], dtype=float)
    roll = pd.DataFrame(arr.T).rolling(window_h, min_periods=1, center=True).sum().to_numpy()
    prob = (roll >= threshold_mm).mean(axis=1) * 100
    return pd.DataFrame({"time": times, "prob": prob, "members": len(keys)})


def summary(learned: Dict, lang: str) -> Dict:
    """Plain-language report of what the engine learned (lead day 1)."""
    ar = lang == "ar"
    names = {"temp": ("الحرارة", "temperature"), "dew": ("نقطة الندى", "dew point"), "wind": ("الرياح", "wind")}
    methods = {"mean": ("المتوسط المصحَّح", "corrected mean"), "invmse": ("أوزان الدقة", "accuracy weights"),
               "ridge": ("انحدار ريدج", "ridge regression")}
    rows = []
    for var in VARS:
        ev = learned.get(var, {}).get(1, {}).get("eval") or {}
        if not ev.get("methods"):
            continue
        best_raw = min(ev["raw"].values())
        mine = ev["methods"][ev["best_method"]]
        gain = (best_raw - mine) / best_raw * 100 if best_raw else 0.0
        rows.append({"var": var, "label": names[var][0 if ar else 1], "best_raw_model": ev["best_raw"],
                     "best_raw": best_raw, "learned": mine, "gain": gain,
                     "method": methods[ev["best_method"]][0 if ar else 1], "n": ev.get("n", 0),
                     "methods": ev["methods"], "raw": ev["raw"]})
    return {"rows": rows}
