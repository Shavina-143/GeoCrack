"""core/assessment.py — how sure we are about a report's level, kept apart from the level itself.

A report's risk level (red / amber / yellow / green = Level 3 / 2 / 1 / no signs seen) says how
urgent it is. These fields say WHERE that level came from, so a temporary fallback is never
mistaken for an AI-confirmed assessment:

    assessment_status    PENDING          report saved, AI check still running
                         COMPLETED        Gemini checked the photo
                         AI_UNAVAILABLE   Gemini could not be reached (quota, timeout, error)
                         EMERGENCY        SOS from a resident: Level 3 by a fixed rule, no AI
                         LEGACY_UNCLASSIFIED  made before these fields existed: how its level was
                                          set is unknown, so it is NOT treated as AI-assessed
    assessment_source    PENDING | GEMINI | SYSTEM_FALLBACK | MANUAL | RESIDENT_SOS | LEGACY
    verification_status  PENDING_REVIEW          AI result, the GN has not reviewed it yet
                         PENDING_MANUAL_REVIEW   no AI result: the GN must look at the photo
                         VERIFIED                the GN reviewed it and set the level

The GN inbox ("notifications") and its retry queue also live here: a report is saved first,
and telling the GN about it can never make the report fail or disappear.
"""
from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from core.safe_json import read_json, update_json

PENDING, COMPLETED, AI_UNAVAILABLE = "PENDING", "COMPLETED", "AI_UNAVAILABLE"
EMERGENCY = "EMERGENCY"            # SOS: Level 3 by a fixed rule, no AI involved
LEGACY_UNCLASSIFIED = "LEGACY_UNCLASSIFIED"   # made before these fields existed: source unknown
LEGACY = "LEGACY"
SRC_PENDING, GEMINI, SYSTEM_FALLBACK, MANUAL = "PENDING", "GEMINI", "SYSTEM_FALLBACK", "MANUAL"
RESIDENT_SOS = "RESIDENT_SOS"
PENDING_REVIEW, PENDING_MANUAL_REVIEW, VERIFIED = "PENDING_REVIEW", "PENDING_MANUAL_REVIEW", "VERIFIED"

FALLBACK_LEVEL = "amber"          # Level 2: temporary, so the report is not overlooked
LEVELS = ("red", "amber", "yellow", "green")

STATUS_TEXT = "AI Assessment Unavailable – Manual Verification Required"

DATA = Path("data")
INBOX = DATA / "gn_inbox.json"            # notifications shown to GN officers
QUEUE = DATA / "notify_queue.json"        # notifications that could not be delivered yet


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def pending() -> dict:
    """Fields for a report that is saved but not yet checked."""
    return {"assessment_status": PENDING, "assessment_source": SRC_PENDING,
            "verification_status": PENDING_REVIEW}


def from_ai() -> dict:
    return {"assessment_status": COMPLETED, "assessment_source": GEMINI,
            "verification_status": PENDING_REVIEW, "assessed_at": _now()}


def fallback(error: str = "") -> dict:
    """Gemini failed: temporary Level 2, clearly marked as not an AI assessment."""
    return {"level": FALLBACK_LEVEL, "assessment_status": AI_UNAVAILABLE,
            "assessment_source": SYSTEM_FALLBACK, "verification_status": PENDING_MANUAL_REVIEW,
            "assessed_at": _now(),
            "fallback": {"level": FALLBACK_LEVEL, "at": _now(), "reason": "AI_UNAVAILABLE",
                         "error": (error or "")[:300]}}


def is_fallback(item: dict) -> bool:
    return item.get("assessment_status") == AI_UNAVAILABLE


def needs_manual(item: dict) -> bool:
    return item.get("verification_status") == PENDING_MANUAL_REVIEW


def manual_review(item: dict, level: str, officer: str, note: str) -> dict:
    """The GN sets the level. Returns the fields to save; earlier AI / fallback data is kept."""
    entry = {"at": _now(), "by": officer, "note": note,
             "from_level": item.get("level"), "to_level": level,
             "from_source": item.get("assessment_source") or GEMINI, "to_source": MANUAL,
             "from_status": item.get("verification_status") or PENDING_REVIEW, "to_status": VERIFIED}
    return {"level": level, "assessment_source": MANUAL, "verification_status": VERIFIED,
            "reviewed_by": officer, "reviewed_at": entry["at"], "review_note": note,
            "level_history": (item.get("level_history") or []) + [entry]}


def first_history(item: dict) -> list[dict]:
    """The first entry of the level history: what the system decided (AI or fallback)."""
    return [{"at": item.get("assessed_at") or item.get("taken_at") or _now(), "by": "system", "note": "",
             "from_level": None, "to_level": item.get("level"), "from_source": None,
             "to_source": item.get("assessment_source"), "from_status": None,
             "to_status": item.get("verification_status")}]


