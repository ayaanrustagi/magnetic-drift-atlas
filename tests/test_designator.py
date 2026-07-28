from atlas.designator import (
    azimuth_to_designator,
    designator_delta,
    normalize_azimuth,
    parse_painted_designator,
    true_to_magnetic_azimuth,
)


def test_normalize_azimuth_wraps_negative():
    assert normalize_azimuth(-5) == 355


def test_normalize_azimuth_wraps_over_360():
    assert normalize_azimuth(365) == 5


def test_true_to_magnetic_azimuth_west_declination_increases_magnetic_azimuth():
    # West (negative) declination: magnetic = true - declination = true + |declination|
    assert true_to_magnetic_azimuth(182, -6.19) == 188.19


def test_true_to_magnetic_azimuth_east_declination_decreases_magnetic_azimuth():
    assert true_to_magnetic_azimuth(100, 10) == 90


def test_azimuth_to_designator_rounds_to_nearest_ten():
    assert azimuth_to_designator(188.19) == 19
    assert azimuth_to_designator(84.9) == 8


def test_azimuth_to_designator_zero_becomes_36():
    assert azimuth_to_designator(0) == 36
    assert azimuth_to_designator(4.9) == 36


def test_azimuth_to_designator_wraps_at_360():
    assert azimuth_to_designator(356) == 36
    assert azimuth_to_designator(359.9) == 36


def test_azimuth_to_designator_matches_tampa_real_runway():
    # KTPA 19R true heading 182 deg, WMM declination ~-6.19 deg (2026.5) -> painted "19R"
    assert azimuth_to_designator(true_to_magnetic_azimuth(182, -6.19)) == 19
    # Reciprocal end "01L" true heading 2 deg -> painted "1"
    assert azimuth_to_designator(true_to_magnetic_azimuth(2, -6.19)) == 1


def test_parse_painted_designator_with_side():
    parsed = parse_painted_designator("19R")
    assert parsed is not None
    assert parsed.number == 19
    assert parsed.side == "R"


def test_parse_painted_designator_without_side():
    parsed = parse_painted_designator("9")
    assert parsed == parse_painted_designator("09")


def test_parse_painted_designator_rejects_non_numeric():
    assert parse_painted_designator("H1") is None
    assert parse_painted_designator("N") is None
    assert parse_painted_designator("ALL") is None


def test_parse_painted_designator_rejects_out_of_range():
    assert parse_painted_designator("37") is None
    assert parse_painted_designator("0") is None


def test_designator_delta_simple():
    assert designator_delta(painted=18, computed=19) == 1
    assert designator_delta(painted=19, computed=18) == -1


def test_designator_delta_wraps_across_36_1_boundary():
    assert designator_delta(painted=36, computed=1) == 1
    assert designator_delta(painted=1, computed=36) == -1


def test_designator_delta_zero_when_equal():
    assert designator_delta(painted=27, computed=27) == 0
