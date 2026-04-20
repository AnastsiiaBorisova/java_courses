#!/usr/bin/env python3
"""Load outcome rows (win/loss), summarize ratios, export CSV summary + PNG dashboard."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

WIN_TOKENS = frozenset(
    {"win", "w", "yes", "y", "1", "true", "t", "pass", "success", "won"}
)
LOSS_TOKENS = frozenset(
    {"loss", "lose", "l", "no", "n", "0", "false", "f", "fail", "failed", "lost"}
)


def _norm_token(raw: object) -> str | None:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    s = str(raw).strip().lower()
    if not s:
        return None
    if s in WIN_TOKENS:
        return "win"
    if s in LOSS_TOKENS:
        return "loss"
    s2 = re.sub(r"[^a-z0-9]+", "", s)
    if s2 in WIN_TOKENS:
        return "win"
    if s2 in LOSS_TOKENS:
        return "loss"
    return None


normalize_outcome = _norm_token


def load_outcomes(
    path: Path,
    outcome_col: str = "outcome",
    date_col: str | None = "date",
    segment_col: str | None = "segment",
) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    if outcome_col not in df.columns:
        raise ValueError(
            f"Missing outcome column {outcome_col!r}. Columns: {list(df.columns)}"
        )
    out = pd.DataFrame({"outcome_raw": df[outcome_col]})
    if date_col and date_col in df.columns:
        out["date"] = pd.to_datetime(df[date_col], errors="coerce")
    else:
        out["date"] = pd.NaT
    if segment_col and segment_col in df.columns:
        out["segment"] = df[segment_col].astype(str).str.strip()
    else:
        out["segment"] = ""
    out["outcome"] = out["outcome_raw"].map(normalize_outcome)
    out = out.dropna(subset=["outcome"])
    if out.empty:
        raise ValueError("No valid win/loss rows after parsing outcomes.")
    return out.reset_index(drop=True)


def ratio_row(label: str, wins: int, losses: int) -> dict:
    total = wins + losses
    return {
        "group": label,
        "wins": wins,
        "losses": losses,
        "total": total,
        "win_ratio": round(wins / total, 4) if total else 0.0,
        "loss_ratio": round(losses / total, 4) if total else 0.0,
    }


def summarize_ratios(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    w = int((df["outcome"] == "win").sum())
    l = int((df["outcome"] == "loss").sum())
    rows.append(ratio_row("overall", w, l))

    if df["segment"].ne("").any():
        for seg, part in df[df["segment"].ne("")].groupby("segment", sort=True):
            rows.append(
                ratio_row(
                    f"segment:{seg}",
                    int((part["outcome"] == "win").sum()),
                    int((part["outcome"] == "loss").sum()),
                )
            )

    if df["date"].notna().any():
        df2 = df.dropna(subset=["date"]).copy()
        iso = df2["date"].dt.isocalendar()
        df2 = df2.assign(_iy=iso.year.astype(int), _iw=iso.week.astype(int))
        for (_y, _w), part in df2.groupby(["_iy", "_iw"], sort=True):
            rows.append(
                ratio_row(
                    f"week:{int(_y)}-W{int(_w):02d}",
                    int((part["outcome"] == "win").sum()),
                    int((part["outcome"] == "loss").sum()),
                )
            )
        df2 = df.dropna(subset=["date"]).copy()
        df2["period"] = df2["date"].dt.to_period("M").astype(str)
        for period, part in df2.groupby("period", sort=True):
            rows.append(
                ratio_row(
                    f"month:{period}",
                    int((part["outcome"] == "win").sum()),
                    int((part["outcome"] == "loss").sum()),
                )
            )

    return pd.DataFrame(rows)


def write_dashboard_png(path: Path, summary: pd.DataFrame) -> None:
    overall = summary.loc[summary["group"] == "overall"].iloc[0]
    wins, losses = int(overall["wins"]), int(overall["losses"])
    seg_rows = summary[summary["group"].str.startswith("segment:")]
    week_rows = summary[summary["group"].str.startswith("week:")]
    month_rows = summary[summary["group"].str.startswith("month:")]
    trend_rows = week_rows if not week_rows.empty else month_rows
    trend_prefix = "week:" if not week_rows.empty else "month:"
    trend_title = "Win ratio by week" if trend_prefix == "week:" else "Win ratio by month"
    total = wins + losses
    baseline = wins / total if total else 0.0

    fig = plt.figure(figsize=(12, 9))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.15], hspace=0.35, wspace=0.3)
    fig.suptitle("Win / loss dashboard", fontsize=15, fontweight="bold", y=0.98)

    ax_pie = fig.add_subplot(gs[0, 0])
    if total > 0:
        ax_pie.pie(
            [wins, losses],
            labels=[f"Wins ({wins})", f"Losses ({losses})"],
            autopct="%1.1f%%",
            colors=["#16a34a", "#dc2626"],
            startangle=90,
        )
    ax_pie.set_title("Outcome mix")

    ax_kpi = fig.add_subplot(gs[0, 1])
    ax_kpi.axis("off")
    lines = [
        f"Total decisions: {total}",
        f"Wins: {wins}  |  Losses: {losses}",
        f"Win ratio: {overall['win_ratio']:.2%}",
        f"Loss ratio: {overall['loss_ratio']:.2%}",
    ]
    ax_kpi.text(
        0.05,
        0.95,
        "\n".join(lines),
        transform=ax_kpi.transAxes,
        va="top",
        ha="left",
        fontsize=12,
        family="monospace",
        linespacing=1.5,
    )
    ax_kpi.set_title("Summary")

    has_seg = not seg_rows.empty
    has_trend = not trend_rows.empty

    if has_seg and has_trend:
        ax_seg = fig.add_subplot(gs[1, 0])
        ax_trend = fig.add_subplot(gs[1, 1])
    elif has_seg:
        ax_seg = fig.add_subplot(gs[1, :])
        ax_trend = None
    elif has_trend:
        ax_seg = None
        ax_trend = fig.add_subplot(gs[1, :])
    else:
        ax_hint = fig.add_subplot(gs[1, :])
        ax_hint.axis("off")
        ax_hint.text(
            0.5,
            0.5,
            "Add date and/or segment columns for breakdown charts.",
            ha="center",
            va="center",
            fontsize=11,
            color="#64748b",
        )
        ax_seg = ax_trend = None

    if ax_seg is not None and has_seg:
        labels = [r["group"].replace("segment:", "") for _, r in seg_rows.iterrows()]
        wr = seg_rows["win_ratio"].tolist()
        x = range(len(labels))
        ax_seg.bar(x, wr, color="#2563eb", edgecolor="#1e40af", linewidth=0.5)
        ax_seg.set_xticks(list(x))
        ax_seg.set_xticklabels(labels, rotation=25, ha="right")
        ax_seg.set_ylim(0, 1)
        ax_seg.set_ylabel("Win ratio")
        ax_seg.set_title("Win ratio by segment")
        if total:
            ax_seg.axhline(baseline, color="#64748b", linestyle="--", linewidth=1)

    if ax_trend is not None and has_trend:
        order = trend_rows.sort_values("group")
        tlabels = [r["group"].replace(trend_prefix, "") for _, r in order.iterrows()]
        twr = order["win_ratio"].tolist()
        tx = range(len(tlabels))
        ax_trend.plot(tx, twr, marker="o", linewidth=2, markersize=7, color="#0d9488")
        ax_trend.set_xticks(list(tx))
        ax_trend.set_xticklabels(tlabels, rotation=35, ha="right")
        ax_trend.set_ylim(0, 1)
        ax_trend.set_ylabel("Win ratio")
        ax_trend.set_title(trend_title)
        ax_trend.grid(True, alpha=0.35)
        if total:
            ax_trend.axhline(baseline, color="#64748b", linestyle="--", linewidth=1)

    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Summarize win/loss ratios from CSV and export summary + dashboard PNG."
    )
    parser.add_argument(
        "csv_path",
        type=Path,
        nargs="?",
        default=Path("data/win_loss_4weeks.csv"),
        help="CSV with an outcome column (default: data/win_loss_4weeks.csv)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("reports"),
        help="Directory for win_loss_summary.csv and win_loss_dashboard.png",
    )
    parser.add_argument(
        "--out-csv",
        type=Path,
        default=None,
        help="Override summary CSV path (default: <out-dir>/win_loss_summary.csv)",
    )
    parser.add_argument(
        "--out-png",
        type=Path,
        default=None,
        help="Override dashboard PNG path (default: <out-dir>/win_loss_dashboard.png)",
    )
    parser.add_argument(
        "--outcome-col",
        default="outcome",
        help="Column name for win/loss values (default: outcome)",
    )
    parser.add_argument(
        "--date-col",
        default="date",
        help="Date column for monthly breakdown; omit with '' to skip (default: date)",
    )
    parser.add_argument(
        "--segment-col",
        default="segment",
        help="Segment column for breakdown; omit with '' to skip (default: segment)",
    )
    args = parser.parse_args()

    path = args.csv_path.resolve()
    if not path.is_file():
        raise SystemExit(f"File not found: {path}")

    date_c = args.date_col if args.date_col else None
    seg_c = args.segment_col if args.segment_col else None

    df = load_outcomes(path, args.outcome_col, date_c, seg_c)
    summary = summarize_ratios(df)

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.out_csv or (out_dir / "win_loss_summary.csv")
    png_path = args.out_png or (out_dir / "win_loss_dashboard.png")

    summary.to_csv(csv_path, index=False)
    write_dashboard_png(png_path, summary)

    print(f"Loaded {len(df)} outcome rows from {path}")
    print(f"Wrote summary: {csv_path}")
    print(f"Wrote dashboard: {png_path}")


if __name__ == "__main__":
    main()
