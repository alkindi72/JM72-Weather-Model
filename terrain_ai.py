"""Terrain-aware physics for the phenomena global models resolve poorly over the UAE:
afternoon cumulonimbus over/near the Hajar, Al-Kous low cloud on the east coast, radiation fog
inland, and the northwesterly shamal with the dust it raises.

Two parts:
1. A terrain fingerprint for every forecast point (elevation, slope, aspect, relative position
   in its surroundings, distance to each coast, which side of the Hajar it lies on, surface type),
   built from real elevation (AWS Terrain Tiles / SRTM) when reachable, otherwise from geometry.
2. Physical indices that combine the model's atmosphere (CAPE, CIN, lifted index, boundary-layer
   height, winds at 925/850/700 hPa, moisture profile, visibility, soil moisture) with that
   fingerprint. Each index also returns the main reasons, so the site can explain itself.

Pure Python + numpy; no Streamlit. Network use is limited to `fetch_dem()`.
"""

from __future__ import annotations

import math
import struct
import zlib
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

import terrain_flow

# ---------------------------------------------------------------------------
# Geography (approximate, for distances and sides; not legal boundaries)
# ---------------------------------------------------------------------------
GULF_COAST = [(51.58, 24.26), (51.80, 24.05), (52.10, 23.98), (52.60, 24.20), (53.10, 24.12), (53.60, 24.05),
              (54.05, 24.22), (54.30, 24.48), (54.50, 24.55), (54.68, 24.72), (54.90, 24.92), (55.12, 25.06),
              (55.30, 25.27), (55.52, 25.47), (55.75, 25.63), (55.96, 25.83), (56.08, 26.06)]
OMAN_COAST = [(56.27, 25.66), (56.36, 25.36), (56.37, 25.12), (56.37, 24.97), (56.40, 24.80)]
# crest line of the northern Hajar inside / along the UAE, north to south
HAJAR_CREST = [(56.10, 26.05), (56.13, 25.85), (56.17, 25.60), (56.20, 25.40), (56.20, 25.20),
               (56.15, 25.00), (56.12, 24.80), (56.05, 24.62), (55.98, 24.40), (56.00, 24.15), (56.10, 23.90),
               (56.30, 23.60)]   # continues into Oman just east of Al Ain / Al Buraimi
HAFEET = [(55.78, 24.16), (55.78, 23.98)]
CITIES_URBAN = [(54.37, 24.45, 18), (55.27, 25.20, 22), (55.42, 25.34, 12), (55.45, 25.40, 6), (55.74, 24.21, 10)]


def _km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    return math.hypot((lon2 - lon1) * 111.32 * math.cos(math.radians((lat1 + lat2) / 2)), (lat2 - lat1) * 110.57)


def _dist_polyline(lon: float, lat: float, line: List[Tuple[float, float]]) -> Tuple[float, Tuple[float, float]]:
    """Shortest distance (km) from a point to a polyline, and the nearest point on it."""
    best, near = 1e9, line[0]
    kx = 111.32 * math.cos(math.radians(lat))
    for (x1, y1), (x2, y2) in zip(line[:-1], line[1:]):
        ax, ay = (x1 - lon) * kx, (y1 - lat) * 110.57
        bx, by = (x2 - lon) * kx, (y2 - lat) * 110.57
        dx, dy = bx - ax, by - ay
        t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
        px, py = ax + t * dx, ay + t * dy
        d = math.hypot(px, py)
        if d < best:
            best, near = d, (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
    return best, near


def _bearing(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Compass bearing (deg) from point 1 to point 2."""
    dx = (lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    dy = lat2 - lat1
    return (math.degrees(math.atan2(dx, dy)) + 360) % 360


def _angdiff(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


# ---------------------------------------------------------------------------
# Elevation: AWS Terrain Tiles (terrarium PNG) with a tiny dependency-free PNG decoder
# ---------------------------------------------------------------------------
TILE_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
DEM_Z = 8


def decode_png_rgb(data: bytes) -> np.ndarray:
    """Decode an 8-bit RGB/RGBA non-interlaced PNG into an (h, w, 3) uint8 array."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w = 8, b"", 0
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + n]
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            if depth != 8 or ctype not in (2, 6) or interlace:
                raise ValueError("unsupported PNG")
            bpp = 3 if ctype == 2 else 4
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
        pos += 12 + n
    raw = zlib.decompress(idat)
    stride = w * bpp
    out = np.zeros((h, stride), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.int32)
    i = 0
    for y in range(h):
        f = raw[i]
        line = np.frombuffer(raw, dtype=np.uint8, count=stride, offset=i + 1).astype(np.int32)
        i += stride + 1
        if f == 0:
            cur = line
        elif f == 2:
            cur = (line + prev) & 255
        elif f == 1:                                    # Sub: running sum per channel
            px = line.reshape(-1, bpp)
            cur = (np.cumsum(px, axis=0) & 255).reshape(-1)
        else:                                           # Average / Paeth: sequential over pixels, vectorised over channels
            px = line.reshape(-1, bpp)
            up = prev.reshape(-1, bpp)
            res = np.zeros_like(px)
            a = np.zeros(bpp, dtype=np.int32)
            c = np.zeros(bpp, dtype=np.int32)
            for x in range(px.shape[0]):
                b = up[x]
                if f == 3:
                    val = px[x] + ((a + b) >> 1)
                else:
                    p = a + b - c
                    pa, pb, pc = np.abs(p - a), np.abs(p - b), np.abs(p - c)
                    pred = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))
                    val = px[x] + pred
                val &= 255
                res[x] = val
                a, c = val, b
            cur = res.reshape(-1)
        out[y] = cur
        prev = cur
    return out.reshape(h, w, bpp)[:, :, :3]


