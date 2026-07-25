from datetime import date

from atlas.declination import _epoch_for, decimal_year, declination_deg


def test_decimal_year_start_of_year():
    assert decimal_year(date(2024, 1, 1)) == 2024.0


def test_decimal_year_mid_year_leap_year():
    # 2024 is a leap year (366 days); July 2 is day 183 (index 182)
    value = decimal_year(date(2024, 7, 2))
    assert 2024.49 < value < 2024.51


def test_epoch_selection_picks_correct_five_year_window():
    assert _epoch_for(2021.5) == 2020
    assert _epoch_for(2024.9) == 2020
    assert _epoch_for(2025.0) == 2025
    assert _epoch_for(2026.5) == 2025


def test_declination_tampa_matches_known_real_world_value():
    # Tampa Intl (KTPA), validated against the runway 19R/1L real-world
    # designation (see designator tests) and pygeomag's own WMM-2025 output.
    value = declination_deg(27.9755, -82.5332, date(2026, 7, 1))
    assert -8 < value < -4


def test_declination_changes_between_epochs_reflecting_secular_drift():
    early = declination_deg(27.9755, -82.5332, date(2021, 12, 1))
    late = declination_deg(27.9755, -82.5332, date(2026, 7, 1))
    assert early != late
