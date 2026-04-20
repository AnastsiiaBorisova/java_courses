#!/usr/bin/env python3
"""
Read a CSV with a date column, compute Q1–Q4 summaries, and export:
  - Excel workbook (input, quarterly pivot-style table, summary stats)
  - PNG dashboard (trends, bars, KPI text, quarterly table)
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from quarterly_core import load_csv, numeric_descriptive, quarterly_summary


def build_overview_table(
    df: pd.DataFrame,
    date_column: str,
    primary_metric: str,
    summary: pd.DataFrame,
) -> pd.DataFrame:
    col_sum = f"{primary_metric}_sum"
    rows: list[tuple[str, str | float | int]] = [
        ("Source rows", len(df)),
        ("Date min", str(df[date_column].min().date())),
        ("Date max", str(df[date_column].max().date())),
        ("Primary KPI (chart focus)", primary_metric),
    ]
    if col_sum in summary.columns and len(summary):
        order = summary.sort_values(["year", "quarter"])
        imax = int(order[col_sum].values.argmax())
        imin = int(order[col_sum].values.argmin())
        rows.append(("Best quarter (sum)", str(order["period"].iloc[imax])))
        rows.append((f"Best quarter {primary_metric} sum", float(order[col_sum].iloc[imax])))
        rows.append(("Weakest quarter (sum)", str(order["period"].iloc[imin])))
        rows.append((f"Weakest quarter {primary_metric} sum", float(order[col_sum].iloc[imin])))
    numeric = df.select_dtypes(include=["number"])
    for col in numeric.columns:
        rows.append((f"{col} — total (all rows)", float(numeric[col].sum())))
        rows.append((f"{col} — mean per row", float(numeric[col].mean())))
    return pd.DataFrame(rows, columns=["Metric", "Value"])


def write_excel_report(
    path: Path,
    df: pd.DataFrame,
    summary: pd.DataFrame,
    date_column: str,
    primary_metric: str,
) -> None:
    overview = build_overview_table(df, date_column, primary_metric, summary)
    desc = numeric_descriptive(df)

    out = df.copy()
    if date_column in out.columns:
        out[date_column] = pd.to_datetime(out[date_column]).dt.strftime("%Y-%m-%d")

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        out.to_excel(writer, sheet_name="Input", index=False)
        summary.to_excel(writer, sheet_name="Quarterly", index=False)
        overview.to_excel(writer, sheet_name="Summary_stats", index=False)
        if not desc.empty:
            desc.to_excel(
                writer,
                sheet_name="Summary_stats",
                startrow=len(overview) + 3,
                index=True,
            )


def write_dashboard_png(
    path: Path,
    df: pd.DataFrame,
    summary: pd.DataFrame,
    date_column: str,
    primary_metric: str,
) -> None:
    col_sum = f"{primary_metric}_sum"
    if col_sum not in summary.columns:
        raise SystemExit(f"No {col_sum!r} in summary; pick another --metric.")

    order = summary.sort_values(["year", "quarter"])
    periods = order["period"].tolist()
    y_primary = order[col_sum].tolist()

    numeric = df.select_dtypes(include=["number"])
    secondary = next((c for c in numeric.columns if c != primary_metric), None)

    fig = plt.figure(figsize=(14, 11), constrained_layout=True)
    gs = fig.add_gridspec(3, 2, height_ratios=[1.15, 1.05, 1.2])
    fig.suptitle("Quarterly dashboard", fontsize=15, fontweight="bold")

    ax_line = fig.add_subplot(gs[0, :])
    ax_line.plot(periods, y_primary, marker="o", linewidth=2.2, markersize=8, color="#2563eb")
    ax_line.fill_between(range(len(periods)), y_primary, alpha=0.12, color="#2563eb")
    ax_line.set_title(f"Trend — {primary_metric} total per quarter")
    ax_line.set_xlabel("Quarter")
    ax_line.set_ylabel(f"{primary_metric} (sum)")
    ax_line.grid(True, alpha=0.35)
    plt.setp(ax_line.xaxis.get_majorticklabels(), rotation=35, ha="right")

    if secondary and len(order):
        sec_sum = f"{secondary}_sum"
        if sec_sum in order.columns:
            ax2 = ax_line.twinx()
            y2 = order[sec_sum].tolist()
            ax2.plot(
                periods,
                y2,
                marker="s",
                linewidth=1.8,
                markersize=6,
                color="#ea580c",
                alpha=0.9,
                linestyle="--",
            )
            ax2.set_ylabel(f"{secondary} (sum)", color="#ea580c")
            ax2.tick_params(axis="y", labelcolor="#ea580c")

    ax_bar = fig.add_subplot(gs[1, 0])
    idx = range(len(periods))
    ax_bar.barh(idx, y_primary, color="#64748b", height=0.65)
    ax_bar.set_yticks(idx)
    ax_bar.set_yticklabels(periods, fontsize=9)
    ax_bar.invert_yaxis()
    ax_bar.set_xlabel(f"{primary_metric} (sum)")
    ax_bar.set_title("Quarter totals (bars)")

    ax_kpi = fig.add_subplot(gs[1, 1])
    ax_kpi.axis("off")
    overview = build_overview_table(df, date_column, primary_metric, summary)
    kpi_text = overview.astype(str).to_string(index=False)
    ax_kpi.set_title("Summary stats")
    ax_kpi.text(
        0.02,
        0.98,
        kpi_text,
        transform=ax_kpi.transAxes,
        va="top",
        ha="left",
        family="monospace",
        fontsize=8.5,
        linespacing=1.35,
    )

    ax_tbl = fig.add_subplot(gs[2, :])
    ax_tbl.axis("off")
    sum_cols = ["period"] + sorted(c for c in summary.columns if c.endswith("_sum"))
    sum_cols = [c for c in sum_cols if c in summary.columns]
    tbl = order[sum_cols].copy()
    for c in tbl.columns:
        if c != "period" and pd.api.types.is_numeric_dtype(tbl[c]):
            tbl[c] = tbl[c].map(lambda v: f"{float(v):,.2f}")
    ax_tbl.set_title("Quarterly sums (all numeric metrics)")
    table = ax_tbl.table(
        cellText=tbl.values,
        colLabels=tbl.columns.tolist(),
        loc="center",
        cellLoc="right",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.05, 1.35)
    for j in range(len(tbl.columns)):
        table[(0, j)].set_facecolor("#e2e8f0")

    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="CSV → Excel report + PNG dashboard")
    parser.add_argument(
        "csv_path",
        type=Path,
        help="Path to CSV file",
    )
    parser.add_argument(
        "--date-column",
        default="date",
        help="Name of the date column (default: date)",
    )
    parser.add_argument(
        "--metric",
        default=None,
        help="Numeric column for the main trend (default: first numeric column)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("reports"),
        help="Output directory for report.xlsx and dashboard.png",
    )
    args = parser.parse_args()

    if not args.csv_path.is_file():
        raise SystemExit(f"File not found: {args.csv_path}")

    df = load_csv(args.csv_path, args.date_column)
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    metric = args.metric or (numeric_cols[0] if numeric_cols else None)
    if not metric:
        raise SystemExit("No numeric column for --metric.")
    if metric not in df.columns:
        raise SystemExit(f"Unknown metric {metric!r}. Numeric columns: {numeric_cols}")

    summary = quarterly_summary(df, args.date_column)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = args.out_dir / "report.xlsx"
    png_path = args.out_dir / "dashboard.png"

    write_excel_report(xlsx_path, df, summary, args.date_column, metric)
    write_dashboard_png(png_path, df, summary, args.date_column, metric)

    print(f"Wrote {xlsx_path}")
    print(f"Wrote {png_path}")


if __name__ == "__main__":
    main()
