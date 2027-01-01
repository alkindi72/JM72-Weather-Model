"""HTML of the «النشرة الجوية» tab: a dark instrument panel with the five-day headline, the temperature river
and, per day, what changes, a tile map of the six regions, wind and sea.

Pure functions (no Streamlit), fed by bulletin.build_day; app.py puts the pieces on the page. Every value comes
from the forecast table the bulletin is built on (calibrated chances for the phenomena)."""

from __future__ import annotations

import html
from typing import Dict, List, Optional, Sequence

# ---- icons (inline SVG, stroke only, aria-hidden) ------------------------------------------------------
_SUN = ("<circle cx='12' cy='12' r='4.2'/><path d='M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6"
        "M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6'/>")
_CLOUD = "<path d='M7 18h10a4 4 0 0 0 0-8 5 5 0 0 0-9.6 1.5A3.3 3.3 0 0 0 7 18z'/>"
ICONS = {
    "sun": ("#f5c451", _SUN),
    "sun_cloud": ("#f5c451", "<circle cx='8' cy='8' r='3.2'/><path d='M8 1.8v1.4M2 8h1.4M3.7 3.7l1 1M12.3 3.7l-1 1'/>"
                             "<path d='M9 19h8a3.6 3.6 0 0 0 0-7.2 4.6 4.6 0 0 0-8.6 1.4A2.9 2.9 0 0 0 9 19z' stroke='#cbd5e1'/>"),
    "cloud": ("#cbd5e1", _CLOUD),
    "rain": ("#7dd3fc", "<path d='M7 15h10a4 4 0 0 0 0-8 5 5 0 0 0-9.6 1.5A3.3 3.3 0 0 0 7 15z'/><path d='M9 18l-1 2.5M13 18l-1 2.5M17 18l-1 2.5'/>"),
    "storm": ("#facc15", "<path d='M7 14h10a4 4 0 0 0 0-8 5 5 0 0 0-9.6 1.5A3.3 3.3 0 0 0 7 14z' stroke='#cbd5e1'/><path d='M12.5 15l-2.5 4h3l-2 4'/>"),
    "fog": ("#cbd5e1", "<path d='M4 9h16M3 13h18M5 17h14'/>"),
    "dust": ("#e9b872", "<path d='M3 9c3-2 6 2 9 0s6-2 9 0M3 14c3-2 6 2 9 0s6-2 9 0M6 19c2-1.4 4 1.4 6 0'/>"),
}


def icon(name: str, size: int = 30) -> str:
    color, body = ICONS.get(name, ICONS["sun"])
    return (f"<svg width='{size}' height='{size}' viewBox='0 0 24 24' fill='none' stroke='{color}' stroke-width='1.8' "
            f"stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>{body}</svg>")


def icon_for(summary: Dict) -> str:
    if summary.get("storm"):
        return "storm"
    if summary.get("rain"):
        return "rain"
    if summary.get("dust"):
        return "dust"
    if summary.get("fog"):
        return "fog"
    return ["sun", "sun_cloud", "cloud", "cloud"][min(3, int(summary.get("base", 0)))]


def _e(text) -> str:
    return html.escape(str(text), quote=False)


