from atlas.faa_record import reconcile_event


def test_reconciled_when_repaint_matches_faa_record():
    # true alignment 010, variation 05W -> magnetic azimuth 015 -> designator 2 (round-half-up).
    result = reconcile_event(
        airport_ident="KTEST", to_ident="02", repaint_year=2023,
        true_alignment_deg=10.0, faa_magnetic_variation_deg=-5.0,
        faa_magnetic_variation_epoch=2020,
    )
    assert result is not None
    assert result.faa_designator == 2
    assert result.reconciled
    assert result.epoch_predates_repaint is True


def test_still_off_when_repaint_does_not_match_faa_record():
    # magnetic azimuth 015 implies 2; a repaint to 04 is 2 units away and
    # not near a boundary, so the FAA's own stored variation does not justify it.
    result = reconcile_event(
        airport_ident="KTEST", to_ident="04", repaint_year=2023,
        true_alignment_deg=10.0, faa_magnetic_variation_deg=-5.0,
        faa_magnetic_variation_epoch=1985,
    )
    assert result.classification == "unexplained"
    assert not result.reconciled


def test_boundary_ambiguity_counts_as_reconciled():
    # true 010 with variation 15W -> azimuth 025, an exact .5 boundary, so
    # both 02 and 03 are permitted by AC 2.3.5.3 and neither is "still off".
    for ident in ("02", "03"):
        result = reconcile_event(
            airport_ident="KTEST", to_ident=ident, repaint_year=2023,
            true_alignment_deg=10.0, faa_magnetic_variation_deg=-15.0,
            faa_magnetic_variation_epoch=2015,
        )
        assert result.reconciled, ident


def test_epoch_predates_repaint_false_when_epoch_is_newer():
    result = reconcile_event(
        airport_ident="KTEST", to_ident="02", repaint_year=2015,
        true_alignment_deg=10.0, faa_magnetic_variation_deg=-5.0,
        faa_magnetic_variation_epoch=2020,
    )
    assert result.epoch_predates_repaint is False


def test_missing_epoch_is_none_not_guessed():
    result = reconcile_event(
        airport_ident="KTEST", to_ident="02", repaint_year=2023,
        true_alignment_deg=10.0, faa_magnetic_variation_deg=-5.0,
        faa_magnetic_variation_epoch=None,
    )
    assert result.epoch_predates_repaint is None


def test_non_numeric_ident_returns_none():
    assert reconcile_event(
        airport_ident="KTEST", to_ident="H1", repaint_year=2023,
        true_alignment_deg=10.0, faa_magnetic_variation_deg=-5.0,
        faa_magnetic_variation_epoch=2020,
    ) is None
