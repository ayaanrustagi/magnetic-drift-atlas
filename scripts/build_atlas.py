"""SECONDARY: cross-section over crowd-sourced OurAirports data, comparing
painted designators against present-day WMM declination.

This is kept for coverage comparison only. It deliberately ignores the
FAA's stored magnetic variation of record, so its mismatch rate is inflated
and is NOT the project's headline number -- see scripts/build_nasr_atlas.py
for the authoritative analysis and README.md for why the difference matters.

Usage: python scripts/build_atlas.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from atlas.atlas_builder import PLAUSIBLE_DEGREES_OFF_LIMIT, build_atlas  # noqa: E402
from atlas.data_sources import load_runway_ends, load_us_airports  # noqa: E402

SNAPSHOT_DIR = REPO_ROOT / "data" / "raw" / "snapshots"
OUTPUT_DIR = REPO_ROOT / "output"


def latest_snapshot_dir() -> Path:
    quarters = sorted(p for p in SNAPSHOT_DIR.iterdir() if p.is_dir())
    return quarters[-1]


def main() -> None:
    latest = latest_snapshot_dir()
    print(f"Using snapshot: {latest.name}")

    us_airports = load_us_airports(SNAPSHOT_DIR / "airports_latest.csv")
    runway_ends = load_runway_ends(latest / "runways.csv", us_airports)
    print(f"Loaded {len(runway_ends)} US runway ends ({runway_ends['airport_ident'].nunique()} airports)")

    atlas = build_atlas(runway_ends, as_of=date.today())

    OUTPUT_DIR.mkdir(exist_ok=True)
    out_path = OUTPUT_DIR / "atlas.csv"
    atlas.to_csv(out_path, index=False)

    implausible = ~atlas["plausible_magnetic_explanation"]
    discretionary = atlas["discretionary_parallel_group"]
    is_closed = atlas["airport_type"] == "closed"
    clean = atlas[~implausible & ~discretionary & ~is_closed]
    mismatches = clean[clean["mismatch"]]

    print(f"\nAnalyzed {len(atlas)} runway ends with numeric painted designators.")
    print("Excluded from headline stats (kept in atlas.csv, flagged, not deleted):")
    print(f"  implausible degrees_off (>{PLAUSIBLE_DEGREES_OFF_LIMIT:.0f} deg -- no real declination is this large; "
          f"almost always a swapped LE/HE record): {implausible.sum()} ({100 * implausible.mean():.1f}%)")
    print(f"  discretionary parallel group (4+ parallel runways; AC 150/5340-1M 2.3.5.4 lets these "
          f"spread across adjacent tens): {discretionary.sum()} ({100 * discretionary.mean():.1f}%)")
    print(f"  airport marked closed (nobody will ever repaint it): {is_closed.sum()} ({100 * is_closed.mean():.1f}%)")
    print(f"\nOf the remaining {len(clean)} clean runway ends, mismatched (painted != WMM-computed today): "
          f"{len(mismatches)} ({100 * len(mismatches) / len(clean):.1f}%)")
    print(f"\nWrote {out_path}")

    print("\nMismatch rate by airport type (clean rows only):")
    by_type = clean.groupby("airport_type")["mismatch"].agg(["sum", "count"])
    by_type["pct"] = 100 * by_type["sum"] / by_type["count"]
    print(by_type.sort_values("count", ascending=False).to_string())

    if len(mismatches):
        print("\nLargest plausible mismatches (by |degrees_off|):")
        top = mismatches.reindex(mismatches["degrees_off"].abs().sort_values(ascending=False).index).head(15)
        cols = ["airport_ident", "airport_name", "airport_type", "state", "end", "painted_ident", "computed_number", "degrees_off"]
        print(top[cols].to_string(index=False))


if __name__ == "__main__":
    main()