CSS = """
<style>
.bn { max-width: 860px; margin: 6px auto 14px; background: #0b1f33; border-radius: 26px; padding: 22px 18px 18px;
      box-shadow: 0 18px 40px rgba(11,31,51,.28); }
.bn, .bn div, .bn span, .bn p, .bn b, .bn li { color: #e8eef5 !important; font-family: 'Tajawal', system-ui, sans-serif !important; }
.bn .bn-kick { display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.bn .bn-kick span { font-size: 13.5px !important; color: #9fb3c8 !important; }
.bn .bn-kick b { font-size: 13.5px !important; color: #d4af37 !important; letter-spacing: .04em; }
.bn .bn-head { font-size: 27px !important; line-height: 1.45; font-weight: 800; color: #ffffff !important; margin: 8px 0 16px; }
.bn .bn-river { background: #102a43; border: 1px solid #1f3b57; border-radius: 22px; padding: 12px 8px 10px; }
.bn .bn-river > span { font-size: 12.5px !important; color: #9fb3c8 !important; font-weight: 700; padding: 0 8px; }
.bn .bn-cols { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; margin-top: 8px; }
.bn .bn-col { display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 6px 2px; border-radius: 16px; }
.bn .bn-col.on { background: #173a5c; border: 1px solid #d4af37; }
.bn .bn-col b { font-size: 14px !important; }
.bn .bn-col .n { font-size: 12.5px !important; color: #9fb3c8 !important; }
.bn .bn-bar { position: relative; width: 14px; height: 140px; border-radius: 8px; background: #0b1f33; margin: 4px 0; }
.bn .bn-bar i { position: absolute; left: 0; right: 0; border-radius: 8px; background: linear-gradient(#ffb347, #5bb6ff); }
.bn .hi { font-size: 16px !important; font-weight: 800; color: #ffd27a !important; }
.bn .lo { font-size: 13.5px !important; color: #8ec5ff !important; }
.bn-day { max-width: 860px; margin: 4px auto 12px; background: #0b1f33; border-radius: 22px; padding: 16px 14px; }
.bn-day, .bn-day div, .bn-day span, .bn-day p, .bn-day b, .bn-day li { color: #e8eef5 !important; font-family: 'Tajawal', system-ui, sans-serif !important; }
.bn-day .bn-title { font-size: 22px !important; font-weight: 800; color: #ffffff !important; }
.bn-day .bn-chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0; }
.bn-day .bn-chips span { background: #d4af37; color: #102a43 !important; font-size: 14px !important; font-weight: 800; border-radius: 999px; padding: 4px 12px; }
.bn-day .bn-text { background: #102a43; border-radius: 16px; padding: 12px 14px; font-size: 17px !important; line-height: 1.9; margin: 0 0 12px; }
.bn-day .bn-lab { font-size: 13.5px !important; font-weight: 700; color: #9fb3c8 !important; margin: 4px 2px 6px; }
.bn-day .bn-map { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; direction: ltr; }
.bn-day .bn-tile { direction: rtl; display: flex; flex-direction: column; gap: 3px; padding: 10px; border-radius: 14px; border: 1px solid #1f3b57; background: #13304d; min-height: 150px; }
.bn-day .bn-tile.wet { background: #14395a; border-color: #2c6a96; }
.bn-day .bn-tile .rg { font-size: 13.5px !important; font-weight: 800; color: #ffffff !important; line-height: 1.3; }
.bn-day .bn-tile .tx { font-size: 28px !important; font-weight: 800; color: #ffd27a !important; line-height: 1.1; }
.bn-day .bn-tile .tn { font-size: 13.5px !important; color: #8ec5ff !important; }
.bn-day .bn-tile .sk { font-size: 13px !important; color: #cbd5e1 !important; line-height: 1.45; }
.bn-day .bn-tile .ph { font-size: 12.5px !important; font-weight: 700; color: #102a43 !important; background: #7dd3fc; border-radius: 6px; padding: 1px 6px; align-self: flex-start; }
.bn-day .bn-tile .rh { font-size: 12.5px !important; color: #9fb3c8 !important; }
.bn-day .bn-tile .rh span { white-space: nowrap; }
.bn-day .bn-two { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 8px; margin-top: 10px; }
.bn-day .bn-card { background: #102a43; border-radius: 16px; padding: 12px; }
.bn-day .bn-card b { font-size: 14.5px !important; color: #d4af37 !important; }
.bn-day .bn-card p { font-size: 15.5px !important; line-height: 1.8; margin: 4px 0 0; }
.bn-day .bn-sea { margin-top: 6px; }
.bn-day .bn-sea span { font-size: 14px !important; }
.bn-day .bn-gauge { height: 8px; border-radius: 4px; background: #0b1f33; margin: 4px 0 2px; overflow: hidden; }
.bn-day .bn-gauge i { display: block; height: 8px; border-radius: 4px; background: #38bdf8; }
.bn-day .bn-warn { margin-top: 10px; background: #3b2412; border: 1px solid #f59e0b; border-radius: 16px; padding: 10px 14px; }
.bn-day .bn-warn b { color: #fbbf24 !important; font-size: 15px !important; }
.bn-day .bn-warn li { font-size: 15px !important; line-height: 1.7; margin: 3px 0; }
@media (max-width: 640px) {
  .bn { padding: 18px 12px 14px; border-radius: 22px; }
  .bn .bn-head { font-size: 22px !important; }
  .bn .bn-bar { height: 120px; }
  .bn-day { padding: 14px 10px; }
  .bn-day .bn-tile { padding: 8px; min-height: 140px; }
  .bn-day .bn-tile .tx { font-size: 24px !important; }
  .bn-day .bn-text { font-size: 16px !important; }
}
</style>
"""

# tile map: north-west to north-east on top, south-west to east below (LTR grid, like a map)
MAP_ORDER = ["islands", "coast", "mountains", "west", "inland", "east"]
MAP_AR = {"islands": "الجزر", "coast": "المناطق الساحلية", "mountains": "المناطق الجبلية",
          "west": "الغربية (الظفرة)", "inland": "المناطق الداخلية", "east": "الساحل الشرقي"}
MAP_EN = {"islands": "Islands", "coast": "Coast", "mountains": "Mountains",
          "west": "West (Al Dhafra)", "inland": "Interior", "east": "East coast"}


