"""Backtest: find actual runway renumbering events in the 2021-2026
snapshot history and measure the lag between when the WMM model would
have flipped the designator and when the FAA actually repainted it.

Usage: python scripts/build_backtest.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from atlas.backtest import run_backtest  # noqa: E402

SNAPSHOT_DIR = REPO_ROOT / "data" / "raw" / "snapshots"
OUTPUT_DIR = REPO_ROOT / "output"


def main() -> None:
    quarterly_dirs = SNAPSHOT_DIR
    airports_csv = SNAPSHOT_DIR / "airports_latest.csv"

    results = run_backtest(quarterly_dirs, airports_csv)

    OUTPUT_DIR.mkdir(exist_ok=True)
    out_path = OUTPUT_DIR / "renumbering_events.csv"
    results.to_csv(out_path, index=False)

    print(f"Found {len(results)} candidate renumbering events (pure relabel: painted ident changed, true heading did not).")
    confirmed = results[results["note"] == "ok"]
    print(f"Model-confirmed magnetic-drift relabels: {len(confirmed)}")
    print(f"Unconfirmed (outside coefficient coverage, or not a magnetic-drift relabel): {len(results) - len(confirmed)}")

    if len(confirmed):
        lag_days = confirmed["lag_days"]
        print(f"\nLag (FAA repaint date minus model crossing date), n={len(confirmed)}:")
        print(f"  median: {lag_days.median():.0f} days ({lag_days.median() / 365.25:.1f} yr)")
        print(f"  mean:   {lag_days.mean():.0f} days ({lag_days.mean() / 365.25:.1f} yr)")
        print(f"  min/max: {lag_days.min():.0f} / {lag_days.max():.0f} days")
        print("\nEvents:")
        cols = ["airport_ident", "end", "from_ident", "to_ident", "repaint_estimate", "model_crossing_date", "lag_days"]
        print(confirmed[cols].to_string(index=False))

    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
