# API Tests (Python) — Cursor Learning Project

Small project to practice writing and running **API tests** in Python using **pytest** + **requests**.

## What’s inside
- `ratios_dashboard.py`: CSV with **week / wins / loss** → console summary + **bar chart** (win rate %) saved as PNG
- `activity_dashboard.py`: **steps + win/loss** in one CSV → weekly summary CSV + **bar-chart dashboard** PNG
- `tests/test_jsonplaceholder_posts.py`: example tests against `https://jsonplaceholder.typicode.com`
- `tests/test_httpbin.py`: example tests against `https://httpbin.org`
- `tests/conftest.py`: shared fixtures (base URLs + `requests.Session`)

## Setup
Create a virtual environment (recommended) and install dependencies:

```bash
cd api-tests-cursor
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

On macOS with Homebrew Python, use a venv (as above). If `pip` is not found, use `python3 -m pip` after activating the venv.

## Run tests

```bash
pytest
```

Run with extra output:

```bash
pytest -vv
```

## Combined activity dashboard (steps + win/loss)

`activity_dashboard.py` loads a CSV with **daily step counts** and **win/loss** outcomes, computes **weekly step totals** (and averages), **win/loss counts and ratios per week**, merges them into one table, exports a **CSV**, and saves a **PNG** with two **bar charts** (weekly steps; stacked wins vs losses per week).

### CSV format

- **Date:** `date`, `day`, or `dt`
- **Steps:** `steps`, `step_count`, `count`, or `value`
- **Outcome:** `outcome` — `win` / `loss` (same aliases as `win_loss_dashboard.py`, e.g. `W`/`L`, `1`/`0`)
- **Optional:** `segment` (stored in raw data; weekly summary focuses on steps + W/L)

Sample (**four ISO weeks**, 28 rows): `data/activity_4weeks.csv`.

### Run

```bash
python activity_dashboard.py
```

Defaults: read `data/activity_4weeks.csv`, write `reports/activity_dashboard_summary.csv` and `reports/activity_dashboard.png`.

```bash
python activity_dashboard.py -i data/activity_4weeks.csv -o reports/my_summary.csv -c reports/my_dashboard.png
```

## Weekly win rate bar chart (`ratios_dashboard.py`)

Reads a CSV with columns **`week`**, **`wins`**, and **`loss`** (or **`losses`**). For each row, **win rate** = `wins / (wins + loss)`. Prints a short summary, then saves a **bar chart** (x = week, y = win rate 0–100%) as a PNG.

### CSV format

- **`week`**: label for the period (e.g. `Week 1`, `2025-W01`)
- **`wins`**, **`loss`**: non-negative integers; `wins + loss` must be &gt; 0 on every row

Sample: **`ratios.csv`** in this folder (four weeks).

### Run

```bash
cd api-tests-cursor
source .venv/bin/activate   # if you use a venv
python ratios_dashboard.py
```

Defaults: read **`ratios.csv`**, write **`reports/ratios_dashboard.png`**.

```bash
python ratios_dashboard.py path/to/data.csv --out-png reports/my_chart.png
```

## Weekly step chart (CSV → summary + PNG)

`steps_analysis.py` (same behavior as `weekly_steps.py`) reads a CSV with daily step counts, aggregates **ISO calendar weeks**, writes a summary CSV, and saves a **bar chart** of weekly totals.

### CSV format

- A **date** column: `date`, `day`, or `dt`
- A **steps** column: `steps`, `step_count`, `count`, or `value`

Example: `steps.csv` in this folder (four ISO weeks of sample data).

### Run

From `api-tests-cursor` (with the venv activated):

```bash
python steps_analysis.py
```

Defaults: read `steps.csv`, write `weekly_steps_summary.csv` and `weekly_steps_chart.png` in the current directory.

Custom paths:

```bash
python steps_analysis.py -i data/my_steps.csv -o reports/summary.csv -c reports/chart.png
```

(`python weekly_steps.py` works the same.)

Dependencies are already listed in `requirements.txt` (`pandas`, `matplotlib`).

## Win/loss ratios → summary CSV + dashboard PNG

`win_loss_dashboard.py` reads rows with **win** or **loss** outcomes, computes **win/loss ratios** (overall, by optional `segment`, by **ISO week** and **calendar month** when `date` is present), exports a **CSV summary**, and saves a **PNG** chart (pie, KPI text, segment bars, weekly or monthly trend).

### CSV format

- **`outcome`** (required): `win` / `loss` (also accepts e.g. `W`, `L`, `1`/`0`, `pass` / `fail`).
- **`date`** (optional): enables weekly + monthly breakdown rows and the trend panel.
- **`segment`** (optional): enables per-segment ratios and bars.

Sample file with **four ISO weeks** (28 daily rows): `data/win_loss_4weeks.csv`. A longer multi-month example: `data/sample_win_loss.csv`.

### Run

With the venv activated, from `api-tests-cursor`:

```bash
python win_loss_dashboard.py
```

Defaults: read `data/win_loss_4weeks.csv`, write `reports/win_loss_summary.csv` and `reports/win_loss_dashboard.png`.

Custom paths:

```bash
python win_loss_dashboard.py data/sample_win_loss.csv --out-dir reports
python win_loss_dashboard.py --out-csv reports/my_summary.csv --out-png reports/my_dashboard.png
```

Column overrides: `--outcome-col`, `--date-col ""` (no dates / no time breakdowns), `--segment-col ""` (no segment breakdown).

## Notes
- These tests call **public demo APIs**. If you’re offline or the service is down, tests may fail.
- To point tests to your own API later, update `BASE_URL` in `tests/conftest.py` (or add env var support).

