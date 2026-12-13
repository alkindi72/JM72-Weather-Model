"""
71wm smart weather lab: small physical models behind the culture-portal experiments.

Each experiment takes a handful of atmospheric inputs (which can be loaded from today's real forecast),
runs a simplified but physically grounded model, and returns a timeline for the animation plus the
numbers and verdict shown to the learner. Pure Python, no Streamlit, so it is unit-tested.
"""

from __future__ import annotations

import math
from typing import Dict, List


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def dewpoint(t_c: float, rh: float) -> float:
    """Magnus formula."""
    a, b = 17.62, 243.12
    g = math.log(max(rh, 1.0) / 100.0) + a * t_c / (b + t_c)
    return b * g / (a - g)


def rel_humidity(t_c: float, td_c: float) -> float:
    a, b = 17.62, 243.12
    return _clamp(100.0 * math.exp(a * td_c / (b + td_c) - a * t_c / (b + t_c)), 1.0, 100.0)


# ---------------------------------------------------------------------------
# 1) Radiation fog through one night (18:00 -> 09:00)
# ---------------------------------------------------------------------------
def fog_night(t_eve: float, td_eve: float, wind_kmh: float, cloud_pct: float, wet_ground: bool = False) -> Dict:
    """Clear calm nights cool the air toward the dew point; wind mixes, cloud blankets, the sun burns it off."""
    hours = list(range(18, 24)) + list(range(0, 10))
    t, td = t_eve, min(td_eve, t_eve)
    blanket = 1.0 - 0.75 * cloud_pct / 100.0                 # cloud returns long-wave radiation
    mixing = math.exp(-wind_kmh / 14.0)                      # wind stirs warmer air down
    T, D, dens, vis = [], [], [], []
    onset = clear = None
    for k, h in enumerate(hours):
        if k:
            if 18 <= h or h < 6:                                 # night: cooling fades as the night goes on
                rate = (2.2 if k < 4 else 1.1 if k < 9 else 0.6) * blanket * (0.35 + 0.65 * mixing)
                if t - td < 0.4:                                 # saturated: latent heat slows further cooling
                    rate *= 0.25
                t -= rate
                if wet_ground:
                    td += 0.12                                   # moist soil feeds vapour overnight
            else:                                                # after sunrise the ground heats the air
                t += 1.6 + 1.4 * (h - 6) / 3.0
            if t < td:                                           # condensation removes vapour: Td follows T down
                td = t
        gap = t - td
        stirred = wind_kmh > 18                                  # too much wind: low stratus, not fog
        d = 0.0 if stirred else _clamp((1.2 - gap) / 1.2, 0.0, 1.0) * (1.0 - wind_kmh / 25.0)
        v = 10.0 if d <= 0.02 else _clamp(10.0 * math.exp(-4.2 * d), 0.05, 10.0)
        if d > 0.45 and onset is None:
            onset = h
        if onset is not None and clear is None and d < 0.2 and (6 <= h <= 9):
            clear = h
        T.append(round(t, 1)); D.append(round(td, 1)); dens.append(round(d, 3)); vis.append(round(v, 2))
    min_vis = min(vis)
    if min_vis < 0.2:
        verdict = "dense"
    elif min_vis < 1.0:
        verdict = "fog"
    elif min_vis < 5.0:
        verdict = "mist"
    else:
        verdict = "none"
    return {"hours": hours, "t": T, "td": D, "density": dens, "vis": vis, "onset": onset, "clear": clear,
            "min_vis": min_vis, "verdict": verdict, "stirred": wind_kmh > 18, "blanket": round(blanket, 2)}


