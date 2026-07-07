"""Runway designator compliance per FAA AC 150/5340-1M, para 2.3.5.

The AC does not define a single "correct" designator in all cases. It
defines a primary rule plus two explicit escapes, both of which this
module encodes so that legitimately-marked runways are not reported as
errors:

  2.3.5.3  "the designator number is the whole number nearest the
           one-tenth of the magnetic azimuth along the runway centerline"
           ... "For a magnetic azimuth ending in the number '5' such as
           185 degrees, the runway designator marking may be either 18
           or 19."  -> rounding is genuinely ambiguous at .5 boundaries.

  2.3.5.4  "On four or more parallel runways, one set of adjacent runways
           is numbered to the nearest one-tenth of the magnetic azimuth
           and the other set of adjacent runways is numbered to the next
           nearest one-tenth of the magnetic azimuth."  -> at such
           airports the assignment is discretionary (2.3.5.6 adds further
           latitude to avoid pilot confusion), so strict arithmetic does
           not apply.

Note on precision: NASR stores true alignment and magnetic variation to
the nearest whole degree, so a computed magnetic azimuth carries roughly
+/-1 degree of quantization. Any azimuth within that tolerance of a .5
boundary is treated as ambiguous rather than wrong.
"""

from __future__ import annotations

from atlas.designator import DEGREES_PER_DESIGNATOR, DESIGNATOR_COUNT, azimuth_to_designator, normalize_azimuth

#: Quantization slack from NASR's whole-degree true alignment and magnetic
#: variation fields. Azimuths this close to a .5 rounding boundary admit
#: either neighbouring designator under AC 2.3.5.3.
BOUNDARY_TOLERANCE_DEG = 1.0

#: AC 2.3.5.4 threshold: at four or more parallel runways the designator
#: assignment is explicitly discretionary.
DISCRETIONARY_PARALLEL_THRESHOLD = 4


def _wrap_designator(value: int) -> int:
    value %= DESIGNATOR_COUNT
    return DESIGNATOR_COUNT if value == 0 else value


def distance_to_rounding_boundary(magnetic_azimuth_deg: float) -> float:
    """Degrees from the nearest .5 rounding boundary (an azimuth ending in 5)."""
    return abs((normalize_azimuth(magnetic_azimuth_deg) % DEGREES_PER_DESIGNATOR) - 5.0)


def is_boundary_ambiguous(magnetic_azimuth_deg: float, tolerance_deg: float = BOUNDARY_TOLERANCE_DEG) -> bool:
    """True when AC 2.3.5.3 permits either neighbouring designator."""
    return distance_to_rounding_boundary(magnetic_azimuth_deg) <= tolerance_deg


def compliant_designators(
    magnetic_azimuth_deg: float,
    tolerance_deg: float = BOUNDARY_TOLERANCE_DEG,
) -> set[int]:
    """Designators permitted by AC 2.3.5.3 for a given magnetic azimuth.

    Normally a single value; two when the azimuth sits on a .5 boundary.
    """
    primary = azimuth_to_designator(magnetic_azimuth_deg)
    permitted = {primary}
    if is_boundary_ambiguous(magnetic_azimuth_deg, tolerance_deg):
        azimuth = normalize_azimuth(magnetic_azimuth_deg)
        lower = _wrap_designator(int(azimuth // DEGREES_PER_DESIGNATOR))
        upper = _wrap_designator(lower + 1)
        permitted.update({lower, upper})
    return permitted


def is_discretionary_parallel(parallel_runway_count: int) -> bool:
    """True when AC 2.3.5.4/2.3.5.6 make the assignment discretionary."""
    return parallel_runway_count >= DISCRETIONARY_PARALLEL_THRESHOLD


def classify(
    painted_number: int,
    magnetic_azimuth_deg: float,
    parallel_runway_count: int,
    tolerance_deg: float = BOUNDARY_TOLERANCE_DEG,
) -> str:
    """Classify a painted designator against the AC.

    Returns one of:
      "compliant"              painted matches the AC's primary rule
      "boundary_ambiguous"     differs, but AC 2.3.5.3 permits it
      "discretionary_parallel" differs, but AC 2.3.5.4 removes the strict rule
      "unexplained"            differs with no AC provision covering it
    """
    if painted_number == azimuth_to_designator(magnetic_azimuth_deg):
        return "compliant"
    if painted_number in compliant_designators(magnetic_azimuth_deg, tolerance_deg):
        return "boundary_ambiguous"
    if is_discretionary_parallel(parallel_runway_count):
        return "discretionary_parallel"
    return "unexplained"
