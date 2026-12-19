"""
Monthly warning register for 71wm.

Every warning gets a serial number per type that restarts each month: تحذير ضباب (1), (2), ...
Marine warnings are numbered separately for each sea: الخليج العربي and بحر عُمان each keep their own sequence.
A warning keeps its number while it is updated (level raised, period extended, new areas); a new
episode of the same type takes the next number. The register for each month is one JSON file kept in
the repository on a separate branch (warnings-archive), so it survives server restarts and redeploys
and does not trigger a redeploy of the site. Without a token it falls back to a local file.
"""

from __future__ import annotations

import base64
import hashlib
import csv
import io
import json
import os
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd

EPISODE_GAP_H = 3          # a warning that comes back within 3 h of the previous end is the same episode
CANCEL_AFTER_H = 2         # a warning that vanished before its end and stayed away 2 h is closed early
                           # (one withdrawn because its chance fell to the issue line or below is closed at once)
TOUCH_EVERY_H = 1          # "last seen" is refreshed at most hourly, to keep writes rare
KIND_AR = {"fog": "تحذير ضباب", "storm": "تحذير عواصف رعدية", "rain": "تحذير أمطار", "dust": "تحذير غبار",
           "wind": "تحذير رياح نشطة", "sea": "تحذير اضطراب البحر", "now": "تنبيه حدوث"}
KIND_EN = {"fog": "Fog warning", "storm": "Thunderstorm warning", "rain": "Rain warning", "dust": "Dust warning",
           "wind": "Strong wind warning", "sea": "Marine warning", "now": "Occurrence alert"}
# marine warnings: one numbering series per sea (keys of warnings_ai.SEA_POINTS start with the sea's name)
SEA_AR = {"gulf": "الخليج العربي", "oman": "بحر عُمان"}
SEA_EN = {"gulf": "Arabian Gulf", "oman": "Sea of Oman"}
STATUS_AR = {"active": "ساري", "ended": "انتهى", "cancelled": "انتهى مبكراً"}
STATUS_EN = {"active": "In force", "ended": "Ended", "cancelled": "Ended early"}
LEVEL_AR = {1: "أصفر", 2: "برتقالي", 3: "أحمر"}
LEVEL_EN = {1: "Yellow", 2: "Orange", 3: "Red"}

# What the site learned about WARN_ARCHIVE_TOKEN from GitHub's answers, for this server process:
#   expires: GitHub's "GitHub-Authentication-Token-Expiration" header (set on tokens with an expiry date)
#   error:   set when GitHub refused the token (expired, revoked or missing the Contents permission)
# The expiry date is also saved once on the warnings-archive branch (status/token.json), where the daily
# token-check workflow reads it and fails two weeks before the token expires.
TOKEN_STATE: Dict[str, Optional[str]] = {"expires": None, "error": None, "error_at": None, "published": None}
TOKEN_STATUS_PATH = "status/token.json"


def month_key(ts: pd.Timestamp) -> str:
    return f"{ts.year}-{ts.month:02d}"


def prev_month_key(ts: pd.Timestamp) -> str:
    p = (ts.replace(day=1) - pd.Timedelta(days=1))
    return month_key(p)


def new_doc(ym: str) -> Dict:
    return {"month": ym, "counters": {}, "warnings": []}


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
class LocalStore:
    """Files on the server's disk (fallback; lost on restart)."""

    def __init__(self, folder: str = "/tmp/71wm_warnings"):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        self.durable = False

    def read(self, ym: str) -> Tuple[Optional[Dict], Optional[str]]:
        path = os.path.join(self.folder, f"{ym}.json")
        if not os.path.exists(path):
            return None, None
        raw = open(path, encoding="utf-8").read()
        return json.loads(raw), hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def write(self, ym: str, doc: Dict, token: Optional[str]) -> bool:
        path = os.path.join(self.folder, f"{ym}.json")
        current = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if (current is None) != (token is None) or (current is not None and hashlib.sha1(current.encode("utf-8")).hexdigest() != token):
            return False                       # someone else wrote meanwhile
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        return True

    def months(self) -> List[str]:
        return sorted((f[:-5] for f in os.listdir(self.folder) if f.endswith(".json")), reverse=True)


