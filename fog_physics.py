"""
Fog forecast from physics, for 71WM's fog warnings.

The warning is issued from the forecast, ahead of time, never from an airport report. Fog forms when the air near
the ground cools to its dew point while the wind is light enough to leave that layer undisturbed and the layers
above are stable. Along the UAE coast the water vapour comes from the sea: the air over the Arabian Gulf
(الخليج العربي) is moistened by the warm sea, the afternoon sea breeze and the light night flow carry it over the
land, and the land cools to it in the last hours of the night, under a clear sky. This module follows those steps
for every forecast hour:

1. Moisture from the sea. Surface air over the oceans holds about 80 % of the water vapour it could hold at the
   sea-surface temperature, so marine air has a dew point Td_sea = dew point of (SST, 80 %). Global models mix the
   coastal night layer with drier land air and come out 1-3 °C too dry on fog nights (Al Bateen, 16 Dec 2026: model
   dew-point depression 2 °C, airport 0 °C), so the night dew point is moved toward Td_sea by a share that falls
   with the distance from the sea, exp(-d / 15 km) (the sea breeze carries the moisture inland, mixing it with
   desert air on the way). A night wind blowing off the land toward the sea brings desert air instead: its
   offshore part, from 8 km/h up, takes the sea share away. The Gulf side uses the Gulf, the east coast the
   Sea of Oman. The sea temperature is the Open-Meteo marine forecast when the site has it, otherwise a monthly
   climatology (SST_CLIMATE).

2. Cooling to saturation. The temperature is the model's forecast (its radiation scheme does the night cooling,
   cloud cover included, and learner.py removes its average error). The dew-point depression D = T - Td is then
   adjusted for what a 9-25 km model grid does not see:
     * cold air drains into basins and wadis on calm nights: up to 1 °C colder (terrain position index);
     * a moist sabkha surface keeps feeding water vapour: 0.5 °C closer to saturation;
     * on the east coast the night drainage wind off the Hajar mixes the air: 1 °C further from saturation;
     * ground above 450 m gets low cloud, not radiation fog (no index there).
   The saturation factor is 1 at D <= 0.5 °C and 0 at D >= 2.5 °C.

3. Turbulence. Fog needs a little wind: in dead calm the water goes into dew and only shallow ground fog forms;
   from 3 to 10 km/h fog thickens; stronger wind mixes the layer and lifts the fog into low cloud, none at 20 km/h.

4. Stability: the Fog Stability Index (FSI, US Air Force), FSI = 2 (T - T850) + (T - Td) + W850, temperatures in
   °C and the 850 hPa wind in knots. Below 31 fog is likely, above 55 unlikely. Without the 850 hPa values the
   925 hPa wind stands in (a low-level jet keeps the layer mixed).

Index = 100 x saturation x wind x stability, 0-95. The models' own visibility below 2 km in moist air also counts.

Expected visibility. Air cooled below its dew point condenses water vapour into droplets; the more it is cooled, the
more liquid water (LWC) the fog holds and the shorter the visibility. Kunkel (1984) gives the extinction of fog from
it, beta = 144.7 LWC^0.88 (km^-1, LWC in g/m^3), and Koschmieder's law the visibility, 3.912 / beta. At 2 m the
air counts as saturated from D = 0.5 °C (the ground below is colder), where fog starts with about 0.02 g/m^3
(visibility near 1 km); the water grows to 0.2 g/m^3 (the top of the range measured in radiation fog, Gultepe et
al. 2007; about 110 m) as the air cools a further 2 °C. Between D = 0.5 and 2 °C: mist, 1 to 3 km.

calibrate.py runs this index over four years of archived forecasts and scores it against the airport reports of
the same hours (METAR archive): the reports check the method afterwards, they never issue a warning.

Standard library only, so it can be tested offline:  python fog_physics.py
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Dict, List, Optional, Tuple

VERSION = 3                      # terrain_ai.FOG_INDEX_VERSION: calibration.json must be trained on the same index
FOG_FROM_H, FOG_TO_H = 20, 10    # hours (local) with a fog index: 20:00 to 10:59
SEA_RH = 80.0                    # % of saturation at the sea temperature, surface air over the sea
SEA_REACH_KM = 15.0              # e-folding distance of the sea moisture inland
OFFSHORE_FULL_KMH = 8.0          # offshore wind from which the land air fully replaces the sea air
D_FULL_C, D_NONE_C = 0.5, 2.5    # saturation factor 1 at or below D_FULL, 0 at or above D_NONE
CALM_KMH, LIGHT_TOP_KMH, MIXED_KMH = 3.0, 10.0, 20.0
CALM_FACTOR = 0.75               # dead calm: dew and shallow ground fog
FSI_LIKELY, FSI_UNLIKELY = 31.0, 55.0
MOUNTAIN_M = 450
COLD_POOL_MAX_C, COLD_POOL_TPI = 1.0, 40.0
SABKHA_C, EAST_COAST_C = 0.5, 1.0
FOG_VIS_M = 1000
MIST_TOP_D_C, MIST_TOP_VIS_M = 2.0, 3000
MIN_VIS_M = 50
LWC_MIN, LWC_MAX, LWC_SPAN_C = 0.02, 0.2, 2.0   # g/m^3, g/m^3, °C
KT_PER_KMH = 1 / 1.852
# Approximate monthly mean sea-surface temperature (°C), January to December, used when no marine forecast is
# available: the Arabian Gulf off Abu Dhabi and Dubai, and the Sea of Oman off Fujairah.
SST_CLIMATE = {
    "gulf": (21.5, 20.5, 22.0, 25.0, 29.0, 31.5, 32.5, 33.5, 32.5, 30.5, 27.0, 23.5),
    "oman": (24.0, 23.5, 24.5, 27.0, 29.5, 30.0, 28.5, 27.5, 28.5, 29.0, 27.5, 25.5),
}


def _c(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x != x else max(lo, min(hi, x))


def _num(x) -> Optional[float]:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if x != x else x


def fog_hours(hour: int) -> bool:
    return hour >= FOG_FROM_H or hour <= FOG_TO_H


def dew_from(t: float, rh: float) -> float:
    """Dew point (°C) from temperature (°C) and relative humidity (%), Magnus formula."""
    rh = max(1.0, min(100.0, rh))
    a, b = 17.625, 243.04
    g = math.log(rh / 100.0) + a * t / (b + t)
    return b * g / (a - g)


def sea_of(fp: Dict) -> str:
    """The sea whose air reaches the point: the Sea of Oman east of the Hajar crest, otherwise the Gulf."""
    return "oman" if fp.get("side") == "east" else "gulf"


def sst_climate(sea: str, when: datetime) -> float:
    """Climatological sea temperature, interpolated between mid-month values."""
    vals = SST_CLIMATE[sea]
    m = when.month - 1
    frac = (when.day - 15) / 30.0
    j = (m + (1 if frac >= 0 else -1)) % 12
    return vals[m] + abs(frac) * (vals[j] - vals[m])


def sea_share(fp: Dict, ws10: float, wd10: Optional[float], onshore_deg: Optional[float]) -> float:
    """Share (0-1) of sea air in the night layer at the point (step 1)."""
    d = _num(fp.get("d_oman") if sea_of(fp) == "oman" else fp.get("d_gulf"))
    if d is None:
        return 0.0
    share = math.exp(-max(0.0, d) / SEA_REACH_KM)
    if wd10 is not None and onshore_deg is not None:
        toward = (wd10 + 180.0) % 360.0                     # the wind blows toward this bearing
        along = math.cos(math.radians(toward - onshore_deg))
        if along < 0:                                       # blowing off the land, toward the sea
            share *= 1.0 - (-along) * min(1.0, max(0.0, ws10) / OFFSHORE_FULL_KMH)
    return share


def local_shift(fp: Dict, ws10: float, why: List[str]) -> float:
    """Change of the dew-point depression (°C) for what the model grid does not resolve (step 2)."""
    shift = 0.0
    tpi = _num(fp.get("tpi")) or 0.0
    if tpi < -10 and ws10 < LIGHT_TOP_KMH:
        shift -= min(COLD_POOL_MAX_C, -tpi / COLD_POOL_TPI)
        why.append("basin")
    if fp.get("surface") == "sabkha":
        shift -= SABKHA_C
        why.append("sabkha")
    if fp.get("side") == "east" and (_num(fp.get("d_oman")) or 99.0) < 40:
        shift += EAST_COAST_C
        why.append("hajar_drainage")
    return shift


def saturation(d: float) -> float:
    return _c((D_NONE_C - d) / (D_NONE_C - D_FULL_C))


def wind_factor(ws10: float) -> float:
    if ws10 < CALM_KMH:
        return CALM_FACTOR + (1 - CALM_FACTOR) * max(0.0, ws10) / CALM_KMH
    if ws10 <= LIGHT_TOP_KMH:
        return 1.0
    return _c((MIXED_KMH - ws10) / (MIXED_KMH - LIGHT_TOP_KMH))


def fsi(t2: float, td: float, t850: float, ws850_kmh: float) -> float:
    """Fog Stability Index: 2 (T - T850) + (T - Td) + W850 [kt]."""
    return 2.0 * (t2 - t850) + max(0.0, t2 - td) + ws850_kmh * KT_PER_KMH


def stability_factor(t2: float, td: float, t850, ws850, ws925) -> Tuple[float, Optional[float]]:
    t850, ws850, ws925 = _num(t850), _num(ws850), _num(ws925)
    if t850 is not None and ws850 is not None:
        f = fsi(t2, td, t850, ws850)
        return _c((FSI_UNLIKELY - f) / (FSI_UNLIKELY - FSI_LIKELY)), round(f, 1)
    if ws925 is not None:
        return _c((24.0 - ws925) / 16.0), None
    return 1.0, None


def kunkel_vis_m(lwc: float) -> float:
    """Visibility (m) in fog of liquid water content lwc (g/m^3): Kunkel (1984) with Koschmieder's law."""
    if lwc <= 0:
        return float("inf")
    return 1000.0 * 3.912 / (144.7 * lwc ** 0.88)


