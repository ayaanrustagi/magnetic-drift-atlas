"""Find the date a runway's WMM-computed designator diverged from its
painted one.

Declination at a fixed point drifts slowly and near-monotonically over the
decades this project covers, so the computed designator crosses a rounding
boundary at most once in the search window. That assumption is what makes
bisection valid here; it is checked at the endpoints before bisecting, and
the search fails closed (returns None) whenever the endpoints do not
bracket exactly one transition.
"""

from __future__ import annotations

from datetime import date, timedelta

from atlas.declination import EARLIEST_SUPPORTED_DATE, declination_deg
from atlas.designator import azimuth_to_designator, true_to_magnetic_azimuth

BISECTION_TOLERANCE = timedelta(days=1)


def computed_designator_on(latitude_deg: float, longitude_deg: float, true_heading_deg: float, when: date) -> int:
    """The designator the WMM implies for this runway end on a given date."""
    declination = declination_deg(latitude_deg, longitude_deg, when)
    return azimuth_to_designator(true_to_magnetic_azimuth(true_heading_deg, declination))


def find_divergence_date(
    latitude_deg: float,
    longitude_deg: float,
    true_heading_deg: float,
    painted_number: int,
    as_of: date,
    earliest: date = EARLIEST_SUPPORTED_DATE,
) -> date | None:
    """Date on which the computed designator stopped matching `painted_number`.

    Returns None when the computed designator still matches on `as_of` (the
    runway is not yet "wrong"), or when it already failed to match at
    `earliest` (the divergence predates available WMM coefficients, so the
    duration would be a lower bound of unknown size rather than a measurement).
    """
    if as_of <= earliest:
        return None

    matches_at_end = computed_designator_on(latitude_deg, longitude_deg, true_heading_deg, as_of) == painted_number
    if matches_at_end:
        return None

    matches_at_start = computed_designator_on(latitude_deg, longitude_deg, true_heading_deg, earliest) == painted_number
    if not matches_at_start:
        return None

    low, high = earliest, as_of
    while high - low > BISECTION_TOLERANCE:
        middle = low + (high - low) / 2
        middle = date(middle.year, middle.month, middle.day)
        if middle == low:
            break
        if computed_designator_on(latitude_deg, longitude_deg, true_heading_deg, middle) == painted_number:
            low = middle
        else:
            high = middle
    return high