class GitHubStore:
    """One JSON file per month in warnings/ on a separate branch of the repository (contents API, sha-guarded)."""

    def __init__(self, repo: str, token: str = "", branch: str = "warnings-archive",
                 get: Optional[Callable] = None, put: Optional[Callable] = None, post: Optional[Callable] = None):
        import requests
        self.repo, self.token, self.branch = repo, token, branch
        self._get, self._put, self._post = get or requests.get, put or requests.put, post or requests.post
        self.durable = True

    def _h(self, auth: bool = True) -> Dict[str, str]:
        h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token and auth:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _note(self, r) -> None:
        """Remember the token's expiry date and any refusal of the token."""
        if not self.token:
            return
        exp = (getattr(r, "headers", None) or {}).get("GitHub-Authentication-Token-Expiration")
        if exp:
            TOKEN_STATE["expires"] = exp
        if r.status_code == 401:
            TOKEN_STATE["error"] = "401"
            TOKEN_STATE["error_at"] = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC")
        elif r.status_code == 403 and "permission" in (getattr(r, "text", "") or "").lower():
            TOKEN_STATE["error"] = "403"
            TOKEN_STATE["error_at"] = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC")
        elif r.status_code in (200, 201) and TOKEN_STATE["error"] == "401":
            TOKEN_STATE["error"] = None

    def _read_get(self, url: str, **kw):
        """GET with the token; if GitHub refuses the token (401), read again without it. The repository is
        public, so the register stays readable (and warnings keep their numbers) after the token expires."""
        r = self._get(url, headers=self._h(), **kw)
        self._note(r)
        if r.status_code == 401 and self.token:
            r = self._get(url, headers=self._h(auth=False), **kw)
        return r

    def _url(self, path: str) -> str:
        return f"https://api.github.com/repos/{self.repo}/contents/{path}"

    def read(self, ym: str) -> Tuple[Optional[Dict], Optional[str]]:
        r = self._read_get(self._url(f"warnings/{ym}.json"), params={"ref": self.branch}, timeout=20)
        if r.status_code == 404:
            return None, None
        if r.status_code != 200:
            raise RuntimeError(f"GitHub read {r.status_code}")
        js = r.json()
        return json.loads(base64.b64decode(js["content"]).decode("utf-8")), js["sha"]

    def _ensure_branch(self) -> None:
        r = self._get(f"https://api.github.com/repos/{self.repo}/git/ref/heads/{self.branch}", headers=self._h(), timeout=20)
        if r.status_code == 200:
            return
        base = None
        for b in ("main", "master"):
            rb = self._get(f"https://api.github.com/repos/{self.repo}/git/ref/heads/{b}", headers=self._h(), timeout=20)
            if rb.status_code == 200:
                base = rb.json()["object"]["sha"]
                break
        if base:
            self._post(f"https://api.github.com/repos/{self.repo}/git/refs", headers=self._h(),
                       json={"ref": f"refs/heads/{self.branch}", "sha": base}, timeout=20)

    def write(self, ym: str, doc: Dict, token: Optional[str]) -> bool:
        if not self.token:
            return False
        body = {"message": f"Warnings register {ym}", "branch": self.branch,
                "content": base64.b64encode(json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8")).decode()}
        if token:
            body["sha"] = token
        r = self._put(self._url(f"warnings/{ym}.json"), headers=self._h(), json=body, timeout=25)
        self._note(r)
        if r.status_code in (401, 403):           # token expired, revoked or without write permission
            return False
        if r.status_code == 404 or (r.status_code == 422 and "branch" in r.text.lower()):
            self._ensure_branch()
            r = self._put(self._url(f"warnings/{ym}.json"), headers=self._h(), json=body, timeout=25)
            self._note(r)
        return r.status_code in (200, 201)        # 409/422 = changed meanwhile: caller re-reads and retries

    def publish_token_status(self) -> None:
        """Save the token's expiry date on the archive branch once (and again only when it changes)."""
        exp = TOKEN_STATE["expires"]
        if not (self.token and exp) or TOKEN_STATE["published"] == exp:
            return
        url = self._url(TOKEN_STATUS_PATH)
        r = self._read_get(url, params={"ref": self.branch}, timeout=20)
        sha = None
        if r.status_code == 200:
            js = r.json()
            sha = js.get("sha")
            try:
                if json.loads(base64.b64decode(js["content"]).decode("utf-8")).get("token_expires") == exp:
                    TOKEN_STATE["published"] = exp
                    return
            except Exception:
                pass
        doc = {"token_expires": exp, "seen_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
               "note": "Expiry date of WARN_ARCHIVE_TOKEN, as GitHub reported it to the site. Read by token_check.yml."}
        body = {"message": "Warnings register token status", "branch": self.branch,
                "content": base64.b64encode(json.dumps(doc, indent=1).encode("utf-8")).decode()}
        if sha:
            body["sha"] = sha
        w = self._put(url, headers=self._h(), json=body, timeout=25)
        self._note(w)
        if w.status_code in (200, 201):
            TOKEN_STATE["published"] = exp

    def put_file(self, path: str, text: str, message: str, tries: int = 3) -> bool:
        """Create or replace one file on the archive branch (used by forecast_feed.py). Needs the token."""
        if not self.token:
            return False
        url = self._url(path)
        content = base64.b64encode(text.encode("utf-8")).decode()
        for _ in range(tries):
            r = self._read_get(url, params={"ref": self.branch}, timeout=20)
            sha = r.json().get("sha") if r.status_code == 200 else None
            body = {"message": message, "branch": self.branch, "content": content}
            if sha:
                body["sha"] = sha
            w = self._put(url, headers=self._h(), json=body, timeout=40)
            self._note(w)
            if w.status_code in (200, 201):
                return True
            if w.status_code in (401, 403):       # token expired, revoked or without write permission
                return False
            if w.status_code == 404 or (w.status_code == 422 and "branch" in (w.text or "").lower()):
                self._ensure_branch()
            # 409/422: the file changed meanwhile, read its new sha and try again
        return False

    def months(self) -> List[str]:
        r = self._read_get(self._url("warnings"), params={"ref": self.branch}, timeout=20)
        if r.status_code != 200:
            return []
        return sorted((x["name"][:-5] for x in r.json() if x.get("name", "").endswith(".json")), reverse=True)


def token_status(now: Optional[pd.Timestamp] = None) -> Dict[str, Optional[object]]:
    """Expiry date and days left of WARN_ARCHIVE_TOKEN as GitHub last reported it, and any refusal."""
    now = now if now is not None else pd.Timestamp.now(tz="UTC")
    exp = TOKEN_STATE["expires"]
    days = None
    if exp:
        try:
            t = pd.Timestamp(exp.replace(" UTC", "+00:00"))
            t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
            days = int((t - now).total_seconds() // 86400)
        except Exception:
            days = None
    return {"expires": exp, "days_left": days, "error": TOKEN_STATE["error"], "error_at": TOKEN_STATE["error_at"]}


def default_store():
    token = (os.getenv("WARN_ARCHIVE_TOKEN") or "").strip()
    repo = os.getenv("WARN_ARCHIVE_REPO", "alkindi72/JM72-Weather-Model")
    if token:
        return GitHubStore(repo, token)
    return LocalStore(os.getenv("WARN_ARCHIVE_DIR", "/tmp/71wm_warnings"))


# ---------------------------------------------------------------------------
# Register logic
# ---------------------------------------------------------------------------
def _ts(x) -> pd.Timestamp:
    return pd.Timestamp(x)


def sea_of(w: Dict) -> Optional[str]:
    """"gulf" or "oman" for a marine warning (from its stored field, else its point keys), None otherwise.
    Records made before the seas were numbered apart carry no field: their keys tell the sea."""
    if w.get("kind") != "sea":
        return None
    if w.get("sea") in SEA_AR:
        return w["sea"]
    keys = list(w.get("keys") or [])
    if keys and all(str(k).startswith("oman") for k in keys):
        return "oman"
    return "gulf" if keys else None


def series(w: Dict) -> str:
    """The numbering series: the warning type, and for marine warnings the sea as well (sea_gulf, sea_oman)."""
    sea = sea_of(w)
    return f"sea_{sea}" if sea else w["kind"]


def title_ar(w: Dict) -> str:
    sea = sea_of(w)
    return f"{KIND_AR['sea']} في {SEA_AR[sea]}" if sea else KIND_AR.get(w["kind"], w["kind"])


def title_en(w: Dict) -> str:
    sea = sea_of(w)
    return f"{KIND_EN['sea']} ({SEA_EN[sea]})" if sea else KIND_EN.get(w["kind"], w["kind"])


def next_serial(doc: Dict, ser: str) -> int:
    """Next number of a series this month. Never below a number already in the month's register, so the
    sequence carries on even if the counter were lost; episodes carried over from last month do not count."""
    used = [int(r["serial"]) for r in doc.get("warnings", []) if not r.get("from_month") and series(r) == ser]
    n = max([int(doc["counters"].get(ser, 0))] + used) + 1
    doc["counters"][ser] = n
    return n


def _same_episode(rec: Dict, card: Dict) -> bool:
    return (rec["kind"] == card["kind"] and series(rec) == series(card) and set(rec["keys"]) & set(card["keys"])
            and _ts(card["start"]) <= _ts(rec["end"]) + pd.Timedelta(hours=EPISODE_GAP_H))


def _withdraw_keys(rec: Dict, drop: List[str]) -> bool:
    """Take areas whose chance fell too low off a warning that stays in force elsewhere."""
    drop = [k for k in drop if k in rec["keys"]]
    if not drop or len(drop) >= len(rec["keys"]):
        return False
    if len(rec["areas"]) == len(rec["keys"]):      # areas follow keys one to one: remove the same entries
        rec["areas"] = [a for k, a in zip(rec["keys"], rec["areas"]) if k not in drop]
    rec["keys"] = [k for k in rec["keys"] if k not in drop]
    return True


def merge(doc: Dict, cards: List[Dict], now: pd.Timestamp, carried: Optional[List[Dict]] = None,
          withdrawn: Optional[List[Dict]] = None) -> bool:
    """Update the month's register with the warnings in force now. Returns True when something changed.

    withdrawn: hazards and areas the site left out because their chance is at or below the issue line
    (warnings_ai.WARN_MIN_CHANCE), or, with reason "obs_cleared", because the airports there no longer report
    the fog that was observed, or, with reason "obs_calm", because the strong wind observed there has eased. A warning still in force there is cancelled at once (or loses those areas)."""
    changed = False
    withdrawn = [x for x in (withdrawn or []) if x.get("kind") in KIND_AR and x.get("keys")]
    recs = doc["warnings"]
    for c in carried or []:                     # episodes still running from last month keep their number
        if not any(r.get("from_month") == c["month"] and r["serial"] == c["serial"] and series(r) == series(c) for r in recs):
            recs.append({**c, "from_month": c["month"]})
            changed = True
    active = [r for r in recs if r["status"] == "active"]
    matched = set()
    for c in cards:
        if c.get("kind") not in KIND_AR or not c.get("keys"):
            continue
        rec = next((r for r in active if _same_episode(r, c)), None)
        if rec is None:
            n = next_serial(doc, series(c))
            rec = {"serial": n, "month": doc["month"], "kind": c["kind"], "title": title_ar(c), "level": c["level"],
                   "keys": list(c["keys"]), "areas": list(c.get("areas_ar") or c["areas"]),
                   "start": _ts(c["start"]).isoformat(), "end": _ts(c["end"]).isoformat(),
                   "issued": now.isoformat(), "last_seen": now.isoformat(), "updates": 0, "status": "active",
                   "details": list(c.get("details_ar") or c["details"])}
            if sea_of(c):
                rec["sea"] = sea_of(c)
            recs.append(rec)
            active.append(rec)
            changed = True
        else:
            upd = False
            if c["level"] > rec["level"]:
                rec["level"], upd = c["level"], True
            new_keys = [k for k in c["keys"] if k not in rec["keys"]]
            if new_keys:
                rec["keys"] += new_keys
                rec["areas"] += [a for a in (c.get("areas_ar") or c["areas"]) if a not in rec["areas"]]
                upd = True
            if _ts(c["end"]) > _ts(rec["end"]):
                rec["end"], upd = _ts(c["end"]).isoformat(), True
            for x in withdrawn:
                if _same_episode(rec, x) and _withdraw_keys(rec, [k for k in x["keys"] if k not in c["keys"]]):
                    upd = True
            if upd:
                rec["updates"] = rec.get("updates", 0) + 1
                rec["details"] = list(c.get("details_ar") or c["details"])
                rec["last_seen"] = now.isoformat()
                changed = True
            elif now - _ts(rec["last_seen"]) >= pd.Timedelta(hours=TOUCH_EVERY_H):
                rec["last_seen"] = now.isoformat()
                changed = True
        matched.add(id(rec))
    for r in active:
        if id(r) in matched:
            continue
        low = next((x for x in withdrawn if _same_episode(r, x)), None)
        if now >= _ts(r["end"]):
            r["status"], changed = "ended", True
        elif low is not None:                    # chance at the issue line or below, or the airports cleared: cancel now
            r["status"], changed = "cancelled", True
            if now > _ts(r["start"]):            # already running: it ends now; not yet begun: its period is kept
                r["end"] = now.isoformat()
            r["cancelled_at"], r["cancel_reason"] = now.isoformat(), low.get("reason") or "low_chance"
            if r["cancel_reason"] == "obs_cleared":
                r["cleared_vis_km"] = low.get("vis_km")
            elif r["cancel_reason"] == "obs_calm":
                r["cleared_wind_kmh"] = low.get("wind_kmh")
            else:
                r["chance"], r["min_chance"] = low.get("chance"), low.get("min_chance")
        elif now - _ts(r["last_seen"]) >= pd.Timedelta(hours=CANCEL_AFTER_H):
            r["status"], r["end"], changed = "cancelled", _ts(r["last_seen"]).isoformat(), True
            r["cancelled_at"] = now.isoformat()
    return changed


def sync(store, cards: List[Dict], now: pd.Timestamp, tries: int = 4, withdrawn: Optional[List[Dict]] = None) -> Dict:
    """Read-modify-write with optimistic locking. Returns the current month's register."""
    ym = month_key(now)
    doc: Dict = new_doc(ym)
    try:
        doc = _sync(store, cards, now, tries, withdrawn, ym)
    finally:
        if hasattr(store, "publish_token_status"):
            try:
                store.publish_token_status()
            except Exception:
                pass
    return doc


def _sync(store, cards: List[Dict], now: pd.Timestamp, tries: int, withdrawn: Optional[List[Dict]], ym: str) -> Dict:
    doc: Dict = new_doc(ym)
    for _ in range(tries):
        doc, tok = store.read(ym)
        doc = doc or new_doc(ym)
        carried = []
        if not doc["warnings"] and not doc["counters"]:      # first write of the month: continue running episodes
            prev, _t = store.read(prev_month_key(now))
            carried = [r for r in (prev or {}).get("warnings", []) if r["status"] == "active" and not r.get("from_month")]
        if not merge(doc, cards, now, carried, withdrawn):
            return doc
        if store.write(ym, doc, tok):
            return doc
    return doc


def serial_for(card: Dict, doc: Dict) -> Optional[int]:
    """Number to show on a card (works for any display language through the language-free keys)."""
    for r in doc.get("warnings", []):
        if r["status"] == "active" and _same_episode(r, card):
            return r["serial"]
    return None


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def _low_note(r: Dict, ar: bool) -> str:
    """' (أُلغي لانخفاض الاحتمال إلى نحو 10٪)' for a warning withdrawn by the chance rule, the clearing of
    observed fog for one withdrawn when the airports cleared, else ''."""
    if r.get("cancel_reason") == "obs_cleared":
        v = r.get("cleared_vis_km")
        if ar:
            return " (انتهى بتحسّن الرؤية المرصودة في المطار" + (f" إلى {v:g} كم" if v is not None else "") + ")"
        return " (ended: airport visibility improved" + (f" to {v:g} km" if v is not None else "") + ")"
    if r.get("cancel_reason") == "obs_calm":
        v = r.get("cleared_wind_kmh")
        if ar:
            return " (انتهى بهدوء الرياح المرصودة في المطار" + (f" إلى {v} كم/س" if v is not None else "") + ")"
        return " (ended: airport wind eased" + (f" to {v} km/h" if v is not None else "") + ")"
    if r.get("cancel_reason") != "low_chance":
        return ""
    pr = r.get("chance")
    if ar:
        return " (أُلغي لانخفاض الاحتمال" + (f" إلى نحو {pr}٪" if pr is not None else "") + ")"
    return " (withdrawn: low chance" + (f", about {pr}%" if pr is not None else "") + ")"


def to_frame(doc: Dict, lang: str = "ar") -> pd.DataFrame:
    ar = lang == "ar"
    rows = []
    for r in sorted(doc.get("warnings", []), key=lambda r: (series(r), r.get("from_month", ""), r["serial"])):
        kind = title_ar(r) if ar else title_en(r)
        num = f"{r['serial']}" + ((" (من الشهر السابق)" if ar else " (from previous month)") if r.get("from_month") else "")
        rows.append({
            ("النوع" if ar else "Type"): kind, ("الرقم" if ar else "No."): num,
            ("المستوى" if ar else "Level"): (LEVEL_AR if ar else LEVEL_EN).get(r["level"], r["level"]),
            ("المناطق" if ar else "Areas"): "، ".join(r["areas"]) if ar else ", ".join(r["areas"]),
            ("البداية" if ar else "Start"): _ts(r["start"]).strftime("%Y-%m-%d %H:%M"),
            ("النهاية" if ar else "End"): _ts(r["end"]).strftime("%Y-%m-%d %H:%M"),
            ("الإصدار" if ar else "Issued"): _ts(r["issued"]).strftime("%Y-%m-%d %H:%M"),
            ("التحديثات" if ar else "Updates"): r.get("updates", 0),
            ("الحالة" if ar else "Status"): (STATUS_AR if ar else STATUS_EN).get(r["status"], r["status"]) + _low_note(r, ar),
            ("الخصائص" if ar else "Characteristics"): " | ".join(r.get("details", [])),
        })
    return pd.DataFrame(rows)


def to_csv(doc: Dict, lang: str = "ar") -> bytes:
    """UTF-8 with BOM so Excel opens Arabic correctly."""
    buf = io.StringIO()
    to_frame(doc, lang).to_csv(buf, index=False, quoting=csv.QUOTE_MINIMAL)
    return ("﻿" + buf.getvalue()).encode("utf-8")
