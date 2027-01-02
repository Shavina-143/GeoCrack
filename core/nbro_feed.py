"""GeoCrack - official NBRI (NBRO) landslide early warnings (owner: Haritha).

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

import html
import json

from core.safe_json import read_json, write_json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import requests
from google.genai import types

from core import ai

BULLETIN_FILE = Path("data") / "nbro_bulletin.json"
NBRI_WARNINGS_PAGE = "https://nbri.gov.lk/index.php?option=com_content&view=category&id=20&Itemid=299&lang=en"
NBRI_RSS = ("https://nbri.gov.lk/index.php?Itemid=299&id=20&lang=en&option=com_content&view=category"
            "&format=feed&type=rss")
NOTICE_CACHE = Path("data") / "nbri_notice.json"
DISTRICTS = ["Ampara", "Anuradhapura", "Badulla", "Batticaloa", "Colombo", "Galle", "Gampaha", "Hambantota",
             "Jaffna", "Kalutara", "Kandy", "Kegalle", "Kilinochchi", "Kurunegala", "Mannar", "Matale",
             "Matara", "Monaragala", "Mullaitivu", "Nuwara Eliya", "Polonnaruwa", "Puttalam", "Ratnapura",
             "Trincomalee", "Vavuniya"]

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


def latest_notice(max_age_s: int = 1800) -> dict:
    """NBRI's newest landslide warning notice, from its public RSS feed (no AI).

    Returns {"title", "link", "published", "districts": [...], "no_warning": bool, "checked_at"}
    or {} if nbri.gov.lk can't be reached and nothing was saved before.
    Saved in data/nbri_notice.json for 30 minutes.
    """
    import time
    import xml.etree.ElementTree as ET
    try:
        saved = json.loads(NOTICE_CACHE.read_text(encoding="utf-8"))
        if time.time() - saved.get("_at", 0) < max_age_s:
            return saved
    except (OSError, ValueError):
        saved = {}
    try:
        r = requests.get(NBRI_RSS, timeout=20, headers={"User-Agent": "GeoCrack/1.0 (DevFest prototype)"})
        r.raise_for_status()
        text = r.content.decode("utf-8", "replace").strip()   # NBRI's feed starts with blank lines
        try:
            item = ET.fromstring(text.encode("utf-8")).find("./channel/item")
            title = (item.findtext("title") or "").strip() if item is not None else ""
            link = (item.findtext("link") or "").strip() if item is not None else ""
            published = (item.findtext("pubDate") or "").strip() if item is not None else ""
            description = item.findtext("description") or "" if item is not None else ""
        except ET.ParseError:                                   # not clean XML: read it with patterns
            block = re.search(r"<item>(.*?)</item>", text, re.S)
            block = block.group(1) if block else ""
            title = re.sub(r"<.*?>", "", (re.search(r"<title>(.*?)</title>", block, re.S) or [None, ""])[1]).strip()
            link = (re.search(r"<link>(.*?)</link>", block, re.S) or [None, ""])[1].strip()
            published = (re.search(r"<pubDate>(.*?)</pubDate>", block, re.S) or [None, ""])[1].strip()
            description = block
        if not title:
            return saved
        pdf = re.search(r'href=["\']?(https://[^"\'\s>]+)', description)
        lewm = re.search(r"LEWM\s*(\d\d)-(\d\d)-(\d{4})\s*(\d\d)_(\d\d)", description)
        notice = {
            "title": html.unescape(title),
            "link": html.unescape(link) or NBRI_WARNINGS_PAGE,
            "published": published,
            "pdf_link": pdf.group(1) if pdf else None,
            # the message's own date (e.g. "LEWM 07-12-2026 12_00"); the RSS date is when the page was first made
            "issued": (f"{lewm.group(3)}-{lewm.group(2)}-{lewm.group(1)} {lewm.group(4)}:{lewm.group(5)}"
                       if lewm else ""),
            "districts": [d for d in DISTRICTS if re.search(r"\b" + d + r"\b", title, re.I)],
            "no_warning": title.lower().startswith("no landslide"),
            "_at": time.time(),
        }
        NOTICE_CACHE.parent.mkdir(parents=True, exist_ok=True)
        write_json(NOTICE_CACHE, notice)
        return notice
    except Exception as e:
        print(f"nbri notice: {type(e).__name__}: {e}", file=sys.stderr)
        return saved


NOTICE_HOURS = 24      # every NBRO message in the Cyclone Ditwah record was valid for 24 hours


def notice_state(n: dict | None, now: datetime | None = None) -> str:
    """"current", "expired" or "unknown" (the issue time could not be read).

    A notice counts for 24 hours after it was issued. The saved copy is also returned when
    nbri.gov.lk is down, so without this an old warning could be shown for days.
    """
    if not n:
        return "unknown"
    now = now or datetime.now()
    when = None
    try:
        if n.get("issued"):
            when = datetime.strptime(n["issued"], "%Y-%m-%d %H:%M")
        elif n.get("published"):
            from email.utils import parsedate_to_datetime
            when = parsedate_to_datetime(n["published"]).astimezone().replace(tzinfo=None)
    except (TypeError, ValueError):
        when = None
    if when is None:
        return "unknown"
    return "current" if now - when < timedelta(hours=NOTICE_HOURS) else "expired"


def warned_districts(n: dict | None, now: datetime | None = None) -> list:
    """Districts in the newest notice, but only while it is still in force (unknown age counts, to be safe)."""
    if not n or n.get("no_warning") or notice_state(n, now) == "expired":
        return []
    return list(n.get("districts") or [])


def pdf_link_from_notice(article_url: str) -> str | None:
    """The bulletin PDF link inside an NBRI notice page (it points to NBRI's OneDrive)."""
    try:
        html = requests.get(article_url, timeout=20, headers={"User-Agent": "GeoCrack/1.0"}).text
    except requests.RequestException:
        return None
    m = re.search(r'href="(https://[^"]*(?:sharepoint\.com|\.pdf)[^"]*)"', html)
    return m.group(1).rstrip('"') if m else None


def read_latest_automatically() -> dict | None:
    """Try the whole chain: RSS -> notice page -> PDF -> Gemini. None if any step fails."""
    notice = latest_notice(max_age_s=0)
    link = notice.get("pdf_link") or (pdf_link_from_notice(notice["link"]) if notice.get("link") else None)
    data = fetch_pdf(link) if link else None
    if not data:
        return None
    b = read_bulletin(data, link)
    b["notice_link"] = notice.get("link")
    b["notice_title"] = notice.get("title")
    save_bulletin(b)
    return b


AUTO_FILE = Path("data") / "nbri_auto.json"


def refresh_in_background(retry_after_s: int = 1800) -> str:
    """Keep the DS-by-DS bulletin up to date without anyone pressing a button.

    If NBRI has published a notice that we have not read yet, read it (RSS -> PDF -> Gemini)
    in a background thread, so pages never wait for it. Tries again at most every 30 minutes.
    Returns "up_to_date", "reading", "no_notice" or "waiting".
    """
    import threading
    import time
    notice = latest_notice()
    if not notice or notice.get("no_warning"):
        return "no_notice"
    b = load_bulletin() or {}
    if b.get("notice_link") == notice.get("link") and is_valid(b):
        return "up_to_date"
    try:
        state = json.loads(AUTO_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    if state.get("link") == notice.get("link") and time.time() - state.get("at", 0) < retry_after_s:
        return "reading" if state.get("running") else "waiting"

    def work():
        ok = False
        try:
            ok = read_latest_automatically() is not None
        except Exception as e:
            print(f"nbri auto-read: {type(e).__name__}: {e}", file=sys.stderr)
        write_json(AUTO_FILE, {"link": notice.get("link"), "at": time.time(), "running": False,
                                         "ok": ok})

    AUTO_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_json(AUTO_FILE, {"link": notice.get("link"), "at": time.time(), "running": True})
    threading.Thread(target=work, daemon=True).start()
    return "reading"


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
        kind="check",                 # an official warning: read until the last cent of the day
    )
    b = json.loads(response.text)
    b["source_url"] = source_url
    b["read_at"] = datetime.now().isoformat(timespec="seconds")
    return b


def fetch_pdf(url: str) -> bytes | None:
    """Download a bulletin PDF from NBRI's OneDrive share link. None if it isn't a PDF.

    OneDrive first sets a guest cookie when the share link is opened, then the same link
    with download=1 returns the PDF itself - so both requests use one session.
    """
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) GeoCrack/1.0"}
    try:
        with requests.Session() as s:
            s.headers.update(headers)
            if "sharepoint.com" in url:
                s.get(url, timeout=30, allow_redirects=True)          # sets the guest cookie
                url = url + ("&" if "?" in url else "?") + "download=1" if "download=1" not in url else url
            r = s.get(url, timeout=60, allow_redirects=True)
            if r.ok and r.content[:4] == b"%PDF":
                return r.content
    except requests.RequestException:
        pass
    return None


def save_bulletin(b: dict) -> None:
    BULLETIN_FILE.parent.mkdir(exist_ok=True)
    write_json(BULLETIN_FILE, b)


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
