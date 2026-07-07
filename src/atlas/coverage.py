"""Extend NASR coverage using OurAirports headings, with per-row provenance.

NASR is authoritative but carries a numeric RUNWAY END TRUE ALIGNMENT for
only about half its runway records. OurAirports has broader coverage but is
crowd-sourced. Rather than silently mixing them, this module joins the two
and labels every row with where its true alignment came from, so the
headline analysis can stay NASR-only while a wider-coverage view remains
available and clearly marked.

Provenance values:
  "nasr"         alignment from FAA NASR (authoritative)
  "ourairports"  alignment backfilled from the crowd-sourced mirror
"""

from __future__ import annotations

import pandas as pd

PROVENANCE_NASR = "nasr"
PROVENANCE_OURAIRPORTS = "ourairports"

#: NASR idents are bare (e.g. "ATL"); OurAirports uses ICAO ("KATL").
_ICAO_US_PREFIX = "K"


def normalize_ident(ident: str) -> str:
    """Reduce an airport identifier to a comparable form across sources."""
    text = str(ident).strip().upper()
    if len(text) == 4 and text.startswith(_ICAO_US_PREFIX):
        return text[1:]
    return text


def normalize_runway_ident(ident: str) -> str:
    """Strip leading zeros so '08L' and '8L' compare equal.

    Only idents of the form <digits>[L|R|C] are normalized. Anything else --
    helipads ("H1"), sealanes ("ALL"), compass-point strips ("N") -- is
    returned unchanged, so that e.g. helipad "H1" never collapses onto
    runway "1" and cause a false match during the merge.
    """
    text = str(ident).strip().upper()
    suffix = ""
    body = text
    if body and body[-1] in ("L", "R", "C"):
        suffix = body[-1]
        body = body[:-1]
    if not body.isdigit():
        return text
    return f"{int(body)}{suffix}"


def merge_coverage(nasr_ends: pd.DataFrame, ourairports_ends: pd.DataFrame) -> pd.DataFrame:
    """Return NASR rows plus OurAirports rows for runway ends NASR lacks.

    Rows are keyed on (normalized airport ident, normalized runway ident).
    NASR always wins where both sources have a row.
    """
    nasr = nasr_ends.copy()
    nasr["airport_key"] = nasr["airport_ident"].map(normalize_ident)
    nasr["runway_key"] = nasr["painted_ident"].map(normalize_runway_ident)
    nasr["alignment_provenance"] = PROVENANCE_NASR

    known_keys = set(zip(nasr["airport_key"], nasr["runway_key"]))

    extra = ourairports_ends.copy()
    extra["airport_key"] = extra["airport_ident"].map(normalize_ident)
    extra["runway_key"] = extra["painted_ident"].map(normalize_runway_ident)
    mask = [
        (airport, runway) not in known_keys
        for airport, runway in zip(extra["airport_key"], extra["runway_key"])
    ]
    extra = extra[mask].copy()
    extra["alignment_provenance"] = PROVENANCE_OURAIRPORTS
    extra = extra.rename(columns={"true_heading_deg": "true_alignment_deg"})

    shared_columns = [
        "airport_key",
        "runway_key",
        "airport_ident",
        "painted_ident",
        "true_alignment_deg",
        "lat",
        "lon",
        "alignment_provenance",
    ]
    for column in shared_columns:
        if column not in extra.columns:
            extra[column] = None
        if column not in nasr.columns:
            nasr[column] = None

    combined = pd.concat([nasr[shared_columns], extra[shared_columns]], ignore_index=True)
    return combined
