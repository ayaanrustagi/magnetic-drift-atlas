"""Backtest: find runways that were actually renumbered in the historical
snapshot record, then ask the WMM model when *it* would have flipped the
designator, and measure the lag between the two.

This is the empirical check on atlas_builder's cross-sectional claims: it
does not assume when a currently-mismatched runway became wrong, it only
reports lag for renumbering events that actually happened in the data.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from atlas.data_sources import load_runway_ends, load_us_airports
from atlas.declination import EARLIEST_SUPPORTED_DATE, declination_deg
from atlas.designator import (
    azimuth_to_designator,
    designator_delta,
    parse_painted_designator,
    true_to_magnetic_azimuth,
)

_HEADING_TOLERANCE_DEG = 0.5  # true heading must be unchanged for this to be a pure relabel

#: A runway's two ends are always ~180 deg apart, i.e. 18 designator units.
#: When a source record swaps which physical end is stored as LE vs HE, both
#: ends appear to jump by close to 18 units at once (e.g. "18/36" recorded as
#: "1/19" flips LE 18->1 and HE 36->19, a delta of -17 on each). That is a
#: bookkeeping artifact, not a repaint, and must never enter the lag stats.
_END_SWAP_MIN_ABS_DELTA = 15
_SEARCH_HORIZON = timedelta(days=365 * 15)
_BISECTION_TOLERANCE = timedelta(days=1)


@dataclass(frozen=True)
class RenumberingEvent:
    runway_id: int
    end: str
    airport_ident: str
    from_ident: str
    to_ident: str
    bracket_start: date
    bracket_end: date
    lat: float
    lon: float
    true_heading_deg: float


@dataclass(frozen=True)
class LagResult:
    event: RenumberingEvent
    repaint_estimate: date
    model_crossing_date: date | None
    lag_days: int | None
    note: str


def load_snapshot_series(snapshot_dir: Path, airports_csv: Path) -> dict[date, pd.DataFrame]:
    """Load every quarterly runways.csv snapshot in snapshot_dir, keyed by
    the snapshot's representative date (first of its quarter)."""
    us_airports = load_us_airports(airports_csv)
    series: dict[date, pd.DataFrame] = {}
    for child in sorted(snapshot_dir.iterdir()):
        runways_csv = child / "runways.csv"
        if not runways_csv.exists():
            continue
        year, month = (int(part) for part in child.name.split("-"))
        snapshot_date = date(year, month, 1)
        series[snapshot_date] = load_runway_ends(runways_csv, us_airports)
    return series


def find_renumbering_events(series: dict[date, pd.DataFrame]) -> list[RenumberingEvent]:
    """Walk the snapshot series and detect pure magnetic relabels: the
    painted designator changed while the true heading did not."""
    dates = sorted(series.keys())

    history: dict[tuple[int, str], list[tuple[date, str, float, str, float, float]]] = {}
    for snapshot_date in dates:
        frame = series[snapshot_date]
        for row in frame.itertuples(index=False):
            key = (row.runway_id, row.end)
            history.setdefault(key, []).append(
                (snapshot_date, str(row.painted_ident), float(row.true_heading_deg), str(row.airport_ident), float(row.lat), float(row.lon))
            )

    events: list[RenumberingEvent] = []
    for (runway_id, end), observations in history.items():
        observations.sort(key=lambda obs: obs[0])
        for previous, current in zip(observations, observations[1:]):
            prev_date, prev_ident, prev_heading, airport_ident, lat, lon = previous
            curr_date, curr_ident, curr_heading, _, _, _ = current
            if prev_ident == curr_ident:
                continue
            if abs(curr_heading - prev_heading) > _HEADING_TOLERANCE_DEG:
                continue  # physical reconstruction, not a magnetic relabel
            prev_parsed = parse_painted_designator(prev_ident)
            curr_parsed = parse_painted_designator(curr_ident)
            if prev_parsed is None or curr_parsed is None:
                continue
            if prev_parsed.number == curr_parsed.number:
                continue  # only the L/R/C suffix changed (e.g. "13L" -> "13LC")
            if abs(designator_delta(prev_parsed.number, curr_parsed.number)) >= _END_SWAP_MIN_ABS_DELTA:
                continue  # LE/HE end swap in the source record, not a repaint
            events.append(
                RenumberingEvent(
                    runway_id=runway_id,
                    end=end,
                    airport_ident=airport_ident,
                    from_ident=prev_ident,
                    to_ident=curr_ident,
                    bracket_start=prev_date,
                    bracket_end=curr_date,
                    lat=lat,
                    lon=lon,
                    true_heading_deg=curr_heading,
                )
            )
    return events


