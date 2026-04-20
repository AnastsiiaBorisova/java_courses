#!/usr/bin/env python3
"""Load daily step counts from CSV, summarize by week, export CSV, and plot a bar chart."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def load_steps(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    date_col = None
    for name in ("date", "day", "dt"):
        if name in df.columns:
            date_col = name
            break
    if date_col is None:
        raise ValueError(
            "CSV must include a date column named one of: date, day, dt "
            f"(found columns: {list(df.columns)})"
        )

    steps_col = None
    for name in ("steps", "step_count", "count", "value"):
        if name in df.columns:
            steps_col = name
            break
    if steps_col is None:
        raise ValueError(
            "CSV must include a steps column named one of: steps, step_count, count, value "
            f"(found columns: {list(df.columns)})"
        )

    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df[date_col], errors="coerce"),
            "steps": pd.to_numeric(df[steps_col], errors="coerce"),
        }
    )
    out = out.dropna(subset=["date", "steps"])
    if out.empty:
        raise ValueError("No valid date/step rows after parsing.")
    return out.sort_values("date").reset_index(drop=True)


def weekly_summary(df: pd.DataFrame) -> pd.DataFrame:
    iso = df["date"].dt.isocalendar()
    g = df.assign(iso_year=iso.year, iso_week=iso.week).groupby(
        ["iso_year", "iso_week"], sort=True
    )
    rows = []
    for (y, w), part in g:
        rows.append(
            {
                "iso_year": int(y),
                "iso_week": int(w),
                "week_label": f"{int(y)}-W{int(w):02d}",
                "week_start": part["date"].min().date().isoformat(),
                "week_end": part["date"].max().date().isoformat(),
                "total_steps": int(part["steps"].sum()),
                "days_recorded": int(part.shape[0]),
                "avg_daily_steps": round(float(part["steps"].mean()), 2),
            }
        )
    return pd.DataFrame(rows)


def plot_weekly_totals(summary: pd.DataFrame, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 5))
    labels = summary["week_label"].tolist()
    totals = summary["total_steps"].tolist()
    ax.bar(labels, totals, color="#2e7d8f", edgecolor="#1a4d5c", linewidth=0.6)
    ax.set_xlabel("Week (ISO)")
    ax.set_ylabel("Total steps")
    ax.set_title("Weekly step totals")
    ax.tick_params(axis="x", rotation=35)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Weekly step totals from a daily CSV.")
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=Path("steps.csv"),
        help="Input CSV with date + steps columns (default: steps.csv)",
    )
    parser.add_argument(
        "-o",
        "--summary",
        type=Path,
        default=Path("weekly_steps_summary.csv"),
        help="Output weekly summary CSV (default: weekly_steps_summary.csv)",
    )
    parser.add_argument(
        "-c",
        "--chart",
        type=Path,
        default=Path("weekly_steps_chart.png"),
        help="Output bar chart PNG (default: weekly_steps_chart.png)",
    )
    args = parser.parse_args()

    df = load_steps(args.input)
    summary = weekly_summary(df)
    summary.to_csv(args.summary, index=False)
    plot_weekly_totals(summary, args.chart)
    print(f"Loaded {len(df)} rows from {args.input}")
    print(f"Wrote summary: {args.summary}")
    print(f"Wrote chart:   {args.chart}")


if __name__ == "__main__":
    main()
