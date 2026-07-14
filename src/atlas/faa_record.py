"""Cross-reference observed renumberings against the FAA's own stored
magnetic variation of record.

Limitation #3 in the README was that backtest lag is measured against WMM
crossing dates -- physics -- rather than against the FAA's own books. The
stored variation is a step function that only moves when the epoch is
refreshed, so it has no continuous crossing date and cannot simply be
substituted into the bisection.

What *is* answerable with current NASR: for each observed repaint, does the
resulting painted designator agree with what the FAA's stored variation
implies? That splits the repaints into two meaningfully different groups.

  reconciled  -- after the repaint, painted matches FAA-of-record. The
                 change brought the pavement into line with the FAA's books.
  still_off   -- after the repaint, painted still disagrees with
                 FAA-of-record, which means the stored variation is itself
                 stale enough that the airport moved past it.

Comparing the epoch year against the repaint year shows which of the two
was updated first.
"""

from __future__ import annotations

from dataclasses import dataclass

from atlas.compliance import classify
from atlas.designator import parse_painted_designator, true_to_magnetic_azimuth
from atlas.designator import azimuth_to_designator


@dataclass(frozen=True)
class ReconciliationResult:
    airport_ident: str
    to_ident: str
    repaint_year: int
    faa_designator: int
    faa_magnetic_variation_deg: float
    faa_magnetic_variation_epoch: int | None
    classification: str
    reconciled: bool
    epoch_predates_repaint: bool | None


def reconcile_event(
    airport_ident: str,
    to_ident: str,
    repaint_year: int,
    true_alignment_deg: float,
    faa_magnetic_variation_deg: float,
    faa_magnetic_variation_epoch: int | None,
    parallel_runway_count: int = 0,
) -> ReconciliationResult | None:
    """Compare a post-repaint designator against the FAA's stored variation."""
    painted = parse_painted_designator(to_ident)
    if painted is None:
        return None

    azimuth = true_to_magnetic_azimuth(true_alignment_deg, faa_magnetic_variation_deg)
    faa_designator = azimuth_to_designator(azimuth)
    classification = classify(
        painted_number=painted.number,
        magnetic_azimuth_deg=azimuth,
        parallel_runway_count=parallel_runway_count,
    )

    return ReconciliationResult(
        airport_ident=airport_ident,
        to_ident=to_ident,
        repaint_year=repaint_year,
        faa_designator=faa_designator,
        faa_magnetic_variation_deg=faa_magnetic_variation_deg,
        faa_magnetic_variation_epoch=faa_magnetic_variation_epoch,
        classification=classification,
        reconciled=classification != "unexplained",
        epoch_predates_repaint=(
            None if faa_magnetic_variation_epoch is None else faa_magnetic_variation_epoch < repaint_year
        ),
    )
