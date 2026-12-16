"""UAE observation network: station catalogue, METAR/SYNOP decoding,
model verification and a plain-language reading of current conditions.

Pure functions (no Streamlit).

Station catalogue sources
- WMO WIS2 metadata of the National Center of Meteorology (urn:wmo:md:ae-ncm:
  observations.surface.surface-synop): 18 stations published every 3 hours.
- NOAA/NCEI WMO 1981-2010 climate normals pages for the airport stations.
- Branch et al. (2021), Geosci. Model Dev. 14, 1615-1637, station table
  (Zenodo record 3894544): 46 NCM stations. Its numbers look like WMO numbers
  but are not (see the note above the network below); they are kept as ref.
- The NCM's hourly WIS2 SYNOP reports (ncm_synop.py) for the real WMO numbers
  and positions of its automatic stations.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd

from bulletin import DIR_AR, DIR_EN, ORDER, REGION_AR, REGION_EN, places

# --------------------------------------------------------------------------
# Catalogue
# --------------------------------------------------------------------------
WIS2_PUBLISHED = {41184, 41194, 41196, 41198, 41200, 41216, 41217, 41218,
                  41230, 41231, 41232, 41233, 41234, 41235, 41236, 41237, 41238, 41239}


@dataclass(frozen=True)
class Station:
    wmo: Optional[int]
    name_en: str
    name_ar: str
    lat: float
    lon: float
    elev: float
    kind: str          # Marine / Desert / Mountain / Airport
    icao: Optional[str] = None
    ref: Optional[int] = None   # number in Branch et al. (2021); not a WMO number, never used to match reports

    @property
    def wigos(self) -> str:
        return f"0-20000-0-{self.wmo}" if self.wmo else "—"

    @property
    def in_wis2(self) -> bool:
        return self.wmo in WIS2_PUBLISHED


STATIONS: List[Station] = [
    # airports (WMO numbers from NOAA/NCEI normals; positions from the same records / AIP)
    Station(41194, "Dubai International Airport", "مطار دبي الدولي", 25.25, 55.33, 8, "Airport", "OMDB"),
    Station(41217, "Zayed International Airport", "مطار زايد الدولي", 24.43, 54.65, 27, "Airport", "OMAA"),
    Station(41216, "Al Bateen Executive Airport", "مطار البطين", 24.428, 54.458, 5, "Airport", "OMAD"),
    Station(41196, "Sharjah International Airport", "مطار الشارقة الدولي", 25.33, 55.51, 35, "Airport", "OMSJ"),
    Station(41184, "Ras Al Khaimah International Airport", "مطار رأس الخيمة الدولي", 25.61, 55.94, 31, "Airport", "OMRK"),
    Station(41198, "Fujairah International Airport", "مطار الفجيرة الدولي", 25.11, 56.32, 46, "Airport", "OMFJ"),
    Station(41218, "Al Ain International Airport", "مطار العين الدولي", 24.26, 55.61, 264, "Airport", "OMAL"),
    Station(None, "Al Maktoum International Airport", "مطار آل مكتوم الدولي", 24.896, 55.161, 52, "Airport", "OMDW"),
    Station(None, "Dalma Airport", "مطار دلما", 24.51, 52.34, 15, "Airport", "OMDL"),
    Station(None, "Sir Bani Yas Airport", "مطار صير بني ياس", 24.284, 52.580, 7, "Airport", "OMBY"),
    # NCM network (Branch et al. 2021 / Zenodo 3894544). The numbers in that table (kept as ref) are not WMO station
    # numbers: twelve of them are Omani stations in WMO block 41 (41256 is Muscat, 41254 Saiq, 41259 Jabal Shams...)
    # and 41230-41239 are other UAE stations in the NCM's WIS2 reports (41230 is Al Dhaid). So a SYNOP is matched only
    # by wmo, which is set only where the WIS2 report itself names the station at the same position.
    Station(None, "Abu Al Bukhoosh", "أبو البخوش", 25.495, 53.146, 0, "Marine", ref=41274),
    Station(None, "Ajman", "عجمان", 25.42, 55.40, 0, "Marine", ref=41258),
    Station(None, "Al Ajban", "العجبان", 24.60, 54.90, 51, "Desert", ref=41260),
    Station(None, "Al Aryam", "الأريام", 24.3083, 54.1719, 11, "Marine", ref=41202),
    Station(41230, "Al Dhaid", "الذيد", 25.2369, 55.8169, 104, "Desert", ref=41203),
    Station(None, "Al Ejeili", "العجيلي", 25.02, 54.10, 0, "Marine", ref=41256),
    Station(None, "Al Faqa", "الفقع", 24.7189, 55.6214, 215, "Mountain", ref=41204),
    Station(None, "Al Malaiha", "مليحة", 25.1306, 55.8881, 152, "Desert", ref=41209),
    Station(None, "Al Qor", "القور", 24.9064, 56.1519, 228, "Mountain", ref=41212),
    Station(None, "Al Rass", "الراس", 24.45, 54.30, 3, "Marine", ref=41259),
    Station(41235, "Al Ruwais", "الرويس", 24.0833, 52.8497, 13, "Marine", ref=41214),
    Station(None, "Al Shiweb", "الشويب", 24.7761, 55.7981, 292, "Mountain", ref=41215),
    Station(None, "Al Shuaibah", "الشعيبة", 24.11, 55.60, 209, "Mountain", ref=41261),
    Station(None, "Arylah", "أريله", 24.99, 54.20, 0, "Marine", ref=41262),
    Station(41236, "Ashaab", "أشعب", 24.39, 54.80, 58, "Desert", ref=41264),
    Station(None, "Dalma", "دلما", 24.4908, 52.2914, 10, "Marine", ref=41220),
    Station(None, "Damsa", "دمسة", 24.18, 55.4133, 169, "Desert", ref=41221),
    Station(None, "Dhudna", "ضدنا", 25.511, 56.325, 51, "Marine", ref=41223),
    Station(None, "Falaj Al Moalla", "فلج المعلا", 25.3378, 55.8661, 96, "Desert", ref=41224),
    Station(None, "Hamim", "حميم", 22.9736, 54.3028, 115, "Desert", ref=41225),
    Station(None, "Hatta", "حتا", 24.811, 56.138, 304, "Mountain", ref=41226),
    Station(None, "Jabal Hafeet", "جبل حفيت", 24.0567, 55.7753, 910, "Mountain", ref=41227),
    Station(None, "Jabal Mebreh", "جبل مبرح", 25.6469, 56.1294, 1485, "Mountain", ref=41229),
    Station(None, "Jabal Yanas", "جبل ينس", 25.73, 56.10, 684, "Mountain", ref=41266),
    Station(None, "Khatam Al Shaklah", "خطم الشكلة", 24.2111, 55.9519, 406, "Mountain", ref=41230),
    Station(41237, "Madinat Zayed", "مدينة زايد", 23.6817, 53.6986, 113, "Desert", ref=41231),
    Station(None, "Makassib", "مكاسب", 24.666, 51.824, 0, "Marine", ref=41232),
    Station(None, "Manama", "المنامة", 25.3853, 56.0081, 204, "Mountain", ref=41233),
    Station(None, "Masafi", "مسافي", 25.4475, 56.1172, 453, "Mountain", ref=41234),
    Station(None, "Mezaira", "مزيرعة", 23.145, 53.7786, 204, "Desert", ref=41235),
    Station(None, "Mezyed", "مزيد", 24.0286, 55.8478, 316, "Mountain", ref=41236),
    Station(None, "Mukhariz", "مخيرز", 22.9347, 52.8778, 142, "Desert", ref=41237),
    Station(None, "Owtaid", "وتييد", 23.3956, 53.1028, 145, "Desert", ref=41238),
    Station(None, "Qasyoura", "قصيورة", 22.8286, 54.8194, 95, "Desert", ref=41240),
    Station(None, "Raknah", "ركنة", 24.3456, 55.7081, 282, "Mountain", ref=41242),
    Station(None, "Ras Al Khaimah", "رأس الخيمة", 25.77, 55.94, 7, "Marine", ref=41267),
    Station(None, "Ras Musherib", "رأس مشعيرب", 24.33, 51.65, 0, "Marine", ref=41243),
    Station(None, "Saih Al Salem", "سيح السلم", 24.8275, 55.3119, 78, "Desert", ref=41246),
    Station(None, "Shoukah", "شوكة", 25.11, 56.00, 232, "Mountain", ref=41269),
    Station(None, "Sir Bani Yas", "صير بني ياس", 24.3169, 52.5978, 101, "Marine", ref=41248),
    Station(None, "Sir Bu Nair", "صير بو نعير", 25.22, 54.2339, 4, "Marine", ref=41249),
    Station(None, "Al Tawiyen", "الطويين", 25.56, 56.0703, 164, "Desert", ref=41251),
    Station(41239, "Um Azimul", "أم الزمول", 22.7142, 55.1386, 114, "Desert", ref=41252),
    Station(None, "Um Ghafa", "أم غافة", 24.0667, 55.9333, 361, "Mountain", ref=41253),
    Station(None, "Umm Al Quwain", "أم القيوين", 25.5333, 55.6583, 12, "Marine", ref=41254),
    Station(None, "Yasat", "الياسات", 24.1722, 51.9883, 15, "Marine", ref=41255),
    # NCM automatic stations that report hourly on WIS2 (ncm_synop.py) and are not in the table above
    Station(41231, "Al Jazeera (Liwa)", "الجزيرة (ليوا)", 23.2911, 52.2889, 70, "Desert"),
    Station(41232, "Al Arad", "العراد", 23.8447, 55.5242, 180, "Desert"),
    Station(41233, "Al Ghuwaifat", "الغويفات", 24.1211, 51.6269, 45, "Desert"),
    Station(41234, "Al Khaznah", "الخزنة", 24.1247, 55.1133, 170, "Desert"),
]
ISLANDS = {"Abu Al Bukhoosh", "Dalma", "Dalma Airport", "Sir Bani Yas", "Sir Bani Yas Airport",
           "Sir Bu Nair", "Yasat", "Makassib", "Al Aryam", "Arylah", "Al Ejeili"}


def region_of(s: Station) -> str:
    if s.name_en in ISLANDS:
        return "islands"
    if s.kind == "Mountain" or s.elev >= 400:
        return "mountains"
    if s.lon >= 56.2:
        return "east"
    if s.lon < 54.0:
        return "west"
    if s.kind in ("Marine", "Airport") and s.name_en not in ("Al Ain International Airport",):
        return "coast"
    return "inland"


# --------------------------------------------------------------------------
# Physics helpers
# --------------------------------------------------------------------------
def rh_from(t: Optional[float], td: Optional[float]) -> Optional[float]:
    """Relative humidity from temperature and dew point (Magnus formula)."""
    if t is None or td is None:
        return None
    a, b = 17.625, 243.04
    return max(0.0, min(100.0, 100 * math.exp(a * td / (b + td) - a * t / (b + t))))


def dew_from(t: Optional[float], rh: Optional[float]) -> Optional[float]:
    if t is None or rh is None or rh <= 0:
        return None
    a, b = 17.625, 243.04
    g = math.log(rh / 100) + a * t / (b + t)
    return b * g / (a - g)


# --------------------------------------------------------------------------
# Weather categories (shared by METAR and SYNOP)
# --------------------------------------------------------------------------
WX = {
    "thunder": ("عاصفة رعدية", "Thunderstorm", "⛈️", 6),
    "rain": ("مطر", "Rain", "🌧️", 5),
    "drizzle": ("رذاذ", "Drizzle", "🌦️", 4),
    "dust": ("غبار / عاصفة رملية", "Dust / sand", "🌪️", 4),
    "fog": ("ضباب", "Fog", "🌫️", 4),
    "mist": ("شبورة", "Mist", "🌁", 2),
    "haze": ("غبار عالق / عتامة", "Haze", "😶‍🌫️", 1),
}


def wx_label(cat: Optional[str], lang: str) -> str:
    if not isinstance(cat, str) or cat not in WX:
        return "—"
    ar, en, icon, _ = WX[cat]
    return f"{icon} {ar if lang == 'ar' else en}"


def metar_category(raw: str) -> Optional[str]:
    """Most significant present-weather group in a METAR (before RMK/TEMPO/BECMG)."""
    found = []
    for t in raw.upper().split()[2:]:
        if t in ("RMK", "TEMPO", "BECMG", "NOSIG"):
            break
        core = t.lstrip("+-")
        core = core[2:] if core.startswith("VC") else core
        if not re.fullmatch(r"(MI|BC|PR|DR|BL|SH|TS|FZ)?(DZ|RA|SN|GR|GS|BR|FG|FU|HZ|DU|SA|PO|SQ|SS|DS)*|TS", core) or not core:
            continue
        if "TS" in core:
            found.append("thunder")
        elif "RA" in core:
            found.append("rain")
        elif "DZ" in core:
            found.append("drizzle")
        elif any(x in core for x in ("DU", "SA", "SS", "DS", "PO")):
            found.append("dust")
        elif "FG" in core:
            found.append("fog")
        elif core == "BR":
            found.append("mist")
        elif core in ("HZ", "FU"):
            found.append("haze")
    return max(found, key=lambda c: WX[c][3]) if found else None


def synop_category(ww: Optional[int]) -> Optional[str]:
    if ww is None:
        return None
    if ww in (13, 17, 29) or 91 <= ww <= 99:
        return "thunder"
    if 60 <= ww <= 69 or 80 <= ww <= 84 or ww in (21, 25):
        return "rain"
    if 50 <= ww <= 59 or ww == 20:
        return "drizzle"
    if 6 <= ww <= 9 or 30 <= ww <= 35:
        return "dust"
    if 40 <= ww <= 49 or ww in (11, 12, 28):
        return "fog"
    if ww == 10:
        return "mist"
    if ww in (4, 5):
        return "haze"
    return None


# --------------------------------------------------------------------------
# METAR
# --------------------------------------------------------------------------
def metar_visibility_km(raw: str) -> Optional[float]:
    tokens = raw.upper().split()
    if "CAVOK" in tokens:
        return 10.0
    for tok in tokens[2:]:
        if tok in ("RMK", "TEMPO", "BECMG"):
            break
        if re.fullmatch(r"\d{4}", tok):
            m = int(tok)
            return 10.0 if m >= 9999 else m / 1000
    return None


def parse_metar(item: Dict) -> Dict:
    raw = str(item.get("rawOb") or "")
    t = item.get("temp")
    td = item.get("dewp")
    wdir = item.get("wdir")
    wspd = item.get("wspd")
    gust = item.get("wgst")
    obs_time = item.get("obsTime")
    try:
        ts = pd.Timestamp(int(obs_time), unit="s") if obs_time else pd.Timestamp(item.get("reportTime"))
    except Exception:
        ts = None
    return {
        "time_utc": ts,
        "temp": float(t) if t is not None else None,
        "dew": float(td) if td is not None else None,
        "rh": rh_from(t, td),
        "wind": float(wspd) * 1.852 if isinstance(wspd, (int, float)) else None,
        "gust": float(gust) * 1.852 if isinstance(gust, (int, float)) else None,
        "wdir": float(wdir) if isinstance(wdir, (int, float)) else None,
        "vis": metar_visibility_km(raw),
        "pres": float(item["altim"]) if isinstance(item.get("altim"), (int, float)) else None,
        "wx": metar_category(raw),
        "raw": raw,
        "source": "METAR",
    }


# --------------------------------------------------------------------------
# SYNOP (FM 12, section 1)
# --------------------------------------------------------------------------
def synop_visibility_km(vv: str) -> Optional[float]:
    if not vv.isdigit():
        return None
    v = int(vv)
    if v <= 50:
        return v / 10
    if 56 <= v <= 80:
        return float(v - 50)
    if 81 <= v <= 88:
        return float(30 + (v - 80) * 5)
    if v == 89:
        return 70.0
    table = {90: 0.0, 91: 0.05, 92: 0.2, 93: 0.5, 94: 1.0, 95: 2.0, 96: 4.0, 97: 10.0, 98: 20.0, 99: 50.0}
    return table.get(v)


def _signed_tenths(group: str) -> Optional[float]:
    s, val = group[1], group[2:5]
    if not val.isdigit() or s not in "01":
        return None
    v = int(val) / 10
    return -v if s == "1" else v


def _pressure(group: str) -> Optional[float]:
    val = group[1:5]
    if not val.isdigit():
        return None
    p = int(val) / 10
    return p + 1000 if p < 100 else p


def parse_synop(report: str) -> Optional[Dict]:
    """Decode section 1 of a land SYNOP: 'AAXX YYGGi IIiii iRixhVV Nddff ...'."""
    text = report.replace("=", " ").upper()
    if "AAXX" not in text:
        return None
    tokens = text[text.index("AAXX"):].split()
    if len(tokens) < 5:
        return None
    yyggi, station, irixhvv, nddff = tokens[1], tokens[2], tokens[3], tokens[4]
    if not (len(yyggi) == 5 and station.isdigit() and len(irixhvv) == 5 and len(nddff) == 5):
        return None
    iw = yyggi[4]
    factor = 1.852 if iw in "34" else (3.6 if iw in "01" else None)
    out: Dict = {"wmo": int(station), "day": int(yyggi[:2]) if yyggi[:2].isdigit() else None,
                 "hour": int(yyggi[2:4]) if yyggi[2:4].isdigit() else None,
                 "vis": synop_visibility_km(irixhvv[3:5]), "source": "SYNOP", "raw": " ".join(tokens)}
    dd, ff = nddff[1:3], nddff[3:5]
    rest = tokens[5:]
    if ff.isdigit():
        speed = int(ff)
        if speed == 99 and rest and rest[0].startswith("00"):
            speed = int(rest[0][2:5]) if rest[0][2:5].isdigit() else speed
            rest = rest[1:]
        out["wind"] = speed * factor if factor else None
    out["wdir"] = (None if not dd.isdigit() or dd in ("99",) else (int(dd) * 10 if dd != "00" else None))
    seen = set()
    for g in rest:
        if g in ("333", "555", "222", "444"):
            break
        if len(g) != 5 or g[0] in seen:
            continue
        k = g[0]
        seen.add(k)
        if k == "1":
            out["temp"] = _signed_tenths(g)
        elif k == "2":
            if g[1] == "9" and g[2:5].isdigit():
                out["rh"] = float(int(g[2:5]))
            else:
                out["dew"] = _signed_tenths(g)
        elif k == "4":
            p = _pressure(g)
            # high stations send geopotential (4a3hhh) instead of sea-level pressure
            if p is not None and 940 <= p <= 1060:
                out["pres"] = p
        elif k == "3" and "pres" not in out:
            out["pres_station"] = _pressure(g)
        elif k == "7" and g[1:3].isdigit():
            out["ww"] = int(g[1:3])
    t, td = out.get("temp"), out.get("dew")
    if "rh" not in out:
        out["rh"] = rh_from(t, td)
    elif td is None:
        out["dew"] = dew_from(t, out["rh"])
    out["wx"] = synop_category(out.get("ww"))
    return out


def parse_ogimet(text: str, wanted: Iterable[int]) -> Dict[int, Dict]:
    """Latest decoded SYNOP per station from Ogimet getsynop output.

    Lines look like: 41194,2026,12,11,12,00,AAXX 11121 41194 ...=
    """
    wanted = set(wanted)
    latest: Dict[int, Dict] = {}
    for line in text.splitlines():
        parts = line.split(",", 6)
        if len(parts) < 7 or not parts[0].strip().isdigit():
            continue
        wmo = int(parts[0])
        if wmo not in wanted:
            continue
        try:
            ts = pd.Timestamp(int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5]))
        except Exception:
            continue
        dec = parse_synop(parts[6])
        if not dec or dec.get("temp") is None:
            continue
        dec["time_utc"] = ts
        if wmo not in latest or ts > latest[wmo]["time_utc"]:
            latest[wmo] = dec
    return latest


# --------------------------------------------------------------------------
# Merge observations with model values
# --------------------------------------------------------------------------
def build_table(metars: List[Dict], synops: Dict[int, Dict], model: List[Dict],
                now_utc: pd.Timestamp, max_age_h: float = 3.5) -> pd.DataFrame:
    """One row per station: best live observation if recent, else model estimate."""
    by_icao = {}
    for item in metars or []:
        code = item.get("icaoId")
        if code:
            by_icao[code] = parse_metar(item)
    rows = []
    for i, s in enumerate(STATIONS):
        mdl = model[i] if i < len(model) else {}
        obs = None
        if s.icao and s.icao in by_icao:
            obs = by_icao[s.icao]
        if (obs is None or obs.get("temp") is None) and s.wmo in synops:
            obs = synops[s.wmo]
        age = None
        if obs is not None and obs.get("time_utc") is not None:
            age = (now_utc - pd.Timestamp(obs["time_utc"])).total_seconds() / 3600
            if age > max_age_h:
                obs = None
        live = obs is not None and obs.get("temp") is not None
        src = obs if live else {}

        def pick(key):
            v = src.get(key) if live else None
            return v if v is not None else mdl.get(key)

        rows.append({
            "wmo": s.wmo, "wigos": s.wigos, "icao": s.icao or "", "name_en": s.name_en, "name_ar": s.name_ar,
            "lat": s.lat, "lon": s.lon, "elev": s.elev, "kind": s.kind, "region": region_of(s),
            "wis2": s.in_wis2, "live": live, "source": src.get("source", "MODEL") if live else "MODEL",
            "age_h": round(age, 1) if live and age is not None else None,
            "temp": pick("temp"), "dew": pick("dew"), "rh": pick("rh"), "wind": pick("wind"),
            "gust": pick("gust"), "wdir": pick("wdir"), "vis": src.get("vis") if live else mdl.get("vis"),
            "pres": pick("pres"), "wx": src.get("wx") if live else mdl.get("wx"),
            "raw": src.get("raw", "") if live else "",
            "m_temp": mdl.get("temp"), "m_rh": mdl.get("rh"), "m_wind": mdl.get("wind"), "m_dew": mdl.get("dew"),
        })
    df = pd.DataFrame(rows)
    df["spread"] = df["temp"] - df["dew"]
    df["err_temp"] = (df["m_temp"] - df["temp"]).where(df["live"])
    df["err_rh"] = (df["m_rh"] - df["rh"]).where(df["live"])
    df["err_wind"] = (df["m_wind"] - df["wind"]).where(df["live"])
    return df


def model_wx(code: Optional[float]) -> Optional[str]:
    """WMO weather code from the forecast model (Open-Meteo) to a category."""
    if code is None or pd.isna(code):
        return None
    c = int(code)
    if c >= 95:
        return "thunder"
    if 61 <= c <= 67 or 80 <= c <= 82:
        return "rain"
    if 51 <= c <= 57:
        return "drizzle"
    if c in (45, 48):
        return "fog"
    return None


# --------------------------------------------------------------------------
# Verification and insights
# --------------------------------------------------------------------------
def verification(df: pd.DataFrame) -> Dict:
    live = df[df["live"] & df["err_temp"].notna()]
    if live.empty:
        return {"n": 0}
    by_region = live.groupby("region")["err_temp"].agg(["mean", "count"])
    return {
        "n": int(len(live)),
        "mae_t": float(live["err_temp"].abs().mean()),
        "bias_t": float(live["err_temp"].mean()),
        "mae_rh": float(live["err_rh"].abs().mean()) if live["err_rh"].notna().any() else None,
        "mae_w": float(live["err_wind"].abs().mean()) if live["err_wind"].notna().any() else None,
        "by_region": by_region,
    }


def stations_ar(n: int) -> str:
    if n == 1:
        return "محطة واحدة"
    if n == 2:
        return "محطتين"
    return f"{n} محطات" if n <= 10 else f"{n} محطة"


def _name(row, lang):
    return row["name_ar"] if lang == "ar" else row["name_en"]


def insights(df: pd.DataFrame, local_hour: int, lang: str) -> Dict:
    ar = lang == "ar"
    bullets: List[str] = []
    live = df[df["live"]]
    base = live if len(live) >= 3 else df
    # temperature contrast
    hot = base.loc[base["temp"].idxmax()]
    cold = base.loc[base["temp"].idxmin()]
    reg_t = base.groupby("region")["temp"].mean().reindex([k for k in ORDER if k in set(base["region"])]).dropna()
    head = (
        f"أعلى حرارة الآن {hot['temp']:.0f}° في {_name(hot, lang)}، وأدناها {cold['temp']:.0f}° في {_name(cold, lang)}."
        if ar else
        f"Warmest now {hot['temp']:.0f}° at {_name(hot, lang)}; coolest {cold['temp']:.0f}° at {_name(cold, lang)}."
    )
    if len(reg_t) >= 2:
        warm_r, cool_r = reg_t.idxmax(), reg_t.idxmin()
        gap = reg_t.max() - reg_t.min()
        if gap >= 2:
            bullets.append(
                f"{places([warm_r], lang)} أدفأ من {places([cool_r], lang)} بنحو {gap:.0f}° في المتوسط."
                if ar else f"{places([warm_r], lang).capitalize()} are about {gap:.0f}° warmer than {places([cool_r], lang)} on average."
            )
    # active weather
    active = df[df["wx"].notna() & df["live"]]
    if not active.empty:
        for cat, grp in active.groupby("wx"):
            names = (("، " if ar else ", ").join(_name(r, lang) for _, r in grp.head(4).iterrows()))
            bullets.append(f"{wx_label(cat, lang)} مرصود الآن في: {names}." if ar else f"{wx_label(cat, lang)} observed now at: {names}.")
    # low visibility
    lowvis = df[df["live"] & df["vis"].notna() & (df["vis"] < 5)]
    if not lowvis.empty:
        r = lowvis.loc[lowvis["vis"].idxmin()]
        bullets.append(
            f"أدنى مدى رؤية {r['vis']:.1f} كم في {_name(r, lang)}." if ar
            else f"Lowest visibility {r['vis']:.1f} km at {_name(r, lang)}."
        )
    # fog risk from dew-point spread (evening/night)
    if local_hour >= 17 or local_hour <= 7:
        risk = df[(df["spread"] <= 2.5) & (df["wind"].fillna(0) <= 12)]
        if len(risk) >= 2:
            regs = sorted(set(risk["region"]), key=ORDER.index)
            bullets.append(
                f"الفرق بين الحرارة ونقطة الندى لا يتجاوز 2.5° مع رياح خفيفة في {stations_ar(len(risk))}، ما يرجّح تكوّن الضباب على {places(regs, lang)} خلال الساعات القادمة."
                if ar else
                f"Temperature–dew point spread is 2.5° or less with light wind at {len(risk)} stations, favouring fog over {places(regs, lang)} in the coming hours."
            )
    # sea breeze (daytime): coast cooler than inland with onshore wind
    if 11 <= local_hour <= 17 and {"coast", "inland"} <= set(base["region"]):
        coast = base[base["region"] == "coast"]
        inland = base[base["region"] == "inland"]
        diff = inland["temp"].mean() - coast["temp"].mean()
        onshore = coast["wdir"].dropna()
        onshore_share = ((onshore >= 270) | (onshore <= 45)).mean() if len(onshore) else 0
        if diff >= 3 and onshore_share >= 0.5:
            bullets.append(
                f"نسيم البحر نشط: الرياح على الساحل شمالية إلى شمالية غربية، والمناطق الداخلية أدفأ بنحو {diff:.0f}°."
                if ar else f"Sea breeze active: northerly to northwesterly winds on the coast, inland about {diff:.0f}° warmer."
            )
    # strongest wind
    if df["wind"].notna().any():
        w = df.loc[df["wind"].idxmax()]
        if w["wind"] >= 25:
            d = "" if pd.isna(w["wdir"]) else (DIR_AR if ar else DIR_EN)[int(((w["wdir"] + 22.5) % 360) // 45)]
            bullets.append(
                f"أقوى رياح {d} {w['wind']:.0f} كم/س في {_name(w, lang)}." if ar
                else f"Strongest wind {d} {w['wind']:.0f} km/h at {_name(w, lang)}."
            )
    # model check
    v = verification(df)
    if v["n"]:
        bias = v["bias_t"]
        if abs(bias) >= 1:
            bullets.append(
                f"النموذج {'أدفأ' if bias > 0 else 'أبرد'} من الواقع بنحو {abs(bias):.1f}° في المتوسط على {stations_ar(v['n'])} رصد حي، فيُستحسن {'خفض' if bias > 0 else 'رفع'} توقعات الحرارة للساعات القادمة بالقدر نفسه تقريباً."
                if ar else
                f"The model runs {abs(bias):.1f}° {'warm' if bias > 0 else 'cold'} on average across {v['n']} live stations; nudge near-term temperatures {'down' if bias > 0 else 'up'} by about that much."
            )
        else:
            bullets.append(
                f"النموذج متوافق مع الرصد الآن: متوسط خطأ الحرارة {v['mae_t']:.1f}° على {stations_ar(v['n'])}."
                if ar else f"The model agrees with observations: mean temperature error {v['mae_t']:.1f}° over {v['n']} stations."
            )
    return {"headline": head, "bullets": bullets, "verification": v}


def corrected_series(model_temps: pd.Series, bias: float, hours_to_zero: int = 12) -> pd.Series:
    """Subtract the current model bias, fading it out over ``hours_to_zero`` hours."""
    out = model_temps.copy().astype(float)
    for i in range(len(out)):
        w = max(0.0, 1 - i / hours_to_zero)
        out.iloc[i] = out.iloc[i] - bias * w
    return out


def region_label(key: str, lang: str) -> str:
    return REGION_AR[key] if lang == "ar" else REGION_EN[key]
