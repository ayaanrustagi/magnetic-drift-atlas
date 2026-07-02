"""Fetch quarterly snapshots of US runway/airport data from the git history
of davidmegginson/ourairports-data (a daily-updated mirror of FAA NASR /
ICAO source data). One commit per quarter is checked out so
scripts/build_backtest.py has a time series to detect renumbering events in.

Usage: python scripts/fetch_snapshots.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CLONE_DIR = REPO_ROOT / "data" / "raw" / ".ourairports-data-clone"
SNAPSHOT_DIR = REPO_ROOT / "data" / "raw" / "snapshots"
SOURCE_URL = "https://github.com/davidmegginson/ourairports-data.git"


def run(args: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True)
    return result.stdout


def ensure_clone() -> None:
    if CLONE_DIR.exists():
        print(f"Updating existing clone at {CLONE_DIR}")
        run(["git", "fetch", "origin"], cwd=CLONE_DIR)
        run(["git", "checkout", "origin/main", "--", "runways.csv", "airports.csv"], cwd=CLONE_DIR)
        return
    print(f"Cloning {SOURCE_URL} (blobless, no checkout)...")
    CLONE_DIR.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "clone", "--filter=blob:none", "--no-checkout", SOURCE_URL, str(CLONE_DIR)])


def one_commit_per_quarter() -> list[tuple[str, str]]:
    """Return [(commit_hash, 'YYYY-MM'), ...] oldest to newest, one per
    calendar quarter, for commits that touched runways.csv."""
    log = run(
        ["git", "log", "--format=%H %ad", "--date=format:%Y-%m", "--", "runways.csv"],
        cwd=CLONE_DIR,
    )
    lines = list(reversed(log.strip().splitlines()))  # oldest first

    seen_quarters: set[tuple[str, int]] = set()
    picked: list[tuple[str, str]] = []
    for line in lines:
        commit_hash, year_month = line.split()
        year, month = year_month.split("-")
        quarter = (int(month) - 1) // 3
        key = (year, quarter)
        if key not in seen_quarters:
            seen_quarters.add(key)
            picked.append((commit_hash, year_month))
    return picked


def write_file_at_commit(commit_hash: str, filename: str, dest: Path) -> None:
    content = run(["git", "show", f"{commit_hash}:{filename}"], cwd=CLONE_DIR)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content)


def main() -> None:
    ensure_clone()
    quarters = one_commit_per_quarter()
    print(f"Found {len(quarters)} quarterly commits touching runways.csv "
          f"({quarters[0][1]} to {quarters[-1][1]})")

    for commit_hash, year_month in quarters:
        dest = SNAPSHOT_DIR / year_month / "runways.csv"
        write_file_at_commit(commit_hash, "runways.csv", dest)
        print(f"  {year_month}: runways.csv <- {commit_hash[:10]}")

    # airports.csv changes far less often; one bookend from each end of the
    # window is enough (coordinates/idents/types are effectively static).
    write_file_at_commit(quarters[0][0], "airports.csv", SNAPSHOT_DIR / "airports_earliest.csv")
    write_file_at_commit(quarters[-1][0], "airports.csv", SNAPSHOT_DIR / "airports_latest.csv")
    print(f"  airports.csv bookends <- {quarters[0][0][:10]}, {quarters[-1][0][:10]}")

    print(f"\nWrote snapshots to {SNAPSHOT_DIR}")


if __name__ == "__main__":
    if sys.version_info < (3, 9):
        raise SystemExit("Python 3.9+ required")
    main()