def visibility_m(t2: float, d: float) -> Optional[float]:
    """Expected visibility (m) from the adjusted dew-point depression d (°C at 2 m); None above the mist range.

    With D_FULL_C or less at 2 m the air just above the cooler ground is saturated and fog forms. Its water content
    grows as the air cools further: from LWC_MIN at D_FULL_C to LWC_MAX when it is LWC_SPAN_C colder (the range
    measured in radiation fog, 0.02-0.2 g/m^3, Gultepe et al. 2007). Kunkel's law turns it into visibility."""
    if d <= D_FULL_C:
        share = _c((D_FULL_C - d) / LWC_SPAN_C)
        return max(MIN_VIS_M, min(FOG_VIS_M, kunkel_vis_m(LWC_MIN + (LWC_MAX - LWC_MIN) * share)))
    if d <= MIST_TOP_D_C:
        return FOG_VIS_M + (MIST_TOP_VIS_M - FOG_VIS_M) * (d - D_FULL_C) / (MIST_TOP_D_C - D_FULL_C)
    return None


def fog_point(fp: Dict, v: Dict, dt: datetime, sst: Optional[float] = None, onshore_deg: Optional[float] = None,
              cap: bool = True) -> Dict:
    """One forecast hour at one point.

    fp: terrain fingerprint (terrain_ai.fingerprint). v: t2, td2 (or rh2), ws10, wd10 and, when available, t850,
    ws850, ws925 and vis (the model's visibility, m). sst: sea temperature of sea_of(fp) (climatology when None).
    onshore_deg: bearing the sea breeze blows toward at the point (terrain_ai._onshore).
    Returns index (0-95), vis_m (expected visibility, None when neither fog nor mist), dd (adjusted dew-point
    depression), td (night dew point used), td_sea, sea (share of sea air), fsi and the physical reasons."""
    out = {"index": 0.0, "vis_m": None, "dd": None, "td": None, "td_sea": None, "sea": 0.0, "fsi": None, "why": []}
    if (_num(fp.get("elev")) or 0.0) > MOUNTAIN_M or not fog_hours(dt.hour):
        return out
    t2 = _num(v.get("t2"))
    if t2 is None:
        return out
    td_m = _num(v.get("td2"))
    if td_m is None:
        rh = _num(v.get("rh2"))
        td_m = dew_from(t2, rh if rh is not None else 50.0)
    td_m = min(td_m, t2)
    ws10 = _num(v.get("ws10")) or 0.0
    why: List[str] = []
    sea_t = _num(sst)
    if sea_t is None:
        sea_t = sst_climate(sea_of(fp), dt)
    td_sea = dew_from(sea_t, SEA_RH)
    share = sea_share(fp, ws10, _num(v.get("wd10")), onshore_deg)
    td = td_m + share * max(0.0, td_sea - td_m)
    if td - td_m >= 0.5:
        why.append("sea_moisture")
    d = (t2 - td) + local_shift(fp, ws10, why)
    s = saturation(d)
    w = wind_factor(ws10)
    m, f = stability_factor(t2, td, v.get("t850"), v.get("ws850"), v.get("ws925"))
    idx = 100.0 * s * w * m
    vis_model = _num(v.get("vis"))
    if vis_model is not None and vis_model < 2000 and d <= D_NONE_C:
        idx = max(idx, 90.0 * _c((2000.0 - vis_model) / 1800.0))     # the models' own fog, in moist air
        why.append("model_visibility")
    if s > 0.6:
        why.append("saturated")
    if ws10 > LIGHT_TOP_KMH and s > 0.3:
        why.append("wind_mixing")
    if m < 0.5:
        why.append("jet_mixing")
    vis = visibility_m(t2, d) if s > 0 else None
    out.update({"index": round(_c(idx, 0, 95 if cap else 100), 1), "vis_m": None if vis is None else int(round(vis, -1)),
                "dd": round(d, 2), "td": round(td, 2), "td_sea": round(td_sea, 1), "sea": round(share, 2),
                "fsi": f, "why": why})
    return out


