"""Survival analysis of runway repainting, plus reconciliation of observed
repaints against the FAA's own stored magnetic variation.

Usage: python scripts/build_survival.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

import pandas as pd  # noqa: E402

from atlas.crossing import find_divergence_date  # noqa: E402
from atlas.data_sources import load_runway_ends, load_us_airports  # noqa: E402
from atlas.designator import parse_painted_designator  # noqa: E402
from atlas.faa_record import reconcile_event  # noqa: E402
from atlas.nasr import load_nasr  # noqa: E402
from atlas.survival import (  # noqa: E402
    Observation,
    kaplan_meier,
    median_survival_days,
    naive_mean_days,
    survival_at,
)

SNAPSHOT_DIR = REPO_ROOT / "data" / "raw" / "snapshots"
NASR_DIR = REPO_ROOT / "data" / "raw" / "nasr"
OUTPUT_DIR = REPO_ROOT / "output"
DAYS_PER_YEAR = 365.25


def build_observations(as_of: date) -> tuple[list[Observation], pd.DataFrame]:
    """Assemble events (observed repaints) and censored (still mis-designated)."""
    events_csv = OUTPUT_DIR / "renumbering_events.csv"
    if not events_csv.exists():
        raise SystemExit("run scripts/build_backtest.py first")
    events = pd.read_csv(events_csv)
    confirmed = events[events["note"] == "ok"]

    observations = [
        Observation(duration_days=int(row.lag_days), observed=True)
        for row in confirmed.itertuples(index=False)
        if pd.notna(row.lag_days) and row.lag_days > 0
    ]
    renumbered_keys = {(row.airport_ident, row.end) for row in confirmed.itertuples(index=False)}

    quarters = sorted(p for p in SNAPSHOT_DIR.iterdir() if p.is_dir())
    us_airports = load_us_airports(SNAPSHOT_DIR / "airports_latest.csv")
    latest = load_runway_ends(quarters[-1] / "runways.csv", us_airports)

    censored_rows = []
    for record in latest.itertuples(index=False):
        if (record.airport_ident, record.end) in renumbered_keys:
            continue
        painted = parse_painted_designator(str(record.painted_ident))
        if painted is None:
            continue
        divergence = find_divergence_date(
            record.lat, record.lon, record.true_heading_deg, painted.number, as_of
        )
        if divergence is None:
            continue  # either still correct, or diverged before WMM coverage
        duration = (as_of - divergence).days
        if duration <= 0:
            continue
        observations.append(Observation(duration_days=duration, observed=False))
        censored_rows.append(
            {
                "airport_ident": record.airport_ident,
                "end": record.end,
                "painted_ident": record.painted_ident,
                "divergence_date": divergence.isoformat(),
                "days_mis_designated": duration,
            }
        )

    return observations, pd.DataFrame(censored_rows)


def reconcile_against_nasr() -> pd.DataFrame:
    apt_txt = NASR_DIR / "APT.txt"
    events_csv = OUTPUT_DIR / "renumbering_events.csv"
    if not apt_txt.exists() or not events_csv.exists():
        return pd.DataFrame()

    _airports, nasr_ends = load_nasr(apt_txt)
    confirmed = pd.read_csv(events_csv)
    confirmed = confirmed[confirmed["note"] == "ok"]

    lookup = {}
    for record in nasr_ends.itertuples(index=False):
        if record.faa_magnetic_variation_deg is None or pd.isna(record.faa_magnetic_variation_deg):
            continue
        lookup[(record.airport_ident, str(record.painted_ident).strip())] = record

    rows = []
    for event in confirmed.itertuples(index=False):
        ident = str(event.airport_ident).lstrip("K") if str(event.airport_ident).startswith("K") else str(event.airport_ident)
        key = (ident, str(event.to_ident).strip().lstrip("0") or str(event.to_ident).strip())
        match = lookup.get((ident, str(event.to_ident).strip())) or lookup.get(key)
        if match is None:
            continue
        result = reconcile_event(
            airport_ident=event.airport_ident,
            to_ident=str(event.to_ident),
            repaint_year=int(str(event.repaint_estimate)[:4]),
            true_alignment_deg=match.true_alignment_deg,
            faa_magnetic_variation_deg=match.faa_magnetic_variation_deg,
            faa_magnetic_variation_epoch=match.faa_magnetic_variation_epoch,
            parallel_runway_count=match.parallel_runway_count,
        )
        if result is not None:
            rows.append(vars(result))
    return pd.DataFrame(rows)


def main() -> None:
    as_of = date.today()
    OUTPUT_DIR.mkdir(exist_ok=True)

    observations, censored = build_observations(as_of)
    events = [o for o in observations if o.observed]
    print(f"Observations: {len(observations)} total -- {len(events)} repaints observed, "
          f"{len(observations) - len(events)} right-censored (still mis-designated)")

    points = kaplan_meier(observations)
    naive = naive_mean_days(observations)
    median = median_survival_days(points)

    print("\n=== Kaplan-Meier: how long a runway stays mis-designated ===")
    if naive is not None:
        print(f"  naive mean over observed repaints only : {naive:.0f} days ({naive / DAYS_PER_YEAR:.1f} yr)  <- BIASED")
    if median is None:
        print("  KM median time-to-repaint              : NOT REACHED")
        print("    the survival curve never falls to 0.5, i.e. most mis-designated runways")
        print("    outlast the observation window. Reporting the naive mean as 'the' answer")
        print("    would understate this by a wide margin.")
    else:
        print(f"  KM median time-to-repaint              : {median} days ({median / DAYS_PER_YEAR:.1f} yr)")
    # Never report past maximum follow-up: beyond it the estimator merely
    # repeats its last step, which would read as data where there is none.
    max_follow_up_days = max(o.duration_days for o in observations)
    max_follow_up_years = max_follow_up_days / DAYS_PER_YEAR
    for years in (5, 10, 15, 20):
        if years > max_follow_up_years:
            print(f"  P(still not repainted at {years:2d} yr)       : n/a (beyond {max_follow_up_years:.1f} yr follow-up)")
            continue
        print(f"  P(still not repainted at {years:2d} yr)       : {survival_at(points, int(years * DAYS_PER_YEAR)):.3f}")
    print(f"\n  Maximum follow-up is {max_follow_up_years:.1f} yr, bounded by the earliest available")
    print("  WMM coefficient set (2010), not by the runways themselves.")

    pd.DataFrame([vars(p) for p in points]).to_csv(OUTPUT_DIR / "survival_curve.csv", index=False)
    censored.to_csv(OUTPUT_DIR / "censored_runways.csv", index=False)

    reconciliation = reconcile_against_nasr()
    if len(reconciliation):
        reconciled = int(reconciliation["reconciled"].sum())
        total = len(reconciliation)
        print(f"\n=== Observed repaints vs FAA's OWN stored variation (n={total}) ===")
        print(f"  reconciled (repaint agrees with FAA record) : {reconciled} ({100 * reconciled / total:.1f}%)")
        print(f"  still off (stored variation itself stale)   : {total - reconciled} ({100 * (total - reconciled) / total:.1f}%)")
        predates = reconciliation["epoch_predates_repaint"].dropna()
        if len(predates):
            share = 100 * predates.astype(bool).mean()
            print(f"  variation epoch predates the repaint        : {share:.1f}%")
        reconciliation.to_csv(OUTPUT_DIR / "repaint_reconciliation.csv", index=False)

    print(f"\nWrote survival_curve.csv, censored_runways.csv to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
