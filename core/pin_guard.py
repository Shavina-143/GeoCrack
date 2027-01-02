"""core/pin_guard.py - stops someone guessing an officer's PIN (owner: Haritha).

Wrong tries are counted per officer account, not per internet address: on Cloud Run many people can
share one address, so a limit per address would let a stranger lock every officer out.

    5 wrong PINs  -> wait 1 minute
    5 more        -> wait 5 minutes
    then every 3  -> wait 15 minutes (never longer: in a disaster the officer must be able to come back)

At that pace trying every 4-digit PIN takes about five weeks, and every 6-digit PIN about nine years.
Signing in with a PIN and no officer ID has one count of its own, shared by all accounts.

A phone that has signed in before is remembered and has its own count, so a stranger who knows the
officer ID cannot lock the officer out of their own phone. A supervisor can unlock an account at once.
The counts are kept in data/pin_guard.json, so restarting the server does not clear them. What is
stored: officer IDs, counts and times. Never a PIN, a phone number or an internet address.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime
from pathlib import Path

from core.safe_json import read_json, update_json

FILE = Path("data") / "pin_guard.json"
WAIT_MIN = (1, 5, 15)            # minutes for the 1st, 2nd and every later lock
TRIES = (5, 5, 3)                # wrong tries allowed before each of them
FORGET_S = 24 * 3600             # a day without a wrong try: start again from the first step
LOG_MAX = 100
PIN_ALONE = "*"                  # sign-in with a PIN and no officer ID has one count of its own
SHORT_PIN = 6                    # shorter than this is shown to the supervisor as "too short"


def _key(officer_id: str, device: str = "") -> str:
    return f"{officer_id}|{device}" if device else officer_id


def _fresh(row: dict | None, now: float) -> dict:
    return dict(row) if row and now - row.get("last", 0) < FORGET_S else {"fails": 0, "locks": 0, "until": 0, "last": 0}


def wait_s(officer_id: str, device: str = "", now: float | None = None) -> int:
    """Seconds this account (on this phone) still has to wait. 0 = may try now."""
    now = now or time.time()
    row = ((read_json(FILE, {}) or {}).get("rows") or {}).get(_key(officer_id, device)) or {}
    return max(0, int(row.get("until", 0) - now + .999))


def wrong(officer_id: str, device: str = "", now: float | None = None) -> int:
    """Count one wrong PIN. Returns the seconds to wait if this try locked the account, else 0."""
    now = now or time.time()
    locked = 0

    def f(d):
        nonlocal locked
        d = d or {}
        rows = {k: r for k, r in (d.get("rows") or {}).items() if now - r.get("last", 0) < FORGET_S}
        row = _fresh(rows.get(_key(officer_id, device)), now)
        row["fails"] += 1
        row["last"] = now
        step = min(row["locks"], len(WAIT_MIN) - 1)
        if row["fails"] >= TRIES[step]:
            locked = WAIT_MIN[step] * 60
            row.update(fails=0, locks=row["locks"] + 1, until=now + locked)
            _log(d, officer_id, "locked", minutes=WAIT_MIN[step], known_phone=bool(device))
        rows[_key(officer_id, device)] = row
        return {**d, "rows": rows}
    update_json(FILE, {}, f)
    return locked


def right(officer_id: str, device: str = "") -> None:
    """The right PIN: this count starts again. A stranger's count on other phones is left as it is."""
    d = read_json(FILE, {}) or {}
    if _key(officer_id, device) in (d.get("rows") or {}):
        update_json(FILE, {}, lambda x: {**(x or {}), "rows": {k: r for k, r in ((x or {}).get("rows") or {}).items()
                                                              if k != _key(officer_id, device)}})


def unlock(officer_id: str, by: str) -> bool:
    """A supervisor clears every count of one account. Returns True if something was cleared."""
    hit = False

    def f(d):
        nonlocal hit
        d = d or {}
        rows = d.get("rows") or {}
        keep = {k: r for k, r in rows.items() if k.split("|", 1)[0] != officer_id}
        hit = len(keep) != len(rows)
        _log(d, officer_id, "unlocked", by=by)
        return {**d, "rows": keep}
    update_json(FILE, {}, f)
    return hit


def _log(d: dict, officer_id: str, event: str, **extra) -> None:
    d["log"] = ((d.get("log") or []) + [{"at": datetime.now().isoformat(timespec="seconds"),
                                          "officer_id": officer_id, "event": event, **extra}])[-LOG_MAX:]


def state(accounts: dict, now: float | None = None) -> dict:
    """For the supervisor's screen: each account, whether it is waiting, and the last lock events."""
    now = now or time.time()
    d = read_json(FILE, {}) or {}
    rows = d.get("rows") or {}

    def one(oid):
        mine = [r for k, r in rows.items() if k.split("|", 1)[0] == oid and now - r.get("last", 0) < FORGET_S]
        wait = max((int(r.get("until", 0) - now + .999) for r in mine), default=0)
        return {"wait_s": max(0, wait), "locks_today": sum(r.get("locks", 0) for r in mine)}
    out = [{"officer_id": oid, "name": a["name"], "gn": a["gn"], "short_pin": len(a["pin"]) < SHORT_PIN, **one(oid)}
           for oid, a in accounts.items()]
    return {"accounts": out, "pin_alone": {"officer_id": PIN_ALONE, **one(PIN_ALONE)}, "log": list(reversed(d.get("log") or []))[:20]}


# ---------- phones that have signed in before ----------

def _sign(secret: bytes, officer_id: str, pin: str, nonce: str) -> str:
    return hmac.new(secret, f"phone|{officer_id}|{pin}|{nonce}".encode(), hashlib.sha256).hexdigest()[:32]


def remember(secret: bytes, officer_id: str, pin: str) -> str:
    """A key this phone keeps after the right PIN. It does not sign anyone in: the PIN is still asked.
    It stops working when the PIN changes."""
    nonce = secrets.token_hex(8)
    return f"{nonce}.{_sign(secret, officer_id, pin, nonce)}"


def known_phone(secret: bytes, officer_id: str, pin: str, key: str | None) -> str:
    """The phone's own counting name when its key is real, else "" (counted with all other phones)."""
    m = re.fullmatch(r"([0-9a-f]{16})\.([0-9a-f]{32})", str(key or ""))
    return m[1] if m and hmac.compare_digest(m[2], _sign(secret, officer_id, pin, m[1])) else ""
