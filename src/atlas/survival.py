"""Kaplan-Meier survival analysis of runway repainting.

The natural question -- "how long does a runway stay mis-designated before
it gets repainted?" -- cannot be answered by averaging the observed
renumberings alone. Doing so conditions on the repaint having already
happened and throws away every runway that is still sitting wrong, which
are exactly the slowest cases. That is textbook right-censoring, and it
biases a naive mean sharply downward.

Here:
  * an EVENT is a runway end observed being renumbered during the snapshot
    window; its duration is the time from WMM divergence to the repaint.
  * a CENSORED observation is a runway end that is currently mis-designated
    and has not been repainted; all we know is that its true duration is at
    least the time elapsed since divergence.

Both populations are drawn from the same OurAirports historical panel so
that the risk set is internally consistent.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    duration_days: int
    observed: bool  # True = repaint seen (event), False = right-censored


@dataclass(frozen=True)
class SurvivalPoint:
    time_days: int
    at_risk: int
    events: int
    survival: float


def kaplan_meier(observations: list[Observation]) -> list[SurvivalPoint]:
    """Kaplan-Meier estimate of S(t) = P(still not repainted at time t).

    Standard product-limit estimator: at each distinct event time, multiply
    the running survival by (1 - d/n), where d is the number of events at
    that time and n the number still at risk. Censored observations stay in
    the risk set until their censoring time, then drop out without
    triggering a step.
    """
    if not observations:
        return []

    ordered = sorted(observations, key=lambda item: item.duration_days)
    total = len(ordered)
    event_times = sorted({item.duration_days for item in ordered if item.observed})

    points: list[SurvivalPoint] = []
    survival = 1.0
    for time_days in event_times:
        at_risk = sum(1 for item in ordered if item.duration_days >= time_days)
        events = sum(1 for item in ordered if item.observed and item.duration_days == time_days)
        if at_risk == 0:
            continue
        survival *= 1.0 - events / at_risk
        points.append(SurvivalPoint(time_days=time_days, at_risk=at_risk, events=events, survival=survival))

    assert total >= len(points)
    return points


def median_survival_days(points: list[SurvivalPoint]) -> int | None:
    """Smallest duration at which estimated survival drops to 0.5 or below.

    Returns None when the curve never reaches 0.5 -- which is the honest
    answer for heavily censored data, not a number to be invented.
    """
    for point in points:
        if point.survival <= 0.5:
            return point.time_days
    return None


def survival_at(points: list[SurvivalPoint], time_days: int) -> float:
    """Estimated survival probability at an arbitrary time."""
    survival = 1.0
    for point in points:
        if point.time_days <= time_days:
            survival = point.survival
        else:
            break
    return survival


def naive_mean_days(observations: list[Observation]) -> float | None:
    """Mean duration over observed events only -- the biased number that
    ignoring censoring would produce. Reported for comparison, not use."""
    events = [item.duration_days for item in observations if item.observed]
    return sum(events) / len(events) if events else None
