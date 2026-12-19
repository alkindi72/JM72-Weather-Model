"""
Fog forecast from physics, for 71WM's fog warnings.

The warning is issued from the forecast, ahead of time, never from an airport report. Fog forms when the air near
the ground cools to its dew point while the wind is light enough to leave that layer undisturbed and the layers
above are stable, under a surface inversion: on a clear night the ground loses heat by radiation and cools the
air just above it first. This module follows those steps for every forecast hour:

1. Moisture. The night dew point is the model's (learner.py removes its average error). An earlier version moved
   it toward the dew point of sea air near the coast; on the four-year record (calibrate.py, Dec 2026) that step
   added false alarms at every coastal airport without catching more fog, so it is gone.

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

5. Surface inversion: on a fog night the ground cools the air above it, so the air at 925 hPa (about 750 m) is
   warmer than at 2 m. Without that inversion the night layer is mixed and fog does not form; the factor rises from
   0 with no inversion to 1 at INVERSION_FULL_C (3 °C). On the four-year record fog nights had a median inversion of
   3.3 °C, nights saturated in the model but without fog 1.8 °C, and a quarter of those none at all.

Index = 100 x saturation x wind x stability x inversion, 0-95. The models' own visibility below 2 km in moist air
also counts.

Four years of archived forecasts against eight airports (6-hour windows, 255 with fog): at index 90 this catches
about 36 % of fog windows, and about 84 % of its alarms have no fog at the airport; version 3 (with the sea
moisture, no inversion) caught 47 % with 92 % false alarms there, and the old empirical index 25 % with 81 %.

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

VERSION = 4                      # terrain_ai.FOG_INDEX_VERSION: calibration.json must be trained on the same index
FOG_FROM_H, FOG_TO_H = 20, 10    # hours (local) with a fog index: 20:00 to 10:59
INVERSION_FULL_C = 3.0           # T925 - T2 at which the surface inversion counts in full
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


def inversion_factor(t2: float, t925) -> float:
    """0-1 from the surface inversion T925 - T2 (step 5); 1 when the 925 hPa temperature is unknown."""
    t925 = _num(t925)
    if t925 is None:
        return 1.0
    return _c((t925 - t2) / INVERSION_FULL_C)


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


def fog_point(fp: Dict, v: Dict, dt: datetime, cap: bool = True) -> Dict:
    """One forecast hour at one point.

    fp: terrain fingerprint (terrain_ai.fingerprint). v: t2, td2 (or rh2), ws10 and, when available, t925, t850,
    ws850, ws925 and vis (the model's visibility, m).
    Returns index (0-95), vis_m (expected visibility, None when neither fog nor mist), dd (adjusted dew-point
    depression), inv (T925 - T2), fsi and the physical reasons."""
    out = {"index": 0.0, "vis_m": None, "dd": None, "inv": None, "fsi": None, "why": []}
    if (_num(fp.get("elev")) or 0.0) > MOUNTAIN_M or not fog_hours(dt.hour):
        return out
    t2 = _num(v.get("t2"))
    if t2 is None:
        return out
    td = _num(v.get("td2"))
    if td is None:
        rh = _num(v.get("rh2"))
        td = dew_from(t2, rh if rh is not None else 50.0)
    td = min(td, t2)
    ws10 = _num(v.get("ws10")) or 0.0
    why: List[str] = []
    d = (t2 - td) + local_shift(fp, ws10, why)
    s = saturation(d)
    w = wind_factor(ws10)
    m, f = stability_factor(t2, td, v.get("t850"), v.get("ws850"), v.get("ws925"))
    inv = inversion_factor(t2, v.get("t925"))
    idx = 100.0 * s * w * m * inv
    vis_model = _num(v.get("vis"))
    if vis_model is not None and vis_model < 2000 and d <= D_NONE_C:
        idx = max(idx, 90.0 * _c((2000.0 - vis_model) / 1800.0))     # the models' own fog, in moist air
        why.append("model_visibility")
    if s > 0.6:
        why.append("saturated")
    if inv >= 0.6 and s > 0.3:
        why.append("inversion")
    if ws10 > LIGHT_TOP_KMH and s > 0.3:
        why.append("wind_mixing")
    if m < 0.5:
        why.append("jet_mixing")
    t925 = _num(v.get("t925"))
    vis = visibility_m(t2, d) if idx >= 1 else None
    out.update({"index": round(_c(idx, 0, 95 if cap else 100), 1), "vis_m": None if vis is None else int(round(vis, -1)),
                "dd": round(d, 2), "inv": None if t925 is None else round(t925 - t2, 1), "fsi": f, "why": why})
    return out


def vis_level(vis_m: Optional[float]) -> int:
    """Warning level from the expected visibility: red below 200 m, orange below 500 m, yellow otherwise."""
    if vis_m is None:
        return 1
    return 3 if vis_m < 200 else (2 if vis_m < 500 else 1)


def _selftest() -> None:
    fp = {"elev": 5, "tpi": 0, "surface": "gravel", "side": "west", "d_gulf": 2.0, "d_oman": 150}
    night = datetime(2026, 12, 16, 6)
    v = {"t2": 19.0, "td2": 18.8, "ws10": 5.0, "t925": 23.0}
    c = fog_point(fp, v, night)
    mixed = fog_point(fp, {**v, "t925": 18.0}, night)                # no inversion: mixed layer, no fog
    dry = fog_point(fp, {**v, "td2": 15.0}, night)
    day = fog_point(fp, v, datetime(2026, 12, 16, 14))
    windy = fog_point(fp, {**v, "ws10": 18.0}, night)
    assert c["index"] >= 85 and c["vis_m"] is not None and c["vis_m"] <= 1000, c
    assert mixed["index"] == 0 and dry["index"] == 0 and day["index"] == 0 and windy["index"] < c["index"] / 2
    assert 150 < kunkel_vis_m(0.1) < 250
    print("ok", c, mixed, windy, sep="\n")


if __name__ == "__main__":
    _selftest()