# ---------------------------------------------------------------------------
# 2) Thunderstorm: lifting a surface air parcel
# ---------------------------------------------------------------------------
def storm_parcel(t_sfc: float, td_sfc: float, t500: float, rh_mid: float, mountain: bool = False) -> Dict:
    """Parcel theory: dry ascent to the cloud base (LCL), moist ascent above it; buoyancy at 500 hPa gives LI.
    Mountains add orographic lift (the Hajar effect); dry mid-levels entrain and weaken the updraft."""
    td_sfc = min(td_sfc, t_sfc)
    lcl_m = 125.0 * (t_sfc - td_sfc)                          # Espy's rule
    boost = 2.0 if mountain else 0.0                          # slopes heat and force the parcel up
    z500 = 5600.0
    t_lcl = t_sfc - 9.8 * lcl_m / 1000.0
    moist_rate = 4.6 + 0.12 * max(0.0, 25.0 - t_lcl)           # warm moist air releases more latent heat
    if lcl_m >= z500:
        t_parcel_500 = t_sfc - 9.8 * z500 / 1000.0
    else:
        t_parcel_500 = t_lcl - moist_rate * (z500 - lcl_m) / 1000.0
    t_parcel_500 += boost
    li = t500 - t_parcel_500
    entrain = _clamp((rh_mid - 20.0) / 50.0, 0.25, 1.0)         # dry air mixed in eats buoyancy
    cape = max(0.0, -li) * 260.0 * entrain
    top_km = lcl_m / 1000.0
    if cape > 50:
        top_km = min(16.0, 5.6 + math.sqrt(cape) / 6.5)
    elif lcl_m < 3500 and rh_mid > 35:
        top_km = min(5.0, lcl_m / 1000.0 + 1.2 + (rh_mid - 35) / 40.0)
    if cape >= 2000 and top_km >= 12:
        verdict = "severe"
    elif cape >= 600 and rh_mid >= 35:
        verdict = "storm"
    elif cape >= 150:
        verdict = "towering"
    elif lcl_m < 3500 and rh_mid > 35:
        verdict = "fair"
    else:
        verdict = "clear"
    rain = {"severe": 90, "storm": 70, "towering": 30, "fair": 5, "clear": 0}[verdict]
    return {"lcl_m": round(lcl_m), "li": round(li, 1), "cape": round(cape), "top_km": round(top_km, 1),
            "verdict": verdict, "rain": rain, "lightning": verdict in ("storm", "severe"),
            "hail": verdict == "severe", "entrain": round(entrain, 2), "mountain": mountain,
            "t_parcel_500": round(t_parcel_500, 1), "t_sfc": t_sfc, "t500": t500, "boost": boost,
            "moist": round(moist_rate, 2)}


# ---------------------------------------------------------------------------
# 3) Sea breeze front over a Gulf-coast cross-section (10:00 -> 19:00)
# ---------------------------------------------------------------------------
BREEZE_PLACES = [(0, "الساحل", "Coast"), (25, "الضواحي", "Suburbs"), (60, "سويحان", "Sweihan"), (110, "قرب العين", "Near Al Ain")]


def sea_breeze(t_land: float, t_sea: float, synoptic_kmh: float) -> Dict:
    """Front speed grows with the land-sea contrast (gravity current, ~sqrt of the density difference);
    an offshore background wind (positive = blowing from land to sea) holds the front back."""
    hours = list(range(10, 20))
    dist, pos, speeds = 0.0, [], []
    for h in hours:
        heat = math.sin(math.pi * _clamp((h - 7) / 12.0, 0.0, 1.0))   # land heating peaks mid-afternoon
        contrast = max(0.0, (t_land - t_sea) * heat)
        v = max(0.0, 3.4 * math.sqrt(contrast) - 0.55 * synoptic_kmh)     # km/h
        dist += v
        pos.append(round(dist, 1)); speeds.append(round(v, 1))
    reach = pos[-1]
    converge = synoptic_kmh > 6 and 15 <= reach <= 120 and (t_land - t_sea) >= 6
    reached = [ar for d, ar, en in BREEZE_PLACES if reach >= d]
    verdict = "none" if reach < 3 else ("pinned" if reach < 15 else ("inland" if reach < 70 else "deep"))
    return {"hours": hours, "front_km": pos, "speed": speeds, "reach_km": reach, "verdict": verdict,
            "convergence": converge, "contrast": round(t_land - t_sea, 1), "reached": reached}


# ---------------------------------------------------------------------------
# 4) Wind-blown dust (saltation threshold with soil moisture)
# ---------------------------------------------------------------------------
SURFACES = {"dunes": 0.30, "gravel": 0.42, "sabkha": 0.55}        # dry threshold friction velocity (m/s), crusted desert soils


