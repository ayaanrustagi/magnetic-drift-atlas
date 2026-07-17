"""Three-way runway designator comparison on authoritative FAA NASR data.

For every US runway end that NASR gives a true alignment for, there are
three different answers to "what should this runway be called?":

  1. painted        -- what NASR records as actually marked on the pavement
  2. FAA-of-record  -- what the designator rule yields using the FAA's own
                       stored MAGNETIC VARIATION AND DIRECTION for that
                       airport (the value the arithmetic is supposed to use)
  3. present-day    -- what the rule yields using today's WMM declination

The gap between (1) and (2) measures FAA internal consistency. The gap
between (2) and (3) measures how stale the stored magnetic variation is.
The gap between (1) and (3) is what a naive "just run the WMM" analysis
would report, and it conflates the two.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from atlas.compliance import classify, distance_to_rounding_boundary
from atlas.declination import declination_deg
from atlas.designator import azimuth_to_designator, parse_painted_designator, true_to_magnetic_azimuth


def _declination_cache_key(latitude_deg: float, longitude_deg: float) -> tuple[float, float]:
    # Declination varies far more slowly than 0.01 deg of position, so
    # rounding here avoids recomputing the model for every runway end at
    # the same field without affecting the result.
    return (round(latitude_deg, 2), round(longitude_deg, 2))


def build_nasr_atlas(runway_ends: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Compute the three-way comparison for each NASR runway end."""
    declination_cache: dict[tuple[float, float], float | None] = {}
    rows = []

    for record in runway_ends.itertuples(index=False):
        painted = parse_painted_designator(str(record.painted_ident))
        if painted is None:
            continue
        if record.faa_magnetic_variation_deg is None or pd.isna(record.faa_magnetic_variation_deg):
            continue

        faa_azimuth = true_to_magnetic_azimuth(record.true_alignment_deg, record.faa_magnetic_variation_deg)
        faa_designator = azimuth_to_designator(faa_azimuth)
        faa_classification = classify(
            painted_number=painted.number,
            magnetic_azimuth_deg=faa_azimuth,
            parallel_runway_count=record.parallel_runway_count,
        )

        present_designator = None
        present_azimuth = None
        present_classification = None
        declination_now = None
        if _has_coordinates(record):
            key = _declination_cache_key(record.lat, record.lon)
            if key not in declination_cache:
                try:
                    declination_cache[key] = declination_deg(record.lat, record.lon, as_of)
                except (ValueError, RuntimeError):
                    declination_cache[key] = None
            declination_now = declination_cache[key]
            if declination_now is not None:
                present_azimuth = true_to_magnetic_azimuth(record.true_alignment_deg, declination_now)
                present_designator = azimuth_to_designator(present_azimuth)
                present_classification = classify(
                    painted_number=painted.number,
                    magnetic_azimuth_deg=present_azimuth,
                    parallel_runway_count=record.parallel_runway_count,
                )

        rows.append(
            {
                "airport_ident": record.airport_ident,
                "airport_name": record.airport_name,
                "facility_type": record.facility_type,
                "state": record.state,
                "runway_id": record.runway_id,
                "painted_ident": record.painted_ident,
                "painted_number": painted.number,
                "true_alignment_deg": record.true_alignment_deg,
                "parallel_runway_count": record.parallel_runway_count,
                "faa_magnetic_variation_deg": record.faa_magnetic_variation_deg,
                "faa_magnetic_variation_epoch": record.faa_magnetic_variation_epoch,
                "faa_magnetic_azimuth_deg": round(faa_azimuth, 2),
                "faa_designator": faa_designator,
                "faa_classification": faa_classification,
                "present_declination_deg": round(declination_now, 3) if declination_now is not None else None,
                "present_magnetic_azimuth_deg": round(present_azimuth, 2) if present_azimuth is not None else None,
                "present_designator": present_designator,
                "present_classification": present_classification,
                "stored_variation_is_stale": (
                    None if present_designator is None else faa_designator != present_designator
                ),
                "distance_to_boundary_deg": round(distance_to_rounding_boundary(faa_azimuth), 2),
                "lat": record.lat,
                "lon": record.lon,
                "as_of": as_of.isoformat(),
            }
        )

    return pd.DataFrame(rows)


def _has_coordinates(record) -> bool:
    return (
        record.lat is not None
        and record.lon is not None
        and not pd.isna(record.lat)
        and not pd.isna(record.lon)
        and -90 < record.lat < 90
        and -180 < record.lon < 180
    )