# ---------- GN inbox + retry queue ----------

class NotifyDown(Exception):
    """Raised by a delivery channel that is not working (used to test the queue too)."""


_down = False        # tests switch delivery off with set_delivery(False)


def set_delivery(working: bool) -> None:
    global _down
    _down = not working


def _deliver(n: dict) -> None:
    """Deliver one notification: a Level 3 alert (alerts.json, the GN's red alert flow) or a
    GN inbox item (e.g. manual verification needed). SMS/email to the GN would also go here."""
    if _down:
        raise NotifyDown("notification delivery is not working")
    if n.get("kind") == "email":
        send_email(n)
        return
    if n.get("kind") == "sos_alert":
        from core.alerts import raise_sos
        from core.storage import load_reports, update_report
        rep = next((r for r in load_reports() if r.get("id") == n["report_id"]), None)
        if rep and not rep.get("gn_alert_id"):
            a = raise_sos(rep)
            update_report(rep["id"], gn_alert_id=a["id"])
        return
    if n.get("kind") == "red_alert":
        from core.alerts import raise_gn_alert
        from core.storage import load_reports, update_report
        rep = next((r for r in load_reports() if r.get("id") == n["report_id"]), None)
        if rep and not rep.get("gn_alert_id") and rep.get("level") == "red":
            a = raise_gn_alert(rep)
            update_report(rep["id"], gn_alert_id=a["id"] if a else None, gn_alert_pending=False)
        return
    update_json(INBOX, [], lambda items: [x for x in (items or []) if x["id"] != n["id"]] + [{**n, "delivered_at": _now()}])


def queue_red_alert(report: dict, error: str = "", kind: str = "red_alert") -> None:
    """A Level 3 / SOS alert could not be raised now: keep it and retry (retry_queue)."""
    if any(q["report_id"] == report["id"] and q.get("kind") == kind for q in (read_json(QUEUE, []) or [])):
        return
    n = {"id": "n-" + uuid.uuid4().hex[:8], "kind": kind, "report_id": report["id"],
         "gn": report.get("gn") or "", "level": "red", "created_at": _now(), "attempts": 1,
         "last_error": (error or "")[:200]}
    update_json(QUEUE, [], lambda q: (q or []) + [n])


def _existing(report_id: str, kind: str) -> dict | None:
    """An open notification of this kind for this report, in the inbox or still queued."""
    for n in (read_json(INBOX, []) or []):
        if n["report_id"] == report_id and n.get("kind") == kind and not n.get("done_at"):
            return {**n, "state": "delivered"}
    for n in (read_json(QUEUE, []) or []):
        if n["report_id"] == report_id and n.get("kind") == kind:
            return {**n, "state": "queued"}
    return None


def notify_gn(report: dict, kind: str = "manual_review") -> dict:
    """Tell the GN about a report (once). If delivery fails, the notification waits in the queue.
    The in-app inbox is the main channel; email is an optional extra (see email_config)."""
    old = _existing(report["id"], kind)
    if old:
        return old                       # never a second notification for the same thing
    n = {"id": "n-" + uuid.uuid4().hex[:8], "kind": kind, "report_id": report["id"],
         "ref": "GC-" + report["id"].split("-", 1)[-1][:6].upper(), "place": report.get("place") or "",
         "gn": report.get("gn") or "", "ds": report.get("ds") or "", "district": report.get("district") or "",
         "level": report.get("level"), "assessment_status": report.get("assessment_status"),
         "verification_status": report.get("verification_status"),
         "taken_at": report.get("taken_at") or "", "created_at": _now(), "attempts": 0}
    try:
        _deliver(n)
        state = "delivered"
    except Exception as e:
        n["attempts"] = 1
        n["last_error"] = str(e)[:200]
        update_json(QUEUE, [], lambda q: (q or []) + [n])
        return {**n, "state": "queued"}
    if email_config():
        try:
            send_email(n)
        except Exception as e:     # email is extra: retry it on its own, the inbox already has it
            err = str(e)[:200]
            update_json(QUEUE, [], lambda q: (q or []) + [{**n, "id": n["id"] + "-mail", "kind": "email",
                                                           "attempts": 1, "last_error": err}])
    return {**n, "state": state}


# ---------- optional email to the GN (off unless SMTP_* settings are given) ----------

def email_config() -> dict | None:
    """SMTP settings from the environment (never from code). Missing -> email is off."""
    import os
    host, to = os.environ.get("SMTP_HOST"), os.environ.get("GN_EMAIL_TO")
    if not host or not to:
        return None
    return {"host": host, "port": int(os.environ.get("SMTP_PORT", "587")), "user": os.environ.get("SMTP_USER", ""),
            "password": os.environ.get("SMTP_PASSWORD", ""), "from": os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER", ""),
            "to": [x.strip() for x in to.split(",") if x.strip()], "tls": os.environ.get("SMTP_TLS", "1") != "0",
            "app_url": os.environ.get("APP_URL", "")}