def vis_level(vis_m: Optional[float]) -> int:
    """Warning level from the expected visibility: red below 200 m, orange below 500 m, yellow otherwise."""
    if vis_m is None:
        return 1
    return 3 if vis_m < 200 else (2 if vis_m < 500 else 1)


def _selftest() -> None:
    coast = {"elev": 5, "tpi": 0, "surface": "gravel", "side": "west", "d_gulf": 2.0, "d_oman": 150}
    inland = {**coast, "d_gulf": 100.0}
    night = datetime(2026, 12, 16, 6)
    v = {"t2": 19.0, "td2": 17.0, "ws10": 5.0, "wd10": 320.0}
    c = fog_point(coast, v, night, onshore_deg=160)                   # light onshore NW: sea air, fog
    off = fog_point(coast, {**v, "wd10": 160.0, "ws10": 9.0}, night, onshore_deg=160)   # SSE, off the land
    far = fog_point(inland, v, night, onshore_deg=160)
    day = fog_point(coast, v, datetime(2026, 12, 16, 14), onshore_deg=160)
    windy = fog_point(coast, {**v, "ws10": 18.0}, night, onshore_deg=160)
    assert c["index"] >= 80 and c["vis_m"] is not None and c["vis_m"] <= 1000, c
    assert off["index"] < 30 and far["index"] < 30 and day["index"] == 0 and windy["index"] < c["index"] / 2
    assert 150 < kunkel_vis_m(0.1) < 250
    assert abs(sst_climate("gulf", datetime(2026, 12, 15)) - 23.5) < 0.01
    print("ok", c, off, far, windy, sep="\n")


if __name__ == "__main__":
    _selftest()
