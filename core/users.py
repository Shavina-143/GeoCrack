"""GeoCrack - resident sign-up: once, then stay signed in (owner: Haritha).

    valid_nic(nic) / valid_phone(phone)         format checks
    register(name, nic, phone, home_gn, home_ds, home_district, language) -> user (with "token")
    send_code(phone) -> code      SIMULATED SMS code for the prototype (shown on screen)
    check_code(phone, code) -> bool
    user_by_token(token) -> user | None     the app keeps the token in a browser cookie,
                                            so people stay signed in (like Instagram)
    users_in_gn(gn) -> [user]               who to warn when the GN confirms an alert

Privacy (Personal Data Protection Act, No. 9 of 2022):
    - the full NIC is NEVER stored: only a masked version for display (••••••789V)
      and a salted hash, so the same NIC can't register twice
    - data is used only for landslide reporting; see the consent text on the sign-up screen
Stored in data/users.json (never committed: data/ is in .gitignore).
"""

import hashlib
import json

from core.safe_json import read_json, write_json
import os
import random
import re
import secrets
import uuid
from datetime import datetime
from pathlib import Path

USERS_FILE = Path("data") / "users.json"
SALT = os.getenv("BIMSANNA_SALT", "bimsanna-prototype-salt")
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


def _hash(nic: str) -> str:
    return hashlib.sha256((SALT + nic.strip().upper()).encode()).hexdigest()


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


def register(name: str, nic: str, phone: str, home_gn: str, home_ds: str = "",
             home_district: str = "", language: str = "si", keep_token: bool = False) -> dict:
    """Create (or re-open) a resident account. Raises ValueError with a plain message.
    keep_token: only for the shared demo account, so several judges can use it at the same time."""
    if not name.strip():
        raise ValueError("name")
    if not valid_nic(nic):
        raise ValueError("nic")
    if not valid_phone(phone):
        raise ValueError("phone")
    users = _load()
    h = _hash(nic)
    for u in users:
        if u["nic_hash"] == h:           # same person signing in on a new phone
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
