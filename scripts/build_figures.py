"""Generate the project's figures.

Usage: python scripts/build_figures.py
Requires: build_nasr_atlas.py, build_backtest.py, build_survival.py to have run.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

OUTPUT_DIR = REPO_ROOT / "output"
FIGURE_DIR = OUTPUT_DIR / "figures"
DAYS_PER_YEAR = 365.25

INK = "#1a1a1a"
ACCENT = "#c1440e"
MUTED = "#9aa0a6"


def _style(axes, title: str, xlabel: str, ylabel: str) -> None:
    axes.set_title(title, fontsize=12, fontweight="bold", color=INK, loc="left", pad=12)
    axes.set_xlabel(xlabel, fontsize=10, color=INK)
    axes.set_ylabel(ylabel, fontsize=10, color=INK)
    axes.spines["top"].set_visible(False)
    axes.spines["right"].set_visible(False)
    axes.grid(axis="y", alpha=0.25, linewidth=0.6)
    axes.set_axisbelow(True)


def figure_epoch_histogram() -> None:
    """The headline: when the FAA last set each airport's magnetic variation."""
    atlas = pd.read_csv(OUTPUT_DIR / "nasr_atlas.csv")
    epochs = atlas["faa_magnetic_variation_epoch"].dropna().astype(int)
    epochs = epochs[(epochs >= 1900) & (epochs <= 2030)]
    counts = epochs.value_counts().sort_index()

    figure, axes = plt.subplots(figsize=(9, 4.5))
    colors = [ACCENT if year <= 1990 else MUTED for year in counts.index]
    axes.bar(counts.index, counts.values, width=2.2, color=colors)
    _style(
        axes,
        "US airports still use decades-old magnetic variation of record",
        "Magnetic variation epoch year (FAA NASR)",
        "Runway ends",
    )
    peak_year = int(counts.idxmax())
    axes.annotate(
        f"{counts.max():,} runway ends\nstill on the {peak_year} epoch",
        xy=(peak_year, counts.max()),
        xytext=(peak_year + 8, counts.max() * 0.82),
        fontsize=9,
        color=ACCENT,
        arrowprops=dict(arrowstyle="->", color=ACCENT, lw=1.2),
    )
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "epoch_histogram.png", dpi=200)
    plt.close(figure)


def figure_compliance_breakdown() -> None:
    atlas = pd.read_csv(OUTPUT_DIR / "nasr_atlas.csv")
    order = ["compliant", "boundary_ambiguous", "discretionary_parallel", "unexplained"]
    labels = {
        "compliant": "Compliant",
        "boundary_ambiguous": "Boundary-ambiguous\n(AC 2.3.5.3)",
        "discretionary_parallel": "Discretionary parallel\n(AC 2.3.5.4)",
        "unexplained": "Unexplained",
    }
    counts = atlas["faa_classification"].value_counts()
    values = [int(counts.get(key, 0)) for key in order]
    total = sum(values)

    figure, axes = plt.subplots(figsize=(9, 3.6))
    left = 0.0
    palette = ["#dfe3e6", "#b8c4cc", "#8fa3ae", ACCENT]
    # Only the widest segment can hold its label inside the bar; the narrow
    # ones are annotated below it with leader lines so nothing clips the axes.
    annotate_below = []
    for value, color, key in zip(values, palette, order):
        axes.barh([0], [value], left=left, color=color, height=0.5)
        caption = f"{labels[key]}\n{value:,} ({100 * value / total:.1f}%)"
        if value / total > 0.25:
            axes.text(left + value / 2, 0, caption, ha="center", va="center", fontsize=9, color=INK)
        else:
            annotate_below.append((left + value / 2, caption, key))
        left += value

    for index, (center, caption, key) in enumerate(annotate_below):
        y_text = -0.46 - 0.30 * index
        axes.annotate(
            caption,
            xy=(center, -0.26), xytext=(center, y_text),
            ha="center", va="top", fontsize=8.5,
            color=ACCENT if key == "unexplained" else INK,
            arrowprops=dict(arrowstyle="-", lw=0.9, color=ACCENT if key == "unexplained" else MUTED),
        )

    axes.set_xlim(0, total)
    axes.set_ylim(-1.35, 0.4)
    axes.set_yticks([])
    axes.set_title(
        f"Painted designator vs FAA's own magnetic variation of record (n={total:,})",
        fontsize=12, fontweight="bold", color=INK, loc="left", pad=12,
    )
    axes.set_xlabel("Runway ends", fontsize=10, color=INK)
    for spine in ("top", "right", "left"):
        axes.spines[spine].set_visible(False)
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "compliance_breakdown.png", dpi=200)
    plt.close(figure)


