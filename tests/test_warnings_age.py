"""Old NBRI notices must not be shown as current warnings (found in a live check on 17 Dec 2026)."""
from datetime import datetime, timedelta

import core.nbro_feed as NF


def _notice(hours_ago: float, **extra) -> dict:
    when = datetime.now() - timedelta(hours=hours_ago)
    return {"title": "Landslide early warning - Kandy, Nuwara Eliya", "link": "https://nbri.gov.lk/x",
            "issued": when.strftime("%Y-%m-%d %H:%M"), "districts": ["Kandy", "Nuwara Eliya"],
            "no_warning": False, **extra}


def test_a_notice_counts_for_24_hours_only():
    assert NF.notice_state(_notice(2)) == "current"
    assert NF.notice_state(_notice(25)) == "expired"
    assert NF.warned_districts(_notice(2)) == ["Kandy", "Nuwara Eliya"]
    assert NF.warned_districts(_notice(25)) == []


def test_a_notice_with_no_readable_time_still_warns_to_be_safe():
    n = _notice(1, issued="", published="not a date")
    assert NF.notice_state(n) == "unknown"
    assert NF.warned_districts(n) == ["Kandy", "Nuwara Eliya"]


def test_the_rss_date_is_used_when_the_message_has_no_date():
    from email.utils import format_datetime
    old = format_datetime((datetime.now() - timedelta(hours=30)).astimezone())
    assert NF.notice_state(_notice(0, issued="", published=old)) == "expired"


def test_kandy_is_not_told_it_is_warned_by_a_25_hour_old_notice(app, monkeypatch):
    client, _ = app
    monkeypatch.setattr(NF, "latest_notice", lambda *a, **k: _notice(25))
    j = client.get("/api/nbri", params={"district": "Kandy"}).json()
    assert j["expired"] is True and j["your_district_warned"] is False
    monkeypatch.setattr(NF, "latest_notice", lambda *a, **k: _notice(3))
    j = client.get("/api/nbri", params={"district": "Kandy"}).json()
    assert j["expired"] is False and j["your_district_warned"] is True
