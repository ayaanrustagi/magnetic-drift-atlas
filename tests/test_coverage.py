import pandas as pd

from atlas.coverage import (
    PROVENANCE_NASR,
    PROVENANCE_OURAIRPORTS,
    merge_coverage,
    normalize_ident,
    normalize_runway_ident,
)


def test_normalize_ident_strips_us_icao_prefix():
    assert normalize_ident("KATL") == "ATL"
    assert normalize_ident("ATL") == "ATL"


def test_normalize_ident_leaves_non_four_char_idents_alone():
    # Many small US fields have alphanumeric idents that must not be mangled
    assert normalize_ident("7B9") == "7B9"
    assert normalize_ident("00AA") == "00AA"


def test_normalize_runway_ident_strips_leading_zeros():
    assert normalize_runway_ident("08L") == "8L"
    assert normalize_runway_ident("8L") == "8L"
    assert normalize_runway_ident("04") == "4"


def test_normalize_runway_ident_preserves_non_numeric():
    assert normalize_runway_ident("H1") == "H1"


def _nasr_frame():
    return pd.DataFrame(
        [dict(airport_ident="ATL", painted_ident="08L", true_alignment_deg=90.0, lat=33.6, lon=-84.4)]
    )


def _ourairports_frame():
    return pd.DataFrame(
        [
            # duplicate of the NASR row, in ICAO/zero-padded form -> must NOT be added
            dict(airport_ident="KATL", painted_ident="8L", true_heading_deg=90.0, lat=33.6, lon=-84.4),
            # genuinely absent from NASR -> must be added and labelled
            dict(airport_ident="KXYZ", painted_ident="18", true_heading_deg=182.0, lat=40.0, lon=-90.0),
        ]
    )


def test_merge_keeps_nasr_and_labels_provenance():
    combined = merge_coverage(_nasr_frame(), _ourairports_frame())
    nasr_rows = combined[combined["alignment_provenance"] == PROVENANCE_NASR]
    assert len(nasr_rows) == 1
    assert nasr_rows.iloc[0]["airport_ident"] == "ATL"


def test_merge_does_not_duplicate_a_row_nasr_already_has():
    combined = merge_coverage(_nasr_frame(), _ourairports_frame())
    atl = combined[combined["airport_key"] == "ATL"]
    assert len(atl) == 1, "KATL/8L must dedupe against NASR ATL/08L"


def test_merge_backfills_only_missing_runways():
    combined = merge_coverage(_nasr_frame(), _ourairports_frame())
    backfilled = combined[combined["alignment_provenance"] == PROVENANCE_OURAIRPORTS]
    assert len(backfilled) == 1
    assert backfilled.iloc[0]["airport_key"] == "XYZ"
    assert backfilled.iloc[0]["true_alignment_deg"] == 182.0