def hero_html(headline: str, issued: str, days: Sequence[Dict], selected: int, lang: str, dir_: str) -> str:
    """days: [{"name", "num", "summary"}] in order."""
    ar = lang == "ar"
    los = [d["summary"].get("lo") for d in days if d["summary"].get("lo") is not None]
    his = [d["summary"].get("hi") for d in days if d["summary"].get("hi") is not None]
    if not his:
        return ""
    lo_s, hi_s = (min(los) if los else min(his) - 10) - 1, max(his) + 1
    span = max(1.0, hi_s - lo_s)
    cols = []
    for i, d in enumerate(days):
        s = d["summary"]
        hi = s.get("hi")
        lo = s.get("lo")
        if hi is None:
            continue
        top = (hi - lo_s) / span * 100
        bottom = ((lo if lo is not None else hi - 1) - lo_s) / span * 100
        bar = f"<i style='bottom:{bottom:.0f}%;height:{max(4, top - bottom):.0f}%'></i>"
        cols.append(
            f"<div class='bn-col{' on' if i == selected else ''}'><b>{_e(d['name'])}</b><span class='n'>{_e(d['num'])}</span>"
            f"{icon(icon_for(s))}<div class='bn-bar'>{bar}</div>"
            f"<span class='hi'>{round(hi)}°</span><span class='lo'>{'—' if lo is None else str(round(lo)) + '°'}</span></div>"
        )
    return (
        f"<div class='bn' dir='{dir_}'>"
        f"<div class='bn-kick'><b>71WM · {'النشرة الجوية' if ar else 'WEATHER BULLETIN'}</b><span>{_e(issued)}</span></div>"
        f"<div class='bn-head'>{_e(headline)}</div>"
        f"<div class='bn-river'><span>{'نهر الحرارة · من الصغرى إلى العظمى' if ar else 'Temperature river · minimum to maximum'}</span>"
        f"<div class='bn-cols'>{''.join(cols)}</div></div></div>"
    )


def day_html(title: str, day: Dict, seas: Dict, lang: str, dir_: str) -> str:
    ar = lang == "ar"
    chips = "".join(f"<span>{_e(c)}</span>" for c in (day.get("changes") or []))
    text = " ".join(p for p in (day["general"], day["humidity"], day["trend"]) if p)
    by_key = {r["key"]: r for r in day["table"]}
    tiles = []
    for k in MAP_ORDER:
        r = by_key.get(k)
        if not r:
            continue
        wet = any(w in r["phenomena"] for w in ("أمطار", "rain"))
        tmin = "—" if r["tmin"] is None else f"{r['tmin']}°"
        tiles.append(
            f"<div class='bn-tile{' wet' if wet else ''}'><span class='rg'>{(MAP_AR if ar else MAP_EN)[k]}</span>"
            f"<span class='tx'>{r['tmax']}°</span><span class='tn'>{'الصغرى' if ar else 'Min'} {tmin}</span>"
            f"<span class='sk'>{_e(r['sky'])}</span>"
            + (f"<span class='ph'>{_e(r['phenomena'])}</span>" if r["phenomena"] else "")
            + f"<span class='rh'>{'الرطوبة' if ar else 'Humidity'} <span dir='ltr'>{_e(r['rh'])}</span></span></div>"
        )
    sea_parts = []
    names = {"الخليج العربي": "gulf", "Arabian Gulf": "gulf", "بحر عُمان": "oman", "Sea of Oman": "oman"}
    for name, line in day["sea"]:
        rng = seas.get(names.get(name, ""))
        width = min(100, (rng[1] / 4.0) * 100) if rng else 0
        sea_parts.append(f"<div class='bn-sea'><span><b>{_e(name)}</b></span><div class='bn-gauge'><i style='width:{width:.0f}%'></i></div>"
                         f"<span>{_e(line)}</span></div>")
    sea_card = (f"<div class='bn-card'><b>{'البحر' if ar else 'Sea'}</b>{''.join(sea_parts)}</div>" if sea_parts else "")
    warn = ""
    if day["warnings"]:
        warn = (f"<div class='bn-warn'><b>⚠️ {'تنبيهات' if ar else 'Advisories'}</b><ul>"
                + "".join(f"<li>{_e(w)}</li>" for w in day["warnings"]) + "</ul></div>")
    return (
        f"<div class='bn-day' dir='{dir_}'><div class='bn-title'>{_e(title)}</div>"
        + (f"<div class='bn-chips'>{chips}</div>" if chips else "<div style='height:10px'></div>")
        + f"<p class='bn-text'>{_e(text)}</p>"
        f"<div class='bn-lab'>{'خريطة المناطق · الشمال إلى الأعلى' if ar else 'Regions map · north up'}</div>"
        f"<div class='bn-map'>{''.join(tiles)}</div>"
        f"<div class='bn-two'><div class='bn-card'><b>{'الرياح' if ar else 'Wind'}</b><p>{_e(day['wind'])}</p></div>{sea_card}</div>"
        f"{warn}</div>"
    )