def _tile_xy(lon: float, lat: float, z: int) -> Tuple[float, float]:
    n = 2 ** z
    r = math.radians(lat)
    return (lon + 180) / 360 * n, (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n


class DEM:
    """Elevation sampler over a lon/lat box assembled from terrarium tiles."""

    def __init__(self, grid: np.ndarray, x0: int, y0: int, z: int):
        self.g, self.x0, self.y0, self.z = grid, x0, y0, z

    def __call__(self, lon: float, lat: float) -> float:
        tx, ty = _tile_xy(lon, lat, self.z)
        px, py = (tx - self.x0) * 256, (ty - self.y0) * 256
        h, w = self.g.shape
        xi, yi = int(max(0, min(w - 2, px))), int(max(0, min(h - 2, py)))
        fx, fy = px - xi, py - yi
        g = self.g
        return float(g[yi, xi] * (1 - fx) * (1 - fy) + g[yi, xi + 1] * fx * (1 - fy)
                     + g[yi + 1, xi] * (1 - fx) * fy + g[yi + 1, xi + 1] * fx * fy)

    def many(self, lons, lats) -> np.ndarray:
        """Heights (m) for arrays of points, same bilinear sampling as __call__."""
        lons, lats = np.asarray(lons, float), np.asarray(lats, float)
        n = 2 ** self.z
        r = np.radians(lats)
        px = ((lons + 180) / 360 * n - self.x0) * 256
        py = ((1 - np.log(np.tan(r) + 1 / np.cos(r)) / math.pi) / 2 * n - self.y0) * 256
        h, w = self.g.shape
        xi = np.clip(px, 0, w - 2).astype(int)
        yi = np.clip(py, 0, h - 2).astype(int)
        fx, fy = px - xi, py - yi
        g = self.g
        return (g[yi, xi] * (1 - fx) * (1 - fy) + g[yi, xi + 1] * fx * (1 - fy)
                + g[yi + 1, xi] * (1 - fx) * fy + g[yi + 1, xi + 1] * fx * fy)


def fetch_dem(get: Callable, box=(51.3, 22.4, 56.7, 26.4), z: int = DEM_Z, timeout: int = 20) -> Optional[DEM]:
    """Download and decode the tiles covering `box` (lon0, lat0, lon1, lat1). Returns None on failure."""
    try:
        x0, y1 = (int(v) for v in _tile_xy(box[0], box[1], z))
        x1, y0 = (int(v) for v in _tile_xy(box[2], box[3], z))
        grid = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), dtype=np.float32)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                r = get(TILE_URL.format(z=z, x=x, y=y), timeout=timeout)
                if getattr(r, "status_code", 200) != 200:
                    return None
                rgb = decode_png_rgb(r.content).astype(np.float32)
                grid[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = \
                    rgb[:, :, 0] * 256 + rgb[:, :, 1] + rgb[:, :, 2] / 256 - 32768
        return DEM(grid, x0, y0, z)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Terrain fingerprint
# ---------------------------------------------------------------------------
def fingerprint(name: str, lat: float, lon: float, kind: str, elev_hint: Optional[float] = None,
                dem: Optional[DEM] = None) -> Dict:
    d_gulf, _ = _dist_polyline(lon, lat, GULF_COAST)
    d_oman, _ = _dist_polyline(lon, lat, OMAN_COAST)
    d_hajar, crest = _dist_polyline(lon, lat, HAJAR_CREST)
    d_hafeet, _ = _dist_polyline(lon, lat, HAFEET)
    side = "east" if lon > crest[0] + 0.01 else "west"
    if dem is not None:
        e = max(0.0, dem(lon, lat))
        k = 1.5 / 111.0
        ex, ey = dem(lon + k / math.cos(math.radians(lat)), lat) - dem(lon - k / math.cos(math.radians(lat)), lat), \
            dem(lon, lat + k) - dem(lon, lat - k)
        slope = math.degrees(math.atan(math.hypot(ex, ey) / 3000))
        aspect = (math.degrees(math.atan2(-ex, -ey)) + 360) % 360   # direction the slope faces
        ring = [dem(lon + 8 / 111 * math.cos(a) / math.cos(math.radians(lat)), lat + 8 / 111 * math.sin(a))
                for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
        tpi = e - float(np.mean([max(0.0, v) for v in ring]))
        source = "dem"
    else:
        base = {"Mountains": 520, "Inland": 180, "Desert": 110, "Coast": 6}.get(kind, 60)
        e = float(elev_hint if elev_hint is not None else base)
        if elev_hint is None and kind == "Inland" and d_hafeet < 30:
            e = 290.0
        slope = 14.0 if kind == "Mountains" or e > 400 else 1.5
        aspect = 90.0 if side == "east" else 270.0
        tpi = 120.0 if e > 1200 else (-25.0 if (kind == "Inland" and d_hajar < 60) else 0.0)
        source = "geometry"
    # ridge along every bearing, for the downslope wind and forced lift in terrain_flow (points near the Hajar only)
    ridges = terrain_flow.ridge_table(dem.many, lon, lat, e) if dem is not None and (d_hajar < 60 or d_hafeet < 25) else None
    island = kind == "Coast" and d_gulf > 8 and lon < 54.8 and e < 30
    urban = any(_km(lon, lat, cx, cy) <= r for cx, cy, r in CITIES_URBAN)
    if e > 300:
        surface = "mountain"
    elif urban:
        surface = "urban"
    elif e < 18 and d_gulf < 35 and lon < 54.4:
        surface = "sabkha"
    elif lat < 23.9 or kind == "Desert":
        surface = "dunes"
    else:
        surface = "gravel"
    return {"name": name, "lat": lat, "lon": lon, "kind": kind, "elev": round(e), "slope": round(slope, 1),
            "aspect": round(aspect), "tpi": round(tpi), "d_gulf": round(d_gulf, 1), "d_oman": round(d_oman, 1),
            "d_hajar": round(d_hajar, 1), "d_hafeet": round(d_hafeet, 1), "side": side, "crest": crest,
            "island": island, "surface": surface, "source": source, "ridges": ridges}


def build_profiles(stations: Dict[str, Dict], elev_hints: Dict[str, float], dem: Optional[DEM] = None) -> Dict[str, Dict]:
    return {n: fingerprint(n, s["lat"], s["lon"], s.get("type", ""), elev_hints.get(n), dem) for n, s in stations.items()}


# ---------------------------------------------------------------------------
# Physics
# ---------------------------------------------------------------------------
def _c(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x != x else max(lo, min(hi, x))   # NaN-safe clamp


def _onshore(fp: Dict) -> float:
    """Bearing the Gulf sea breeze blows toward at this point (from the nearest coast inland)."""
    _, near = _dist_polyline(fp["lon"], fp["lat"], GULF_COAST)
    return _bearing(near[0], near[1], fp["lon"], fp["lat"])


def convection(fp: Dict, v: Dict, hour: int) -> Tuple[float, List[str]]:
    """Thunderstorm (cumulonimbus) probability 0-95 with reasons."""
    why: List[str] = []
    cape, cin, li = v["cape"], abs(v.get("cin", 0.0) or 0.0), v.get("li")
    moist = 0.45 * v["rh850"] + 0.35 * v["rh700"] + 0.20 * v["rh500"]
    tcwv = v.get("tcwv")
    inst = _c((cape - 120) / 900)
    if li is not None and li == li:
        inst = max(inst, _c((-li - 0.5) / 5))
    if inst > .25:
        why.append("instability")
    inhibit = 1 - _c((cin - 60) / 220) * 0.75
    if cin > 120:
        why.append("cin")
    wet = _c((moist - 38) / 32) * (1.15 if tcwv and tcwv > 32 else 1.0)
    if moist < 40:
        why.append("dry_mid")
    heat = math.exp(-((hour - 15) / 3.2) ** 2)          # afternoon heating peak
    # triggers -------------------------------------------------------------
    trig = 0.15
    # 1) orographic: wind at 850 hPa blowing toward the crest on this side, plus anabatic heating on slopes
    if fp["d_hajar"] < 40 or fp["d_hafeet"] < 15:
        to_crest = 270 if fp["side"] == "east" else 90
        wind_to = (v["wd850"] + 180) % 360
        up = max(0.0, math.cos(math.radians(_angdiff(wind_to, to_crest)))) * _c(v["ws850"] / 30)
        near = _c(1 - min(fp["d_hajar"], fp["d_hafeet"] * 2.5) / 40)
        oro = _c(0.35 + 0.5 * up + 0.35 * _c(fp["elev"] / 900)) * near
        oro = max(oro, near * 0.55 * heat * 1.6)           # thermal (anabatic) trigger on sunny slopes
        if oro > trig:
            trig = oro
            why.append("orographic")
    # 1b) forced lift computed from the flow and the real ridge (terrain_flow): the wind's own energy lifts the air
    #     past its condensation level and, when U^2/2 exceeds the CIN, through the cap
    forced = (v.get("lift") or {}).get("trigger", 0.0)
    if forced > trig:
        trig = forced
        why.append("forced_lift")
    # 2) sea-breeze convergence inland (Al Ain, Sweihan, Al Dhaid belt), weak-moderate easterly synoptic flow
    if 15 <= fp["d_gulf"] <= 145 and not fp["island"]:       # the sea breeze reaches ~130 km inland by late afternoon
        easterly = 50 <= v["wd850"] <= 200 and v["ws850"] < 28
        conv = _c(1 - abs(fp["d_gulf"] - 80) / 65) * heat * (1.0 if easterly else 0.45)
        if conv > trig:
            trig = conv
            why.append("seabreeze")
    # 3) storms drifting off the mountains with the 700 hPa steering wind
    steer_to = (v["wd700"] + 180) % 360
    if fp["d_hajar"] <= 80 and fp["d_hajar"] > 5:
        from_crest = _bearing(fp["crest"][0], fp["crest"][1], fp["lon"], fp["lat"])
        align = math.cos(math.radians(_angdiff(steer_to, from_crest)))
        late = math.exp(-((hour - 16.5) / 3.5) ** 2)
        drift = _c(align) * _c(0.3 + v["ws700"] / 25) * (1 - fp["d_hajar"] / 80) * late
        if drift > .15:
            trig = max(trig, drift)
            why.append("drift")
    # 4) synoptic forcing (winter troughs) works at any hour
    synoptic = _c(v["precip_prob"] / 70) * _c((moist - 45) / 25)
    if synoptic > trig:
        trig = synoptic
        why.append("synoptic")
    diurnal = max(heat, 0.25 + 0.75 * synoptic)
    p = 100 * inst * wet * inhibit * trig * diurnal * 1.9
    p = max(p, 0.35 * v["precip_prob"] * _c((cape - 80) / 300))   # never ignore the models' own signal
    if fp["island"] or (fp["surface"] in ("sabkha", "urban") and fp["d_gulf"] < 15 and synoptic < .3):
        p *= 0.55                                                  # cool sea air stabilises the coast
    return round(_c(p, 0, 95), 1), why


def kous(fp: Dict, v: Dict, hour: int) -> Tuple[float, float, List[str]]:
    """Al-Kous low cloud (0-95) and the drizzle it brings (0-60) on the east coast / east slopes."""
    why: List[str] = []
    wd = v.get("wd925", v["wd10"])
    se = 55 <= wd <= 175
    if not se or (fp["side"] == "west" and fp["d_hajar"] > 25) or fp["d_oman"] > 70:
        return 0.0, 0.0, why
    rh_low = max(v.get("rh925", v["rh2"]), v["rh2"])
    moist = _c((rh_low - 62) / 30)
    upslope = math.cos(math.radians(_angdiff((wd + 180) % 360, 270))) if fp["side"] == "east" else 0.4
    lift = _c(0.35 + 0.65 * max(0.0, upslope)) * _c(0.5 + max(v.get("ws925", v["ws10"]), v["ws10"]) / 30)
    pbl = v.get("pbl")
    cap = 1.0 if pbl is None or pbl != pbl else _c(1.25 - pbl / 1600, .35, 1.0)   # shallow layer traps moisture
    near = _c(1 - fp["d_oman"] / 70) if fp["side"] == "east" else _c(1 - fp["d_hajar"] / 25) * .6
    k = 100 * moist * lift * cap * near
    k = max(k, k * 0.6 + 0.5 * v["cloud_low"] * moist)
    lift = v.get("lift") or {}
    if lift.get("cloud", 0) > 0:                       # cloud depth from the forced lift on the real ridge
        forced = lift["cloud"] * (0.6 + 0.4 * moist)
        if forced > k:
            k = forced
            why.append("forced_lift")
    if fp["elev"] > 500:
        k *= 1.15
    if k > 20:
        why += ["se_flow", "moist_low"] + (["upslope"] if upslope > .5 else []) + (["shallow_pbl"] if cap > .8 else [])
    dz = 0.0
    if k > 45 and rh_low > 86 and (hour <= 10 or hour >= 22):
        dz = _c((k - 45) / 50) * 60 * (1.2 if fp["elev"] > 300 else 1)
        why.append("drizzle")
    return round(_c(k, 0, 95), 1), round(_c(dz, 0, 60), 1), why


# Version of the fog index below; calibrate.py writes it into calibration.json so a calibration can be matched to
# the index it was trained on. 2 (Dec 2026): peak moved from 05:00 to around sunrise and fog hours run to 10:59.
FOG_INDEX_VERSION = 2


def fog_peak_hour(month: int) -> int:
    """Hour (local) when fog is most likely. Fog here forms in the last hours of the night and is thickest around
    and just after sunrise (about 07:00 in winter, 05:30 in summer). calibration.json (Dec 2026) found the old index,
    which peaked at 05:00, matched the airport reports best when moved two hours later (fog lag +2 h)."""
    return 7 if month in (10, 11, 12, 1, 2, 3) else 6


def fog_saturation(dd: float) -> float:
    """0-1 from the dew-point depression (°C): 1 at 0.2 °C or less, 0 at 3.2 °C or more."""
    return _c((3.2 - dd) / 3.0)


def fog_hours(hour: int) -> bool:
    """Hours when the fog index is computed: 20:00 to 10:59 local."""
    return hour >= 20 or hour <= 10


def fog_potential(fp: Dict, v: Dict, hour: int, month: int) -> float:
    """The fog index the hour would have if the air were saturated (everything but the moisture term), 0-100.
    app.py multiplies it by fog_saturation() of an observation-corrected dew point for the first hours."""
    if fp["elev"] > 450 or not fog_hours(hour):
        return 0.0
    f, _ = fog(fp, {**v, "td2": v["t2"], "vis": None}, hour, month, cap=False)
    return f


def fog(fp: Dict, v: Dict, hour: int, month: int, cap: bool = True) -> Tuple[float, List[str]]:
    """Radiation / advection fog probability 0-95 with reasons."""
    why: List[str] = []
    if fp["elev"] > 450:                               # mountain tops get cloud, not radiation fog
        return 0.0, why
    if not fog_hours(hour):
        return 0.0, why
    t2, td2 = v["t2"], v.get("td2")
    dd = (t2 - td2) if td2 is not None and td2 == td2 else (100 - v["rh2"]) / 5
    sat = fog_saturation(dd)
    calm = _c((14 - v["ws10"]) / 12)
    jet = _c((24 - v.get("ws925", v["ws10"] * 1.6)) / 16)      # low-level jet keeps the layer mixed
    clear = _c(1 - v.get("cloud_mid", 0) / 80)                  # mid/high cloud stops radiative cooling
    ph = fog_peak_hour(month)
    hd = min(abs(hour - ph), 24 - abs(hour - ph))        # fog peaks around sunrise
    peak = math.exp(-(hd / 3.0) ** 2)
    season = 1.15 if month in (11, 12, 1, 2, 3) else (0.9 if month in (9, 10, 4) else 0.55)
    terrain = 1.0
    if fp["tpi"] < -10:
        terrain *= 1.2
        why.append("basin")
    if fp["surface"] == "sabkha":
        terrain *= 1.2
        why.append("sabkha")
    if 5 <= fp["d_gulf"] <= 90 and not fp["island"]:
        terrain *= 1.1                                   # sea-breeze moisture left inland after sunset
        why.append("advected_moisture")
    if fp["surface"] == "urban":
        terrain *= 0.85
    f = 100 * sat * calm * jet * clear * season * terrain * (0.55 + 0.45 * peak)
    vis = v.get("vis")
    if vis is not None and vis == vis and vis < 2000:
        f = max(f, 100 * _c((2000 - vis) / 1800) * 0.9)
        why.append("model_visibility")
    if sat > .6:
        why.append("saturated")
    if jet < .4:
        why.append("jet_mixing")
    if not cap:
        return round(_c(f, 0, 100), 1), why
    return round(_c(f, 0, 95), 1), why


def shamal(fp: Dict, v: Dict, hour: int) -> Tuple[float, List[str]]:
    """Wind-raised dust index 0-95 (northwesterly shamal and strong southerlies inland) with reasons."""
    why: List[str] = []
    wd = v["wd10"]
    nw = wd >= 280 or wd <= 35
    south = 140 <= wd <= 220
    day = 9 <= hour <= 17
    mixed = max(v["ws10"], (0.72 * v.get("ws925", 0)) if day else 0.0, v["gust"] * 0.62)
    if day and v.get("ws925", 0) * 0.72 > v["ws10"] + 4:
        why.append("jet_mixdown")
    thr = {"dunes": 20, "gravel": 22, "sabkha": 30, "urban": 28, "mountain": 34}.get(fp["surface"], 24)
    excess = _c((mixed - thr) / 30)
    if not (nw or south) or excess <= 0:
        return 0.0, why
    exp = 1.0
    if nw:
        why.append("nw_flow")
        if v.get("downslope"):
            exp *= 0.8                                   # the flow comes down the lee: not sheltered (rocky wadis,
            why.append("downslope")                      # less loose sand than the dunes)
        elif fp["side"] == "east" and fp["d_hajar"] < 30:
            exp *= 0.3
            why.append("sheltered")
        elif fp["d_gulf"] < 160:
            exp *= 1.1
    else:
        why.append("southerly")
        exp *= 1.0 if fp["d_gulf"] > 40 else 0.5
    soil = v.get("soil")
    if soil is not None and soil == soil and soil > 0.12:
        exp *= 0.45
        why.append("wet_soil")
    d = 100 * excess * exp * (1.0 if day else 0.75) + 8 * (1 if v["gust"] > 45 else 0)
    return round(_c(d, 0, 95), 1), why


def evaluate(fp: Dict, v: Dict, hour: int, month: int) -> Dict:
    s, ws = convection(fp, v, hour)
    k, dz, wk = kous(fp, v, hour)
    f, wf = fog(fp, v, hour, month)
    d, wd = shamal(fp, v, hour)
    return {"storm": s, "kous": k, "kous_drizzle": dz, "fog": f, "shamal": d, "fog_pot": fog_potential(fp, v, hour, month),
            "why": {"storm": ws, "kous": wk, "fog": wf, "shamal": wd}}


def rain_prob(storm: float, precip_prob: float, kous_drizzle: float, lat: float, lon: float) -> float:
    """Rain probability: the models' precipitation signal, raised where convection or Al-Kous drizzle is expected."""
    factor = 0.82 if (lat <= 24.2 or lon >= 54.5) else 0.6
    r = precip_prob * factor
    if storm >= 35:
        r = max(r, storm * (0.6 if precip_prob >= 10 else 0.38))
    return float(min(90.0, max(r, kous_drizzle)))


def station_class(fp: Dict) -> str:
    """Calibration class: east coast / east slopes, interior, or Gulf coast."""
    if fp["side"] == "east" and fp["d_oman"] < 40:
        return "east"
    if fp["d_gulf"] > 35 or fp["elev"] > 250:
        return "inland"
    return "coast"


REASONS = {
    "instability": ("طاقة عدم استقرار كافية", "enough instability"),
    "cin": ("طبقة مثبّطة تكبح الحمل", "a capping layer holds convection back"),
    "dry_mid": ("جفاف الطبقات الوسطى", "dry mid-levels"),
    "orographic": ("رفع تضاريسي فوق الحجر وتسخين السفوح", "orographic lift and heated slopes"),
    "seabreeze": ("تقارب جبهة نسيم البحر في الداخل", "sea-breeze convergence inland"),
    "drift": ("خلايا تنجرف من الجبال مع رياح 700 هيكتوباسكال", "cells drifting off the mountains with the 700 hPa wind"),
    "synoptic": ("منخفض أو أخدود جوي يدعم الهطول", "a trough supporting rain"),
    "se_flow": ("رياح جنوبية شرقية من بحر عُمان", "southeasterly flow off the Gulf of Oman"),
    "moist_low": ("رطوبة عالية قرب السطح", "moist lower layers"),
    "upslope": ("صعود الهواء على السفوح الشرقية", "air forced up the eastern slopes"),
    "shallow_pbl": ("طبقة حدية ضحلة تحبس الرطوبة", "a shallow layer trapping moisture"),
    "drizzle": ("رذاذ من سحب الكوس", "drizzle from Al-Kous cloud"),
    "basin": ("حوض منخفض يتجمع فيه الهواء البارد", "a low basin where cold air pools"),
    "sabkha": ("سطح سبخي رطب", "a moist sabkha surface"),
    "advected_moisture": ("رطوبة أدخلها نسيم البحر عصراً", "moisture carried inland by the afternoon sea breeze"),
    "model_visibility": ("النماذج تتوقع تدنياً في الرؤية", "models expect low visibility"),
    "saturated": ("الحرارة تقترب من نقطة الندى", "temperature close to the dew point"),
    "jet_mixing": ("رياح علوية تمنع تكوّن الضباب", "low-level jet mixing the air"),
    "jet_mixdown": ("نزول رياح 925 هيكتوباسكال إلى السطح نهاراً", "the 925 hPa jet mixing down by day"),
    "nw_flow": ("رياح شمالية غربية (شمال)", "northwesterly shamal"),
    "southerly": ("رياح جنوبية نشطة في الداخل", "fresh southerlies inland"),
    "sheltered": ("محمي بجبال الحجر", "sheltered by the Hajar"),
    "wet_soil": ("تربة رطبة تقلل إثارة الغبار", "moist soil limits dust"),
    "forced_lift": ("رفع قسري للهواء على سفوح الحجر يوصله لمستوى التكاثف", "air forced up the Hajar slopes past its condensation level"),
    "downslope": ("رياح هابطة من جبال الحجر تشتد على السفح والساحل", "downslope wind off the Hajar, stronger on the lee slope and coast"),
    "advected": ("غبار محمول من خارج الدولة وفق نموذج CAMS", "dust carried in from outside the UAE (CAMS)"),
}


def explain(keys: List[str], lang: str) -> str:
    idx = 0 if lang == "ar" else 1
    seen, out = set(), []
    for k in keys:
        if k in REASONS and k not in seen:
            seen.add(k)
            out.append(REASONS[k][idx])
    return ("، " if lang == "ar" else ", ").join(out)


# ---------------------------------------------------------------------------
# One forecast point/hour -> calibrated probabilities (shared by the site and the alert service)
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Dust from two sources: lifted locally by the wind (shamal index) or carried in (CAMS concentration)
# ---------------------------------------------------------------------------
CAMS_MID = 300.0     # µg/m³ near the surface ≈ 3–4 km visibility (D'Almeida 1986): the 50 % point
# CAMS dust counts in full only when the 10 m wind can keep it in the air near the ground. Airport reports of
# 16–18 Dec 2026 (8 airports, 923 forecast–report pairs, 14 dust reports): every dust report came with a forecast
# wind of 24 km/h or more, while CAMS at 400–1000 µg/m³ with lighter wind (Al Ain all day on the 18th) brought
# visibility of 9–10 km and no dust. Below CAMS_WIND_LOW only CAMS_CALM_SHARE of the CAMS part is kept, rising
# linearly to all of it at CAMS_WIND_FULL. The share in calm air keeps dust carried in on still days (haze).
CAMS_WIND_LOW = 15.0    # km/h
CAMS_WIND_FULL = 25.0   # km/h
CAMS_CALM_SHARE = 0.3


def cams_dust_index(conc: Optional[float]) -> float:
    """Chance (0-100) of a dust event from the CAMS surface concentration (logistic in log-concentration)."""
    if conc is None or conc != conc or conc <= 0:
        return 0.0
    return float(100.0 / (1.0 + math.exp(-3.0 * (math.log(conc) - math.log(CAMS_MID)))))


def cams_wind_share(wind: Optional[float]) -> float:
    """Share (0-1) of the CAMS dust chance that counts at this 10 m wind (km/h); all of it when the wind is unknown."""
    if wind is None or wind != wind:
        return 1.0
    ramp = min(1.0, max(0.0, (float(wind) - CAMS_WIND_LOW) / (CAMS_WIND_FULL - CAMS_WIND_LOW)))
    return CAMS_CALM_SHARE + (1.0 - CAMS_CALM_SHARE) * ramp


def dust_combined(local: float, conc: Optional[float], wind: Optional[float] = None) -> Tuple[float, bool]:
    """Either source can bring dust: P = 1 − (1 − P_local)(1 − P_advected). Returns (index, advected dominates).

    wind (km/h, 10 m) scales the CAMS part with cams_wind_share; without it CAMS counts in full."""
    a = cams_dust_index(conc) * cams_wind_share(wind)
    comb = 100.0 * (1.0 - (1.0 - local / 100.0) * (1.0 - a / 100.0))
    return float(min(100.0, comb)), a >= 15.0 and a > local


def forecast_point(g, fp: Dict, dt, lat: float, lon: float, cal=None, dust_ext: Optional[float] = None) -> Dict:
    """g(key, default) reads one hourly model value. Returns storm/rain/fog/kous/dust (0-100) and the physical reasons."""
    temp = g("temperature_2m", 35.0)
    rh = g("relative_humidity_2m", 50.0)
    wind_dir = g("winddirection_10m", 0.0)
    wind = g("windspeed_10m", 0.0)
    gust = g("windgusts_10m", wind)
    precip_prob = g("precipitation_probability", 0.0)
    v = {
        "t2": temp, "td2": g("dew_point_2m"), "rh2": rh, "ws10": wind, "wd10": wind_dir, "gust": gust,
        "cape": g("cape", 0.0), "cin": g("convective_inhibition"), "li": g("lifted_index"), "pbl": g("boundary_layer_height"),
        "tcwv": g("total_column_integrated_water_vapour"),
        "rh925": g("relative_humidity_925hPa", rh), "rh850": g("relative_humidity_850hPa", 50.0),
        "rh700": g("relative_humidity_700hPa", 50.0), "rh500": g("relative_humidity_500hPa", 50.0),
        "ws925": g("windspeed_925hPa", wind * 1.5), "wd925": g("winddirection_925hPa", wind_dir),
        "ws850": g("windspeed_850hPa", wind * 1.6), "wd850": g("winddirection_850hPa", wind_dir),
        "ws700": g("windspeed_700hPa", wind * 1.8), "wd700": g("winddirection_700hPa", wind_dir),
        "cloud_low": g("cloudcover_low", 0.0), "cloud_mid": g("cloudcover_mid", 0.0),
        "vis": g("visibility"), "soil": g("soil_moisture_0_to_1cm"), "precip_prob": precip_prob,
        "t925": g("temperature_925hPa"), "t850": g("temperature_850hPa"), "t700": g("temperature_700hPa"),
    }
    if v["cin"] is None:
        v["cin"] = 0.0
    # mountain flow (terrain_flow): downslope wind in the lee replaces the models' 10 m wind when stronger, and the
    # forced lift on the windward side feeds Al-Kous cloud and the thunderstorm trigger
    flow = terrain_flow.evaluate(fp, v)
    if flow["lee"].get("active"):
        v["ws10"], v["gust"], v["downslope"] = flow["lee"]["wind"], flow["lee"]["gust"], True
    v["lift"] = flow["lift"]
    res = evaluate(fp, v, dt.hour, dt.month)
    out = {"storm": res["storm"], "fog": res["fog"], "kous": res["kous"], "dust": res["shamal"],
           "rain": rain_prob(res["storm"], precip_prob, res["kous_drizzle"], lat, lon), "why": res["why"],
           "dust_wind": res["shamal"], "fog_pot": res["fog_pot"],
           "wind": v["ws10"], "gust": v["gust"], "wind_model": wind, "flow": flow}
    if dust_ext is not None:
        out["dust"], adv = dust_combined(res["shamal"], dust_ext, v["ws10"])
        if adv:
            out["why"] = {**out["why"], "shamal": ["advected"] + [k for k in out["why"].get("shamal", []) if k != "advected"]}
    # The physical risk index (0-100) stays the main value: maps, colours and warning thresholds use it.
    # The calibrated value is the observed frequency of the event within a 6-hour window, kept alongside.
    for ph in ("storm", "rain", "fog", "kous", "dust"):
        out[ph + "_cal"] = None
    if cal:
        from calibrate import apply as _apply, usable as _usable   # lazy: calibrate imports this module
        cls = station_class(fp)
        # a dust calibration is only valid for the same inputs it was trained on (wind only, or wind + CAMS)
        dust_ok = (cal.get("dust_inputs", "wind") == "wind+cams") == (dust_ext is not None)
        for ph in ("storm", "rain", "fog", "kous", "dust"):
            if (ph == "dust" and not dust_ok) or not _usable(cal, ph):
                continue
            out[ph + "_cal"] = _apply(cal, ph, out[ph], cls)
    return out
