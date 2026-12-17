"""Department of Meteorology feed -> GeoCrack warnings (core/met_feed.py), on a saved copy of the real feed."""
import json
from datetime import datetime, timezone
from pathlib import Path

from core import met_feed as M
from core.official_warnings import applies

FEED = json.loads((Path(__file__).parent / "fixtures" / "met_warnings.json").read_text(encoding="utf-8"))
NOW = datetime(2026, 12, 16, 17, 0, tzinfo=timezone.utc).timestamp()


def items():
    return {it["hazard"]: it for it in M.to_items(FEED, NOW)}


def test_expired_warnings_are_dropped():
    assert len(M.to_items(FEED, NOW)) == 3          # the 10 Dec copy has expired


def test_levels_and_hazards():
    it = items()
    assert it["lightning"]["level"] == "amber"      # "Amber – Be Prepared", type Thunderstorm
    assert it["marine"]["level"] == "red"
    assert it["heavy_rain"]["level"] == "yellow"


def test_departments_own_sinhala_and_tamil_text_is_kept():
    li = items()["lightning"]["i18n"]
    assert li["si"]["title"].startswith("තැඹිලි")
    assert "மின்னல்" in li["ta"]["summary"]
    assert li["en"]["advice"]                        # the "what to do" bullets


def test_named_districts_apply_and_others_do_not():
    li = items()["lightning"]
    assert applies(li, {"province": "Western", "district": "Colombo", "ds": "Colombo"})
    assert not applies(li, {"province": "Central", "district": "Kandy", "ds": "Gangawata Korale"})


def test_ds_divisions_inside_a_district_count_only_themselves():
    rain = items()["heavy_rain"]
    assert applies(rain, {"province": "Uva", "district": "Badulla", "ds": "Haputale"})
    assert not applies(rain, {"province": "Uva", "district": "Badulla", "ds": "Badulla"})
    assert "Thanamalwila" in rain["areas"]["ds"]     # spelled "Tanamalwila" in the warning


def test_sea_warnings_never_apply_on_land():
    sea = items()["marine"]
    assert not applies(sea, {"province": "Southern", "district": "Galle", "ds": "Galle Four Gravets"})


def test_island_wide_wording():
    names = M._place_names()
    assert "island-wide" in M._areas({"area": "Whole island", "areas": [], "content": {}}, names)["provinces"]
