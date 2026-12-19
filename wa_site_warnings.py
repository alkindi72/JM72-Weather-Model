"""
Send the site's own published warnings to WhatsApp.

The site writes every warning it publishes to the register on the warnings-archive branch, and
warn_feed.py turns that register into feed/warnings.json. This module reads that feed and sends each
new item to the WhatsApp recipients, so a WhatsApp message always says exactly what the site says:
the same warning number, level, areas, start and end, and the measured characteristics.

One feed item is one piece of news (see warn_feed.py): a warning issued, a real update (level raised,
period extended, new areas) or a cancellation before its end. Each recipient receives each item once.

Rules:
  * An item older than MAX_AGE_H is never sent, so a lost memory or a new recipient never brings a
    flood of old news.
  * A warning whose end has already passed is not sent as news.
  * A failed send is not recorded, so it is tried again on the next run (while still inside MAX_AGE_H).
  * The sea is always «الخليج العربي», never the bare word.

Secrets (environment only, never in the repository), the same as alert_service.py:
  WHATSAPP_TOKEN        permanent System User token from Meta Business
  WHATSAPP_PHONE_ID     the sending number's Phone Number ID
  ALERT_WHATSAPP_TO     recipients, international format without + or 00 (comma/newline separated)
Optional:
  WHATSAPP_TEMPLATE     approved template name (default weather_alert_ar, the one in ALERTS_WHATSAPP.md)
  WHATSAPP_LANG         template language code (default ar)
  WHATSAPP_API_VERSION  default v25.0
  ALERT_DRY_RUN         true = show what would be sent, send nothing (the default)

Standard library only:
    python wa_site_warnings.py --feed archive/feed/warnings.json --state wa_site_state.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

UAE = timezone(timedelta(hours=4))
MAX_AGE_H = 6               # news older than this is never sent
KEEP_DAYS = 40              # how long sent ids are remembered
STATE_VERSION = 1

LEVEL_TXT = {1: "🟡 أصفر", 2: "🟠 برتقالي", 3: "🔴 أحمر"}
KIND_AR = {"fog": "تحذير ضباب", "storm": "تحذير عواصف رعدية", "rain": "تحذير أمطار", "dust": "تحذير غبار",
           "wind": "تحذير رياح نشطة", "sea": "تحذير اضطراب البحر", "now": "تنبيه حدوث"}
CODE = {"fog": "FG", "storm": "TS", "rain": "RA", "dust": "DU", "wind": "WI", "sea": "SE", "now": "OC"}
DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
ADVICE = {
    "storm": {1: "تابع التحديثات وتجنب الأودية ومجاري السيول عند تكوّن السحب.",
              2: "ابتعد عن الأودية والمناطق المنخفضة، وتجنب الأنشطة الخارجية والبحرية وقت الذروة، وثبّت الأشياء القابلة للتطاير.",
              3: "ابقَ في مكان آمن، ولا تعبر الأودية أو الطرق المغمورة إطلاقاً، وأجّل التنقل غير الضروري واتبع تعليمات الجهات الرسمية."},
    "rain":  {1: "قد تكون الطرق زلقة؛ خفّف السرعة واترك مسافة أمان.",
              2: "تجنب المناطق المنخفضة وتجمعات المياه، وخفّف السرعة وأضئ المصابيح.",
              3: "تجنب المناطق المنخفضة والأودية، وأجّل التنقل غير الضروري واتبع تعليمات الجهات الرسمية."},
    "fog":   {1: "قد تنخفض الرؤية أفقياً؛ خفّف السرعة واترك مسافة أمان.",
              2: "خفّف السرعة كثيراً، واستخدم المصابيح المنخفضة، ولا تتجاوز، وتجنب التنقل غير الضروري وقت الذروة.",
              3: "رؤية شبه معدومة: أجّل السفر حتى تتحسن الرؤية، وإن اضطررت فالتزم بأقصى درجات الحذر."},
    "dust":  {1: "قد تنخفض الرؤية بسبب الغبار؛ يُنصح مرضى الحساسية والربو بالحذر.",
              2: "أغلق النوافذ، وارتدِ كمامة عند الخروج، وخفّف السرعة، وتجنب الأنشطة البحرية لاضطراب البحر.",
              3: "ابقَ في الداخل قدر الإمكان، وأجّل التنقل والأنشطة البحرية، وثبّت الأشياء القابلة للتطاير."},
    "wind":  {1: "ثبّت الأشياء القابلة للتطاير، وانتبه أثناء القيادة.",
              2: "ثبّت الأشياء القابلة للتطاير، وتجنب الأنشطة الخارجية والبحرية، وانتبه للمركبات المرتفعة.",
              3: "ابقَ في مكان آمن، وأجّل التنقل والأنشطة الخارجية والبحرية، واتبع تعليمات الجهات الرسمية."},
    "sea":   {1: "توخَّ الحذر عند ممارسة الأنشطة البحرية.",
              2: "تجنب الإبحار والأنشطة البحرية والسباحة.",
              3: "لا تبحر ولا تقترب من الشواطئ، واتبع تعليمات الجهات الرسمية."},
    "now":   {1: "تابع التحديثات وتوخَّ الحذر.",
              2: "توخَّ الحذر وتجنب التنقل غير الضروري في المناطق المتأثرة.",
              3: "ابقَ في مكان آمن واتبع تعليمات الجهات الرسمية."},
}
_BARE_GULF = re.compile(r"الخليج(?!\s*العربي)")


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------
def gulf(text: str) -> str:
    """The sea is always «الخليج العربي», never the bare word."""
    return _BARE_GULF.sub("الخليج العربي", text)


def clean(s: str, limit: int = 300) -> str:
    """Template parameters may not contain new lines, tabs or long runs of spaces."""
    s = re.sub(r"\s+", " ", gulf(str(s))).strip()
    return (s[: limit - 1] + "…") if len(s) > limit else (s or "—")


def dt(value: str) -> datetime:
    d = datetime.fromisoformat(value)
    return d.replace(tzinfo=UAE) if d.tzinfo is None else d.astimezone(UAE)


def ar_time(d: datetime) -> str:
    return f"{DAYS_AR[d.weekday()]} {d.day} {MONTHS_AR[d.month - 1]} الساعة {d:%H:%M}"


def news_kind(item: dict) -> str:
    """new | update | cancel"""
    if str(item.get("id", "")).endswith("-x"):
        return "cancel"
    return "update" if int(item.get("_71wm", {}).get("updates") or 0) else "new"


def compose(item: dict) -> Tuple[List[str], str]:
    """The seven template parameters (same template as ALERTS_WHATSAPP.md) and the plain-text rendering."""
    d = item.get("_71wm", {})
    kind = d.get("kind", "")
    level = int(d.get("level") or 1)
    serial = int(d.get("serial") or 0)
    month = d.get("month") or dt(d["start"]).strftime("%Y-%m")
    y, m = (int(x) for x in month.split("-"))
    sea = d.get("sea") if kind == "sea" else None
    name = d.get("title") or KIND_AR.get(kind, "تحذير")
    code = {"gulf": "SG", "oman": "SO"}.get(sea) or CODE.get(kind, "WX")      # each sea has its own numbering
    news = news_kind(item)
    updates = int(d.get("updates") or 0)

    p1 = f"{code}-{month}-{serial:02d} ({name} رقم {serial} لشهر {MONTHS_AR[m - 1]} {y})"
    tag = {"new": "تحذير جديد", "update": f"تحديث رقم {updates}", "cancel": "إلغاء"}[news]
    p2 = f"{LEVEL_TXT.get(level, level)} ({tag})"
    p3 = name
    p4 = "، ".join(d.get("areas") or []) or "—"
    p5 = f"يبدأ {ar_time(dt(d['start']))} وينتهي {ar_time(dt(d['end']))}"
    details = list(d.get("details") or [])
    if news == "cancel":
        reason = cancel_reason(d)
        p5 = f"أُلغي التحذير ({p5})"
        p6 = reason or "أُلغي التحذير قبل موعد انتهائه."
        p7 = "انتهى سريان هذا التحذير. تابع موقع 71WM لأي تحذير جديد."
    else:
        p6 = "، ".join(details) or "—"
        advice = ADVICE.get(kind, {})
        p7 = advice.get(level) or (advice.get(max(advice)) if advice else "تابع التحديثات وتوخَّ الحذر.")
    params = [clean(x) for x in (p1, p2, p3, p4, p5, p6, p7)]
    return params, render(params)


def cancel_reason(d: dict) -> str:
    if d.get("cancel_reason") == "obs_cleared":
        v = d.get("cleared_vis_km")
        return ("سبب الإلغاء: تحسّنت الرؤية المرصودة في المطارات" + (f" إلى {v:g} كم" if v is not None else "")
                + " ولم يعد الضباب مرصوداً")
    if d.get("cancel_reason") == "obs_calm":
        v = d.get("cleared_wind_kmh")
        return ("سبب الإلغاء: هدأت الرياح المرصودة في المطارات" + (f" إلى {v} كم/س" if v is not None else "")
                + "، ولم تعد بقوة التحذير")
    if d.get("cancel_reason") == "low_chance":
        pr = d.get("chance")
        return "سبب الإلغاء: انخفض الاحتمال الفعلي لحدوثها" + (f" إلى نحو {pr}٪" if pr is not None else "") \
            + "، وهو لا يتجاوز حد إصدار التحذير"
    return ""


def render(p: List[str]) -> str:
    """Plain-text rendering identical to the approved template body (see ALERTS_WHATSAPP.md)."""
    return ("تنبيه طقس من منصة 71wm\n"
            f"رقم التنبيه: {p[0]}\nالمستوى: {p[1]}\nالظاهرة: {p[2]}\nالمناطق: {p[3]}\nالموعد: {p[4]}\n"
            f"الحالة الجوية: {p[5]}\nالإرشادات: {p[6]}\n"
            "رسالة آلية من نماذج عددية معايرة بالرصد الفعلي. التفاصيل الكاملة على موقع 71wm.")


# ---------------------------------------------------------------------------
# Choosing what to send
# ---------------------------------------------------------------------------
def due(items: List[dict], sent: Dict[str, str], now: datetime) -> List[dict]:
    """Items this recipient has not had, still fresh, oldest first."""
    out = []
    for it in items:
        iid = it.get("id")
        d = it.get("_71wm") or {}
        if not iid or iid in sent or not d.get("start") or not d.get("end"):
            continue
        try:
            published = dt(it["date_published"])
            end = dt(d["end"])
        except (KeyError, ValueError):
            continue
        if now - published > timedelta(hours=MAX_AGE_H):
            continue
        if news_kind(it) != "cancel" and end <= now:
            continue                         # already over: not news any more
        out.append(it)
    out.sort(key=lambda i: dt(i["date_published"]))
    return out


def warning_key(item: dict) -> Tuple[str, str, int]:
    d = item.get("_71wm") or {}
    kind = str(d.get("kind"))
    if kind == "sea" and d.get("sea"):          # الخليج العربي and بحر عُمان are numbered apart
        kind = f"sea_{d['sea']}"
    return (str(d.get("month")), kind, int(d.get("serial") or 0))


def latest_only(items: List[dict]) -> Tuple[List[dict], List[dict]]:
    """When one warning has several unsent items (issued, then updated or cancelled), only its newest is sent.
    Returns (to send, superseded)."""
    newest: Dict[Tuple[str, str, int], dict] = {}
    for it in items:                          # items are oldest first
        newest[warning_key(it)] = it
    keep = [it for it in items if newest[warning_key(it)] is it]
    return keep, [it for it in items if newest[warning_key(it)] is not it]


# ---------------------------------------------------------------------------
# WhatsApp Cloud API
# ---------------------------------------------------------------------------
def _post(url: str, headers: dict, body: dict, timeout: int = 30) -> Tuple[int, dict]:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except ValueError:
            return e.code, {}


class WhatsApp:
    def __init__(self, post: Callable = _post, sleep: Callable = time.sleep):
        self.post, self.sleep = post, sleep
        self.token = os.environ.get("WHATSAPP_TOKEN", "").strip()
        self.phone_id = os.environ.get("WHATSAPP_PHONE_ID", "").strip()
        self.template = (os.environ.get("WHATSAPP_TEMPLATE") or "weather_alert_ar").strip()
        self.lang = (os.environ.get("WHATSAPP_LANG") or "ar").strip()
        self.version = (os.environ.get("WHATSAPP_API_VERSION") or "v25.0").strip()

    def ready(self) -> bool:
        return bool(self.token and self.phone_id)

    def send(self, to: str, params: List[str]) -> Tuple[bool, str]:
        body = {"messaging_product": "whatsapp", "to": to, "type": "template",
                "template": {"name": self.template, "language": {"code": self.lang},
                             "components": [{"type": "body",
                                             "parameters": [{"type": "text", "text": x} for x in params]}]}}
        url = f"https://graph.facebook.com/{self.version}/{self.phone_id}/messages"
        last = ""
        for attempt in range(4):
            try:
                code, js = self.post(url, {"Authorization": f"Bearer {self.token}"}, body)
                if code == 200:
                    return True, ((js.get("messages") or [{}])[0]).get("id", "")
                err = js.get("error", {}) if isinstance(js, dict) else {}
                last = f"HTTP {code} {err.get('code', '')}: {err.get('message', '')}".strip()
                if code not in (429, 500, 502, 503, 504):
                    break              # permanent (bad token, unapproved template, number not allowed): do not hammer
            except Exception as exc:   # network trouble: try again
                last = str(exc)
            self.sleep(2 ** attempt * 2)
        return False, last


# ---------------------------------------------------------------------------
# State and run
# ---------------------------------------------------------------------------
def load_state(path: Path) -> dict:
    try:
        s = json.loads(path.read_text(encoding="utf-8"))
        if s.get("version") == STATE_VERSION:
            return s
    except Exception:
        pass
    return {"version": STATE_VERSION, "recipients": {}}


def prune(state: dict, now: datetime) -> None:
    cut = now - timedelta(days=KEEP_DAYS)
    for rec in state["recipients"].values():
        for iid, at in list(rec.items()):
            try:
                if dt(at) < cut:
                    del rec[iid]
            except ValueError:
                del rec[iid]


def recipients() -> List[str]:
    out = []
    for tok in re.split(r"[,;\n]+", os.environ.get("ALERT_WHATSAPP_TO", "")):
        num = re.sub(r"\D", "", tok)
        if num.startswith("00"):
            num = num[2:]
        if 8 <= len(num) <= 15 and num not in out:
            out.append(num)
    return out


def mask(num: str) -> str:
    return num if num == "preview" else f"…{num[-4:]}"


def run(items: List[dict], state: dict, targets: List[str], wa: Optional[WhatsApp], now: datetime) -> List[dict]:
    """Send what each recipient has not had yet. wa=None means trial: record nothing as sent to real numbers."""
    report = []
    for to in targets:
        sent = state["recipients"].setdefault(to, {})
        todo, superseded = latest_only(due(items, sent, now))
        for it in todo:
            params, text = compose(it)
            if wa is None:
                ok, info = True, "dry-run"
            else:
                ok, info = wa.send(to, params)
            if ok:
                sent[it["id"]] = now.isoformat()
                for old in superseded:            # the newer message already says everything the older one did
                    if warning_key(old) == warning_key(it):
                        sent[old["id"]] = now.isoformat()
            report.append({"to": mask(to), "id": it["id"], "ok": ok, "info": info, "text": text})
    return report


def summary(now: datetime, items: List[dict], report: List[dict], dry: bool, n_targets: int) -> str:
    lines = [f"## 71WM site warnings → WhatsApp — {now:%Y-%m-%d %H:%M} (UAE){' — DRY RUN' if dry else ''}",
             f"Feed items: {len(items)} · recipients: {n_targets}", ""]
    if not report:
        lines.append("Nothing new to send.")
    seen = set()
    for r in report:
        lines.append(f"- {'✅' if r['ok'] else '❌'} {r['to']} · {r['id']} · {r['info']}")
        if r["id"] not in seen:
            seen.add(r["id"])
            lines += ["", "```", r["text"], "```", ""]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None, now: Optional[datetime] = None, wa: Optional[WhatsApp] = None) -> int:
    ap = argparse.ArgumentParser(description="Send the site's published warnings to WhatsApp.")
    ap.add_argument("--feed", default="feed/warnings.json")
    ap.add_argument("--state", default=os.environ.get("WA_SITE_STATE_PATH", "wa_site_state.json"))
    args = ap.parse_args(argv)

    now = (now or datetime.now(timezone.utc)).astimezone(UAE)
    dry = os.environ.get("ALERT_DRY_RUN", "true").strip().lower() not in ("0", "false", "no")
    try:
        items = json.loads(Path(args.feed).read_text(encoding="utf-8")).get("items", [])
    except Exception as exc:
        print(f"Cannot read the feed ({exc}): nothing sent.")
        return 1

    state_path = Path(args.state)
    state = load_state(state_path)
    prune(state, now)

    if dry:
        targets, sender = ["preview"], None
    else:
        sender = wa or WhatsApp()
        targets = recipients()
        if not sender.ready() or not targets:
            print("Live mode, but WHATSAPP_TOKEN / WHATSAPP_PHONE_ID / ALERT_WHATSAPP_TO are not all set: nothing sent.")
            return 1

    report = run(items, state, targets, sender, now)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    text = summary(now, items, report, dry, len(targets))
    print(text)
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(text)
    return 0 if all(r["ok"] for r in report) else 1


if __name__ == "__main__":
    sys.exit(main())
