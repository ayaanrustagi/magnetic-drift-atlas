"""Loading and reshaping OurAirports CSV snapshots (a git-versioned mirror
of FAA NASR / ICAO airport data) into one row per runway end.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

_RUNWAY_COLUMNS = [
    "id",
    "airport_ref",
    "airport_ident",
    "closed",
    "le_ident",
    "le_latitude_deg",
    "le_longitude_deg",
    "le_heading_degT",
    "he_ident",
    "he_latitude_deg",
    "he_longitude_deg",
    "he_heading_degT",
]


#: AC 150/5340-1M 2.3.5.4 gives airports with four or more parallel runways
#: latitude to number one set to the nearest one-tenth of the magnetic
#: azimuth and another set to the *next* nearest, so strict arithmetic does
#: not apply there. Counted per shared heading, since that is what makes
#: runways parallel.
_DISCRETIONARY_PARALLEL_THRESHOLD = 4


def _flag_parallel_runway_groups(runway_ends: pd.DataFrame) -> pd.Series:
    """True for runway ends belonging to a group of 4+ parallel runways.

    Runways sharing a true heading at one airport are parallel. This is
    authentic, not a data defect: KATL genuinely records all five of its
    parallel runways at true alignment 090, and NASR shows the identical
    values. Because AC 2.3.5.4 (and 2.3.5.6) let such airports spread
    designators across adjacent tens -- KATL is painted 8L/8R/9L/9R/10 --
    strict designator arithmetic does not apply and these rows are reported
    separately rather than counted as mismatches.
    """
    counts = runway_ends.groupby(["airport_ident", "end", "true_heading_deg"])["runway_id"].transform("nunique")
    return counts >= _DISCRETIONARY_PARALLEL_THRESHOLD


def load_us_airports(airports_csv: Path) -> pd.DataFrame:
    """Load airports.csv, keeping only US-registered airports."""
    airports = pd.read_csv(
        airports_csv,
        usecols=["id", "ident", "name", "type", "latitude_deg", "longitude_deg", "iso_country", "iso_region"],
    )
    return airports[airports["iso_country"] == "US"].copy()


def load_runway_ends(runways_csv: Path, us_airports: pd.DataFrame) -> pd.DataFrame:
    """Load runways.csv and reshape into one row per runway end (LE/HE),
    restricted to runways belonging to a US airport.

    Runway-end coordinates are frequently blank in the source data (only
    populated when a precise threshold survey exists); when missing, the
    airport's reference point coordinates are used instead. Declination
    does not vary meaningfully across the footprint of a single airfield,
    so this substitution has no effect at the 10-degree rounding
    granularity runway designators use.
    """
    runways = pd.read_csv(runways_csv, usecols=_RUNWAY_COLUMNS)
    runways = runways[runways["airport_ref"].isin(us_airports["id"])]
    runways = runways[runways["closed"] == 0]

    airport_lookup = us_airports.set_index("id")[["ident", "name", "type", "iso_region", "latitude_deg", "longitude_deg"]]

    ends = []
    for prefix, other_prefix in (("le", "he"), ("he", "le")):
        subset = runways[
            [
                "id",
                "airport_ref",
                "airport_ident",
                f"{prefix}_ident",
                f"{prefix}_latitude_deg",
                f"{prefix}_longitude_deg",
                f"{prefix}_heading_degT",
            ]
        ].copy()
        subset.columns = ["runway_id", "airport_ref", "airport_ident", "painted_ident", "lat", "lon", "true_heading_deg"]
        subset["end"] = prefix.upper()
        subset["opposite_end_ident"] = runways[f"{other_prefix}_ident"].values
        ends.append(subset)

    long_df = pd.concat(ends, ignore_index=True)

    joined = long_df.join(airport_lookup, on="airport_ref", rsuffix="_airport")
    joined["lat"] = joined["lat"].fillna(joined["latitude_deg"])
    joined["lon"] = joined["lon"].fillna(joined["longitude_deg"])
    joined = joined.drop(columns=["latitude_deg", "longitude_deg"])
    joined = joined.rename(columns={"name": "airport_name", "iso_region": "state"})

    joined = joined.dropna(subset=["lat", "lon", "true_heading_deg", "painted_ident"])
    joined = joined.reset_index(drop=True)
    joined["discretionary_parallel_group"] = _flag_parallel_runway_groups(joined)
    return joined
