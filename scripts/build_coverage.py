"""Report how much of the US runway population each source covers, and
write a combined extended-coverage table with per-row provenance.

The headline analysis stays NASR-only; this quantifies what that costs.

Usage: python scripts/build_coverage.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from atlas.coverage import PROVENANCE_NASR, PROVENANCE_OURAIRPORTS, merge_coverage  # noqa: E402
from atlas.data_sources import load_runway_ends, load_us_airports  # noqa: E402
from atlas.nasr import load_nasr  # noqa: E402

SNAPSHOT_DIR = REPO_ROOT / "data" / "raw" / "snapshots"
NASR_DIR = REPO_ROOT / "data" / "raw" / "nasr"
OUTPUT_DIR = REPO_ROOT / "output"


def main() -> None:
    apt_txt = NASR_DIR / "APT.txt"
    if not apt_txt.exists():
        raise SystemExit("run scripts/fetch_nasr.py first")

    _airports, nasr_ends = load_nasr(apt_txt)

    quarters = sorted(p for p in SNAPSHOT_DIR.iterdir() if p.is_dir())
    us_airports = load_us_airports(SNAPSHOT_DIR / "airports_latest.csv")
    ourairports_ends = load_runway_ends(quarters[-1] / "runways.csv", us_airports)

    combined = merge_coverage(nasr_ends, ourairports_ends)
    OUTPUT_DIR.mkdir(exist_ok=True)
    combined.to_csv(OUTPUT_DIR / "extended_coverage.csv", index=False)

    counts = combined["alignment_provenance"].value_counts()
    nasr_count = int(counts.get(PROVENANCE_NASR, 0))
    backfilled = int(counts.get(PROVENANCE_OURAIRPORTS, 0))
    total = nasr_count + backfilled

    print(f"NASR runway ends with true alignment (authoritative) : {nasr_count:6d}  ({100 * nasr_count / total:.1f}%)")
    print(f"Backfilled from OurAirports (crowd-sourced)          : {backfilled:6d}  ({100 * backfilled / total:.1f}%)")
    print(f"Combined extended coverage                           : {total:6d}")
    print(
        f"\nHeadline analysis uses the {nasr_count} NASR rows only. The backfilled rows are"
        f"\nkept in extended_coverage.csv and labelled, so a wider-coverage view is"
        f"\navailable without silently mixing provenance into the headline number."
    )
    print(f"\nWrote {OUTPUT_DIR / 'extended_coverage.csv'}")


if __name__ == "__main__":
    main()
