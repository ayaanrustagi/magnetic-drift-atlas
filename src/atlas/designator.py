"""Pure math for converting headings to runway designators.

A runway designator is the whole number nearest one-tenth the magnetic
azimuth of the runway centerline, measured clockwise from magnetic north,
per FAA AC 150/5340-1. Designators run 1-36; 0 is expressed as 36.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DESIGNATOR_COUNT = 36
DEGREES_PER_DESIGNATOR = 10.0

_PAINTED_PATTERN = re.compile(r"^(\d{1,2})([LRC])?$")


def normalize_azimuth(degrees: float) -> float:
    """Wrap an azimuth into [0, 360)."""
    return degrees % 360.0


def true_to_magnetic_azimuth(true_azimuth_deg: float, declination_deg: float) -> float:
    """Convert a true-north azimuth to a magnetic-north azimuth.

    Declination is signed east-positive (WMM convention): true = magnetic + declination.
    """
    return normalize_azimuth(true_azimuth_deg - declination_deg)


def azimuth_to_designator(magnetic_azimuth_deg: float) -> int:
    """Round a magnetic azimuth to its 1-36 runway designator (round-half-up, 0 -> 36)."""
    azimuth = normalize_azimuth(magnetic_azimuth_deg)
    designator = int((azimuth / DEGREES_PER_DESIGNATOR) + 0.5)
    designator %= DESIGNATOR_COUNT
    return DESIGNATOR_COUNT if designator == 0 else designator


@dataclass(frozen=True)
class PaintedDesignator:
    number: int
    side: str | None  # "L", "R", "C", or None


def parse_painted_designator(ident: str) -> PaintedDesignator | None:
    """Parse a runway end ident like '19R' into (19, 'R'). Returns None for
    non-numeric idents (helipads, dirt strips like 'N'/'S', 'H1', 'ALL')."""
    match = _PAINTED_PATTERN.match(ident.strip())
    if match is None:
        return None
    number = int(match.group(1))
    if not (1 <= number <= DESIGNATOR_COUNT):
        return None
    return PaintedDesignator(number=number, side=match.group(2))


def designator_delta(painted: int, computed: int) -> int:
    """Signed shortest-path difference between two designators, in units of
    10 degrees, on the 1-36 circular scale. Positive means the computed
    designator is clockwise (higher) of the painted one.

    The result lies in [-18, 18). The exactly-antipodal case (18 units, i.e.
    180 degrees apart) is genuinely sign-ambiguous -- both directions are
    equally short -- and is returned as -18 by convention. Callers that care
    about antipodal pairs, such as the LE/HE end-swap guard in backtest.py,
    should compare on abs().
    """
    raw = computed - painted
    return (raw + DESIGNATOR_COUNT // 2) % DESIGNATOR_COUNT - DESIGNATOR_COUNT // 2
