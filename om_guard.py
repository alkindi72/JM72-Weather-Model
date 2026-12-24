"""
Open-Meteo guard for 71wm: counts the calls the site makes and keeps it running when Open-Meteo refuses.

Open-Meteo's free access allows fewer than 10,000 calls a day, 5,000 an hour and 600 a minute, and it
counts a request by its weight, not as one: every location is one call, and a request with more than 10
variables or more than 14 days counts as more (30 variables = 3 calls per location). The main forecast
request alone asks for 109 points and about 30 variables, so it weighs about 330 calls per model.

What this module does, for every Open-Meteo request the site makes:
  * counts the estimated weight per day (UTC) and per hour, and the refusals, for the admin page;
  * keeps the last good answer of each request (in memory, up to MAX_AGE_H hours) and serves it when
    Open-Meteo refuses (429, 5xx) or does not answer, so the site keeps its last forecast instead of
    going blank;
  * after a 429 (limit reached) it stops calling Open-Meteo for a while (Retry-After, or COOLDOWN_S),
    serving the last good answers meanwhile, instead of hammering a service that already said no.

State lives in this imported module, so it survives Streamlit's reruns of app.py for the life of the
server process (Render restarts and sleeps reset it).
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional, Tuple

import requests
from requests.structures import CaseInsensitiveDict

MAX_AGE_H = 12               # oldest answer served in place of a refused one
MAX_ENTRIES = 120            # answers kept in memory (oldest dropped first)
MAX_BYTES = 25_000_000       # a single answer larger than this is not kept
MAX_TOTAL_BYTES = 60_000_000  # all kept answers together (Render's free instance has 512 MB in all)
COOLDOWN_S = 600             # pause after a 429 without Retry-After
FREE_DAILY_LIMIT = 10_000    # Open-Meteo free tier, for the admin gauge

_lock = threading.Lock()
_good: "OrderedDict[Tuple, Tuple[float, bytes, Dict[str, str]]]" = OrderedDict()
_usage: Dict[str, Dict[str, float]] = {}      # "YYYY-MM-DD" -> counters
_hours: Dict[str, float] = {}                 # "YYYY-MM-DDTHH" -> weight
_blocked_until = 0.0
_last_refusal: Optional[str] = None


def _utc() -> datetime:
    return datetime.now(timezone.utc)


def _count_list(v: Any) -> int:
    if v is None:
        return 0
    if isinstance(v, (list, tuple)):
        return len(v)
    return len([x for x in str(v).split(",") if x.strip()])


def weight(params: Dict[str, Any]) -> float:
    """Open-Meteo's weight for one request: locations x max(1, variables/10) x max(1, days/14)."""
    locs = max(1, _count_list(params.get("latitude")))
    nvars = sum(_count_list(params.get(k)) for k in ("hourly", "daily", "current", "minutely_15"))
    days = 0.0
    try:
        days = float(params.get("forecast_days") or 0) + float(params.get("past_days") or 0)
    except (TypeError, ValueError):
        days = 0.0
    if not days and params.get("start_date") and params.get("end_date"):
        try:
            d0 = datetime.fromisoformat(str(params["start_date"]))
            d1 = datetime.fromisoformat(str(params["end_date"]))
            days = (d1 - d0).days + 1
        except ValueError:
            days = 0.0
    return locs * max(1.0, nvars / 10.0) * max(1.0, days / 14.0)


def _key(url: str, params: Dict[str, Any]) -> Tuple:
    return (url.split("//", 1)[-1].split("/", 1)[-1],      # path only: free and paid hosts share answers
            tuple(sorted((k, str(v)) for k, v in params.items() if k != "apikey")))


def _bump(name: str, amount: float = 1.0) -> None:
    day = _utc().strftime("%Y-%m-%d")
    with _lock:
        d = _usage.setdefault(day, {"weight": 0.0, "requests": 0, "refused": 0, "served_saved": 0, "errors": 0})
        d[name] = d.get(name, 0) + amount
        if len(_usage) > 8:
            for old in sorted(_usage)[:-8]:
                _usage.pop(old, None)
        if name == "weight":
            hour = _utc().strftime("%Y-%m-%dT%H")
            _hours[hour] = _hours.get(hour, 0.0) + amount
            if len(_hours) > 48:
                for old in sorted(_hours)[:-48]:
                    _hours.pop(old, None)


