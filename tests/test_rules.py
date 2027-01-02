"""Tests for core/rules.py (written by Haritha, for Heashalla's decide_level).

Run from the project folder with:   pytest -q

decide_level(signs, crack_change, rain_24h, image_usable) must return
{"level": "green" | "amber" | "red", "reasons": [ ...plain-English strings... ]}

Rules (prototype, based on NBRI's 100 mm Level 2 and 150 mm Level 3 thresholds):
RED   if any: rain_24h >= 150 and a medium/high sign (confidence >= 0.5)
              two or more different sign types at medium/high, each with confidence >= 0.5
              a high sign (confidence >= 0.7) and rain_24h >= 100
AMBER if any: a medium/high sign
              crack is "wider" (any rain); with rain_24h >= 100 also "check_growth" for the officer
              rain_24h >= 100 and any sign at all
              photo unusable, or any sign with confidence < 0.5
GREEN otherwise (never when unsure)
"""

from core.rules import decide_level


def sign(type_="ground_crack", severity="medium", confidence=0.9):
    return {"type": type_, "severity": severity, "confidence": confidence, "evidence": "test"}


# ---------- GREEN ----------

def test_no_signs_light_rain_is_green():
    assert decide_level([], None, 20, True)["level"] == "green"


def test_low_sign_light_rain_is_yellow():
    assert decide_level([sign(severity="low")], None, 20, True)["level"] == "yellow"


# ---------- AMBER ----------

def test_medium_sign_light_rain_is_amber():
    assert decide_level([sign()], None, 20, True)["level"] == "amber"


def test_high_sign_light_rain_is_amber():
    assert decide_level([sign(severity="high")], None, 20, True)["level"] == "amber"


def test_wider_crack_light_rain_is_amber():
    assert decide_level([], "wider", 20, True)["level"] == "amber"


def test_heavy_rain_with_low_sign_is_amber():
    assert decide_level([sign(severity="low")], None, 110, True)["level"] == "amber"


def test_unusable_photo_is_amber_never_green():
    assert decide_level([], None, 0, False)["level"] == "amber"


def test_low_confidence_sign_is_amber():
    assert decide_level([sign(severity="low", confidence=0.3)], None, 10, True)["level"] == "amber"


# ---------- RED ----------

def test_wider_crack_and_100mm_rain_goes_to_the_officer_not_to_evacuation():
    r = decide_level([], "wider", 120, True)
    assert r["level"] == "amber" and r["check_growth"] and "officer must compare" in r["reasons"][0]
    assert "check_growth" not in decide_level([], "wider", 20, True)
    both = decide_level([sign(severity="high", confidence=0.8)], "wider", 120, True)      # a serious sign is still Level 3
    assert both["level"] == "red" and both["check_growth"]


def test_150mm_rain_and_medium_sign_is_red():
    assert decide_level([sign()], None, 160, True)["level"] == "red"


def test_two_different_medium_signs_is_red():
    signs = [sign("ground_crack"), sign("leaning_tree_post_or_fence")]
    assert decide_level(signs, None, 0, True)["level"] == "red"


def test_two_signs_are_not_red_when_the_ai_is_unsure_of_one():
    signs = [sign("ground_crack"), sign("leaning_tree_post_or_fence", confidence=0.3)]
    assert decide_level(signs, None, 0, True)["level"] == "amber"


def test_high_sign_and_100mm_rain_is_red():
    assert decide_level([sign(severity="high", confidence=0.8)], None, 100, True)["level"] == "red"


# ---------- Edge cases ----------

def test_two_signs_of_same_type_is_not_automatically_red():
    signs = [sign("ground_crack"), sign("ground_crack")]
    assert decide_level(signs, None, 0, True)["level"] == "amber"


def test_150mm_rain_but_no_sign_is_not_red():
    assert decide_level([], None, 160, True)["level"] != "red"


def test_every_result_has_reasons_except_green_may_be_short():
    for result in [
        decide_level([sign()], None, 20, True),
        decide_level([], "wider", 120, True),
        decide_level([], None, 0, False),
    ]:
        assert result["reasons"], "amber and red must explain why"


# ---------- YELLOW (NBRO Level 1 - Watch), added Tue 8 Dec ----------

def test_75mm_rain_no_sign_is_yellow():
    assert decide_level([], None, 80, True)["level"] == "yellow"


def test_74mm_rain_no_sign_is_green():
    assert decide_level([], None, 74, True)["level"] == "green"


def test_crack_longer_light_rain_is_yellow():
    assert decide_level([], "longer", 10, True)["level"] == "yellow"


def test_new_cracks_light_rain_is_yellow():
    assert decide_level([], "new_cracks", 10, True)["level"] == "yellow"


def test_no_visible_change_no_rain_is_green():
    assert decide_level([], "no_visible_change", 10, True)["level"] == "green"


def test_every_level_has_reasons():
    for args in ([], None, 0, True), ([sign(severity="low")], None, 0, True), ([sign()], None, 0, True), ([sign()], "wider", 160, True):
        assert decide_level(*args)["reasons"]


# ---------- NBRI official level, added Tue 8 Dec ----------

def test_strong_sign_in_nbri_level3_area_is_red():
    assert decide_level([sign()], None, 20, True, nbro_level=3)["level"] == "red"


def test_low_sign_in_nbri_level2_area_is_amber():
    assert decide_level([sign(severity="low")], None, 20, True, nbro_level=2)["level"] == "amber"


def test_no_sign_in_nbri_level1_area_is_yellow():
    assert decide_level([], None, 0, True, nbro_level=1)["level"] == "yellow"


def test_no_sign_in_nbri_level3_area_is_not_green():
    assert decide_level([], None, 0, True, nbro_level=3)["level"] != "green"
