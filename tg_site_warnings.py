"""
Post the site's own published warnings to a Telegram channel.

Same source and the same rules as wa_site_warnings.py (the WhatsApp sender): the warnings the site publishes,
read from feed/warnings.json on the warnings-archive branch. A post therefore says exactly what the site says:
the same warning number, level, areas, start and end, the measured characteristics, and «الخليج العربي».

Each feed item (a warning issued, a real update, a cancellation before its end) is posted once. When one warning
has several unposted items, only the newest is posted. Items older than 6 hours, and warnings already over, are
never posted. A failed post is not recorded, so it is tried again on the next run.

Secrets (environment only, never in the repository):
  TELEGRAM_BOT_TOKEN    the bot's token from @BotFather
  TELEGRAM_CHANNEL_ID   @channelusername for a public channel, or the -100… id of a private one
Optional:
  ALERT_DRY_RUN         true = show what would be posted, post nothing (the default)

Standard library only:
    python tg_site_warnings.py --feed archive/feed/warnings.json --state tg_site_state.json
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from wa_site_warnings import (ADVICE, CODE, KIND_AR, LEVEL_TXT, MONTHS_AR, UAE, ar_time, cancel_reason, due, dt,
                              gulf, latest_only, load_state, news_kind, prune, warning_key)

CHANNEL = "channel"            # the state keeps one "recipient": the channel


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------
def compose(item: dict) -> str:
    """The post, in Telegram HTML. Every value from the feed is escaped."""
    d = item.get("_71wm", {})
    kind = d.get("kind", "")
    level = int(d.get("level") or 1)
    serial = int(d.get("serial") or 0)
    month = d.get("month") or dt(d["start"]).strftime("%Y-%m")
    y, m = (int(x) for x in month.split("-"))
    name = KIND_AR.get(kind, "تحذير")
    news = news_kind(item)
    updates = int(d.get("updates") or 0)
    tag = {"new": "تحذير جديد", "update": f"تحديث رقم {updates}", "cancel": "إلغاء"}[news]

    def e(s) -> str:
        return html.escape(gulf(str(s)), quote=False)

    lines = [f"<b>{e(LEVEL_TXT.get(level, level))} | {e(name)} رقم {serial} ({e(tag)})</b>",
             f"رقم التحذير: {CODE.get(kind, 'WX')}-{month}-{serial:02d} ({e(name)} رقم {serial} لشهر {MONTHS_AR[m - 1]} {y})",
             f"المناطق: {e('، '.join(d.get('areas') or []) or '—')}",
             f"يبدأ: {e(ar_time(dt(d['start'])))}",
             f"ينتهي: {e(ar_time(dt(d['end'])))}"]
    if news == "cancel":
        lines.append("الحالة: أُلغي التحذير")
        reason = cancel_reason(d)
        if reason:
            lines.append(e(reason))
        lines.append("انتهى سريان هذا التحذير.")
    else:
        details = list(d.get("details") or [])
        if details:
            lines.append("الخصائص:")
            lines += [f"• {e(x)}" for x in details]
        advice = ADVICE.get(kind, {})
        tip = advice.get(level) or (advice.get(max(advice)) if advice else "")
        if tip:
            lines.append(f"الإرشادات: {e(tip)}")
    url = str(item.get("url") or "")
    if url.startswith("https://"):
        lines.append(f'<a href="{html.escape(url, quote=True)}">التفاصيل على موقع 71WM</a>')
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Telegram Bot API
# ---------------------------------------------------------------------------
def _post(url: str, body: dict, timeout: int = 30) -> Tuple[int, dict]:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except ValueError:
            return e.code, {}


class Telegram:
    def __init__(self, post: Callable = _post, sleep: Callable = time.sleep):
        self.post, self.sleep = post, sleep
        self.token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        self.chat = os.environ.get("TELEGRAM_CHANNEL_ID", "").strip()

    def ready(self) -> bool:
        return bool(self.token and self.chat)

    def send(self, text: str) -> Tuple[bool, str]:
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"      # never printed: it holds the token
        body = {"chat_id": self.chat, "text": text, "parse_mode": "HTML",
                "link_preview_options": {"is_disabled": True}}
        last = ""
        for attempt in range(4):
            wait = 2 ** attempt * 2
            try:
                code, js = self.post(url, body)
                if code == 200 and js.get("ok"):
                    return True, f"message {js.get('result', {}).get('message_id', '')}"
                last = f"HTTP {code}: {js.get('description', '')}".strip()
                if code == 429:
                    wait = int((js.get("parameters") or {}).get("retry_after") or wait)
                elif code < 500:
                    break              # permanent (bad token, bot not admin, wrong channel id): do not hammer
            except Exception as exc:   # network trouble: try again, without echoing anything that may hold the token
                last = type(exc).__name__
            self.sleep(min(wait, 60))
        return False, last


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------
def run(items: List[dict], state: dict, tg: Optional[Telegram], now: datetime) -> List[dict]:
    """Post what the channel has not had yet. tg=None means trial: nothing is posted."""
    report = []
    sent = state["recipients"].setdefault(CHANNEL, {})
    todo, superseded = latest_only(due(items, sent, now))
    for it in todo:
        text = compose(it)
        ok, info = (True, "dry-run") if tg is None else tg.send(text)
        if ok:
            sent[it["id"]] = now.isoformat()
            for old in superseded:            # the newer post already says everything the older one did
                if warning_key(old) == warning_key(it):
                    sent[old["id"]] = now.isoformat()
        report.append({"id": it["id"], "ok": ok, "info": info, "text": text})
    return report


def summary(now: datetime, items: List[dict], report: List[dict], dry: bool) -> str:
    lines = [f"## 71WM site warnings → Telegram — {now:%Y-%m-%d %H:%M} (UAE){' — DRY RUN' if dry else ''}",
             f"Feed items: {len(items)}", ""]
    if not report:
        lines.append("Nothing new to post.")
    for r in report:
        lines += [f"- {'✅' if r['ok'] else '❌'} {r['id']} · {r['info']}", "", "```", r["text"], "```", ""]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None, now: Optional[datetime] = None, tg: Optional[Telegram] = None) -> int:
    ap = argparse.ArgumentParser(description="Post the site's published warnings to a Telegram channel.")
    ap.add_argument("--feed", default="feed/warnings.json")
    ap.add_argument("--state", default=os.environ.get("TG_SITE_STATE_PATH", "tg_site_state.json"))
    args = ap.parse_args(argv)

    now = (now or datetime.now(timezone.utc)).astimezone(UAE)
    dry = os.environ.get("ALERT_DRY_RUN", "true").strip().lower() not in ("0", "false", "no")
    try:
        items = json.loads(Path(args.feed).read_text(encoding="utf-8")).get("items", [])
    except Exception as exc:
        print(f"Cannot read the feed ({exc}): nothing posted.")
        return 1

    state_path = Path(args.state)
    state = load_state(state_path)
    prune(state, now)

    sender = None
    if not dry:
        sender = tg or Telegram()
        if not sender.ready():
            print("Live mode, but TELEGRAM_BOT_TOKEN / TELEGRAM_CHANNEL_ID are not both set: nothing posted.")
            return 1

    report = run(items, state, sender, now)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    text = summary(now, items, report, dry)
    print(text)
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(text)
    return 0 if all(r["ok"] for r in report) else 1


if __name__ == "__main__":
    sys.exit(main())
