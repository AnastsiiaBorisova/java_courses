#!/usr/bin/env python3
"""Load weekly wins/losses from CSV, print win-rate summary, save bar chart PNG."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def _resolve_loss_column(columns: list[str]) -> str:
    lower = {c.lower().strip(): c for c in columns}
    if "loss" in lower:
        return lower["loss"]
    if "losses" in lower:
        return lower["losses"]
    raise ValueError(
        "CSV needs a loss column named 'loss' or 'losses'. "
        f"Found: {columns}"
    )


def load_weekly(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [str(c).strip() for c in df.columns]
    colmap = {c.lower(): c for c in df.columns}
    for need in ("week", "wins"):
        if need not in colmap:
            raise ValueError(
                f"Missing required column {need!r}. Columns: {list(df.columns)}"
            )
    wcol, wins_col = colmap["week"], colmap["wins"]
    lcol = _resolve_loss_column(list(df.columns))
    out = pd.DataFrame(
        {
            "week": df[wcol].astype(str).str.strip(),
            "wins": pd.to_numeric(df[wins_col], errors="coerce"),
            "loss": pd.to_numeric(df[lcol], errors="coerce"),
        }
    )
    if out["wins"].isna().any() or out["loss"].isna().any():
        bad = out[out["wins"].isna() | out["loss"].isna()]
        raise ValueError(f"Non-numeric wins/loss values in rows:\n{bad}")
    out["total"] = out["wins"] + out["loss"]
    if (out["total"] <= 0).any():
        bad = out[out["total"] <= 0]
        raise ValueError(f"wins + loss must be > 0 for each row. Problem rows:\n{bad}")
    out["win_rate"] = out["wins"] / out["total"]
    return out


def print_summary(df: pd.DataFrame) -> None:
    print("Win / loss summary by week")
    print("-" * 50)
    for _, r in df.iterrows():
        print(
            f"  {r['week']}: wins={int(r['wins'])}, loss={int(r['loss'])}, "
            f"win rate={r['win_rate']:.1%}"
        )
    overall_w = int(df["wins"].sum())
    overall_l = int(df["loss"].sum())
    tot = overall_w + overall_l
    overall_rate = overall_w / tot if tot else 0.0
    print("-" * 50)
    print(
        f"  Overall: wins={overall_w}, loss={overall_l}, win rate={overall_rate:.1%}"
    )


def write_bar_chart(data: pd.DataFrame, out_png: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 5))
    x = range(len(data))
    ax.bar(x, data["win_rate"] * 100.0, color="#2563eb", edgecolor="#1e40af", linewidth=0.6)
    ax.set_xticks(list(x))
    ax.set_xticklabels(data["week"].tolist())
    ax.set_xlabel("Week")
    ax.set_ylabel("Win rate (%)")
    ax.set_ylim(0, 100)
    ax.set_title("Win rate by week")
    ax.grid(axis="y", alpha=0.35)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Weekly win rate from CSV (week, wins, loss) → console summary + bar chart PNG."
    )
    parser.add_argument(
        "csv_path",
        type=Path,
        nargs="?",
        default=Path("ratios.csv"),
        help="CSV with columns week, wins, loss (default: ratios.csv)",
    )
    parser.add_argument(
        "--out-png",
        type=Path,
        default=Path("reports/ratios_dashboard.png"),
        help="Output PNG path (default: reports/ratios_dashboard.png)",
    )
    args = parser.parse_args()
    path = args.csv_path.resolve()
    if not path.is_file():
        raise SystemExit(f"File not found: {path}")

    df = load_weekly(path)
    print_summary(df)
    out_png = args.out_png.resolve()
    write_bar_chart(df, out_png)
    print(f"Wrote chart: {out_png}")


if __name__ == "__main__":
    main()
