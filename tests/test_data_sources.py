from pathlib import Path

import pandas as pd
import pytest

from atlas.data_sources import load_runway_ends, load_us_airports


@pytest.fixture
def fixtures_dir(tmp_path: Path) -> Path:
    airports = pd.DataFrame(
        [
            dict(id=1, ident="KXXX", name="Test Field", type="small_airport", latitude_deg=40.0, longitude_deg=-90.0, iso_country="US", iso_region="US-IL"),
            dict(id=2, ident="EGXX", name="Foreign Field", type="small_airport", latitude_deg=51.0, longitude_deg=0.0, iso_country="GB", iso_region="GB-ENG"),
        ]
    )
    runways = pd.DataFrame(
        [
            # US runway with full end coordinates
            dict(
                id=10, airport_ref=1, airport_ident="KXXX", length_ft=5000, width_ft=100,
                surface="ASPH", lighted=1, closed=0,
                le_ident="18", le_latitude_deg=40.01, le_longitude_deg=-90.01, le_elevation_ft=100, le_heading_degT=182.0, le_displaced_threshold_ft=None,
                he_ident="36", he_latitude_deg=40.02, he_longitude_deg=-90.02, he_elevation_ft=100, he_heading_degT=2.0, he_displaced_threshold_ft=None,
            ),
            # US runway missing end coords -> should fall back to airport coords
            dict(
                id=11, airport_ref=1, airport_ident="KXXX", length_ft=3000, width_ft=75,
                surface="ASPH", lighted=1, closed=0,
                le_ident="9", le_latitude_deg=None, le_longitude_deg=None, le_elevation_ft=None, le_heading_degT=92.0, le_displaced_threshold_ft=None,
                he_ident="27", he_latitude_deg=None, he_longitude_deg=None, he_elevation_ft=None, he_heading_degT=272.0, he_displaced_threshold_ft=None,
            ),
            # Closed US runway -> excluded
            dict(
                id=12, airport_ref=1, airport_ident="KXXX", length_ft=2000, width_ft=60,
                surface="TURF", lighted=0, closed=1,
                le_ident="4", le_latitude_deg=None, le_longitude_deg=None, le_elevation_ft=None, le_heading_degT=42.0, le_displaced_threshold_ft=None,
                he_ident="22", he_latitude_deg=None, he_longitude_deg=None, he_elevation_ft=None, he_heading_degT=222.0, he_displaced_threshold_ft=None,
            ),
            # Foreign runway -> excluded entirely
            dict(
                id=13, airport_ref=2, airport_ident="EGXX", length_ft=5000, width_ft=100,
                surface="ASPH", lighted=1, closed=0,
                le_ident="9", le_latitude_deg=None, le_longitude_deg=None, le_elevation_ft=None, le_heading_degT=92.0, le_displaced_threshold_ft=None,
                he_ident="27", he_latitude_deg=None, he_longitude_deg=None, he_elevation_ft=None, he_heading_degT=272.0, he_displaced_threshold_ft=None,
            ),
        ]
    )
    airports_csv = tmp_path / "airports.csv"
    runways_csv = tmp_path / "runways.csv"
    airports.to_csv(airports_csv, index=False)
    runways.to_csv(runways_csv, index=False)
    return tmp_path


def test_load_us_airports_filters_by_country(fixtures_dir: Path):
    airports = load_us_airports(fixtures_dir / "airports.csv")
    assert list(airports["ident"]) == ["KXXX"]


def test_load_runway_ends_excludes_closed_and_foreign(fixtures_dir: Path):
    us_airports = load_us_airports(fixtures_dir / "airports.csv")
    ends = load_runway_ends(fixtures_dir / "runways.csv", us_airports)
    # 2 open US runways x 2 ends = 4 rows; closed and foreign runways excluded
    assert len(ends) == 4
    assert set(ends["runway_id"]) == {10, 11}


def test_load_runway_ends_falls_back_to_airport_coords_when_missing(fixtures_dir: Path):
    us_airports = load_us_airports(fixtures_dir / "airports.csv")
    ends = load_runway_ends(fixtures_dir / "runways.csv", us_airports)
    row = ends[(ends["runway_id"] == 11) & (ends["end"] == "LE")].iloc[0]
    assert row["lat"] == 40.0
    assert row["lon"] == -90.0


def test_load_runway_ends_keeps_precise_end_coords_when_present(fixtures_dir: Path):
    us_airports = load_us_airports(fixtures_dir / "airports.csv")
    ends = load_runway_ends(fixtures_dir / "runways.csv", us_airports)
    row = ends[(ends["runway_id"] == 10) & (ends["end"] == "LE")].iloc[0]
    assert row["lat"] == 40.01
    assert row["lon"] == -90.01


def test_load_runway_ends_does_not_flag_a_small_parallel_group(fixtures_dir: Path):
    # Fixture airport KXXX has two open runways; fewer than four parallel
    # runways means AC 2.3.5.4 does not apply and strict designator
    # arithmetic still governs.
    us_airports = load_us_airports(fixtures_dir / "airports.csv")
    ends = load_runway_ends(fixtures_dir / "runways.csv", us_airports)
    assert not ends["discretionary_parallel_group"].any()


def test_flag_parallel_runway_groups_catches_four_or_more_parallel_runways(tmp_path: Path):
    airports = pd.DataFrame(
        [dict(id=1, ident="KHUB", name="Hub Field", type="large_airport", latitude_deg=40.0, longitude_deg=-90.0, iso_country="US", iso_region="US-IL")]
    )
    # Four parallel runways sharing a true heading, as KATL genuinely does.
    # This is authentic data, and AC 2.3.5.4 lets the designators spread
    # across adjacent tens, so these must be flagged as discretionary.
    rows = []
    for i, (le_ident, he_ident) in enumerate([("08L", "26R"), ("08R", "26L"), ("09L", "27R"), ("09R", "27L")]):
        rows.append(
            dict(
                id=100 + i, airport_ref=1, airport_ident="KHUB", length_ft=9000, width_ft=150,
                surface="CON", lighted=1, closed=0,
                le_ident=le_ident, le_latitude_deg=None, le_longitude_deg=None, le_elevation_ft=None, le_heading_degT=90.0, le_displaced_threshold_ft=None,
                he_ident=he_ident, he_latitude_deg=None, he_longitude_deg=None, he_elevation_ft=None, he_heading_degT=270.0, he_displaced_threshold_ft=None,
            )
        )
    runways = pd.DataFrame(rows)
    airports_csv = tmp_path / "airports.csv"
    runways_csv = tmp_path / "runways.csv"
    airports.to_csv(airports_csv, index=False)
    runways.to_csv(runways_csv, index=False)

    us_airports = load_us_airports(airports_csv)
    ends = load_runway_ends(runways_csv, us_airports)
    assert ends["discretionary_parallel_group"].all()
