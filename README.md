# Magnetic Drift Atlas

A runway number is not a name, it's a computation. FAA AC 150/5340-1M
§2.3.5.3 defines it as "the whole number nearest the one-tenth of the
magnetic azimuth along the runway centerline." Magnetic azimuth depends on
magnetic declination, which drifts continuously as Earth's magnetic field
changes.

But the FAA does not recompute that from live physics. Every US airport in
the national airspace database carries a stored `MAGNETIC VARIATION AND
DIRECTION` (e.g. `05W`) paired with a `MAGNETIC VARIATION EPOCH YEAR`. That
stored pair, not today's geomagnetic field, is what the designator
arithmetic is actually supposed to use.

**The median US airport's magnetic variation of record is from the year
2000. The single most common epoch is 1985, 41 years stale. One airport is
still on a 1904 epoch.**

So there are three different answers to "what should this runway be called?"

1. **painted**: what NASR records as marked on the pavement
2. **FAA-of-record**: what the rule yields using the FAA's own stored variation
3. **present-day**: what the rule yields using today's WMM declination

The gap between (1) and (2) measures FAA internal consistency. The gap
between (2) and (3) measures how stale the stored value is. The gap between
(1) and (3) is what a naive "just run the WMM" analysis reports, and it
conflates the two.

## Headline results

Authoritative FAA NASR data, cycle 2026-07-09, n = 12,009 runway ends that
carry a painted ident, a true alignment, and a magnetic variation of record:

| painted vs FAA's own variation of record | count | share |
|---|---:|---:|
| compliant | 9,779 | 81.4% |
| boundary-ambiguous (permitted by AC §2.3.5.3) | 1,363 | 11.3% |
| discretionary parallel (permitted by AC §2.3.5.4) | 46 | 0.4% |
| **unexplained** | **821** | **6.8%** |

**6.8% of US runway ends disagree with the FAA's own recorded magnetic
variation and are not covered by any provision in the AC.**

Separately, the staleness of the stored value:

- **18.0%** of runway ends have an FAA-of-record designator that differs
  from the present-day WMM designator.
- A naive present-day-WMM-only analysis reports **20.0%** unexplained,
  roughly triple the defensible 6.8%. That inflation is the cost of
  ignoring the epoch, and it is the single easiest way to get this
  analysis wrong.

### Historical backtest

From quarterly snapshots of a git-versioned FAA-derived mirror
(Nov 2021 to Jul 2026), 632 candidate pure relabels were found; **107 were
confirmed** as genuine magnetic-drift renumberings (painted ident changed,
true heading did not, no LE/HE end swap, and the WMM independently agrees
with the direction of change).

