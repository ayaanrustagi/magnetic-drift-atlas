from datetime import date

import pandas as pd

from atlas.atlas_builder import build_atlas


def _runway_ends(rows):
    return pd.DataFrame(rows)


def test_build_atlas_flags_match_for_tampa_real_runway():
    ends = _runway_ends(
        [
            dict(
                runway_id=1, airport_ident="KTPA", airport_name="Tampa Intl", type="large_airport", state="US-FL",
                end="LE", painted_ident="19R", true_heading_deg=182.0, lat=27.9755, lon=-82.5332, discretionary_parallel_group=False,
            ),
        ]
    )
    atlas = build_atlas(ends, as_of=date(2026, 7, 1))
    assert len(atlas) == 1
    row = atlas.iloc[0]
    assert row["painted_number"] == 19
    assert row["computed_number"] == 19
    assert not row["mismatch"]
    assert row["plausible_magnetic_explanation"]


def test_build_atlas_skips_non_numeric_painted_idents():
    ends = _runway_ends(
        [
            dict(
                runway_id=1, airport_ident="00A", airport_name="Total RF Heliport", type="heliport", state="US-PA",
                end="LE", painted_ident="H1", true_heading_deg=182.0, lat=40.0, lon=-75.0, discretionary_parallel_group=False,
            ),
        ]
    )
    atlas = build_atlas(ends, as_of=date(2026, 7, 1))
    assert len(atlas) == 0


def test_build_atlas_flags_implausible_mismatch_from_swapped_ends():
    # Real KOA-style data-entry error: le_ident="01" paired with a heading
    # that actually belongs to the "19" end. This produces a ~180 deg
    # "mismatch" that no real declination value could ever cause.
    ends = _runway_ends(
        [
            dict(
                runway_id=1, airport_ident="7B9", airport_name="Ellington Airport", type="small_airport", state="US-CT",
                end="LE", painted_ident="01", true_heading_deg=175.0, lat=41.9253, lon=-72.4571, discretionary_parallel_group=False,
            ),
        ]
    )
    atlas = build_atlas(ends, as_of=date(2026, 7, 1))
    row = atlas.iloc[0]
    assert abs(row["degrees_off"]) > 100
    assert not row["plausible_magnetic_explanation"]
