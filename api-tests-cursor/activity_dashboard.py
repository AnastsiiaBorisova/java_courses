#!/usr/bin/env python3
"""Load daily steps + win/loss outcomes, summarize by week, export CSV, bar-chart dashboard PNG."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from weekly_steps import weekly_summary
from win_loss_dashboard import normalize_outcome, summarize_ratios


def load_activity_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    date_col = None
    for name in ("date", "day", "dt"):
        if name in df.columns:
            date_col = name
            break
    if date_col is None:
        raise ValueError(
            "CSV needs a date column: date, day, or dt. "
            f"Found: {list(df.columns)}"
        )

    steps_col = None
    for name in ("steps", "step_count", "count", "value"):
        if name in df.columns:
            steps_col = name
            break
    if steps_col is None:
        raise ValueError(
            "CSV needs a steps column: steps, step_count, count, or value. "
            f"Found: {list(df.columns)}"
        )

    if "outcome" not in df.columns:
        raise ValueError(
            f"CSV needs an outcome column (win/loss). Found: {list(df.columns)}"
        )

    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df[date_col], errors="coerce"),
            "steps": pd.to_numeric(df[steps_col], errors="coerce"),
            "outcome_raw": df["outcome"],
        }
    )
    if "segment" in df.columns:
        out["segment"] = df["segment"].astype(str).str.strip()
    else:
        out["segment"] = ""

    out["outcome"] = out["outcome_raw"].map(normalize_outcome)
    out = out.dropna(subset=["date", "steps", "outcome"])
    if out.empty:
        raise ValueError("No rows with valid date, steps, and outcome after parsing.")
    return out.sort_values("date").reset_index(drop=True)


def build_weekly_merged(df: pd.DataFrame) -> pd.DataFrame:
    steps_df = df[["date", "steps"]]
    weekly = weekly_summary(steps_df)

    wl_df = df[["date", "outcome", "segment"]]
    wl_summ = summarize_ratios(wl_df)
    week_rows = wl_summ[wl_summ["group"].str.startswith("week:")].copy()
    week_rows["week_label"] = week_rows["group"].str.replace(
        "week:", "", regex=False
    )

    merged = weekly.merge(
        week_rows[["week_label", "wins", "losses", "win_ratio", "loss_ratio"]],
        on="week_label",
        how="left",
    )

    overall = wl_summ.loc[wl_summ["group"] == "overall"].iloc[0]
    tail = pd.DataFrame(
        [
            {
                "iso_year": None,
                "iso_week": None,
                "week_label": "OVERALL",
                "week_start": "",
                "week_end": "",
                "total_steps": int(df["steps"].sum()),
                "days_recorded": len(df),
                "avg_daily_steps": round(float(df["steps"].mean()), 2),
                "wins": int(overall["wins"]),
                "losses": int(overall["losses"]),
                "win_ratio": overall["win_ratio"],
                "loss_ratio": overall["loss_ratio"],
            }
        ]
    )
    return pd.concat([merged, tail], ignore_index=True)


def write_dashboard_png(path: Path, merged: pd.DataFrame, df: pd.DataFrame) -> None:
    per_week = merged[merged["week_label"] != "OVERALL"].copy()
    if per_week.empty:
        raise ValueError("No weekly rows to plot.")

    labels = per_week["week_label"].tolist()
    x = range(len(labels))
    wins = per_week["wins"].fillna(0).astype(int).tolist()
    losses = per_week["losses"].fillna(0).astype(int).tolist()
    totals = per_week["total_steps"].tolist()

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(11, 9), gridspec_kw={"height_ratios": [1.05, 1.0]}
    )
    fig.suptitle("Steps & win/loss — weekly dashboard", fontsize=14, fontweight="bold")

    ax1.bar(labels, totals, color="#2e7d8f", edgecolor="#1a4d5c", linewidth=0.6)
    ax1.set_xlabel("Week (ISO)")
    ax1.set_ylabel("Total steps")
    ax1.set_title("Weekly step totals")
    ax1.tick_params(axis="x", rotation=35)
    ax1.grid(True, axis="y", alpha=0.3)

    ax2.bar(x, wins, label="Wins", color="#16a34a", edgecolor="#14532d", linewidth=0.5)
    ax2.bar(
        x,
        losses,
        bottom=wins,
        label="Losses",
        color="#dc2626",
        edgecolor="#7f1d1d",
        linewidth=0.5,
    )
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(labels, rotation=35, ha="right")
    ax2.set_ylabel("Count")
    ax2.set_title("Win / loss count per week (stacked bars)")
    ax2.legend(loc="upper right")
    ax2.grid(True, axis="y", alpha=0.3)

    o = merged.loc[merged["week_label"] == "OVERALL"].iloc[0]
    note = (
        f"Overall: {int(o['wins'])} wins, {int(o['losses'])} losses  "
        f"→ win ratio {float(o['win_ratio']):.1%}  |  "
        f"{len(df)} days, {int(o['total_steps']):,} total steps"
    )
    fig.text(0.5, 0.02, note, ha="center", fontsize=10, color="#334155")

    plt.tight_layout(rect=[0, 0.04, 1, 0.96])
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Weekly steps + win/loss from one CSV → summary CSV + bar-chart PNG."
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=Path("data/activity_4weeks.csv"),
        help="CSV with date, steps, outcome (default: data/activity_4weeks.csv)",
    )
    parser.add_argument(
        "-o",
        "--summary",
        type=Path,
        default=Path("reports/activity_dashboard_summary.csv"),
        help="Output merged weekly summary CSV",
    )
    parser.add_argument(
        "-c",
        "--chart",
        type=Path,
        default=Path("reports/activity_dashboard.png"),
        help="Output dashboard PNG",
    )
    args = parser.parse_args()

    path = args.input.resolve()
    if not path.is_file():
        raise SystemExit(f"File not found: {path}")

    df = load_activity_csv(path)
    merged = build_weekly_merged(df)

    args.summary.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(args.summary, index=False)
    write_dashboard_png(args.chart, merged, df)

    print(f"Loaded {len(df)} rows from {path}")
    print(f"Wrote summary: {args.summary}")
    print(f"Wrote chart:   {args.chart}")


if __name__ == "__main__":
    main()
