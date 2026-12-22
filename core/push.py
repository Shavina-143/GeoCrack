"""core/push.py — alerts as phone notifications with Firebase Cloud Messaging (owner: Haritha).

A resident taps "Get alerts on this phone"; the browser gives a Firebase token, which is saved here
with the resident's GN division. When the GN officer CONFIRMS a warning, or writes a notice for the area,
every phone saved for that division gets a notification in its own language. Nothing is sent before
the GN decides: the same rule as the SMS.

Switched on only when all of these are set (otherwise the app hides the button and sends nothing):
    FIREBASE_API_KEY, FIREBASE_PROJECT_ID, FIREBASE_SENDER_ID, FIREBASE_APP_ID   the web app's public config
                          (or all four as one line of JSON in FIREBASE_WEB_CONFIG)
    FCM_VAPID_KEY         Cloud Messaging -> Web Push certificates -> key pair
    and server credentials: FIREBASE_CREDENTIALS (key file) or Cloud Run's service account
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from core.safe_json import read_json, update_json

FILE = Path("data") / "push.json"
VAPID = os.getenv("FCM_VAPID_KEY", "").strip()


def web_config() -> dict | None:
    """The Firebase web app's public config: FIREBASE_WEB_CONFIG (one line of JSON), or four simple settings
    (easier to type in PowerShell): FIREBASE_API_KEY, FIREBASE_PROJECT_ID, FIREBASE_SENDER_ID, FIREBASE_APP_ID."""
    try:
        cfg = json.loads(os.getenv("FIREBASE_WEB_CONFIG", "") or "null")
    except ValueError:
        cfg = None
    if not isinstance(cfg, dict):
        env = {k: os.getenv(f"FIREBASE_{v}", "").strip() for k, v in
               (("apiKey", "API_KEY"), ("projectId", "PROJECT_ID"), ("messagingSenderId", "SENDER_ID"), ("appId", "APP_ID"))}
        cfg = env if all(env.values()) else None
    return cfg if isinstance(cfg, dict) and cfg.get("projectId") and cfg.get("messagingSenderId") else None


def is_on() -> bool:
    return bool(VAPID and web_config())


def public_config() -> dict:
    """What the browser needs (all public values; no secret here)."""
    return {"on": True, "config": web_config(), "vapid": VAPID} if is_on() else {"on": False}


def _messaging():
    import firebase_admin
    from firebase_admin import credentials, messaging
    if not firebase_admin._apps:
        key = os.getenv("FIREBASE_CREDENTIALS", "").strip()
        if key and Path(key).exists():
            firebase_admin.initialize_app(credentials.Certificate(key))
        else:   # Cloud Run: the service account of the same Google Cloud project
            firebase_admin.initialize_app(options={"projectId": (web_config() or {}).get("projectId")})
    return messaging


def subscribe(token: str, place: dict, lang: str, user_id: str | None) -> dict:
    token = (token or "").strip()
    if not token or len(token) > 4096:
        raise ValueError("bad token")
    row = {"token": token, "gn": place.get("gn"), "ds": place.get("ds"), "district": place.get("district"),
           "lang": lang if lang in ("si", "ta", "en") else "si", "user_id": user_id,
           "at": datetime.now().isoformat(timespec="seconds")}
    update_json(FILE, [], lambda items: [x for x in (items or []) if x.get("token") != token] + [row])
    return row


def unsubscribe(token: str) -> None:
    update_json(FILE, [], lambda items: [x for x in (items or []) if x.get("token") != token])


def subscribers(match) -> list[dict]:
    return [s for s in (read_json(FILE, default=[]) or []) if match(s)]


def send(subs: list[dict], text_for, url: str = "/") -> dict:
    """text_for(lang) -> (title, body). Data-only messages: the app's service worker shows them.
    Tokens that Firebase says are gone are removed. Returns {"sent": n, "failed": n}."""
    if not subs or not is_on():
        return {"sent": 0, "failed": 0, "on": is_on()}
    messaging = _messaging()
    sent = failed = 0
    dead = []
    by_lang: dict[str, list[dict]] = {}
    for s in subs:
        by_lang.setdefault(s.get("lang") or "si", []).append(s)
    for lang, group in by_lang.items():
        title, body = text_for(lang)
        tokens = [s["token"] for s in group]
        for i in range(0, len(tokens), 500):          # FCM takes up to 500 tokens per call
            chunk = tokens[i:i + 500]
            msg = messaging.MulticastMessage(
                tokens=chunk, data={"title": title, "body": body, "url": url},
                webpush=messaging.WebpushConfig(headers={"Urgency": "high", "TTL": "21600"}))
            res = messaging.send_each_for_multicast(msg)
            sent += res.success_count
            failed += res.failure_count
            for tok, r in zip(chunk, res.responses):
                code = getattr(getattr(r, "exception", None), "code", "") or ""
                if not r.success and ("unregistered" in str(code).lower() or "not-found" in str(code).lower()
                                      or "invalid-argument" in str(code).lower()):
                    dead.append(tok)
    if dead:
        update_json(FILE, [], lambda items: [x for x in (items or []) if x.get("token") not in dead])
    return {"sent": sent, "failed": failed, "on": True}
