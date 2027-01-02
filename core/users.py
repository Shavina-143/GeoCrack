"""GeoCrack - resident sign-up: once, then stay signed in (owner: Haritha).

    valid_nic(nic) / valid_phone(phone)         format checks
    register(name, nic, phone, home_gn, home_ds, home_district, language) -> user (with "token")
    sms_on() / sms_config()                     real SMS codes with Firebase Phone Authentication (SMS_LOGIN=1)
    phone_from_firebase(id_token) -> phone      the number Google checked with the SMS code
    send_code(phone) -> code      without SMS_LOGIN: a DEMO code shown on screen, clearly marked as such
    check_code(phone, code) -> bool
    set_area(user_id, place)                    the person's area comes from their location, never from a form
    user_by_token(token) -> user | None     the app keeps the token in a browser cookie,
                                            so people stay signed in (like Instagram)
    users_in_gn(gn) -> [user]               who to warn when the GN confirms an alert

Privacy (Personal Data Protection Act, No. 9 of 2022):
    - the full NIC is NEVER stored: only a masked version for display (••••••789V)
      and a fingerprint made with a secret key (core/keys.py), so the same NIC can't register twice
    - data is used only for landslide reporting; see the consent text on the sign-up screen
Stored in data/users.json (never committed: data/ is in .gitignore).
"""

import hashlib
import hmac
import json

from core.keys import nic_key
from core.safe_json import one_at_a_time, read_json, write_json
import os
import random
import re
import secrets
import uuid
from datetime import datetime
from pathlib import Path

USERS_FILE = Path("data") / "users.json"
OLD_SALT = os.getenv("BIMSANNA_SALT", "bimsanna-prototype-salt")   # only to recognise accounts made before 2 Jan 2027
KEYED = "k1:"                                                       # a fingerprint made with the secret key starts with this
DEMO_HASH = "demo"                                                 # the shared demo account has no real NIC
DEMO_NIC = "200012345678"
_codes: dict[str, str] = {}   # phone -> code (in memory; prototype only)


def valid_nic(nic: str) -> bool:
    """Old NIC: 9 digits + V or X (123456789V). New NIC: 12 digits (200012345678)."""
    nic = (nic or "").strip().upper()
    return bool(re.fullmatch(r"\d{9}[VX]", nic) or re.fullmatch(r"\d{12}", nic))


def valid_phone(phone: str) -> bool:
    """Sri Lankan mobile: 07XXXXXXXX or +947XXXXXXXX."""
    p = re.sub(r"[\s-]", "", phone or "")
    return bool(re.fullmatch(r"(?:\+94|0)7\d{8}", p))


def mask_nic(nic: str) -> str:
    nic = nic.strip().upper()
    return "•" * (len(nic) - 4) + nic[-4:]


def _old_hash(nic: str) -> str:
    return hashlib.sha256((OLD_SALT + nic.strip().upper()).encode()).hexdigest()


def _keyed(old_hash: str, key: bytes) -> str:
    return KEYED + hmac.new(key, old_hash.encode(), hashlib.sha256).hexdigest()


@one_at_a_time(USERS_FILE)
def protect_old_hashes() -> int:
    """Fingerprints saved before the secret key existed are locked with the key, all at once (safe to repeat).
    It works on the stored fingerprint, so nobody has to type their NIC again. Returns how many changed."""
    key = nic_key()
    users, n, demo = _load(), 0, _old_hash(DEMO_NIC)
    for u in users:
        h = u.get("nic_hash") or ""
        new = DEMO_HASH if h == demo else _keyed(h, key) if key and re.fullmatch(r"[0-9a-f]{64}", h) else h
        if new != h:
            u["nic_hash"] = new
            n += 1
    if n:
        _save(users)
    return n


def signup_on() -> bool:
    return nic_key() is not None


def _load() -> list[dict]:
    try:
        return read_json(USERS_FILE, [])
    except (OSError, ValueError):
        return []


def _save(users: list[dict]) -> None:
    USERS_FILE.parent.mkdir(exist_ok=True)
    write_json(USERS_FILE, users)


