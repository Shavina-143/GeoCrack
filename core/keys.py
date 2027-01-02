"""core/keys.py - the secret keys behind the stored fingerprints (owner: Haritha).

A NIC number has so few possible values that a plain fingerprint of it can be reversed by trying them all.
So the fingerprint is made with a secret key (HMAC-SHA256) that is not in the code and not beside the data.

    NIC_HASH_KEY    the secret, 32 characters or more. On Google Cloud it comes from Secret Manager.
                    On a laptop, if it is not set, a random one is made once in data/nic_key (never committed).
    nic_key()       the key, or None when it is missing on a server
    device_key()    for the fingerprint of a phone's random id; never stops a report

Without NIC_HASH_KEY a server does not start new sign-ups (they answer "signup_off"). Everything else keeps
working: emergencies, reports without an account, people already signed in, and officers.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sys
from pathlib import Path

MIN_LEN = 32
_told = False


def on_server() -> bool:
    return bool(os.getenv("K_SERVICE")) or os.getenv("GEOCRACK_PRODUCTION") == "1"


def nic_key() -> bytes | None:
    global _told
    k = os.getenv("NIC_HASH_KEY", "").strip()
    if len(k) >= MIN_LEN:
        return k.encode()
    if on_server():
        if not _told:
            _told = True
            print("NIC_HASH_KEY is missing or shorter than 32 characters: new sign-ups are off. Reports still work.",
                  file=sys.stderr, flush=True)
        return None
    f = Path("data") / "nic_key"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip().encode()


def device_key() -> bytes:
    k = nic_key() or os.getenv("API_SECRET", "").strip().encode() or b"geocrack-device"
    return hmac.new(k, b"device", hashlib.sha256).digest()      # a different key for a different use
