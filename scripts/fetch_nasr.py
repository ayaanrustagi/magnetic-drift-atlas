"""Download the current FAA NASR 28-day subscription APT data.

NASR is the authoritative US source for runway true alignment and for each
airport's magnetic variation of record. Usage: python scripts/fetch_nasr.py
"""

from __future__ import annotations

import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
NASR_DIR = REPO_ROOT / "data" / "raw" / "nasr"
INDEX_URL = "https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/"
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def find_current_cycle() -> str:
    """Scrape the subscription index for the most recent cycle date."""
    html = _fetch(INDEX_URL).decode("utf-8", errors="replace")
    cycles = sorted(set(re.findall(r"\d{4}-\d{2}-\d{2}", html)))
    if not cycles:
        raise RuntimeError("could not find any NASR cycle dates on the subscription index")
    return cycles[-1]


def main() -> None:
    cycle = find_current_cycle()
    print(f"Current NASR cycle: {cycle}")
    NASR_DIR.mkdir(parents=True, exist_ok=True)

    apt_txt = NASR_DIR / "APT.txt"
    layout_txt = NASR_DIR / "apt_rf.txt"

    layout_url = f"https://nfdc.faa.gov/webContent/28DaySub/{cycle}/Layout_Data/apt_rf.txt"
    print(f"Downloading layout spec: {layout_url}")
    layout_txt.write_bytes(_fetch(layout_url))

    apt_zip = NASR_DIR / "APT.zip"
    apt_url = f"https://nfdc.faa.gov/webContent/28DaySub/{cycle}/APT.zip"
    print(f"Downloading APT.zip (~10 MB): {apt_url}")
    apt_zip.write_bytes(_fetch(apt_url))

    print("Extracting APT.txt...")
    with zipfile.ZipFile(apt_zip) as archive:
        with archive.open("APT.txt") as source, open(apt_txt, "wb") as target:
            while chunk := source.read(1 << 20):
                target.write(chunk)
    apt_zip.unlink()

    (NASR_DIR / "CYCLE.txt").write_text(f"{cycle}\n")
    size_mb = apt_txt.stat().st_size / (1 << 20)
    print(f"\nWrote {apt_txt} ({size_mb:.0f} MB), cycle {cycle}")


if __name__ == "__main__":
    if sys.version_info < (3, 9):
        raise SystemExit("Python 3.9+ required")
    main()
