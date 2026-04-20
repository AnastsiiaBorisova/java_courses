# API Tests (Python) — Cursor Learning Project

Small project to practice writing and running **API tests** in Python using **pytest** + **requests**.

## What’s inside
- `tests/test_jsonplaceholder_posts.py`: example tests against `https://jsonplaceholder.typicode.com`
- `tests/test_httpbin.py`: example tests against `https://httpbin.org`
- `tests/conftest.py`: shared fixtures (base URLs + `requests.Session`)

## Setup
Create a virtual environment (recommended) and install dependencies:

```bash
cd api-tests-cursor
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run tests

```bash
pytest
```

Run with extra output:

```bash
pytest -vv
```

## Weekly step chart (CSV → summary + PNG)

`weekly_steps.py` reads a CSV with daily step counts, aggregates **ISO calendar weeks**, writes a summary CSV, and saves a **bar chart** of weekly totals.

### CSV format

- A **date** column: `date`, `day`, or `dt`
- A **steps** column: `steps`, `step_count`, `count`, or `value`

Example: `steps.csv` in this folder (four ISO weeks of sample data).

### Run

From `api-tests-cursor` (with the venv activated):

```bash
python weekly_steps.py
```

Defaults: read `steps.csv`, write `weekly_steps_summary.csv` and `weekly_steps_chart.png` in the current directory.

Custom paths:

```bash
python weekly_steps.py -i data/my_steps.csv -o reports/summary.csv -c reports/chart.png
```

Dependencies are already listed in `requirements.txt` (`pandas`, `matplotlib`).

## Notes
- These tests call **public demo APIs**. If you’re offline or the service is down, tests may fail.
- To point tests to your own API later, update `BASE_URL` in `tests/conftest.py` (or add env var support).