def dust_lift(wind_kmh: float, soil_moisture: float, surface: str = "dunes") -> Dict:
    """u* from the log wind profile; the threshold rises with soil moisture (Fécan et al. 1999);
    horizontal flux ~ u*^3 (1 - u*t^2/u*^2) (White 1979); visibility falls with the dust load."""
    u10 = wind_kmh / 3.6
    ustar = 0.4 * u10 / math.log(10.0 / 0.001)
    w_res = 0.5                                                     # residual moisture of sandy soil, %
    f_moist = 1.0 if soil_moisture <= w_res else math.sqrt(1.0 + 1.21 * (soil_moisture - w_res) ** 0.68)
    ut = SURFACES.get(surface, 0.30) * f_moist
    flux = 0.0 if ustar <= ut else ustar ** 3 * (1 - (ut / ustar) ** 2) * (1 + ut / ustar)
    load = flux / 0.25                                              # relative dust load (1 = typical dust storm)
    # tuned to UAE reports: ~5 km at 35 km/h, ~1 km at 50 km/h, ~0.3 km at 65 km/h over dry dunes
    vis = 10.0 if flux <= 0 else _clamp(10.0 / (1.0 + 87.0 * flux ** 1.62), 0.05, 10.0)
    thr_kmh = ut / 0.4 * math.log(10.0 / 0.001) * 3.6
    if vis < 0.2:
        verdict = "severe"
    elif vis < 1.0:
        verdict = "storm"
    elif vis < 5.0:
        verdict = "blowing"
    elif flux > 0:
        verdict = "drifting"
    else:
        verdict = "calm"
    return {"ustar": round(ustar, 3), "ut": round(ut, 3), "threshold_kmh": round(thr_kmh), "flux": round(flux, 5),
            "load": round(load, 2), "vis": round(vis, 2), "verdict": verdict, "moist_factor": round(f_moist, 2)}


# ---------------------------------------------------------------------------
# Verdict labels and a rule-based explanation (used when no AI key is configured)
# ---------------------------------------------------------------------------
VERDICTS = {
    "fog": {"none": ("لا ضباب", "No fog"), "mist": ("شبورة خفيفة", "Mist"), "fog": ("ضباب", "Fog"),
            "dense": ("ضباب كثيف", "Dense fog")},
    "storm": {"clear": ("سماء صافية", "Clear sky"), "fair": ("سحب ركامية خفيفة", "Fair-weather cumulus"),
              "towering": ("سحب ركامية متطورة", "Towering cumulus"), "storm": ("عاصفة رعدية", "Thunderstorm"),
              "severe": ("عاصفة رعدية شديدة مع برد", "Severe storm with hail")},
    "breeze": {"none": ("لا يتكوّن نسيم بحر", "No sea breeze"), "pinned": ("نسيم محصور على الساحل", "Breeze pinned at the coast"),
               "inland": ("نسيم يتوغل في الداخل", "Breeze moves inland"), "deep": ("نسيم يتوغل عميقاً", "Breeze reaches deep inland")},
    "dust": {"calm": ("لا غبار", "No dust"), "drifting": ("زحف رملي قرب السطح", "Drifting sand"),
             "blowing": ("غبار مثار", "Blowing dust"), "storm": ("عاصفة غبارية", "Dust storm"),
             "severe": ("عاصفة غبارية شديدة", "Severe dust storm")},
}


def verdict_label(exp: str, key: str, lang: str) -> str:
    a, e = VERDICTS[exp][key]
    return a if lang == "ar" else e