def figure_survival_curve() -> None:
    curve_path = OUTPUT_DIR / "survival_curve.csv"
    if not curve_path.exists():
        return
    curve = pd.read_csv(curve_path)
    if curve.empty:
        return

    years = curve["time_days"] / DAYS_PER_YEAR
    figure, axes = plt.subplots(figsize=(9, 4.5))
    axes.step([0, *years], [1.0, *curve["survival"]], where="post", color=ACCENT, lw=2)
    axes.axhline(0.5, color=MUTED, ls="--", lw=1, label="median threshold (never reached)")
    axes.set_ylim(0, 1.02)
    _style(
        axes,
        "Most mis-designated runways are never repainted",
        "Years since the runway's designator became wrong",
        "P(still not repainted)",
    )
    axes.legend(frameon=False, fontsize=9, loc="lower left")
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "survival_curve.png", dpi=200)
    plt.close(figure)


def figure_lag_distribution() -> None:
    events = pd.read_csv(OUTPUT_DIR / "renumbering_events.csv")
    confirmed = events[events["note"] == "ok"]
    if confirmed.empty:
        return
    lag_years = confirmed["lag_days"].dropna() / DAYS_PER_YEAR

    figure, axes = plt.subplots(figsize=(9, 4.2))
    axes.hist(lag_years, bins=16, color=MUTED, edgecolor="white")
    axes.axvline(lag_years.median(), color=ACCENT, lw=2,
                 label=f"median {lag_years.median():.1f} yr (observed repaints only)")
    _style(
        axes,
        f"Lag from model crossing to observed repaint (n={len(lag_years)})",
        "Years", "Runway ends",
    )
    axes.legend(frameon=False, fontsize=9)
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "lag_distribution.png", dpi=200)
    plt.close(figure)


def figure_unexplained_by_state() -> None:
    atlas = pd.read_csv(OUTPUT_DIR / "nasr_atlas.csv")
    grouped = atlas.groupby("state")["faa_classification"].agg(
        unexplained=lambda values: (values == "unexplained").sum(), total="size"
    )
    grouped = grouped[grouped["total"] >= 50]
    grouped["rate"] = 100 * grouped["unexplained"] / grouped["total"]
    top = grouped.sort_values("rate", ascending=False).head(15).iloc[::-1]

    figure, axes = plt.subplots(figsize=(8, 5.5))
    axes.barh(top.index, top["rate"], color=ACCENT)
    for state, rate, count in zip(top.index, top["rate"], top["total"]):
        axes.text(rate + 0.2, state, f"{rate:.1f}%  (n={count})", va="center", fontsize=8, color=INK)
    _style(axes, "Unexplained designators by state (states with 50+ runway ends)",
           "Share of runway ends unexplained (%)", "")
    axes.grid(axis="y", alpha=0)
    axes.grid(axis="x", alpha=0.25, linewidth=0.6)
    axes.set_xlim(0, top["rate"].max() * 1.25)
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "unexplained_by_state.png", dpi=200)
    plt.close(figure)


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    for builder in (
        figure_epoch_histogram,
        figure_compliance_breakdown,
        figure_survival_curve,
        figure_lag_distribution,
        figure_unexplained_by_state,
    ):
        builder()
        print(f"  built {builder.__name__}")
    print(f"\nWrote figures to {FIGURE_DIR}")


if __name__ == "__main__":
    main()
