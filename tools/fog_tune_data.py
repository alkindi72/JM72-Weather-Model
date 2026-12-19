"""One-off data export for tuning the fog physics (fog_physics.py) on the four-year record.

Fetches the same data as calibrate.py (IEM METAR of the eight airports, Open-Meteo archived forecasts) and writes
them, without any training, to out/: obs.csv.gz (station, local hour, fog 0/1, observed T/Td, visibility, wind),
fc.csv.gz (archived forecasts) and profiles.json (terrain fingerprints with the DEM). Run by
.github/workflows/fog_tune_data.yml on its branch only; the result is a downloadable artifact."""
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import calibrate      # noqa: E402
import terrain_ai     # noqa: E402

years = float(os.getenv("YEARS", "4"))
end = (datetime.now(timezone.utc) - timedelta(days=2)).date()
start = max(date(2022, 1, 1), end - timedelta(days=int(365 * years)))
os.makedirs("out", exist_ok=True)
raw = calibrate.fetch_raw_observations(requests.get, start, end)
lab = calibrate.label_events(raw)
raw["valid"] = pd.to_datetime(raw["valid"], utc=True)
raw["hour"] = raw["valid"].dt.tz_convert("Asia/Dubai").dt.tz_localize(None).dt.floor("h")
for c in ("tmpf", "dwpf", "vsby", "sknt", "drct"):
    raw[c] = pd.to_numeric(raw.get(c), errors="coerce")
agg = raw.groupby(["station", "hour"]).agg(t_f=("tmpf", "mean"), td_f=("dwpf", "mean"), vis_mi=("vsby", "min"),
                                          kt=("sknt", "mean")).reset_index()
obs = lab.merge(agg, on=["station", "hour"], how="left")
obs.to_csv("out/obs.csv.gz", index=False)
print("obs", len(obs), int(obs["fog"].sum()), flush=True)
fc = calibrate.fetch_forecasts(requests.get, start, end)
fc.to_csv("out/fc.csv.gz", index=False)
print("fc", len(fc), flush=True)
try:
    dem = terrain_ai.fetch_dem(lambda u, timeout=20: requests.get(u, timeout=timeout))
except Exception:
    dem = None
A = calibrate.AIRPORTS
prof = {c: terrain_ai.fingerprint(c, A[c][2], A[c][3], calibrate.KINDS[c], None, dem) for c in A}
json.dump(prof, open("out/profiles.json", "w"), default=lambda o: o.tolist() if isinstance(o, np.ndarray) else str(o))
print("dem", dem is not None)
