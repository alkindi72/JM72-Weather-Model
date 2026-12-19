"""Check the mountain-flow physics (terrain_flow.py) on a past day, hour by hour, against Fujairah airport.

It runs the same calculation the site makes, from the model run archived by Open-Meteo for that day (wind and
temperature at 10 m, 925, 850 and 700 hPa), and puts three numbers side by side for every hour:

    the models' own 10 m wind  |  the wind after the downslope physics  |  what Fujairah airport (OMFJ) reported

The airport reports come from the site's own archive (forecast/observed/YYYY-MM-DD.jsonl on the warnings-archive
branch). They are only used to check the result; nothing is fitted to them.

    python terrain_flow_check.py --date 2026-12-19
    python terrain_flow_check.py --date 2026-12-19 --models ecmwf_ifs,icon_seamless

Needs internet access to Open-Meteo, AWS Terrain Tiles and raw.githubusercontent.com. Makes 1 Open-Meteo request
per model.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from typing import Callable, Dict, List, Optional

import terrain_ai
import terrain_flow

POINT = ("Fujairah Int'l Airport", 25.1122, 56.3240, "Inland", "OMFJ")
OM_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
OBS_URL = "https://raw.githubusercontent.com/alkindi72/JM72-Weather-Model/warnings-archive/forecast/observed/{day}.jsonl"
VARS = ("temperature_2m,dew_point_2m,relative_humidity_2m,windspeed_10m,winddirection_10m,windgusts_10m,"
        "windspeed_925hPa,winddirection_925hPa,windspeed_850hPa,winddirection_850hPa,"
        "temperature_925hPa,temperature_850hPa,temperature_700hPa,relative_humidity_925hPa,cape,convective_inhibition")


def model_hours(get: Callable, day: str, model: str) -> Dict[str, Dict[str, Optional[float]]]:
    """time (local, YYYY-MM-DDTHH:MM) -> variable -> value, for one model and one day."""
    r = get(OM_URL, params={"latitude": POINT[1], "longitude": POINT[2], "hourly": VARS, "models": model,
                            "start_date": day, "end_date": day, "timezone": "Asia/Dubai"}, timeout=60)
    if getattr(r, "status_code", 200) != 200:
        raise RuntimeError(f"Open-Meteo {model}: HTTP {r.status_code}")
    h = r.json().get("hourly") or {}
    out = {}
    for i, t in enumerate(h.get("time") or []):
        out[t] = {k: (None if not h.get(k) or h[k][i] is None else float(h[k][i])) for k in VARS.split(",")}
    return out


def observed(get: Callable, day: str) -> Dict[str, float]:
    """Hour (local) -> mean wind (km/h) reported at OMFJ in that hour's routine METAR."""
    r = get(OBS_URL.format(day=day), timeout=30)
    out: Dict[str, float] = {}
    if getattr(r, "status_code", 200) != 200:
        return out
    for line in r.text.splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("icao") != POINT[4] or rec.get("type") != "METAR" or rec.get("wind_kt") is None:
            continue
        t = rec["obs_time"][:16]
        if t.endswith(":00"):
            out[t] = round(float(rec["wind_kt"]) * 1.852, 1)
    return out


def flow_inputs(m: Dict[str, Optional[float]]) -> Dict:
    return {"ws10": m["windspeed_10m"] or 0.0, "wd10": m["winddirection_10m"] or 0.0,
            "gust": m["windgusts_10m"] or m["windspeed_10m"] or 0.0,
            "ws925": m["windspeed_925hPa"], "wd925": m["winddirection_925hPa"],
            "ws850": m["windspeed_850hPa"], "wd850": m["winddirection_850hPa"],
            "t925": m["temperature_925hPa"], "t850": m["temperature_850hPa"], "t700": m["temperature_700hPa"],
            "t2": m["temperature_2m"], "td2": m["dew_point_2m"], "rh2": m["relative_humidity_2m"],
            "rh925": m["relative_humidity_925hPa"], "cape": m["cape"] or 0.0, "cin": m["convective_inhibition"] or 0.0}


def run(get: Callable, day: str, models: List[str]) -> List[Dict]:
    dem = terrain_ai.fetch_dem(lambda u, timeout=20: get(u, timeout=timeout))
    fp = terrain_ai.fingerprint(POINT[0], POINT[1], POINT[2], POINT[3], 24.0 if dem is None else None, dem)
    obs = observed(get, day)
    per_model = {m: model_hours(get, day, m) for m in models}
    rows = []
    for t in sorted(set().union(*[set(x) for x in per_model.values()])):
        lee = [terrain_flow.lee_wind(fp, flow_inputs(per_model[m][t])) | {"model_name": m}
               for m in models if t in per_model[m] and per_model[m][t]["windspeed_10m"] is not None]
        if not lee:
            continue
        model_w = sum(per_model[x["model_name"]][t]["windspeed_10m"] for x in lee) / len(lee)
        phys_w = sum(x.get("wind", per_model[x["model_name"]][t]["windspeed_10m"]) for x in lee) / len(lee)
        best = max(lee, key=lambda x: x.get("wind", 0))
        rows.append({"time": t, "model": round(model_w, 1), "physics": round(phys_w, 1), "obs": obs.get(t),
                     "M": best.get("M"), "regime": best.get("regime"), "U_cross": best.get("cross_kmh"), "N": best.get("N")})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--date", required=True, help="day to check, YYYY-MM-DD (UAE time)")
    ap.add_argument("--models", default="ecmwf_ifs,gfs_seamless,icon_seamless")
    a = ap.parse_args()
    datetime.strptime(a.date, "%Y-%m-%d")
    import requests
    rows = run(requests.get, a.date, [m.strip() for m in a.models.split(",") if m.strip()])
    print(f"{'time':16} {'model':>6} {'physics':>8} {'OMFJ':>6}  {'M':>5} regime    U across km/h")
    for r in rows:
        obs = "" if r["obs"] is None else "%.1f" % r["obs"]
        print(f"{r['time']:16} {r['model']:6.1f} {r['physics']:8.1f} {obs:>6}  "
              f"{'' if r['M'] is None else r['M']:>5} {r['regime'] or '-':9} {r['U_cross'] or ''}")
    both = [r for r in rows if r["obs"] is not None]
    if both:
        em = sum(abs(r["model"] - r["obs"]) for r in both) / len(both)
        ep = sum(abs(r["physics"] - r["obs"]) for r in both) / len(both)
        print(f"\nmean error against OMFJ over {len(both)} hours: models {em:.1f} km/h, with physics {ep:.1f} km/h")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    raise SystemExit(main())