def _computed_designator_on(lat: float, lon: float, true_heading: float, when: date) -> int:
    declination = declination_deg(lat, lon, when)
    magnetic_azimuth = true_to_magnetic_azimuth(true_heading, declination)
    return azimuth_to_designator(magnetic_azimuth)


def _find_crossing_date(event: RenumberingEvent, from_number: int, to_number: int) -> date | None:
    """Bisect backward from bracket_start to find the date the WMM-computed
    designator flipped from from_number to to_number. Returns None if the
    model disagrees with the observed transition anywhere in the search
    horizon (e.g. the FAA change wasn't actually about magnetic drift)."""
    hi = event.bracket_start
    lo = max(hi - _SEARCH_HORIZON, EARLIEST_SUPPORTED_DATE)
    if lo >= hi:
        return None  # no coefficient coverage before the repaint at all

    computed_at_hi = _computed_designator_on(event.lat, event.lon, event.true_heading_deg, hi)
    if computed_at_hi != to_number:
        return None  # model hadn't caught up to the new designator even at repaint time

    computed_at_lo = _computed_designator_on(event.lat, event.lon, event.true_heading_deg, lo)
    if computed_at_lo != from_number:
        return None  # crossing predates available WMM coefficient coverage, or model never agreed with the old value

    while hi - lo > _BISECTION_TOLERANCE:
        mid = lo + (hi - lo) / 2
        mid = date(mid.year, mid.month, mid.day)
        if mid == lo:
            break
        if _computed_designator_on(event.lat, event.lon, event.true_heading_deg, mid) == to_number:
            hi = mid
        else:
            lo = mid
    return hi


def compute_lag(event: RenumberingEvent) -> LagResult:
    from_number = parse_painted_designator(event.from_ident).number
    to_number = parse_painted_designator(event.to_ident).number

    bracket_width = event.bracket_end - event.bracket_start
    repaint_estimate = event.bracket_start + bracket_width / 2

    crossing = _find_crossing_date(event, from_number, to_number)
    if crossing is None:
        return LagResult(
            event=event,
            repaint_estimate=repaint_estimate,
            model_crossing_date=None,
            lag_days=None,
            note="model does not confirm this as a pure magnetic-drift relabel within the search horizon",
        )

    lag_days = (repaint_estimate - crossing).days
    return LagResult(
        event=event,
        repaint_estimate=repaint_estimate,
        model_crossing_date=crossing,
        lag_days=lag_days,
        note="ok",
    )


def run_backtest(snapshot_dir: Path, airports_csv: Path) -> pd.DataFrame:
    series = load_snapshot_series(snapshot_dir, airports_csv)
    events = find_renumbering_events(series)
    results = [compute_lag(event) for event in events]

    rows = []
    for result in results:
        event = result.event
        rows.append(
            {
                "airport_ident": event.airport_ident,
                "runway_id": event.runway_id,
                "end": event.end,
                "from_ident": event.from_ident,
                "to_ident": event.to_ident,
                "bracket_start": event.bracket_start.isoformat(),
                "bracket_end": event.bracket_end.isoformat(),
                "repaint_estimate": result.repaint_estimate.isoformat(),
                "model_crossing_date": result.model_crossing_date.isoformat() if result.model_crossing_date else None,
                "lag_days": result.lag_days,
                "note": result.note,
            }
        )
    return pd.DataFrame(rows)