One of the 107 is **KAUS (Austin-Bergstrom)**, 17L/35R and 17R/35L to
18L/36R and 18R/36L, a change
[publicly reported](https://simpleflying.com/airport-runways-renumbered/)
as a real magnetic-drift redesignation, which the model predicted the
direction of years ahead of the repaint.

### Survival analysis: why the obvious statistic is wrong

The tempting number is "median lag from divergence to repaint = 9.6 years,"
averaged over those 107 events. **That number is badly biased**, because it
conditions on the repaint having already happened. Every runway still
sitting mis-designated (the slow cases, which are the majority) is
excluded from it. This is textbook right-censoring.

Treating it properly (Kaplan-Meier, 107 events against **1,402
right-censored** runway ends drawn from the same panel):

| | |
|---|---|
| naive mean over observed repaints | 9.6 yr, **biased** |
| KM median time-to-repaint | **not reached** |
| P(still not repainted at 5 yr) | 0.988 |
| P(still not repainted at 10 yr) | 0.946 |
| P(still not repainted at 15 yr) | 0.822 |

The survival curve never falls to 0.5, so a median does not exist within
16.5 years of follow-up. **Roughly 82% of runways whose designator has
become wrong are still wrong 15 years later.** Reporting the naive 9.6-year
mean as "how long it takes" would understate this enormously: it describes
only the minority that ever got fixed.

Maximum follow-up is bounded at 16.5 years by the earliest available WMM
coefficient set (2010), not by the runways.

### Do repaints agree with the FAA's own books?

Of the confirmed repaints matchable to a current NASR record (n=60):

- **93.3%** are *reconciled*: after repainting, the painted designator
  agrees with what the FAA's stored variation implies.
- **6.7%** are *still off*: the stored variation is itself stale enough
  that the airport moved past it.
- **95%** have a variation epoch that predates the repaint.

So when the FAA does act, the result is consistent with its own records.
The records simply are not acted on often, which is exactly what the
survival curve shows.

## Why NASR is the headline source

`OurAirports` is crowd-sourced and is used here **only** for history, since its
git log is the only free source of past runway designators. Every current
compliance number comes from FAA NASR.

NASR is authoritative but incomplete: 12,697 of 23,208 RWY records carry a
numeric `RUNWAY END TRUE ALIGNMENT`. That raw ratio understates real
coverage, though, because many of those records are helipads, sealanes and
other non-numeric facilities that have no designator to check. Measured
against comparable runway ends, NASR covers **73.1%** (12,697 of 17,364);
OurAirports supplies the remaining 26.9%.

`scripts/build_coverage.py` writes `extended_coverage.csv`, which merges
both sources and labels every row with an `alignment_provenance` of `nasr`
or `ourairports`, so a wider-coverage view exists without letting
crowd-sourced values leak into the headline number. The FAA's own
Aeronautical Charting Forum has raised the missing-alignment gap as a known
data issue.

## What the AC actually says (and what blogs get wrong)

The primary source is [AC 150/5340-1M](https://www.faa.gov/airports/resources/advisory_circulars/index.cfm/go/document.current/documentnumber/150_5340-1).
Two things widely repeated online do not survive contact with it:

1. **There is no renumbering threshold in the AC.** It specifies how to
   *compute* a designator and says nothing about when a runway must be
   repainted due to drift. The "5 degrees" and "7 degrees" thresholds cited
   in aviation blogs and news coverage are **not in the primary source**.
   This project therefore makes no claim about when the FAA is *required*
   to act; it measures observed lag instead.
2. **Rounding is explicitly ambiguous at boundaries.** §2.3.5.3: "For a
   magnetic azimuth ending in the number '5' such as 185 degrees, the
   runway designator marking may be either 18 or 19." Both are compliant.
3. **Airports with 4+ parallel runways get latitude.** §2.3.5.4: "one set
   of adjacent runways is numbered to the nearest one-tenth of the magnetic
   azimuth and the other set ... to the next nearest one-tenth," with
   §2.3.5.6 adding further discretion to avoid pilot confusion.

That third rule explains Atlanta. KATL's five parallel runways are all
recorded at true alignment 090 with variation 05W (epoch 2015), giving a
magnetic azimuth of exactly 095, itself a boundary. The painted set spans
8L/8R/9L/9R/10, which is legitimate under §2.3.5.4, **not** a data defect.
An earlier version of this project wrongly flagged that pattern as corrupt
source data; it is authentic, and NASR shows the identical alignments.

## Limitations (measured, not hidden)

1. **Whole-degree quantization.** NASR stores true alignment and magnetic
   variation to the nearest degree, so a computed magnetic azimuth carries
   ~±1° of slack. Azimuths within 1° of a .5 boundary are classified
   boundary-ambiguous rather than wrong. Tightening that tolerance to 0
   would move ~1,363 runway ends into "unexplained" on the strength of
   rounding noise alone.
2. **The backtest only sees 2010 onward** (earliest bundled WMM
   coefficient set) and only events falling inside the Nov 2021 to Jul 2026
   snapshot window at quarterly resolution (~3-month bracket). Tampa's real
   2011 renumbering is correctly reported as *not confirmable* rather than
   assigned a fabricated crossing date; the pipeline fails closed.
3. **Backtest durations are measured against WMM crossing, not
   FAA-of-record crossing.** The stored variation is a step function that
   only moves when the epoch is refreshed, so it has no continuous crossing
   date to bisect for. Durations here are therefore physics-referenced, not
   a compliance deadline. The reconciliation analysis above is the partial
   answer that *is* computable from current NASR: it checks agreement at
   the repaint rather than deriving a second clock.
4. **The survival analysis mixes two populations from one source.** Events
   come from observed renumberings in the OurAirports panel and censored
   observations from currently-mis-designated ends in the same panel's
   latest snapshot. Keeping both on one source makes the risk set
   consistent, but it inherits that source's crowd-sourced provenance,
   unlike the NASR-only headline.
5. **Censored durations assume a single crossing.** Divergence dates come
   from bisection, which is valid because declination drifts
   near-monotonically at a fixed point over this window. Endpoints are
   checked and the search fails closed when they do not bracket exactly one
   transition.
6. **Cosmetic churn is filtered by parsed integer, not string** (`06L`→`6L`,
   `4`→`04`, `13L`→`13LC` are not renumberings), and **LE/HE end swaps are
   explicitly excluded**: a swap flips both ends by ~18 designator units
   at once (`18/36` recorded as `1/19`), which is bookkeeping, not a repaint.
7. **This is not an FAA compliance audit.** "Unexplained" means the painted
   designator does not follow from the AC's arithmetic given NASR's own
   stored values. It may reflect a stale database record rather than
   incorrect pavement markings, and this project cannot distinguish those
   without ground truth.

## Reproducing

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3 scripts/fetch_nasr.py         # authoritative current data (~10 MB)
python3 scripts/build_nasr_atlas.py   # -> output/nasr_atlas.csv  (HEADLINE)

python3 scripts/fetch_snapshots.py    # OurAirports git history, for backtest only
python3 scripts/build_backtest.py     # -> output/renumbering_events.csv
python3 scripts/build_survival.py     # -> output/survival_curve.csv, censored_runways.csv
python3 scripts/build_coverage.py     # -> output/extended_coverage.csv
python3 scripts/build_figures.py      # -> output/figures/*.png

pytest -q                             # 71 tests
```

## Figures

| file | shows |
|---|---|
| `epoch_histogram.png` | when the FAA last set each airport's magnetic variation, the 1985 spike |
| `compliance_breakdown.png` | painted vs FAA-of-record, split by AC provision |
| `survival_curve.png` | P(still not repainted) against years mis-designated |
| `lag_distribution.png` | lag for the 107 observed repaints (the biased view, for contrast) |
| `unexplained_by_state.png` | unexplained share by state, concentrated in the Great Plains |

## Layout

```
src/atlas/
  designator.py    pure math: azimuth <-> 1-36 designator
  compliance.py    AC 150/5340-1M 2.3.5 rules incl. both documented escapes
  declination.py   WMM wrapper, epoch auto-selection (2010/2015/2020/2025)
  crossing.py      bisection for the date a designator diverged
  nasr.py          FAA NASR fixed-width parser (authoritative source)
  nasr_atlas.py    three-way painted / FAA-of-record / present-day comparison
  survival.py      Kaplan-Meier estimator with right-censoring
  faa_record.py    reconcile observed repaints against FAA's stored variation
  coverage.py      NASR + OurAirports merge with per-row provenance
  data_sources.py  OurAirports CSV loader (history only)
  atlas_builder.py legacy OurAirports cross-section (secondary)
  backtest.py      renumbering-event detection + duration analysis
scripts/           fetch_nasr, build_nasr_atlas, fetch_snapshots, build_backtest,
                   build_survival, build_coverage, build_figures, build_atlas
tests/             71 pytest tests, incl. AC-example regression cases
output/            nasr_atlas.csv (headline), renumbering_events.csv,
                   survival_curve.csv, extended_coverage.csv, figures/
```

## Sources

- [FAA NASR 28-day subscription](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/): authoritative runway/airport data, incl. true alignment and magnetic variation of record.
- [FAA AC 150/5340-1M](https://www.faa.gov/airports/resources/advisory_circulars/index.cfm/go/document.current/documentnumber/150_5340-1), Standards for Airport Markings: the designator rule.
- [NOAA/NCEI World Magnetic Model](https://www.ncei.noaa.gov/products/world-magnetic-model) via [`pygeomag`](https://pypi.org/project/pygeomag/).
- [OurAirports data mirror](https://github.com/davidmegginson/ourairports-data): historical designators only.