def explain(exp: str, p: Dict, r: Dict, lang: str = "ar") -> str:
    ar = lang == "ar"
    if exp == "fog":
        if r["stirred"]:
            return ("الرياح أقوى من 18 كم/س، فهي تخلط الهواء البارد الملاصق للأرض بالهواء الأدفأ فوقه، فلا يصل إلى نقطة الندى ولا يتكوّن الضباب." if ar else
                    "Wind above 18 km/h mixes the cold air at the ground with warmer air above, so it never reaches the dew point and fog cannot form.")
        if r["verdict"] == "none":
            return (f"الفرق بين الحرارة ونقطة الندى بقي كبيراً، فالهواء لم يتشبّع. {'الغيوم أعادت جزءاً من الحرارة إلى الأرض فأبطأت التبريد. ' if p['cloud'] > 40 else ''}جرّب رفع نقطة الندى أو تقليل الرياح." if ar else
                    f"The gap between temperature and dew point stayed large, so the air never saturated. {'Cloud sent heat back to the ground and slowed the cooling. ' if p['cloud'] > 40 else ''}Try a higher dew point or less wind.")
        return (f"في ليلة {'صافية' if p['cloud'] < 30 else 'غائمة جزئياً'} وهادئة فقدت الأرض حرارتها بالإشعاع، فهبطت حرارة الهواء حتى لامست نقطة الندى نحو الساعة {r['onset']:02d}:00 وتكثّف بخار الماء قطيرات معلّقة. أدنى رؤية {r['min_vis']:.2f} كم، ثم أذابت الشمس الضباب {('نحو ' + str(r['clear']) + ':00') if r['clear'] else 'صباحاً'}." if ar else
                f"On a {'clear' if p['cloud'] < 30 else 'partly cloudy'} calm night the ground lost heat by radiation, the air cooled to its dew point around {r['onset']:02d}:00 and vapour condensed into suspended droplets. Lowest visibility {r['min_vis']:.2f} km; the sun cleared it {('around ' + str(r['clear']) + ':00') if r['clear'] else 'in the morning'}.")
    if exp == "storm":
        base = (f"يصعد الهواء من السطح فيبرد حتى يتشبّع عند قاعدة السحابة على ارتفاع {r['lcl_m']:,} م. " if ar else
                f"Air rising from the surface cools until it saturates at a cloud base of {r['lcl_m']:,} m. ")
        if r["verdict"] in ("storm", "severe"):
            return base + (f"فوقها يبقى أدفأ من محيطه (مؤشر الرفع {r['li']}) فيكسب طاقة {r['cape']:,} جول/كغ ويبني سحابة قمتها نحو {r['top_km']} كم: عاصفة رعدية{' مع احتمال برد' if r['hail'] else ''}." if ar else
                           f"Above it the parcel stays warmer than its surroundings (lifted index {r['li']}), gains {r['cape']:,} J/kg and builds a cloud to about {r['top_km']} km: a thunderstorm{' with possible hail' if r['hail'] else ''}.")
        if r["verdict"] == "clear":
            return base + ("لكن قاعدة السحابة عالية جداً أو الجو مستقر، فيبرد الهواء الصاعد أسرع من محيطه ويعود للهبوط قبل أن يبني سحابة." if ar else
                           "But the base is too high or the air is stable: the rising parcel cools faster than its surroundings and sinks back before building a cloud.")
        return base + (f"الجو قريب من الاستقرار (مؤشر الرفع {r['li']})، فتتكوّن سحب ركامية لا تصل إلى طور العاصفة. {'الطبقات الوسطى الجافة تُضعف التيار الصاعد. ' if p['rh_mid'] < 40 else ''}" if ar else
                       f"The air is close to stable (lifted index {r['li']}), so cumulus forms but does not become a storm. {'Dry mid-levels weaken the updraft. ' if p['rh_mid'] < 40 else ''}")
    if exp == "breeze":
        if r["verdict"] == "none":
            return ("الرياح العامة القادمة من اليابسة أقوى من نسيم البحر فتمنعه من دخول الساحل، أو أن اليابسة ليست أسخن من البحر بما يكفي." if ar else
                    "The background offshore wind is stronger than the breeze and keeps it out, or the land is not warm enough compared with the sea.")
        return (f"سخنت اليابسة أكثر من البحر بـ {r['contrast']}°، فاندفع هواء البحر الأبرد والأثقل نحو الداخل كجبهة وصلت نحو {r['reach_km']:.0f} كم بحلول المساء، رافعاً الرطوبة حيث مرّ.{' التقاء الجبهة بالرياح المعاكسة يرفع الهواء وقد يطلق سحباً ركامية في الداخل.' if r['convergence'] else ''}" if ar else
                f"The land became {r['contrast']}° warmer than the sea, so cooler, denser sea air pushed inland as a front reaching about {r['reach_km']:.0f} km by evening, raising humidity on its way.{' Where it meets the opposing wind, air is forced up and inland cumulus may form.' if r['convergence'] else ''}")
    if r["verdict"] == "calm":
        return (f"الرياح أضعف من عتبة تحريك الحبيبات على هذا السطح (نحو {r['threshold_kmh']} كم/س{'، رفعتها رطوبة التربة' if r['moist_factor'] > 1.05 else ''})، فتبقى الرمال في مكانها." if ar else
                f"The wind is below the threshold that moves grains on this surface (about {r['threshold_kmh']} km/h{', raised by soil moisture' if r['moist_factor'] > 1.05 else ''}), so the sand stays put.")
    return (f"تجاوزت الرياح عتبة {r['threshold_kmh']} كم/س، فبدأت الحبيبات تقفز وتصطدم بالسطح وتقذف الغبار الناعم إلى الأعلى. كمية الغبار تتضاعف مع مكعب سرعة الرياح، لذلك هبطت الرؤية إلى نحو {r['vis']:.1f} كم." if ar else
            f"The wind passed the {r['threshold_kmh']} km/h threshold: grains hop, hit the surface and blast fine dust aloft. The dust load grows with the cube of the wind speed, so visibility dropped to about {r['vis']:.1f} km.")
