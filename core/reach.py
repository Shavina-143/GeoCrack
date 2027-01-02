"""core/reach.py - reaching people who do not have the app yet (owner: Haritha).

    Posters    one A4 page for each GN division with a QR code that opens the report form, in three languages
    Sharing    a WhatsApp message with a link
    Counts     how many phones opened GeoCrack from a poster, a shared message or an SMS in the last 7 days

Counts are only numbers for a day and a GN division. No phone number, internet address, device or name is
kept. The phone itself remembers that it was counted today, so it does not ask to be counted again.
"""

from __future__ import annotations

import html
import re
import threading
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from core.safe_json import read_json, update_json

FILE = Path("data") / "visits.json"
DAYS = 7
SOURCES = ("qr", "wa", "sms")          # poster, WhatsApp, SMS
_SRC = re.compile(r"^(qr|wa|sms)-(LK\d{7})$")


@lru_cache(maxsize=2048)
def qr_svg(link: str) -> str:
    """The QR code as an SVG picture. Level Q still reads when a quarter of it is dirty or torn."""
    import qrcode
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, border=4)
    q.add_data(link)
    q.make(fit=True)
    m = q.get_matrix()                 # includes the white edge a phone needs
    path = "".join(f"M{x} {y}h1v1h-1z" for y, row in enumerate(m) for x, on in enumerate(row) if on)
    n = len(m)
    return (f'<svg viewBox="0 0 {n} {n}" shape-rendering="crispEdges" role="img" aria-label="QR">'
            f'<rect width="{n}" height="{n}" fill="#fff"/><path d="{path}" fill="#000"/></svg>')


POSTER = {
    "si": ("පොළොවේ හෝ බිත්තියේ ඉරිතැලීමක් දුටුවාද?", "මෙය ස්කෑන් කර ඡායාරූපයක් එවන්න", "අනතුරක් නම් දැන්ම ඉවත් වන්න. 117 අමතන්න.", "ස්මාර්ට් දුරකථනයක් නැද්ද? ඔබේ ග්‍රාම නිලධාරීට කියන්න:"),
    "ta": ("நிலத்தில் அல்லது சுவரில் வெடிப்பு கண்டீர்களா?", "இதை ஸ்கேன் செய்து புகைப்படம் அனுப்புங்கள்", "ஆபத்து எனில் இப்போதே வெளியேறுங்கள். 117 ஐ அழையுங்கள்.", "ஸ்மார்ட்போன் இல்லையா? உங்கள் கிராம அலுவலரிடம் சொல்லுங்கள்:"),
    "en": ("Seen a crack in the ground or a wall?", "Scan this and send a photo", "In danger? Leave now. Call 117.", "No smartphone? Tell your Grama Niladhari:"),
}
TEST_LINE = {"si": "අත්හදා බැලීමේ අනුවාදයකි. රජයේ සේවාවක් නොවේ.", "ta": "சோதனைப் பதிப்பு. அரச சேவை அல்ல.", "en": "Test version. Not a government service."}

_CSS = """@page{size:A4 portrait;margin:0}*{box-sizing:border-box}body{margin:0;background:#dfe7e8;color:#10262b;font-family:"Noto Sans Sinhala","Noto Sans Tamil","Nirmala UI","Iskoola Pota",Latha,system-ui,sans-serif}
.bar{position:sticky;top:0;display:flex;gap:1rem;align-items:center;justify-content:center;padding:.8rem;background:#fff;border-bottom:1px solid #b9c8ca;flex-wrap:wrap}.bar button{font:600 1.1rem system-ui,sans-serif;min-height:48px;padding:0 1.6rem;border:0;border-radius:14px;background:#0b5a5e;color:#fff;cursor:pointer}
.sheet{width:210mm;height:297mm;margin:8mm auto;padding:13mm 14mm 10mm;background:#fff;display:flex;flex-direction:column;align-items:center;text-align:center;overflow:hidden;break-after:page}
.place{font-size:17pt;font-weight:700;line-height:1.35}.place small{display:block;font-size:11pt;font-weight:500;color:#3d555a}
.ask{margin:5mm 0 2mm;width:100%}.ask p{margin:0 0 1.5mm;font-size:20pt;font-weight:700;line-height:1.3}
.qr{width:86mm;height:86mm;border:1.2mm solid #0b5a5e;border-radius:6mm;padding:2mm}.qr svg{display:block;width:100%;height:100%}
.do{margin:3mm 0 4mm;width:100%}.do p{margin:0 0 .8mm;font-size:15pt;font-weight:600;line-height:1.35}
.danger{width:100%;background:#b3261e;color:#fff;border-radius:5mm;padding:4mm 6mm;-webkit-print-color-adjust:exact;print-color-adjust:exact}.danger p{margin:0;font-size:15pt;font-weight:700;line-height:1.42}
.gn{width:100%;margin-top:4mm;text-align:left;font-size:11.5pt;line-height:1.5}.gn b{display:block;border-bottom:.4mm solid #10262b;height:8mm}
.foot{margin-top:auto;width:100%;display:flex;justify-content:space-between;align-items:end;gap:6mm;font-size:8.5pt;color:#3d555a;text-align:left;line-height:1.45}.foot span:last-child{text-align:right;word-break:break-all}
@media print{body{background:#fff}.bar{display:none}.sheet{margin:0}}"""


