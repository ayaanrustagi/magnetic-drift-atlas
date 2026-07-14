"""Parse FAA NASR APT.txt -- the authoritative source for US runway data.

NASR is a fixed-width legacy format. Field offsets below come from the
official layout file (Layout_Data/apt_rf.txt) shipped with each 28-day
subscription cycle; they are 1-indexed there and converted to 0-indexed
Python slices here.

NASR is authoritative but sparse: only ~27% of RWY records carry a numeric
RUNWAY END TRUE ALIGNMENT. The FAA's own Aeronautical Charting Forum has
raised this as a known data gap. Runways without it cannot be checked and
are excluded rather than guessed at.

Crucially, NASR also carries the FAA's MAGNETIC VARIATION AND DIRECTION
(to the nearest degree, e.g. "05W") together with a MAGNETIC VARIATION
EPOCH YEAR. That stored pair -- not a live geomagnetic model -- is the
value the designator arithmetic is actually supposed to use.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

# --- APT record slices (0-indexed) ---
_APT_SITE = slice(3, 14)
_APT_TYPE = slice(14, 27)
_APT_IDENT = slice(27, 31)
_APT_STATE = slice(48, 50)
_APT_NAME = slice(133, 183)
_APT_LAT_SEC = slice(538, 550)
_APT_LON_SEC = slice(565, 577)
_APT_MAGVAR = slice(586, 589)
_APT_MAGVAR_EPOCH = slice(589, 593)

# --- RWY record slices (0-indexed) ---
_RWY_SITE = slice(3, 14)
_RWY_ID = slice(16, 23)
_RWY_BASE_IDENT = slice(65, 68)
_RWY_BASE_TRUE_ALIGNMENT = slice(68, 71)
_RWY_RECIP_IDENT = slice(287, 290)
_RWY_RECIP_TRUE_ALIGNMENT = slice(290, 293)

_PARALLEL_SUFFIXES = ("L", "R", "C")


@dataclass(frozen=True)
class AirportRecord:
    site: str
    ident: str
    name: str
    facility_type: str
    state: str
    latitude_deg: float | None
    longitude_deg: float | None
    magnetic_variation_deg: float | None
    magnetic_variation_epoch: int | None


def parse_dms_seconds(raw: str) -> float | None:
    """Parse a NASR seconds-format coordinate like '1234567.8900N'.

    The value is total arc-seconds followed by a hemisphere letter.
    """
    text = raw.strip()
    if len(text) < 2:
        return None
    hemisphere = text[-1].upper()
    try:
        arc_seconds = float(text[:-1])
    except ValueError:
        return None
    degrees = arc_seconds / 3600.0
    if hemisphere in ("S", "W"):
        return -degrees
    if hemisphere in ("N", "E"):
        return degrees
    return None


def parse_magnetic_variation(raw: str) -> float | None:
    """Parse NASR magnetic variation like '05W' -> -5.0, '18E' -> 18.0.

    Returned east-positive to match the WMM declination sign convention.
    """
    text = raw.strip()
    if len(text) < 2:
        return None
    direction = text[-1].upper()
    try:
        magnitude = int(text[:-1])
    except ValueError:
        return None
    if direction == "E":
        return float(magnitude)
    if direction == "W":
        return float(-magnitude)
    return None


def _parse_int(raw: str) -> int | None:
    text = raw.strip()
    return int(text) if text.isdigit() else None


def load_nasr(apt_txt: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse APT.txt into (airports, runway_ends) DataFrames.

    runway_ends has one row per runway end that carries a numeric true
    alignment, joined to its airport's magnetic variation of record.
    """
    airports: dict[str, AirportRecord] = {}
    raw_runway_rows: list[tuple[str, str, str, int]] = []

    with open(apt_txt, encoding="latin-1") as handle:
        for line in handle:
            record_type = line[:3]
            if record_type == "APT":
                site = line[_APT_SITE].strip()
                airports[site] = AirportRecord(
                    site=site,
                    ident=line[_APT_IDENT].strip(),
                    name=line[_APT_NAME].strip(),
                    facility_type=line[_APT_TYPE].strip(),
                    state=line[_APT_STATE].strip(),
                    latitude_deg=parse_dms_seconds(line[_APT_LAT_SEC]),
                    longitude_deg=parse_dms_seconds(line[_APT_LON_SEC]),
                    magnetic_variation_deg=parse_magnetic_variation(line[_APT_MAGVAR]),
                    magnetic_variation_epoch=_parse_int(line[_APT_MAGVAR_EPOCH]),
                )
            elif record_type == "RWY":
                site = line[_RWY_SITE].strip()
                runway_id = line[_RWY_ID].strip()
                for ident_slice, alignment_slice in (
                    (_RWY_BASE_IDENT, _RWY_BASE_TRUE_ALIGNMENT),
                    (_RWY_RECIP_IDENT, _RWY_RECIP_TRUE_ALIGNMENT),
                ):
                    alignment = _parse_int(line[alignment_slice])
                    if alignment is None:
                        continue
                    raw_runway_rows.append((site, runway_id, line[ident_slice].strip(), alignment))

    airports_df = pd.DataFrame([vars(record) for record in airports.values()])

    parallel_counts = _count_parallel_runways(raw_runway_rows)

    runway_rows = []
    for site, runway_id, painted_ident, true_alignment in raw_runway_rows:
        airport = airports.get(site)
        if airport is None:
            continue
        runway_rows.append(
            {
                "site": site,
                "runway_id": runway_id,
                "painted_ident": painted_ident,
                "true_alignment_deg": true_alignment,
                "airport_ident": airport.ident,
                "airport_name": airport.name,
                "facility_type": airport.facility_type,
                "state": airport.state,
                "lat": airport.latitude_deg,
                "lon": airport.longitude_deg,
                "faa_magnetic_variation_deg": airport.magnetic_variation_deg,
                "faa_magnetic_variation_epoch": airport.magnetic_variation_epoch,
                "parallel_runway_count": parallel_counts.get(site, 0),
            }
        )

    runway_ends_df = pd.DataFrame(runway_rows)
    return airports_df, runway_ends_df


def _count_parallel_runways(raw_runway_rows: list[tuple[str, str, str, int]]) -> dict[str, int]:
    """Count runways per site whose identifier carries an L/R/C suffix.

    AC 150/5340-1M 2.3.5.4 gives airports with four or more parallel
    runways latitude to number one set to the nearest one-tenth of the
    magnetic azimuth and another set to the *next* nearest, so strict
    arithmetic does not apply at those airports.
    """
    per_site_runways: dict[str, set[str]] = {}
    for site, runway_id, _painted_ident, _alignment in raw_runway_rows:
        if any(suffix in runway_id for suffix in _PARALLEL_SUFFIXES):
            per_site_runways.setdefault(site, set()).add(runway_id)
    return {site: len(runway_ids) for site, runway_ids in per_site_runways.items()}
