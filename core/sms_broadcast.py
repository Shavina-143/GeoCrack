"""core/sms_broadcast.py - the three SMS messages for a whole area, as a PREVIEW (owner: Haritha).

GeoCrack never sends these. An SMS to everyone in an area goes out through the Disaster Management Centre
(DMC) and the phone companies, and that needs an agreement we do not have yet. This file writes the exact
words, counts what they would cost, and keeps the officer's prepared messages so they can be shown and tested.

    rain       heavy rain: look for warning signs, with a link to send a photo
    leave      leave now: NO link (nobody should stop to open a web page), names one checked safety centre.
               Only for one GN division, and only with an approval from NBRI or DMC written down.
    shelters   open safety centres, with a link to the list

Rules: fixed words, no AI. Never an example centre. Every link stops after 3 days or when an officer ends it.
English is the agreed wording. Sinhala and Tamil are drafts: a fluent speaker must read them first.
"""

from __future__ import annotations

import math
import os
import secrets
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from core.safe_json import read_json, update_json

FILE = Path("data") / "sms_drafts.json"
KINDS = ("rain", "leave", "shelters")
LANGS = ("en", "si", "ta")
LINK_DAYS = 3
REPEAT_HOURS = 6                      # the same message for the same area again within this time is stopped
RS_PER_PART = 0.79                    # Text.lk price page, read 2 Jan 2027: Rs 0.59 to 0.79 a part; the dearest is used here
APPROVERS = ("NBRI", "DMC")
# People must recognise the address. Until there is an official short one, the preview shows an example.
SHORT_BASE = os.getenv("GEOCRACK_SHORT_LINK", "").strip().rstrip("/")
EXAMPLE_BASE = "example.lk/s"
CHECKED = {"en": True, "si": False, "ta": False}

TEXT = {
    "rain": {
        "en": "Heavy rain in {area}. Seen cracks, leaning trees or muddy water? Send a photo from a safe place: {link} In danger? Leave and call 117.",
        "si": "{area}: අධික වැසි. ඉරිතැලීම්, ඇල වූ ගස් හෝ මඩ වතුර දුටුවාද? ආරක්ෂිත තැනක සිට ඡායාරූපයක් එවන්න: {link} අනතුරක් නම් ඉවත් වී 117 අමතන්න.",
        "ta": "{area}: கனமழை. வெடிப்பு, சாய்ந்த மரம் அல்லது சேற்று நீர் கண்டீர்களா? பாதுகாப்பான இடத்திலிருந்து புகைப்படம் அனுப்புங்கள்: {link} ஆபத்து எனில் வெளியேறி 117 ஐ அழையுங்கள்.",
    },
    "leave": {
        "en": "LEAVE NOW. Landslide danger in {area}. Go to {centre}. Do not wait. Help: 117",
        "si": "දැන්ම ඉවත් වන්න. නායයෑම් අනතුර: {area}. යා යුතු තැන: {centre}. බලා නොසිටින්න. උදව්: 117",
        "ta": "இப்போதே வெளியேறுங்கள். மண்சரிவு ஆபத்து: {area}. செல்ல வேண்டிய இடம்: {centre}. காத்திருக்க வேண்டாம். உதவி: 117",
    },
    "shelters": {
        "en": "Safety centres open in {area}: {link} Help: 117",
        "si": "{area}. විවෘත ආරක්ෂිත මධ්‍යස්ථාන: {link} උදව්: 117",
        "ta": "{area}. திறந்துள்ள பாதுகாப்பு நிலையங்கள்: {link} உதவி: 117",
    },
}
# A place name cannot take an ending here (names are filled in), so in Sinhala and Tamil it stands on its own.
# Added to the two messages with a link, only when it does not make the SMS longer by a part (no extra cost).
NO_PHONE = {"en": " No smartphone? Call 117.", "si": " ස්මාර්ට් දුරකථනයක් නැද්ද? 117 අමතන්න.", "ta": " ஸ்மார்ட்போன் இல்லையா? 117 ஐ அழையுங்கள்."}

_GSM = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿"
           "abcdefghijklmnopqrstuvwxyzäöñüà")
_GSM_TWO = set("^{}\\[~]|€")          # these count as two characters


def count(text: str) -> dict:
    """How phone companies count an SMS: 160 letters in plain English letters, 70 in Sinhala or Tamil;
    a longer message is cut into parts of 153 or 67, and every part is paid for."""
    if all(c in _GSM or c in _GSM_TWO for c in text):
        n, one, more, kind = sum(2 if c in _GSM_TWO else 1 for c in text), 160, 153, "GSM-7"
    else:
        n, one, more, kind = len(text.encode("utf-16-le")) // 2, 70, 67, "Unicode"
    return {"chars": n, "encoding": kind, "parts": 1 if n <= one else math.ceil(n / more)}


def write(kind: str, areas: dict, code: str, centre: str = "") -> dict:
    """{lang: {text, chars, encoding, parts, rs_per_1000, checked}} for one message. areas: {lang: area name}."""
    link = f"{SHORT_BASE or EXAMPLE_BASE}/{code}"
    out = {}
    for lang in LANGS:
        text = TEXT[kind][lang].format(area=areas.get(lang) or areas["en"], link=link, centre=centre)
        if kind == "shelters" and count(text + NO_PHONE[lang])["parts"] == count(text)["parts"]:
            text += NO_PHONE[lang]
        c = count(text)
        out[lang] = {"text": text, **c, "rs_per_1000": round(c["parts"] * RS_PER_PART * 1000), "checked": CHECKED[lang]}
    return out


def new_code() -> str:
    return "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(5))      # no 0/o, 1/l/i


def _now() -> datetime:
    return datetime.now()


def is_active(d: dict, now: datetime | None = None) -> bool:
    return not d.get("ended_at") and (now or _now()).isoformat(timespec="seconds") < d.get("expires_at", "")


def list_all() -> list[dict]:
    return read_json(FILE, []) or []


def repeat_of(kind: str, area_key: str, now: datetime | None = None) -> dict | None:
    """The same message for the same area, prepared a short time ago and not ended."""
    cutoff = ((now or _now()) - timedelta(hours=REPEAT_HOURS)).isoformat(timespec="seconds")
    return next((d for d in reversed(list_all()) if d["kind"] == kind and d["area_key"] == area_key
                 and d["at"] >= cutoff and is_active(d, now)), None)


def prepare(kind: str, area: dict, texts: dict, code: str, by: str, **extra) -> dict:
    now = _now()
    d = {"id": "m-" + uuid.uuid4().hex[:6], "kind": kind, "area": area, "area_key": area["key"], "code": code,
         "texts": texts, "by": by, "at": now.isoformat(timespec="seconds"), "sent": False,
         "expires_at": (now + timedelta(days=LINK_DAYS)).isoformat(timespec="seconds"), **extra}
    update_json(FILE, [], lambda items: ((items or []) + [d])[-300:])
    return d


def end(mid: str, by: str) -> dict | None:
    hit = None

    def f(items):
        nonlocal hit
        for d in items or []:
            if d["id"] == mid:
                hit = d
                d.setdefault("ended_at", _now().isoformat(timespec="seconds"))
                d.setdefault("ended_by", by)
        return items or []
    update_json(FILE, [], f)
    return hit


def by_code(code: str) -> dict | None:
    return next((d for d in list_all() if d.get("code") == code), None)
