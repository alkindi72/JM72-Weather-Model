"""Mountain flow over the Hajar: downslope winds in the lee and forced lift on the windward side.

Global models smooth the Hajar into a low hill a few hundred metres high, so they miss two things seen every season:

1. With westerly or northwesterly flow, the air that crosses the crest comes down the eastern slopes and reaches
   Fujairah, Kalba, Khor Fakkan and Dibba much stronger than the models give (often about twice the wind on the
   west side).
2. With an active easterly, the moist air off the Gulf of Oman is pushed up the eastern slopes. Once it is lifted
   past its condensation level it builds low cloud and cumulus, and with instability it can set off showers.

Both are computed ahead of time from the model atmosphere (wind and temperature at 925, 850 and 700 hPa, the 2 m dew
point, CIN, CAPE) and the real height of the terrain. Live observations are not used.

Downslope wind (lee side)
  N    Brunt-Vaisala frequency from the potential temperature between 925 and 850 hPa: how strongly the air
       resists being moved up or down. N^2 = (g / theta) * d(theta)/dz.
  h    barrier height: the ridge top upwind of the point minus the point's own height (elevation tiles).
  U    wind across the ridge at about crest height (925-850 hPa), the part blowing toward the point.
  M = N*h/U   (the inverse Froude number). This one number decides how air crosses a ridge:
       M < 0.5    weak mountain waves; the lee speeds up by about N*h (linear theory, Smith 1980).
       0.7 - 1.6  the waves break over the crest and the flow behaves like water over a weir: it turns
                  supercritical and rushes down the lee slope, with a hydraulic jump further out (Long 1954,
                  Smith 1985, Durran 1986). Lee winds of 2-3 times the upstream wind are normal in this range.
       M > 1.6    most of the low air is blocked and goes around the ridge; only the layer above the dividing
                  height crosses, so the gain in the lee fades.
  Lee wind = A(M) * U across the ridge (plus the along-ridge part), brought down to 10 m and faded with distance
  from the crest. The site keeps the models' wind when it is stronger than this estimate.

Forced lift (windward side)
  A parcel moving at U toward a ridge, in air of stability N, can rise about U/N before it stops (Sheppard 1956).
  Lift = min(ridge height above the upwind ground, U/N). The air saturates once the lift reaches its condensation
  level, about 125 m per degree of dew-point depression. Lift beyond that is cloud depth. When the energy of the
  flow, U^2/2 in J/kg, is larger than the CIN, the forced lift also breaks the cap, and with CAPE the cloud can grow
  into cumulus and showers.

Pure Python (numpy only for building the ridge table). No Streamlit, no network.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

G = 9.81
KMH = 3.6
# typical heights of the pressure levels over the UAE in winter (m). Close enough for a stability estimate.
LEVEL_Z = {925: 800.0, 850: 1520.0, 700: 3150.0}

# ---- constants (each is a physical choice, documented here so it can be tuned) ------------------------------------
A_MAX = 2.0          # lee amplification in the breaking / hydraulic range. 2D numerical runs give 2-3 (Durran 1986,
                     # Miller & Durran 1991); the Hajar is a finite ridge with gaps, so the low end is taken.
SURFACE = 0.75       # 10 m wind / wind in the downslope jet a few hundred metres up, over rough ground (log law)
LEE_FULL_KM = 20.0   # full effect up to this distance downwind of the ridge top
LEE_DECAY_KM = 15.0  # then the gain fades with this e-folding distance
BLEND = 0.8          # share of the physics estimate used when it beats the models (the models resolve part of it)
GUST_FACTOR = 1.3    # gust / mean wind in the downslope flow (Fujairah 19 Dec 2026: 23-27 kt with no gust group)
MIN_BARRIER_M = 250.0
MIN_CROSS_MS = 4.0   # below this the flow across the ridge is too weak to matter (about 15 km/h)
N_MIN, N_MAX = 0.004, 0.025
RAY_KM = 40.0        # how far upwind / downwind the ridge is looked for
SECTOR_DEG = 10
LCL_M_PER_C = 125.0  # height of the condensation level per degree of dew-point depression
WINDWARD_KM = 30.0   # forced lift counts up to this distance before the ridge top
LEE_SIDES = ("east",)  # downslope wind is applied on the east side of the Hajar (west/northwest flow) only, for now.
                       # The same physics gives easterly downslope winds on the west side (Ras Al Khaimah, Al Dhaid);
                       # that is left off until it has been checked against those airports.


def _ok(x) -> bool:
    return x is not None and x == x


def _c(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x != x else max(lo, min(hi, x))


def _angdiff(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def theta(t_c: float, p_hpa: float) -> float:
    """Potential temperature (K) of air at t_c (°C) and p_hpa."""
    return (t_c + 273.15) * (1000.0 / p_hpa) ** 0.2857


# ---------------------------------------------------------------------------
# Ridge table from the elevation tiles (built once per point, stored in the terrain fingerprint)
# ---------------------------------------------------------------------------
def ridge_table(dem_many, lon: float, lat: float, elev: float) -> List[Tuple[float, float, float]]:
    """For every bearing 0, 10 ... 350: (highest ground along that bearing within RAY_KM, its distance in km,
    lowest ground along it). Three rays 5° apart are averaged, so a single peak or a single gap does not decide
    the barrier the flow feels. dem_many(lons, lats) returns heights (m) for numpy arrays."""
    d = np.arange(0.5, RAY_KM + 0.01, 0.5)
    kx = 111.32 * math.cos(math.radians(lat))
    table = []
    for b in range(0, 360, SECTOR_DEG):
        tops, dists, lows = [], [], []
        for off in (-5, 0, 5):
            a = math.radians(b + off)
            h = np.maximum(0.0, np.asarray(dem_many(lon + d * math.sin(a) / kx, lat + d * math.cos(a) / 110.57), float))
            k = int(np.argmax(h))
            tops.append(float(h[k]))
            dists.append(float(d[k]))
            lows.append(float(np.min(h[: k + 1])))
        table.append((round(float(np.mean(tops))), round(float(np.mean(dists)), 1), round(min(float(np.mean(lows)), elev))))
    return table


def ridge_geometry(fp: Dict, bearing: float) -> Optional[Tuple[float, float, float]]:
    """Fallback ridge when no elevation tiles: the Hajar crest at about 900 m when the bearing points at it."""
    crest = fp.get("crest")
    if not crest or fp.get("d_hajar", 999) > RAY_KM:
        return None
    dx = (crest[0] - fp["lon"]) * math.cos(math.radians(fp["lat"]))
    to_crest = (math.degrees(math.atan2(dx, crest[1] - fp["lat"])) + 360) % 360
    if _angdiff(bearing, to_crest) > 50:
        return None
    return 900.0, max(1.0, fp["d_hajar"]), 0.0 if fp.get("d_oman", 99) < 15 or fp.get("d_gulf", 99) < 15 else 150.0


def ridge(fp: Dict, bearing: float) -> Optional[Tuple[float, float, float]]:
    """(top m, distance km, lowest m) of the ridge along `bearing` from the point, or None when there is none."""
    tab = fp.get("ridges")
    if tab:
        k = int(round((bearing % 360) / SECTOR_DEG)) % len(tab)
        top, dist, low = tab[k]
        return (float(top), float(dist), float(low)) if top - fp["elev"] >= 50 else None
    return ridge_geometry(fp, bearing)


def to_crest_bearing(fp: Dict) -> float:
    crest = fp.get("crest") or (fp["lon"], fp["lat"])
    dx = (crest[0] - fp["lon"]) * math.cos(math.radians(fp["lat"]))
    return (math.degrees(math.atan2(dx, crest[1] - fp["lat"])) + 360) % 360


# ---------------------------------------------------------------------------
# Atmosphere
# ---------------------------------------------------------------------------
def stability(v: Dict, elev: float = 0.0) -> Tuple[float, str]:
    """Brunt-Vaisala frequency N (1/s) of the layer the ridge sits in, and where it came from."""
    t925, t850, t700 = v.get("t925"), v.get("t850"), v.get("t700")
    parts = []
    if _ok(t925) and _ok(t850):
        th1, th2 = theta(t925, 925), theta(t850, 850)
        parts.append((0.75, G / ((th1 + th2) / 2) * (th2 - th1) / (LEVEL_Z[850] - LEVEL_Z[925])))
    if _ok(t850) and _ok(t700):
        th1, th2 = theta(t850, 850), theta(t700, 700)
        parts.append((0.25, G / ((th1 + th2) / 2) * (th2 - th1) / (LEVEL_Z[700] - LEVEL_Z[850])))
    src = "levels"
    if not parts and _ok(v.get("t2")) and _ok(t850) and LEVEL_Z[850] - elev > 300:
        p_sfc = 1013.0 * math.exp(-elev / 8400.0)
        th1, th2 = theta(v["t2"], p_sfc), theta(t850, 850)
        parts.append((1.0, G / ((th1 + th2) / 2) * (th2 - th1) / (LEVEL_Z[850] - elev)))
        src = "surface"
    if not parts:
        return 0.010, "default"     # a typical winter value over the UAE
    n2 = sum(w * x for w, x in parts) / sum(w for w, _ in parts)
    return (math.sqrt(n2) if n2 > 0 else 0.0), src


def wind_at(v: Dict, z: float) -> Tuple[float, float]:
    """Wind (m/s, direction from) at height z, interpolated between 925 and 850 hPa as vectors."""
    s1, d1 = v.get("ws925"), v.get("wd925")
    s2, d2 = v.get("ws850"), v.get("wd850")
    if not (_ok(s1) and _ok(d1)):
        s1, d1 = v["ws10"] * 1.5, v["wd10"]
    if not (_ok(s2) and _ok(d2)):
        s2, d2 = s1, d1
    w = _c((z - LEVEL_Z[925]) / (LEVEL_Z[850] - LEVEL_Z[925]))
    u = -(1 - w) * s1 * math.sin(math.radians(d1)) - w * s2 * math.sin(math.radians(d2))
    vv = -(1 - w) * s1 * math.cos(math.radians(d1)) - w * s2 * math.cos(math.radians(d2))
    return math.hypot(u, vv) / KMH, (math.degrees(math.atan2(-u, -vv)) + 360) % 360


def amplification(m: float) -> float:
    """Lee surface speed-up for the inverse Froude number m = N*h/U (see the module notes)."""
    if m <= 0.5:
        return 1.0 + 0.9 * m                                  # linear waves: speed-up of about N*h
    if m <= 0.85:
        return 1.45 + (A_MAX - 1.45) * (m - 0.5) / 0.35      # waves steepen and start to break
    if m <= 1.6:
        return A_MAX                                         # breaking / hydraulic jump regime
    return 1.0 + (A_MAX - 1.0) * math.exp(-(m - 1.6) / 0.8)  # blocked: the low air goes around


def regime(m: float) -> str:
    return "linear" if m < 0.5 else ("breaking" if m <= 1.6 else "blocked")


# ---------------------------------------------------------------------------
# The two effects
# ---------------------------------------------------------------------------
def lee_wind(fp: Dict, v: Dict) -> Dict:
    """Downslope wind at the point. Returns {"active": False} when no ridge is upwind or the flow is too weak."""
    out: Dict = {"active": False}
    if fp.get("side") not in LEE_SIDES:
        return out
    s0, d0 = wind_at(v, 1200.0)
    rg = ridge(fp, d0)
    if rg is None:
        return out
    top, dist, _low = rg
    h = top - fp["elev"]
    if h < MIN_BARRIER_M or dist > RAY_KM:
        return out
    s, d = wind_at(v, top)
    normal = (to_crest_bearing(fp) if fp.get("crest") else d)
    ang = _angdiff(d, normal)
    cross, along = s * math.cos(math.radians(ang)), s * abs(math.sin(math.radians(ang)))
    if cross < MIN_CROSS_MS:
        return out
    n, src = stability(v, fp["elev"])
    n = _c(n, N_MIN, N_MAX)
    m = n * h / cross
    a = amplification(m)
    fade = 1.0 if dist <= LEE_FULL_KM else math.exp(-(dist - LEE_FULL_KM) / LEE_DECAY_KM)
    gain = 1.0 + (a - 1.0) * fade
    lee = KMH * SURFACE * math.hypot(gain * cross, along)
    model = float(v["ws10"])
    wind = model + BLEND * (lee - model) if lee > model else model
    gust = max(float(v.get("gust", model) or model), wind * GUST_FACTOR) if wind > model else float(v.get("gust", model) or model)
    out.update({"active": wind > model + 0.5, "wind": round(wind, 1), "gust": round(gust, 1), "lee": round(lee, 1),
                "model": round(model, 1), "M": round(m, 2), "N": round(n, 4), "N_src": src, "h": round(h),
                "dist_km": dist, "cross_kmh": round(cross * KMH, 1), "A": round(a, 2), "regime": regime(m)})
    return out


def windward_lift(fp: Dict, v: Dict) -> Dict:
    """Forced lift of the low-level flow on the slope the wind blows into: cloud depth and cap-breaking."""
    out: Dict = {"active": False, "cloud": 0.0, "trigger": 0.0}
    wd = v.get("wd925") if _ok(v.get("wd925")) else v["wd10"]
    ws = v.get("ws925") if _ok(v.get("ws925")) else v["ws10"] * 1.5
    to_dir = (wd + 180) % 360
    ahead, behind = ridge(fp, to_dir), ridge(fp, wd)
    on_slope = fp["elev"] > 300 and fp.get("slope", 0) > 4
    if ahead is None and not on_slope:
        return out
    top, dist, _ = ahead if ahead is not None else (fp["elev"], 0.0, 0.0)
    if dist > WINDWARD_KM:
        return out
    base = min(behind[2], fp["elev"]) if behind is not None else (0.0 if fp.get("d_oman", 99) < 20 else min(fp["elev"], 150.0))
    rise = max(top, fp["elev"]) - base                       # how far the air must climb from where it started
    normal = (to_crest_bearing(fp) if fp.get("crest") else to_dir)
    cross = ws / KMH * math.cos(math.radians(_angdiff(to_dir, normal)))
    if rise < 150 or cross < 2.0:
        return out
    n, _src = stability(v, base)
    n = _c(n, N_MIN, N_MAX)
    lift = min(rise, cross / n)                              # Sheppard: U/N is how high the flow can climb
    td = v.get("td2")
    dd = (v["t2"] - td) if _ok(td) else (100 - v.get("rh2", 50)) / 5
    lcl = LCL_M_PER_C * max(0.0, dd)
    rh_low = max(v.get("rh925", 0) or 0, v.get("rh2", 0) or 0)
    if rh_low > 80:                                          # moist layer above the surface: use its depression too
        lcl = min(lcl, LCL_M_PER_C * (100 - rh_low) / 5)
    depth = lift - lcl
    cloud = 100 * _c(depth / 500) if depth > 0 else 0.0
    cin = abs(v.get("cin") or 0.0)
    cape = v.get("cape") or 0.0
    breaks_cap = 0.5 * cross ** 2 >= cin
    trigger = _c(depth / 800) * _c((cape - 100) / 500) * (1.0 if breaks_cap else 0.3) if depth > 0 else 0.0
    out.update({"active": cloud > 0, "cloud": round(cloud, 1), "trigger": round(trigger, 2), "lift_m": round(lift),
                "lcl_m": round(lcl), "depth_m": round(depth), "rise_m": round(rise), "cross_kmh": round(cross * KMH, 1),
                "N": round(n, 4), "breaks_cap": breaks_cap})
    return out


def evaluate(fp: Dict, v: Dict) -> Dict:
    return {"lee": lee_wind(fp, v), "lift": windward_lift(fp, v)}
