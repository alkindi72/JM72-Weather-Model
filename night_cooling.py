"""
Cooling of clear, calm nights before sunrise, for 71WM's temperature forecast.

Why: on clear nights with little wind the air next to the ground loses its link with the air above (the night
layer "decouples"). The ground then cools by radiation alone, and the 2 m air with it, much faster than the global
models give: their 9-25 km grid keeps mixing the low layer, and their land surface holds the day's heat too long.
Checked against the airport reports of 16-27 Dec 2026: at 6 AM Ras Al Khaimah airport came out 3-7 °C too warm
on every night of 21-27 Dec, Sharjah, Zayed and Al Maktoum 1.5-2 °C, while Al Ain (night wind 11-17 km/h) and the
seafront airports were close. Those reports only check the method; they never enter it.

How, from the forecast only, for every hour between midnight and two hours after sunrise:

1. Net long-wave loss of the ground under a clear sky, F = sigma T^4 (1 - eps), with the sky emissivity of Brunt
   (1932), eps = 0.52 + 0.065 sqrt(e), e the vapour pressure (hPa) from the forecast dew point. Dry air lets more
   heat out: with a dew point of 2 °C F is about 115 W/m^2, with 15 °C about 85 W/m^2. Cloud closes the window:
   eps -> eps + (1 - eps) * cloud, cloud = the larger of the models' low and middle cloud cover (the table's
   Cloud Low and Cloud Mid).
2. The ground's answer to a steady loss F (Brunt 1939): the temperature falls with the square root of the time
   since sunset, dT = 2 F / (sqrt(pi) mu) * (sqrt(t1) - sqrt(t0)), mu the thermal admittance of the soil
   (dry sand and gravel about 650 J m^-2 K^-1 s^-1/2, Oke 1987). Only part of the ground's cooling reaches 2 m:
   COUPLE = 0.5, the usual ratio of screen to surface cooling in a night inversion.
3. Decoupling needs light wind: full below 5 km/h at 10 m, none from 12 km/h (the shear then keeps the layer mixed).
4. Marine air: near the sea the night air comes off warm water and the ground layer cannot cool on its own. The
   land share is 1 - exp(-d / 15 km), d the distance to the nearer sea (the same 15 km reach of sea air as
   fog_physics.py).
5. Each hour the model's own cooling is subtracted: only the cooling the model misses is added, and it adds up
   through the night. After sunrise the sun warms the ground again: the extra cooling fades to zero in two hours.
6. The air stops cooling near its dew point (water condenses as dew and gives back its latent heat), so the
   temperature never goes below the dew point + 0.5 °C.

Dew point stays as forecast; the humidity is recomputed from it, and the apparent temperature moves with the
temperature. The fog index (fog_physics.py) keeps the models' temperature, because calibration.json was trained
on that index.

Standard library only:  python night_cooling.py
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Sequence

VERSION = 1
SIGMA = 5.67e-8
MU = 650.0                  # thermal admittance of dry sand / gravel, J m^-2 K^-1 s^-1/2
COUPLE = 0.5                # share of the ground's radiative cooling felt at 2 m
CALM_KMH, MIXED_KMH = 5.0, 12.0
SEA_REACH_KM = 15.0
FADE_AFTER_SUNRISE_H = 2.0
DEW_MARGIN_C = 0.5
URBAN_FACTOR = 0.5           # buildings and paving store the day's heat (urban heat island, Oke 1982)
MAX_COOLING_C = 8.0


def _num(x) -> Optional[float]:
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def sun_hours(lat: float, lon: float, day: datetime) -> tuple:
    """(sunrise, sunset) in UAE time (+04:00), decimal hours. Good to a few minutes."""
    n = day.timetuple().tm_yday
    b = math.radians(360.0 / 365.0 * (n - 81))
    decl = math.radians(23.44) * math.sin(b)
    h0 = math.degrees(math.acos(max(-1.0, min(1.0, -math.tan(math.radians(lat)) * math.tan(decl)))))
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)       # equation of time, minutes
    noon = 12.0 + (4.0 * (60.0 - lon) - eot) / 60.0
    return noon - h0 / 15.0, noon + h0 / 15.0


def dew_from(t: float, rh: float) -> float:
    rh = max(1.0, min(100.0, rh))
    a, b = 17.625, 243.04
    g = math.log(rh / 100.0) + a * t / (b + t)
    return b * g / (a - g)


def rh_from(t: float, td: float) -> float:
    a, b = 17.625, 243.04
    return max(1.0, min(100.0, 100.0 * math.exp(a * td / (b + td) - a * t / (b + t))))


def net_longwave(t: float, td: float, cloud: float = 0.0) -> float:
    """Net long-wave loss of the ground, W/m^2 (step 1)."""
    e = 6.112 * math.exp(17.67 * td / (td + 243.5))
    eps = 0.52 + 0.065 * math.sqrt(max(0.0, e))
    eps = eps + (1.0 - eps) * max(0.0, min(1.0, cloud))
    return SIGMA * (t + 273.15) ** 4 * (1.0 - eps)


def wind_factor(ws10: float) -> float:
    return max(0.0, min(1.0, (MIXED_KMH - ws10) / (MIXED_KMH - CALM_KMH)))


def land_share(fp: Dict) -> float:
    ds = [d for d in (_num(fp.get("d_gulf")), _num(fp.get("d_oman"))) if d is not None]
    share = 1.0 if not ds else 1.0 - math.exp(-max(0.0, min(ds)) / SEA_REACH_KM)
    if fp.get("urban") or fp.get("surface") == "urban":
        share *= URBAN_FACTOR
    return share


def series_cooling(fp: Dict, lat: float, lon: float, times: Sequence[datetime], temp: Sequence[float],
                   rh: Sequence[float], wind: Sequence[float], cloud: Optional[Sequence[float]] = None) -> List[float]:
    """Extra cooling (°C, 0 or negative) for one place, hour by hour. times: local (UAE) time, sorted, hourly.
    Nights are counted from midnight (or the first hour given) to sunrise + 2 h."""
    n = len(times)
    out = [0.0] * n
    cloud = cloud if cloud is not None else [0.0] * n
    excess, night = 0.0, None
    for k in range(n):
        t = times[k]
        rise, sset = sun_hours(lat, lon, t)
        h = t.hour + t.minute / 60.0
        if h > rise + FADE_AFTER_SUNRISE_H:      # daytime and evening: the models' cooling stands
            excess, night = 0.0, None
            continue
        T, R, W = _num(temp[k]), _num(rh[k]), _num(wind[k])
        if T is None or R is None:
            continue
        td = dew_from(T, R)
        if night != t.date():                    # first hour of this night (midnight, or the first hour given)
            night, excess = t.date(), 0.0
        elif k > 0 and h > 0:
            hp = times[k - 1].hour + times[k - 1].minute / 60.0
            if hp < rise:
                prev_sunset = (24.0 - sset)                      # hours from yesterday's sunset to midnight
                t0, t1 = (prev_sunset + hp) * 3600.0, (prev_sunset + min(h, rise)) * 3600.0
                c = _num(cloud[k]) or 0.0
                k_ = 2.0 * net_longwave(T, td, c) / (math.sqrt(math.pi) * MU)
                phys = COUPLE * k_ * (math.sqrt(t1) - math.sqrt(t0))
                tp = _num(temp[k - 1])
                model = max(0.0, (tp - T)) if (tp is not None and h <= rise) else 0.0
                f = wind_factor(W if W is not None else MIXED_KMH) * land_share(fp)
                excess += f * max(0.0, phys - model)
        cool = -min(excess, MAX_COOLING_C)
        if h > rise:
            cool *= max(0.0, 1.0 - (h - rise) / FADE_AFTER_SUNRISE_H)
        cool = max(cool, min(0.0, td + DEW_MARGIN_C - T))     # step 6
        out[k] = round(cool, 2)
    return out


def apply(df, fingerprints: Dict[str, Dict], times_of: Dict[str, datetime]):
    """Apply to the site's forecast table (one row per Station and Time, columns Temperature, Humidity, Wind,
    Apparent Temp, Cloud Low and Cloud Mid in %, Latitude, Longitude). Adds "Night Cooling" (°C). Returns the table.
    Without the cloud columns the hours count as cloudy and nothing is added (never cool a night that may be
    overcast)."""
    if df is None or df.empty or "Temperature" not in df:
        return df
    df = df.copy()
    df["Night Cooling"] = 0.0
    for col in ("Temperature", "Apparent Temp", "Humidity"):
        if col in df:
            df[col] = df[col].astype(float)
    for name, rows in df.groupby("Station", sort=False):
        rows = rows.assign(_t=rows["Time"].map(times_of)).dropna(subset=["_t"]).sort_values("_t")
        if rows.empty:
            continue
        first = rows.iloc[0]
        if "Cloud Low" in rows and "Cloud Mid" in rows:
            cloud = [max(_num(a) or 0.0, _num(b) or 0.0) / 100.0 for a, b in zip(rows["Cloud Low"], rows["Cloud Mid"])]
        else:
            cloud = [1.0] * len(rows)
        cool = series_cooling(fingerprints.get(name) or {}, float(first["Latitude"]), float(first["Longitude"]),
                              list(rows["_t"]), list(rows["Temperature"]), list(rows["Humidity"]),
                              list(rows["Wind"]), cloud)
        for idx, c, t, r, a in zip(rows.index, cool, rows["Temperature"], rows["Humidity"], rows["Apparent Temp"]):
            if c >= 0:
                continue
            td = dew_from(float(t), float(r))
            t_new = float(t) + c
            df.at[idx, "Temperature"] = round(t_new, 1)
            df.at[idx, "Apparent Temp"] = round(float(a) + c, 1)
            df.at[idx, "Humidity"] = round(rh_from(t_new, min(td, t_new)))
            df.at[idx, "Night Cooling"] = round(c, 1)
    return df


def _selftest() -> None:
    fp_inland = {"d_gulf": 15.0, "d_oman": 34.0}
    fp_sea = {"d_gulf": 1.0, "d_oman": 200.0}
    day = datetime(2026, 12, 22)
    times = [day + timedelta(hours=h) for h in range(0, 12)]
    temp = [15.0, 14.6, 14.3, 14.1, 13.9, 13.8, 13.8, 14.5, 17.0, 20.0, 22.0, 23.0]
    rh = [43, 45, 46, 47, 48, 48, 48, 46, 40, 34, 30, 28]
    calm = series_cooling(fp_inland, 25.61, 55.94, times, temp, rh, [4.0] * 12)
    windy = series_cooling(fp_inland, 25.61, 55.94, times, temp, rh, [15.0] * 12)
    sea = series_cooling(fp_sea, 24.43, 54.46, times, temp, rh, [4.0] * 12)
    cloudy = series_cooling(fp_inland, 25.61, 55.94, times, temp, rh, [4.0] * 12, [1.0] * 12)
    assert calm[0] == 0.0 and min(calm) < -2.0, calm
    assert all(c == 0.0 for c in windy), windy
    assert min(sea) > min(calm) / 4, sea
    assert all(c == 0.0 for c in cloudy), cloudy
    assert calm[11] == 0.0, calm                   # gone two hours after sunrise
    rise, sset = sun_hours(25.61, 55.94, day)
    assert 6.6 < rise < 7.2 and 17.3 < sset < 17.9, (rise, sset)
    print("night_cooling ok; calm inland night at 6 AM:", calm[6], "°C")


if __name__ == "__main__":
    _selftest()