def poster_link(base: str, code: str) -> str:
    return f"{base}/report?src=qr-{code}"


def poster_page(places: list[dict], base: str, print_word: str) -> str:
    """One A4 page for each GN division. places: items of core.geo (names in three languages and gn_code)."""
    e = html.escape
    sheets = []
    for p in places:
        names = [p.get("gn_si"), p.get("gn_ta"), p["gn"]]
        names = " · ".join(dict.fromkeys(e(n) for n in names if n))
        sheets.append(
            f'<section class=sheet><div class=place>{names}<small>{e(p["ds"])}, {e(p["district"])}</small></div>'
            f'<div class=ask>{"".join(f"<p lang={k}>{v[0]}</p>" for k, v in POSTER.items())}</div>'
            f'<div class=qr>{qr_svg(poster_link(base, p["gn_code"]))}</div>'
            f'<div class=do>{"".join(f"<p lang={k}>{v[1]}</p>" for k, v in POSTER.items())}</div>'
            f'<div class=danger>{"".join(f"<p lang={k}>{v[2]}</p>" for k, v in POSTER.items())}</div>'
            f'<div class=gn>{"<br>".join(f"<span lang={k}>{v[3]}</span>" for k, v in POSTER.items())}<b></b></div>'
            f'<div class=foot><span>{"<br>".join(TEST_LINE.values())}</span><span>GeoCrack<br>{e(base.split("//")[-1])}/report<br>{e(p["gn_code"])}</span></div></section>')
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<meta name=robots content=noindex><title>GeoCrack poster, {e(places[0]['ds'] if len(places) > 1 else places[0]['gn'])}</title><style>{_CSS}</style>"
            f"<div class=bar><button onclick='print()'>{e(print_word)}</button><span>A4 · {len(places)}</span></div>{''.join(sheets)}")


# ---------- visit counts ----------

_lock = threading.Lock()
_new: dict[tuple[str, str], int] = {}        # counted since the last save: one file write for many visits
_timer: threading.Timer | None = None


def source_ok(src: str) -> str | None:
    """"qr-LK2330195" when it is a source we know and a real GN division; otherwise None (not counted)."""
    from core.geo import gn_by_code
    m = _SRC.match(src or "")
    return src if m and gn_by_code(m[2]) else None


def hit(src: str) -> bool:
    global _timer
    if not source_ok(src):
        return False
    with _lock:
        key = (date.today().isoformat(), src)
        _new[key] = _new.get(key, 0) + 1
        if _timer is None or not _timer.is_alive():
            _timer = threading.Timer(3, flush)
            _timer.daemon = True
            _timer.start()
    return True


def flush() -> None:
    with _lock:
        new, keep = dict(_new), (date.today() - timedelta(days=DAYS - 1)).isoformat()
        _new.clear()
    if not new:
        return

    def add(days):
        days = {d: v for d, v in (days or {}).items() if d >= keep}          # older days are deleted
        for (d, src), n in new.items():
            days.setdefault(d, {})
            days[d][src] = days[d].get(src, 0) + n
        return days
    update_json(FILE, {}, add)


def week(today: date | None = None) -> dict:
    """{gn_code: {"qr": n, "wa": n, "sms": n}} for the last 7 days."""
    flush()
    first = ((today or date.today()) - timedelta(days=DAYS - 1)).isoformat()
    out: dict[str, dict] = {}
    for d, srcs in (read_json(FILE, {}) or {}).items():
        if d >= first:
            for src, n in srcs.items():
                kind, code = src.split("-", 1)
                row = out.setdefault(code, dict.fromkeys(SOURCES, 0))
                row[kind] += n
    return out
