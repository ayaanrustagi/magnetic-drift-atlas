"""Magnetic declination lookups via the NOAA World Magnetic Model (WMM).

WMM coefficient sets are published in 5-year epochs (2010, 2015, 2020, 2025).
Each is only valid within its epoch's window, so this module picks the right
coefficient set for whatever date is being queried and caches the loaded
model (loading coefficients is the expensive part).
"""

from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache

from pygeomag import GeoMag

_EPOCH_YEARS = (2010, 2015, 2020, 2025)

EARLIEST_SUPPORTED_DATE = date(min(_EPOCH_YEARS), 1, 1)


def decimal_year(when: date) -> float:
    """Convert a calendar date to a decimal year (e.g. 2024-07-02 -> 2024.5)."""
    year_start = datetime(when.year, 1, 1)
    next_year_start = datetime(when.year + 1, 1, 1)
    elapsed = datetime(when.year, when.month, when.day) - year_start
    total = next_year_start - year_start
    return when.year + elapsed / total


def _epoch_for(decimal_year_value: float) -> int:
    candidates = [e for e in _EPOCH_YEARS if e <= decimal_year_value]
    if not candidates:
        raise ValueError(
            f"no WMM coefficients available for year {decimal_year_value}; "
            f"earliest supported epoch is {min(_EPOCH_YEARS)}"
        )
    return max(candidates)


@lru_cache(maxsize=len(_EPOCH_YEARS))
def _model_for_epoch(epoch: int) -> GeoMag:
    return GeoMag(base_year=epoch)


def declination_deg(latitude_deg: float, longitude_deg: float, when: date) -> float:
    """Magnetic declination (degrees, east-positive) at a point and date."""
    year = decimal_year(when)
    model = _model_for_epoch(_epoch_for(year))
    result = model.calculate(glat=latitude_deg, glon=longitude_deg, alt=0, time=year)
    return result.d
