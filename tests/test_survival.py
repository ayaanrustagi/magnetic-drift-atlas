import pytest

from atlas.survival import (
    Observation,
    kaplan_meier,
    median_survival_days,
    naive_mean_days,
    survival_at,
)


def test_kaplan_meier_empty():
    assert kaplan_meier([]) == []


def test_kaplan_meier_all_events_no_censoring():
    # 4 subjects, events at 1,2,3,4 -> S drops 0.75, 0.5, 0.25, 0
    observations = [Observation(duration_days=d, observed=True) for d in (1, 2, 3, 4)]
    points = kaplan_meier(observations)
    assert [round(p.survival, 4) for p in points] == [0.75, 0.5, 0.25, 0.0]


def test_kaplan_meier_tied_events_step_once():
    observations = [
        Observation(duration_days=5, observed=True),
        Observation(duration_days=5, observed=True),
        Observation(duration_days=9, observed=True),
        Observation(duration_days=9, observed=True),
    ]
    points = kaplan_meier(observations)
    assert len(points) == 2
    assert points[0].events == 2
    assert points[0].at_risk == 4
    assert points[0].survival == pytest.approx(0.5)


def test_censored_observation_stays_in_risk_set_then_drops_without_a_step():
    # Censored at 2 must count in the risk set at t=1 but must not create a
    # step of its own; the only steps come from the events at 1 and 3.
    observations = [
        Observation(duration_days=1, observed=True),
        Observation(duration_days=2, observed=False),
        Observation(duration_days=3, observed=True),
    ]
    points = kaplan_meier(observations)
    assert [p.time_days for p in points] == [1, 3]
    assert points[0].at_risk == 3
    assert points[0].survival == pytest.approx(2 / 3)
    # at t=3 only the single remaining subject is still at risk
    assert points[1].at_risk == 1
    assert points[1].survival == pytest.approx(0.0)


def test_censoring_makes_survival_higher_than_ignoring_it():
    # Same events, but with many long-running censored subjects the curve
    # must stay higher -- this is the bias correction the whole module exists for.
    events_only = [Observation(duration_days=d, observed=True) for d in (100, 200)]
    with_censored = events_only + [Observation(duration_days=5000, observed=False) for _ in range(20)]
    assert survival_at(kaplan_meier(with_censored), 200) > survival_at(kaplan_meier(events_only), 200)


def test_median_survival_returns_none_when_curve_never_reaches_half():
    # One event among many long censored subjects -> S stays well above 0.5
    observations = [Observation(duration_days=10, observed=True)]
    observations += [Observation(duration_days=9000, observed=False) for _ in range(50)]
    assert median_survival_days(kaplan_meier(observations)) is None


def test_median_survival_found_when_curve_crosses_half():
    observations = [Observation(duration_days=d, observed=True) for d in (1, 2, 3, 4)]
    assert median_survival_days(kaplan_meier(observations)) == 2


def test_survival_at_before_first_event_is_one():
    observations = [Observation(duration_days=10, observed=True)]
    assert survival_at(kaplan_meier(observations), 5) == 1.0


def test_naive_mean_ignores_censored_and_is_biased_low():
    observations = [
        Observation(duration_days=100, observed=True),
        Observation(duration_days=8000, observed=False),
    ]
    # The censored runway has already outlasted the event by 80x, yet the
    # naive mean reports only the event.
    assert naive_mean_days(observations) == 100.0


def test_naive_mean_none_without_events():
    assert naive_mean_days([Observation(duration_days=5, observed=False)]) is None
