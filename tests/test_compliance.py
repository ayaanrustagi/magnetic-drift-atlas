from atlas.compliance import (
    classify,
    compliant_designators,
    distance_to_rounding_boundary,
    is_boundary_ambiguous,
    is_discretionary_parallel,
)


def test_distance_to_rounding_boundary():
    assert distance_to_rounding_boundary(185.0) == 0.0
    assert distance_to_rounding_boundary(183.0) == 2.0
    assert distance_to_rounding_boundary(180.0) == 5.0


def test_ac_example_183_degrees_gives_18():
    # AC 150/5340-1M 2.3.5.3: "where the magnetic azimuth along the runway
    # centerline is 183 degrees, the runway designator marking would be 18"
    assert compliant_designators(183.0) == {18}


def test_ac_example_87_degrees_gives_9():
    # AC 2.3.5.3: "for a magnetic azimuth of 87 degrees, the runway
    # designation marking would be 9"
    assert compliant_designators(87.0) == {9}


def test_ac_example_185_degrees_permits_either_18_or_19():
    # AC 2.3.5.3: "For a magnetic azimuth ending in the number '5' such as
    # 185 degrees, the runway designator marking may be either 18 or 19."
    assert compliant_designators(185.0) == {18, 19}


def test_boundary_ambiguity_respects_whole_degree_quantization():
    # NASR stores alignment/variation to the nearest degree, so 184.2 could
    # really be 185. Treated as ambiguous, not wrong.
    assert is_boundary_ambiguous(184.2)
    assert not is_boundary_ambiguous(182.0)


def test_boundary_ambiguity_wraps_across_360():
    # 355 deg is a .5 boundary between designators 35 and 36
    assert compliant_designators(355.0) == {35, 36}


def test_boundary_ambiguity_wraps_to_36_not_zero():
    # 5 deg is the boundary between 36 (i.e. 0) and 1; must never yield 0
    permitted = compliant_designators(5.0)
    assert 0 not in permitted
    assert permitted == {36, 1}


def test_is_discretionary_parallel_threshold():
    assert not is_discretionary_parallel(3)
    assert is_discretionary_parallel(4)


def test_classify_compliant():
    assert classify(painted_number=18, magnetic_azimuth_deg=183.0, parallel_runway_count=0) == "compliant"


def test_classify_boundary_ambiguous():
    # At 185 deg the round-half-up primary is 19, so a runway painted 19 is
    # plainly compliant; the AC's alternative reading, 18, is the one that
    # must be accepted as boundary-ambiguous rather than flagged wrong.
    assert classify(painted_number=19, magnetic_azimuth_deg=185.0, parallel_runway_count=0) == "compliant"
    assert classify(painted_number=18, magnetic_azimuth_deg=185.0, parallel_runway_count=0) == "boundary_ambiguous"


def test_classify_discretionary_parallel_matches_real_atlanta():
    # KATL: NASR true alignment 090 for all five parallel runways, magnetic
    # variation of record 05W (epoch 2015) -> magnetic azimuth 095, which is
    # itself a .5 boundary. Painted designators span 8L/8R/9L/9R/10. The 8s
    # are outside the boundary pair but permitted under AC 2.3.5.4/2.3.5.6.
    assert classify(painted_number=8, magnetic_azimuth_deg=95.0, parallel_runway_count=4) == "discretionary_parallel"
    # ...while the 9s and 10 are covered by plain boundary ambiguity.
    assert classify(painted_number=9, magnetic_azimuth_deg=95.0, parallel_runway_count=4) == "boundary_ambiguous"
    assert classify(painted_number=10, magnetic_azimuth_deg=95.0, parallel_runway_count=4) == "compliant"


def test_classify_unexplained():
    # 3 degrees off with no parallel-runway latitude and not near a boundary
    assert classify(painted_number=17, magnetic_azimuth_deg=183.0, parallel_runway_count=0) == "unexplained"
