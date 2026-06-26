"""Build the authoritative NASR-based atlas and print the three-way summary.

Usage: python scripts/build_nasr_atlas.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from atlas.nasr import load_nasr  # noqa: E402
from atlas.nasr_atlas import build_nasr_atlas  # noqa: E402

NASR_DIR = REPO_ROOT / "data" / "raw" / "nasr"
OUTPUT_DIR = REPO_ROOT / "output"


def main() -> None:
    apt_txt = NASR_DIR / "APT.txt"
    if not apt_txt.exists():
        raise SystemExit("APT.txt not found -- run scripts/fetch_nasr.py first")

    cycle_file = NASR_DIR / "CYCLE.txt"
    cycle = cycle_file.read_text().strip() if cycle_file.exists() else "unknown"
    print(f"NASR cycle: {cycle}")

    airports, runway_ends = load_nasr(apt_txt)
    print(f"Parsed {len(airports)} airports, {len(runway_ends)} runway ends with a numeric true alignment")

    atlas = build_nasr_atlas(runway_ends, as_of=date.today())
    OUTPUT_DIR.mkdir(exist_ok=True)
    out_path = OUTPUT_DIR / "nasr_atlas.csv"
    atlas.to_csv(out_path, index=False)

    total = len(atlas)
    print(f"\nAnalyzed {total} runway ends (painted ident + true alignment + magnetic variation of record).\n")

    print("=== Painted vs FAA's OWN magnetic variation of record (AC 150/5340-1M) ===")
    counts = atlas["faa_classification"].value_counts()
    for label in ("compliant", "boundary_ambiguous", "discretionary_parallel", "unexplained"):
        count = int(counts.get(label, 0))
        print(f"  {label:24s} {count:6d}  ({100 * count / total:5.1f}%)")
    unexplained = int(counts.get("unexplained", 0))
    print(f"\n  HEADLINE: {unexplained} runway ends ({100 * unexplained / total:.1f}%) disagree with the FAA's own")
    print("            recorded magnetic variation and are not covered by any AC provision.")

    with_present = atlas[atlas["present_designator"].notna()]
    if len(with_present):
        stale = int(with_present["stored_variation_is_stale"].sum())
        print(f"\n=== Staleness of the stored magnetic variation (n={len(with_present)}) ===")
        print(f"  FAA-of-record designator != present-day WMM designator: {stale} ({100 * stale / len(with_present):.1f}%)")
        naive = int((with_present["present_classification"] == "unexplained").sum())
        print(f"  A naive present-day-WMM-only analysis would report      : {naive} ({100 * naive / len(with_present):.1f}%) unexplained")
        print("  -- the inflation between those two numbers is the cost of ignoring the epoch.")

    epochs = atlas["faa_magnetic_variation_epoch"].dropna().astype(int)
    if len(epochs):
        print(f"\n=== Magnetic variation epoch year (n={len(epochs)}) ===")
        print(f"  median epoch: {int(epochs.median())}   oldest: {epochs.min()}   newest: {epochs.max()}")
        print("  most common:")
        for year, count in epochs.value_counts().head(6).items():
            print(f"    {year}: {count} runway ends ({100 * count / len(epochs):.1f}%)")

    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