def email_text(n: dict, app_url: str = "") -> tuple[str, str]:
    subject = f"GeoCrack: New Report – Manual Verification Required · {n.get('ref', '')}"
    body = "\n".join([
        "New Report – Manual Verification Required", "",
        f"{STATUS_TEXT}.", "",
        "This report has been temporarily classified as Level 2 (Amber). No AI-confirmed risk "
        "assessment is available. Please review the original photograph and update the risk classification.", "",
        f"Report: {n.get('ref', '')}", f"Place: {n.get('place', '')}",
        f"GN division: {n.get('gn', '')} ({n.get('ds', '')}, {n.get('district', '')})",
        f"Submitted: {n.get('taken_at', '')}", "Temporary risk level: Level 2 – Amber",
        "Assessment status: AI Assessment Unavailable", "Verification status: Manual Verification Required", "",
        (f"Open it (GN login needed): {app_url.rstrip('/')}/#{n.get('ref', '')}" if app_url else
         "Open GeoCrack and use 'Go to ID' with the report number."),
        "", "The photo is not attached: it is private and opens only inside GeoCrack."])
    return subject, body


def send_email(n: dict) -> None:
    import smtplib
    from email.message import EmailMessage
    cfg = email_config()
    if not cfg:
        return
    if _down:
        raise NotifyDown("notification delivery is not working")
    subject, body = email_text(n, cfg["app_url"])
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, cfg["from"], ", ".join(cfg["to"])
    msg.set_content(body)
    with smtplib.SMTP(cfg["host"], cfg["port"], timeout=15) as s:
        if cfg["tls"]:
            s.starttls()
        if cfg["user"]:
            s.login(cfg["user"], cfg["password"])
        s.send_message(msg)


def retry_queue() -> dict:
    """Try to deliver every queued notification again. Safe to call often."""
    q = read_json(QUEUE, []) or []
    if not q:
        return {"delivered": 0, "waiting": 0}
    sent, left = 0, []
    for n in q:
        try:
            _deliver(n)
            sent += 1
        except Exception as e:
            left.append({**n, "attempts": n.get("attempts", 0) + 1, "last_error": str(e)[:200]})
            continue
        if n.get("kind") == "manual_review" and email_config():
            try:
                send_email(n)
            except Exception as e:
                left.append({**n, "id": n["id"] + "-mail", "kind": "email", "attempts": 1, "last_error": str(e)[:200]})
    ids = {n["id"] for n in q}
    update_json(QUEUE, [], lambda cur: left + [x for x in (cur or []) if x["id"] not in ids])
    return {"delivered": sent, "waiting": len(left)}


def inbox(gn_ok) -> list[dict]:
    """Delivered notifications the officer may see (gn_ok(item) -> bool), newest first."""
    return sorted([n for n in read_json(INBOX, []) or [] if gn_ok(n)], key=lambda n: n["created_at"], reverse=True)


def mark_done(report_id: str) -> None:
    def f(items):
        for n in items or []:
            if n["report_id"] == report_id and not n.get("done_at"):
                n["done_at"] = _now()
        return items or []
    update_json(INBOX, [], f)


def queue_size() -> int:
    return len(read_json(QUEUE, []) or [])


_started = False


def start_retry_worker(every_s: int = 30) -> None:
    """Background thread: deliver queued notifications when the channel works again."""
    global _started
    if _started:
        return
    _started = True

    def loop():
        while True:
            time.sleep(every_s)
            try:
                retry_queue()
            except Exception:
                pass
    threading.Thread(target=loop, daemon=True, name="notify-retry").start()


def stale_pending(items: list[dict], minutes: int = 10) -> list[dict]:
    """Reports still 'PENDING' long after they were saved (the check crashed or the server
    restarted mid-check). They are turned into the fallback, never left without a level."""
    cut = (datetime.now() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    return [r for r in items if r.get("assessment_status") == PENDING and (r.get("taken_at") or "") < cut]


def legacy_fields() -> dict:
    """For an old record without assessment fields. Its level and contents are left as they are."""
    return {"assessment_status": LEGACY_UNCLASSIFIED, "assessment_source": LEGACY,
            "verification_status": PENDING_REVIEW, "legacy_marked_at": _now()}


def mark_legacy(items: list[dict]) -> int:
    """Add legacy_fields() to every item that has no assessment_status. Returns how many."""
    n = 0
    for it in items or []:
        if not it.get("assessment_status"):
            it.update(legacy_fields())
            n += 1
    return n
