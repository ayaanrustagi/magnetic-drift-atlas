"""Build the cross-sectional atlas: for every US runway end, compare the
painted designator against what the current WMM says it should be.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from atlas.declination import declination_deg
from atlas.designator import (
    azimuth_to_designator,
    designator_delta,
    parse_painted_designator,
    true_to_magnetic_azimuth,
)

_RATE_LOOKBACK = timedelta(days=365)

# No location on Earth has WMM declination anywhere near this magnitude, and
# designators are supposed to be repainted once drift exceeds ~5 deg. A
# degrees_off this large cannot be explained by magnetic drift -- it means
# the source record's runway ends are mislabeled or the heading is wrong
# (both occur in OurAirports/NASR for small, rarely-surveyed GA strips).
# These rows are kept in the output but excluded from headline mismatch
# statistics; see README for the empirical distribution that justified 25.
PLAUSIBLE_DEGREES_OFF_LIMIT = 25.0


def _angle_diff(a_deg: float, b_deg: float) -> float:
    """Signed shortest-path difference a - b, wrapped to (-180, 180]."""
    return ((a_deg - b_deg + 180) % 360) - 180


def build_atlas(runway_ends: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Compute, for each runway end, the WMM-predicted designator and how it
    compares to the painted one. One row per runway end that has a parsable
    numeric painted ident.
    """
    rows = []
    for record in runway_ends.itertuples(index=False):
        painted = parse_painted_designator(str(record.painted_ident))
        if painted is None:
            continue

        declination_now = declination_deg(record.lat, record.lon, as_of)
        declination_year_ago = declination_deg(record.lat, record.lon, as_of - _RATE_LOOKBACK)
        secular_rate = declination_now - declination_year_ago  # deg/year, east-positive

        magnetic_azimuth = true_to_magnetic_azimuth(record.true_heading_deg, declination_now)
        computed = azimuth_to_designator(magnetic_azimuth)
        painted_center_azimuth = (painted.number % 36) * 10.0
        degrees_off = _angle_diff(magnetic_azimuth, painted_center_azimuth)

        rows.append(
            {
                "runway_id": record.runway_id,
                "airport_ident": record.airport_ident,
                "airport_name": record.airport_name,
                "airport_type": record.type,
                "state": record.state,
                "end": record.end,
                "painted_ident": record.painted_ident,
                "painted_number": painted.number,
                "computed_number": computed,
                "mismatch": computed != painted.number,
                "designator_delta": designator_delta(painted.number, computed),
                "degrees_off": round(degrees_off, 3),
                "plausible_magnetic_explanation": abs(degrees_off) <= PLAUSIBLE_DEGREES_OFF_LIMIT,
                "discretionary_parallel_group": record.discretionary_parallel_group,
                "declination_deg": round(declination_now, 3),
                "secular_rate_deg_per_yr": round(secular_rate, 4),
                "lat": record.lat,
                "lon": record.lon,
                "as_of": as_of.isoformat(),
            }
        )

    return pd.DataFrame(rows)
