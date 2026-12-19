"""
Public warnings feed for 71wm (RSS 2.0 and JSON Feed 1.1).

The site page is built with JavaScript, so feed readers and services such as IFTTT cannot read the
warnings from it. This module turns the monthly warning register (warnings/YYYY-MM.json on the
warnings-archive branch, written by warn_archive.py) into two static files that any reader can poll:

    feed/warnings.xml   RSS 2.0
    feed/warnings.json  JSON Feed 1.1

Only the published warnings of the register go into the feed (type, number, level, areas, start, end,
measurable characteristics, status). Nothing from the AI lab or the admin pages is read.

Each item's id is the warning's month, type (for marine warnings also the sea: الخليج العربي and بحر عُمان
are numbered apart) and serial number plus its update count, so a reader
notifies once when a warning is issued and once more for each real update (level raised, period
extended, new areas), once if it is cancelled before its end (for example when its chance falls to the
issue line or below), and never for the hourly "still in force" refresh.

Standard library only, so the feed job needs no installs:
    python warn_feed.py --archive <folder with YYYY-MM.json files> --out <folder for the feed files>
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from typing import Dict, List, Optional
from xml.sax.saxutils import escape

UAE = timezone(timedelta(hours=4))          # the register stores UAE local time without an offset
SITE_URL = "https://jm72-weather-model.onrender.com"
FEED_BASE = "https://raw.githubusercontent.com/alkindi72/JM72-Weather-Model/warnings-archive/feed"
KEEP_DAYS = 3                               # ended warnings stay in the feed this long after their end
MAX_ITEMS = 50

LEVEL_AR = {1: "أصفر", 2: "برتقالي", 3: "أحمر"}
LEVEL_ICON = {1: "🟡", 2: "🟠", 3: "🔴"}
STATUS_AR = {"active": "ساري", "ended": "انتهى", "cancelled": "انتهى مبكراً"}
DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
_BARE_GULF = re.compile(r"الخليج(?!\s*العربي)")


def _gulf(text: str) -> str:
    """The sea is always «الخليج العربي», never the bare word."""
    return _BARE_GULF.sub("الخليج العربي", text)


SEA_AR = {"gulf": "الخليج العربي", "oman": "بحر عُمان"}


def _sea(r: Dict) -> Optional[str]:
    """The sea of a marine warning ("gulf" / "oman"), from its field or, for older records, its point keys."""
    if r.get("kind") != "sea":
        return None
    if r.get("sea") in SEA_AR:
        return r["sea"]
    keys = [str(k) for k in r.get("keys") or []]
    if keys and all(k.startswith("oman") for k in keys):
        return "oman"
    return "gulf" if keys else None


def _title(r: Dict) -> str:
    sea = _sea(r)
    if sea:
        return f"تحذير اضطراب البحر في {SEA_AR[sea]}"
    return r.get("title", "تحذير")


def _dt(value: str) -> datetime:
    d = datetime.fromisoformat(value)
    return d.replace(tzinfo=UAE) if d.tzinfo is None else d.astimezone(UAE)


def _ar_time(d: datetime) -> str:
    return f"{DAYS_AR[d.weekday()]} {d.day} {MONTHS_AR[d.month - 1]} {d.year}، الساعة {d:%H:%M}"


def load_register(folder: str, months: List[str]) -> List[Dict]:
    recs: List[Dict] = []
    for ym in months:
        path = os.path.join(folder, f"{ym}.json")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        for r in doc.get("warnings", []):
            if r.get("from_month"):          # a running episode copied from last month: the original is in that month's file
                continue
            recs.append(r)
    return recs


def _months_to_read(now: datetime) -> List[str]:
    first = now.replace(day=1)
    prev = first - timedelta(days=1)
    return [f"{now.year}-{now.month:02d}", f"{prev.year}-{prev.month:02d}"]


def to_items(recs: List[Dict], now: datetime, site_url: str = SITE_URL) -> List[Dict]:
    items = []
    for r in recs:
        try:
            start, end, issued = _dt(r["start"]), _dt(r["end"]), _dt(r["issued"])
            updated = _dt(r.get("last_seen") or r["issued"])
        except (KeyError, ValueError):
            continue
        status = r.get("status", "active")
        if status != "active" and end < now - timedelta(days=KEEP_DAYS):
            continue
        level = int(r.get("level", 1))
        updates = int(r.get("updates", 0))
        areas = [_gulf(a) for a in r.get("areas", [])]
        details = [_gulf(d) for d in r.get("details", [])]
        name = f"{_title(r)} ({r['serial']})"
        sea = _sea(r)
        # the sea goes into the id of warnings numbered per sea; older records keep the id they were published with
        series = f"{r['kind']}-{r['sea']}" if r.get("sea") in SEA_AR else r["kind"]
        # a warning cancelled before its end gets its own item, so readers are told once that it was cancelled
        cancelled = status == "cancelled" and bool(r.get("cancelled_at"))
        prefix = "إلغاء: " if cancelled else ("تحديث: " if updates else "")
        title = f"{prefix}{LEVEL_ICON.get(level, '')} {name}، المستوى {LEVEL_AR.get(level, level)}: {'، '.join(areas)}".strip()
        lines = [
            f"{name}",
            f"المستوى: {LEVEL_AR.get(level, level)}",
            f"المناطق: {'، '.join(areas)}",
            f"يبدأ: {_ar_time(start)}",
            f"ينتهي: {_ar_time(end)}",
        ]
        if details:
            lines.append("الخصائص:")
            lines += [f"• {d}" for d in details]
        lines.append(f"الحالة: {'أُلغي' if cancelled else STATUS_AR.get(status, status)}")
        if cancelled:
            try:
                lines.append(f"وقت الإلغاء: {_ar_time(_dt(r['cancelled_at']))}")
            except ValueError:
                pass
        if r.get("cancel_reason") == "obs_cleared":
            v = r.get("cleared_vis_km")
            lines.append("سبب الإلغاء: تحسّنت الرؤية المرصودة في المطارات" + (f" إلى {v:g} كم" if v is not None else "")
                         + " ولم يعد الضباب مرصوداً")
        if r.get("cancel_reason") == "obs_calm":
            v = r.get("cleared_wind_kmh")
            lines.append("سبب الإلغاء: هدأت الرياح المرصودة في المطارات" + (f" إلى {v} كم/س" if v is not None else "")
                         + "، ولم تعد بقوة التحذير")
        if r.get("cancel_reason") == "low_chance":
            pr, line = r.get("chance"), r.get("min_chance")
            lines.append("سبب الإلغاء: انخفض الاحتمال الفعلي لحدوثها" + (f" إلى نحو {pr}٪" if pr is not None else "")
                         + (f"، وهو لا يتجاوز حد إصدار التحذير ({line:g}٪)" if line is not None else ""))
        if updates:
            lines.append(f"عدد التحديثات: {updates}")
        try:
            published = _dt(r["cancelled_at"]) if cancelled else (updated if updates else issued)
        except ValueError:
            published = updated if updates else issued
        items.append({
            "id": f"71wm-{r.get('month', start.strftime('%Y-%m'))}-{series}-{r['serial']}-u{updates}" + ("-x" if cancelled else ""),
            "title": title,
            "text": "\n".join(lines),
            "published": published,
            "url": site_url.rstrip("/") + "/?p=control",
            "data": {"kind": r["kind"], "sea": sea, "title": _title(r), "serial": r["serial"], "month": r.get("month"), "level": level,
                     "level_name": LEVEL_AR.get(level), "areas": areas, "start": start.isoformat(),
                     "end": end.isoformat(), "issued": issued.isoformat(), "status": status,
                     "updates": updates, "details": details,
                     "cancel_reason": r.get("cancel_reason"), "chance": r.get("chance"),
                     "cleared_vis_km": r.get("cleared_vis_km"), "cleared_wind_kmh": r.get("cleared_wind_kmh")},
        })
    items.sort(key=lambda i: i["published"], reverse=True)
    return items[:MAX_ITEMS]


def to_rss(items: List[Dict], now: datetime, site_url: str = SITE_URL, feed_base: str = FEED_BASE) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
           "<channel>",
           "<title>تحذيرات 71WM للطقس في الإمارات</title>",
           f"<link>{escape(site_url)}</link>",
           "<description>التحذيرات الجوية المنشورة على موقع 71WM: النوع والمستوى والمناطق ووقت البداية والنهاية والخصائص المقيسة.</description>",
           "<language>ar</language>",
           f"<lastBuildDate>{format_datetime(now)}</lastBuildDate>",
           "<ttl>15</ttl>",
           f'<atom:link href="{escape(feed_base)}/warnings.xml" rel="self" type="application/rss+xml"/>']
    for i in items:
        out += ["<item>",
                f"<title>{escape(i['title'])}</title>",
                f"<link>{escape(i['url'])}</link>",
                f'<guid isPermaLink="false">{escape(i["id"])}</guid>',
                f"<pubDate>{format_datetime(i['published'])}</pubDate>",
                f"<category>{escape(i['data']['kind'])}</category>",
                f"<description>{escape(i['text']).replace(chr(10), '&lt;br/&gt;')}</description>",
                "</item>"]
    out += ["</channel>", "</rss>"]
    return "\n".join(out) + "\n"


def to_json_feed(items: List[Dict], site_url: str = SITE_URL, feed_base: str = FEED_BASE) -> str:
    feed = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": "تحذيرات 71WM للطقس في الإمارات",
        "home_page_url": site_url,
        "feed_url": f"{feed_base}/warnings.json",
        "language": "ar",
        "items": [{"id": i["id"], "url": i["url"], "title": i["title"], "content_text": i["text"],
                   "date_published": i["published"].isoformat(), "tags": [i["data"]["kind"]],
                   "_71wm": i["data"]} for i in items],
    }
    return json.dumps(feed, ensure_ascii=False, indent=1) + "\n"


def build(archive: str, out: str, now: Optional[datetime] = None, site_url: str = SITE_URL) -> int:
    now = (now or datetime.now(UAE)).astimezone(UAE)
    items = to_items(load_register(archive, _months_to_read(now)), now, site_url)
    os.makedirs(out, exist_ok=True)
    # lastBuildDate only moves when the items change, so the files (and the branch) stay quiet otherwise
    xml_path, json_path = os.path.join(out, "warnings.xml"), os.path.join(out, "warnings.json")
    body = to_json_feed(items, site_url)
    old = open(json_path, encoding="utf-8").read() if os.path.exists(json_path) else None
    if old != body or not os.path.exists(xml_path):
        with open(json_path, "w", encoding="utf-8") as fh:
            fh.write(body)
        with open(xml_path, "w", encoding="utf-8") as fh:
            fh.write(to_rss(items, now, site_url))
    return len(items)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Build the 71wm public warnings feed from the monthly register.")
    ap.add_argument("--archive", default="warnings", help="folder holding YYYY-MM.json register files")
    ap.add_argument("--out", default="feed", help="folder to write warnings.xml and warnings.json")
    ap.add_argument("--site-url", default=os.getenv("SITE_URL") or SITE_URL)
    a = ap.parse_args(argv)
    n = build(a.archive, a.out, site_url=a.site_url)
    print(f"feed: {n} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