def _saved(key: Tuple) -> Optional[requests.Response]:
    with _lock:
        item = _good.get(key)
    if not item:
        return None
    ts, content, headers = item
    if time.time() - ts > MAX_AGE_H * 3600:
        return None
    r = requests.Response()
    r.status_code = 200
    r._content = content
    r.headers = CaseInsensitiveDict(headers)
    r.encoding = "utf-8"
    r.from_saved = True          # type: ignore[attr-defined]
    r.saved_age_s = time.time() - ts  # type: ignore[attr-defined]
    return r


def _keep(key: Tuple, r: requests.Response) -> None:
    content = r.content or b""
    if len(content) > MAX_BYTES:
        return
    headers = {"Content-Type": r.headers.get("Content-Type", "application/json")}
    with _lock:
        now = time.time()
        _good[key] = (now, content, headers)
        _good.move_to_end(key)
        # answers too old to be served are dropped, then the oldest go until count and size fit
        for k in [k for k, v in _good.items() if now - v[0] > MAX_AGE_H * 3600]:
            del _good[k]
        total = sum(len(v[1]) for v in _good.values())
        while _good and (len(_good) > MAX_ENTRIES or total > MAX_TOTAL_BYTES):
            _, old = _good.popitem(last=False)
            total -= len(old[1])


def _refused(code: int) -> requests.Response:
    r = requests.Response()
    r.status_code = code
    r._content = b'{"error": true, "reason": "Open-Meteo paused after a refusal"}'
    r.encoding = "utf-8"
    return r


def get(url: str, params: Dict[str, Any], timeout: int = 20,
        http_get: Optional[Callable[..., requests.Response]] = None, keep: bool = True) -> requests.Response:
    """requests.get for Open-Meteo, counted and protected. Same return type and errors as requests.get,
    except that a refused or failed request returns the last good answer when there is one.

    keep=False: counted, and paused after a 429 like the rest, but the answer is neither kept nor served from the
    kept ones (a visitor's own position must not stay in memory, nor push the site's forecasts out of it)."""
    global _blocked_until, _last_refusal
    http_get = http_get or requests.get
    key = _key(url, params) if keep else None
    saved_for = (lambda k: _saved(k)) if keep else (lambda k: None)
    keep_answer = _keep if keep else (lambda k, r: None)

    if time.time() < _blocked_until:                 # paused after a 429: do not call
        saved = saved_for(key)
        if saved is not None:
            _bump("served_saved")
            return saved
        return _refused(429)

    _bump("requests")
    _bump("weight", weight(params))
    try:
        r = http_get(url, params=params, timeout=timeout)
    except requests.RequestException:
        _bump("errors")
        saved = saved_for(key)
        if saved is not None:
            _bump("served_saved")
            return saved
        raise

    if r.status_code == 200:
        keep_answer(key, r)
        return r
    if r.status_code == 429 or r.status_code >= 500:
        _bump("refused")
        if r.status_code == 429:
            try:
                wait = float(r.headers.get("Retry-After") or COOLDOWN_S)
            except ValueError:
                wait = COOLDOWN_S
            _blocked_until = time.time() + max(60.0, min(wait, 3600.0))
            _last_refusal = _utc().strftime("%Y-%m-%d %H:%M UTC")
        saved = saved_for(key)
        if saved is not None:
            _bump("served_saved")
            return saved
    return r                                          # 400 and the like go back unchanged (callers handle them)


def usage() -> Dict[str, Any]:
    """Counters for the admin page."""
    day = _utc().strftime("%Y-%m-%d")
    hour = _utc().strftime("%Y-%m-%dT%H")
    with _lock:
        today = dict(_usage.get(day, {}))
        last_hour = _hours.get(hour, 0.0)
        saved_n, saved_mb = len(_good), round(sum(len(v[1]) for v in _good.values()) / 1e6, 1)
    return {"day": day, "today": today, "this_hour": last_hour, "daily_limit": FREE_DAILY_LIMIT,
            "paused": time.time() < _blocked_until, "last_refusal": _last_refusal, "saved_answers": saved_n,
            "saved_mb": saved_mb}
