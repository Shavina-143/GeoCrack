"""BimSanna - official NBRI (NBRO) landslide early warnings (owner: Haritha).

NBRI publishes a "Landslide Early Warning Message" (LEWM) PDF, usually several times a
day in bad weather. It lists, per district, the DS divisions at:
    Level 1  Watch       (yellow)   rain > 75 mm in 24 h
    Level 2  Alert       (amber)    rain > 100 mm
    Level 3  Evacuation  (red)      rain > 150 mm

This file turns that PDF into data the app can use:

    read_bulletin(pdf_bytes)        Gemini reads the PDF -> dict (below)
    fetch_pdf(url)                  try to download a bulletin from its link (best effort)
    save_bulletin(b) / load_bulletin()
    nbro_level(district, ds)        0-3 for a DS division, from the latest VALID bulletin
    bulletin_status()               what to show in the GN banner

Bulletin dict:
    {"message_id": "LEWM-07-12-2026-1200-03", "update": 3,
     "valid_from": "2026-12-07T12:00", "valid_to": "2026-12-08T12:00",
     "levels": [{"district": "Kandy", "level": 2, "ds": ["Pasbage Korale", ...]}, ...],
     "source_url": "...", "read_at": "..."}

The automatic download can fail (the PDFs sit on NBRI's OneDrive and may need a browser).
Then the GN officer (or an admin) uploads the PDF on the Officer page -> read_bulletin().

Try it:   python -m core.nbro_feed path\\to\\LEWM.pdf
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import requests
from google.genai import types

from core import ai

BULLETIN_FILE = Path("data") / "nbro_bulletin.json"
NBRI_WARNINGS_PAGE = "https://nbri.gov.lk/index.php?option=com_content&view=categories&id=20&Itemid=299&lang=en"

BULLETIN_PROMPT = (
    "This is a Landslide Early Warning Message from Sri Lanka's National Building Research "
    "Institute (NBRI/NBRO). Extract exactly what it says: the message ID, the update number, "
    "the validity period (start and end, as YYYY-MM-DDTHH:MM in Sri Lanka time), and for each "
    "district every Divisional Secretariat (DS) division listed under warning level 1 (Watch), "
    "level 2 (Alert) and level 3 (Evacuation). Copy DS names as written, without the arrow or "
    "star marks and without the words 'Divisional Secretariat Division(s) (DSD) and surrounding "
    "areas'. Do not guess anything that is not in the document."
)

BULLETIN_SCHEMA = {
    "type": "object",
    "properties": {
        "message_id": {"type": "string"},
        "update": {"type": "integer"},
        "valid_from": {"type": "string"},
        "valid_to": {"type": "string"},
        "levels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "district": {"type": "string"},
                    "level": {"type": "integer", "enum": [1, 2, 3]},
                    "ds": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["district", "level", "ds"],
            },
        },
    },
    "required": ["message_id", "valid_from", "valid_to", "levels"],
}


def read_bulletin(pdf_bytes: bytes, source_url: str = "") -> dict:
    """Gemini reads the bulletin PDF and returns the levels as data."""
    response = ai._call_gemini(
        [types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
         "Extract the warning levels from this bulletin."],
        config=types.GenerateContentConfig(
            system_instruction=BULLETIN_PROMPT,
            response_mime_type="application/json",
            response_schema=BULLETIN_SCHEMA,
        ),
    )
    b = json.loads(response.text)
    b["source_url"] = source_url
    b["read_at"] = datetime.now().isoformat(timespec="seconds")
    return b


def fetch_pdf(url: str) -> bytes | None:
    """Best effort: download a bulletin PDF from its share link. None if it isn't a PDF."""
    try:
        if "sharepoint.com" in url and "download=1" not in url:
            url += ("&" if "?" in url else "?") + "download=1"
        r = requests.get(url, timeout=30, allow_redirects=True)
        if r.ok and r.content[:4] == b"%PDF":
            return r.content
    except requests.RequestException:
        pass
    return None


def save_bulletin(b: dict) -> None:
    BULLETIN_FILE.parent.mkdir(exist_ok=True)
    BULLETIN_FILE.write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")


def load_bulletin() -> dict | None:
    try:
        return json.loads(BULLETIN_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _norm(name: str) -> str:
    """'Pasbage Korale' / 'pasbage-korale' / 'Passbage Korale DSD' -> 'pasbagekorale'"""
    n = re.sub(r"\b(dsd?|divisional secretariat|division|s?)\b", "", (name or "").lower())
    return re.sub(r"[^a-z]", "", n)


def _same(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    return bool(a) and bool(b) and (a == b or a in b or b in a)


def is_valid(b: dict | None, now: datetime | None = None) -> bool:
    if not b:
        return False
    now = now or datetime.now()
    try:
        return datetime.fromisoformat(b["valid_from"]) <= now <= datetime.fromisoformat(b["valid_to"])
    except (KeyError, ValueError):
        return False


def nbro_level(district: str, ds: str, b: dict | None = None, now: datetime | None = None) -> int:
    """0 = no NBRI warning for this DS division (or no valid bulletin), else 1, 2 or 3."""
    b = b if b is not None else load_bulletin()
    if not is_valid(b, now):
        return 0
    best = 0
    for row in b.get("levels", []):
        if district and not _same(row["district"], district):
            continue
        if any(_same(d, ds) for d in row.get("ds", [])):
            best = max(best, int(row["level"]))
    return best


def bulletin_status(now: datetime | None = None) -> dict:
    """For the GN banner: is there a valid bulletin, and which districts are at which level."""
    b = load_bulletin()
    if not b:
        return {"available": False}
    return {
        "available": True, "valid": is_valid(b, now),
        "message_id": b.get("message_id"), "valid_from": b.get("valid_from"),
        "valid_to": b.get("valid_to"), "source_url": b.get("source_url", ""),
        "levels": b.get("levels", []),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps(bulletin_status(), ensure_ascii=False, indent=2))
        sys.exit()
    arg = sys.argv[1]
    pdf = fetch_pdf(arg) if arg.startswith("http") else Path(arg).read_bytes()
    if not pdf:
        sys.exit("Could not download a PDF from that link. Download it in the browser and pass the file.")
    bulletin = read_bulletin(pdf, arg if arg.startswith("http") else "")
    save_bulletin(bulletin)
    print(json.dumps(bulletin, ensure_ascii=False, indent=2))