def send_code(phone: str) -> str:
    """SIMULATED: a real app would send this by SMS. The prototype shows it on screen."""
    code = f"{random.randint(0, 999999):06d}"
    _codes[re.sub(r'[\s-]', '', phone)] = code
    return code


def check_code(phone: str, code: str) -> bool:
    return _codes.get(re.sub(r"[\s-]", "", phone)) == (code or "").strip()


def same_phone(a: str | None, b: str | None) -> bool:
    tail = lambda x: re.sub(r"\D", "", x or "")[-9:]
    return len(tail(a)) == 9 and tail(a) == tail(b)


def sms_config() -> dict | None:
    """Firebase web config for Phone Authentication (public values), or None when it is not set up."""
    from core.push import web_config
    c = web_config()
    if not c or not c.get("apiKey"):
        return None
    return {**c, "authDomain": c.get("authDomain") or os.getenv("FIREBASE_AUTH_DOMAIN", "").strip() or f"{c['projectId']}.firebaseapp.com"}


def sms_on() -> bool:
    return os.getenv("SMS_LOGIN", "").strip().lower() in ("1", "true", "yes") and bool(sms_config())


def phone_from_firebase(id_token: str) -> str:
    """The phone number inside a Firebase sign-in token. Google signed it after the right SMS code was typed,
    so the number cannot be made up by the browser. Raises ValueError when the token is not valid."""
    from core.push import _messaging
    _messaging()                                   # starts firebase_admin with the same credentials as push
    from firebase_admin import auth
    try:
        return auth.verify_id_token(id_token).get("phone_number") or ""
    except Exception as e:
        raise ValueError("code") from e


@one_at_a_time(USERS_FILE)
def set_area(user_id: str, place: dict) -> None:
    """Remember which GN division the person is in, so that a warning confirmed there reaches them."""
    if not place.get("gn"):
        return
    users = _load()
    for u in users:
        if u["id"] == user_id and u.get("home_gn") != place["gn"]:
            u.update({"home_gn": place["gn"], "home_ds": place.get("ds") or "", "home_district": place.get("district") or ""})
            _save(users)
            return


@one_at_a_time(USERS_FILE)
def register(name: str, nic: str, phone: str, home_gn: str = "", home_ds: str = "",
             home_district: str = "", language: str = "si", keep_token: bool = False) -> dict:
    """Create (or re-open) a resident account. Raises ValueError with a plain message.
    keep_token: only for the shared demo account, so several judges can use it at the same time."""
    if not name.strip():
        raise ValueError("name")
    if not valid_nic(nic):
        raise ValueError("nic")
    if not valid_phone(phone):
        raise ValueError("phone")
    key = nic_key()
    if not key and not keep_token:
        raise ValueError("signup_off")
    protect_old_hashes()
    h = DEMO_HASH if keep_token else _keyed(_old_hash(nic), key)   # the shared demo account has no real NIC
    users = _load()
    for u in users:
        if u["nic_hash"] == h:           # same person signing in on a new phone
            if not same_phone(u.get("phone"), phone):
                raise ValueError("nic_phone")   # knowing someone's NIC must not open their account
            if not (keep_token and u.get("token")):
                u["token"] = secrets.token_urlsafe(24)
            u.update({"phone": phone, "language": language})
            _save(users)
            return u
    user = {
        "id": "u-" + uuid.uuid4().hex[:8], "name": name.strip(),
        "nic_masked": mask_nic(nic), "nic_hash": h, "phone": phone.strip(),
        "home_gn": home_gn, "home_ds": home_ds, "home_district": home_district,
        "language": language, "token": secrets.token_urlsafe(24),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    users.append(user)
    _save(users)
    return user


def user_by_token(token: str | None) -> dict | None:
    if not token:
        return None
    return next((u for u in _load() if u.get("token") == token), None)


def users_in_gn(gn: str) -> list[dict]:
    return [u for u in _load() if u.get("home_gn") == gn]
