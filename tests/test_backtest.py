from datetime import date

import pandas as pd

from atlas.backtest import RenumberingEvent, compute_lag, find_renumbering_events


def _frame(rows):
    return pd.DataFrame(rows)


def test_find_renumbering_events_detects_pure_relabel():
    series = {
        date(2022, 1, 1): _frame(
            [
                dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="18", true_heading_deg=182.0, lat=1.0, lon=2.0),
            ]
        ),
        date(2022, 4, 1): _frame(
            [
                dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="19", true_heading_deg=182.0, lat=1.0, lon=2.0),
            ]
        ),
    }
    events = find_renumbering_events(series)
    assert len(events) == 1
    event = events[0]
    assert event.from_ident == "18"
    assert event.to_ident == "19"
    assert event.bracket_start == date(2022, 1, 1)
    assert event.bracket_end == date(2022, 4, 1)


def test_find_renumbering_events_ignores_physical_reconstruction():
    # Heading changed too (>0.5 deg) -> this is a rebuild, not a magnetic relabel.
    series = {
        date(2022, 1, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="18", true_heading_deg=182.0, lat=1.0, lon=2.0)]
        ),
        date(2022, 4, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="19", true_heading_deg=188.0, lat=1.0, lon=2.0)]
        ),
    }
    assert find_renumbering_events(series) == []


def test_find_renumbering_events_ignores_le_he_end_swap():
    # Real PATK pattern: runway "18/36" later recorded as "1/19" because the
    # source swapped which physical end is stored first. The LE ident jumps
    # 18 -> 1 (delta -17), which is a bookkeeping artifact, not a repaint.
    # The heading is left unchanged here so that ONLY the delta guard can
    # reject it -- proving the guard works on its own.
    series = {
        date(2022, 1, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="PATK", painted_ident="18", true_heading_deg=182.0, lat=62.3, lon=-150.1)]
        ),
        date(2022, 4, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="PATK", painted_ident="01", true_heading_deg=182.0, lat=62.3, lon=-150.1)]
        ),
    }
    assert find_renumbering_events(series) == []


def test_find_renumbering_events_still_accepts_a_normal_one_step_relabel():
    # Guard must not swallow ordinary drift relabels (delta of 1).
    series = {
        date(2022, 1, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="36", true_heading_deg=2.0, lat=40.0, lon=-90.0)]
        ),
        date(2022, 4, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="01", true_heading_deg=2.0, lat=40.0, lon=-90.0)]
        ),
    }
    # 36 -> 1 wraps forward by exactly one designator unit, not an end swap.
    assert len(find_renumbering_events(series)) == 1


def test_find_renumbering_events_ignores_side_only_change():
    series = {
        date(2022, 1, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="18L", true_heading_deg=182.0, lat=1.0, lon=2.0)]
        ),
        date(2022, 4, 1): _frame(
            [dict(runway_id=1, end="LE", airport_ident="KXXX", painted_ident="18R", true_heading_deg=182.0, lat=1.0, lon=2.0)]
        ),
    }
    assert find_renumbering_events(series) == []


def test_compute_lag_finds_crossing_for_a_confirmed_magnetic_relabel():
    # Fairbanks-area coordinates (fast secular drift). True heading 205 deg
    # is engineered so the WMM-computed designator flips 18 -> 19 around
    # late 2012 (verified directly against pygeomag). We pretend the repaint
    # was recorded in our snapshots as happening in 2014 -- well after the
    # model would already say 19 -- to produce an unambiguous positive lag.
    event = RenumberingEvent(
        runway_id=999,
        end="LE",
        airport_ident="TEST",
        from_ident="18",
        to_ident="19",
        bracket_start=date(2014, 1, 1),
        bracket_end=date(2014, 4, 1),
        lat=64.8151,
        lon=-147.8560,
        true_heading_deg=205.0,
    )
    result = compute_lag(event)
    assert result.note == "ok"
    assert result.model_crossing_date is not None
    assert date(2012, 6, 1) <= result.model_crossing_date <= date(2013, 1, 1)
    assert result.lag_days is not None
    assert 300 < result.lag_days < 700


def test_compute_lag_reports_no_confirmation_when_outside_coefficient_coverage():
    # Real KTPA 18R->19R relabel (true heading 182 deg) actually happened in
    # 2011, but the WMM already said 19 as far back as our earliest bundled
    # coefficient set (2010) -- the true crossing predates what we can
    # verify. This should fail closed (None), not raise or guess.
    event = RenumberingEvent(
        runway_id=1,
        end="LE",
        airport_ident="KTPA",
        from_ident="18R",
        to_ident="19R",
        bracket_start=date(2011, 3, 1),
        bracket_end=date(2011, 6, 1),
        lat=27.9755,
        lon=-82.5332,
        true_heading_deg=182.0,
    )
    result = compute_lag(event)
    assert result.model_crossing_date is None
    assert result.lag_days is None
    assert result.note != "ok"
