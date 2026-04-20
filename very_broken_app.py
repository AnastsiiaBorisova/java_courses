#!/usr/bin/env python3
"""
DataFlow Analytics — daily ETL: FTP CSVs + optional API enrichment, Postgres load, summary email.
"""

from __future__ import annotations

import csv
import json
import logging
import sys
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from email.mime.text import MIMEText
from ftplib import FTP, error_perm
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import psycopg2
import requests
import smtplib
from psycopg2.extras import execute_batch
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import (
    API_CONFIG,
    DATA_DIR,
    DATABASE_CONFIG,
    EMAIL_CONFIG,
    FTP_CONFIG,
    FTP_TIMEOUT_SEC,
    LOG_DIR,
    REQUEST_TIMEOUT_SEC,
)

REQUIRED_CSV_FIELDS = ("customer_id", "amount", "date", "category")
INSERT_SQL = """
    INSERT INTO customer_transactions (customer_id, amount, transaction_date, category)
    VALUES (%s, %s, %s, %s)
"""


@dataclass
class TransactionRecord:
    customer_id: str
    amount: Decimal
    transaction_date: str
    category: str


class DataFlowProcessor:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or Path(__file__).resolve().parent
        self.data_dir = self.base_dir / DATA_DIR
        self.log_dir = self.base_dir / LOG_DIR
        self.logger = self._setup_logging()
        self.processed_records = 0
        self.db_connection = None
        self._http = self._build_http_session()

    def _setup_logging(self) -> logging.Logger:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.log_dir / "app.log"
        logger = logging.getLogger(__name__)
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            fh = logging.FileHandler(log_path, encoding="utf-8")
            fh.setFormatter(
                logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
            )
            logger.addHandler(fh)
            ch = logging.StreamHandler(sys.stderr)
            ch.setFormatter(
                logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
            )
            logger.addHandler(ch)
        return logger

    def _build_http_session(self) -> requests.Session:
        session = requests.Session()
        retries = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=(502, 503, 504),
            allowed_methods=("GET", "HEAD"),
        )
        adapter = HTTPAdapter(max_retries=retries)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def connect_to_database(self) -> None:
        try:
            self.db_connection = psycopg2.connect(
                host=DATABASE_CONFIG["host"],
                database=DATABASE_CONFIG["database"],
                user=DATABASE_CONFIG["user"],
                password=DATABASE_CONFIG["password"],
                port=DATABASE_CONFIG["port"],
                connect_timeout=30,
            )
            self.logger.info("Database connection established")
        except psycopg2.Error:
            self.logger.exception("Database connection failed")
            raise

    def fetch_api_data(self, endpoint: str) -> Any:
        base = API_CONFIG["base_url"].rstrip("/") + "/"
        url = urljoin(base, endpoint.lstrip("/"))
        headers = {
            "Authorization": f"Bearer {API_CONFIG['api_key']}",
            "Content-Type": "application/json",
        }
        response = self._http.get(
            url,
            headers=headers,
            timeout=REQUEST_TIMEOUT_SEC,
        )
        response.raise_for_status()
        return response.json()

    def download_csv_files(self) -> list[Path]:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        downloaded: list[Path] = []
        ftp = FTP(timeout=FTP_TIMEOUT_SEC)
        try:
            ftp.connect(FTP_CONFIG["host"], FTP_CONFIG["port"])
            ftp.login(FTP_CONFIG["username"], FTP_CONFIG["password"])
            ftp.set_pasv(True)
            try:
                names = ftp.nlst()
            except error_perm as e:
                self.logger.error("FTP nlst failed: %s", e)
                raise
            csv_names = [n for n in names if n.lower().endswith(".csv")]
            for filename in csv_names:
                local_path = self.data_dir / Path(filename).name
                with open(local_path, "wb") as local_file:
                    ftp.retrbinary(f"RETR {filename}", local_file.write)
                downloaded.append(local_path)
                self.logger.info("Downloaded %s", filename)
        finally:
            try:
                ftp.quit()
            except Exception:
                ftp.close()
        return downloaded

    def _parse_row(self, row: dict[str, str], source: str) -> TransactionRecord | None:
        missing = [f for f in REQUIRED_CSV_FIELDS if f not in row or row[f] == ""]
        if missing:
            self.logger.warning(
                "%s: skipping row missing fields %s: %s",
                source,
                missing,
                row,
            )
            return None
        try:
            amount = Decimal(row["amount"].strip())
        except (InvalidOperation, AttributeError):
            self.logger.warning("%s: bad amount %r", source, row.get("amount"))
            return None
        return TransactionRecord(
            customer_id=row["customer_id"].strip(),
            amount=amount,
            transaction_date=row["date"].strip(),
            category=row["category"].strip(),
        )

    def process_csv_file(self, file_path: Path) -> list[TransactionRecord]:
        out: list[TransactionRecord] = []
        try:
            with open(file_path, newline="", encoding="utf-8") as csvfile:
                reader = csv.DictReader(csvfile)
                if reader.fieldnames:
                    fn = {f.strip() for f in reader.fieldnames if f}
                    req = set(REQUIRED_CSV_FIELDS)
                    if not req <= fn:
                        self.logger.error(
                            "%s: missing columns need %s have %s",
                            file_path,
                            sorted(req),
                            sorted(fn),
                        )
                        return out
                for row in reader:
                    rec = self._parse_row(
                        {k: (v or "") for k, v in row.items()},
                        str(file_path),
                    )
                    if rec:
                        out.append(rec)
                        self.processed_records += 1
        except OSError as e:
            self.logger.error("Cannot read %s: %s", file_path, e)
            raise
        return out

    def _records_from_api_payload(self, api_data: Any) -> list[TransactionRecord]:
        if isinstance(api_data, list):
            raw_rows = api_data
        elif isinstance(api_data, dict):
            raw_rows = None
            for key in ("data", "records", "results", "items"):
                v = api_data.get(key)
                if isinstance(v, list):
                    raw_rows = v
                    break
            if raw_rows is None:
                self.logger.info(
                    "API response has no list field (data/records/results/items); skipping merge"
                )
                return []
        else:
            self.logger.info(
                "API response type %s not merged", type(api_data).__name__
            )
            return []

        out: list[TransactionRecord] = []
        for item in raw_rows:
            if not isinstance(item, dict):
                continue
            row = {k: str(v) if v is not None else "" for k, v in item.items()}
            rec = self._parse_row(row, "api")
            if rec:
                out.append(rec)
                self.processed_records += 1
        return out

    def store_data(self, records: list[TransactionRecord]) -> None:
        if not self.db_connection:
            raise RuntimeError("No database connection")
        if not records:
            self.logger.info("No records to store")
            return

        cursor = self.db_connection.cursor()
        try:
            params = [
                (
                    r.customer_id,
                    r.amount,
                    r.transaction_date,
                    r.category,
                )
                for r in records
            ]
            execute_batch(cursor, INSERT_SQL, params, page_size=500)
            self.db_connection.commit()
            self.logger.info("Stored %d records", len(records))
        except Exception:
            self.db_connection.rollback()
            raise
        finally:
            cursor.close()

    def generate_report(self) -> dict[str, Any] | None:
        if not self.db_connection:
            return None
        cursor = self.db_connection.cursor()
        try:
            cursor.execute(
                """
                SELECT category, COUNT(*) AS transaction_count, SUM(amount) AS total_amount
                FROM customer_transactions
                GROUP BY category
                ORDER BY category
                """
            )
            results = cursor.fetchall()
        finally:
            cursor.close()

        report: dict[str, Any] = {
            "generated_at": datetime.now(tz=None).isoformat(),
            "total_processed": self.processed_records,
            "category_summary": [],
        }
        for row in results:
            total = row[2]
            report["category_summary"].append(
                {
                    "category": row[0],
                    "count": row[1],
                    "total": str(total) if total is not None else "0",
                }
            )
        return report

    def send_email_report(self, report: dict[str, Any]) -> None:
        if not EMAIL_CONFIG.get("recipient") or not EMAIL_CONFIG.get("sender"):
            self.logger.warning("Email sender/recipient not configured; skipping send")
            return

        msg = MIMEText(json.dumps(report, indent=2), "plain", "utf-8")
        msg["Subject"] = "Daily Data Processing Report"
        msg["From"] = EMAIL_CONFIG["sender"]
        msg["To"] = EMAIL_CONFIG["recipient"]

        server: smtplib.SMTP | None = None
        try:
            server = smtplib.SMTP(
                EMAIL_CONFIG["smtp_server"],
                EMAIL_CONFIG["smtp_port"],
                timeout=30,
            )
            server.starttls()
            user = EMAIL_CONFIG.get("username")
            pwd = EMAIL_CONFIG.get("password")
            if user:
                server.login(user, pwd or "")
            server.send_message(msg)
            self.logger.info("Report email sent successfully")
        finally:
            if server is not None:
                try:
                    server.quit()
                except Exception:
                    server.close()

    def run_daily_process(self) -> int:
        """Run pipeline; returns 0 on success, 1 on failure."""
        try:
            self.logger.info("Starting daily data processing")
            self.processed_records = 0

            self.connect_to_database()

            csv_files = self.download_csv_files()

            api_data = self.fetch_api_data("customer-data")
            api_records = self._records_from_api_payload(api_data)

            all_records: list[TransactionRecord] = []
            for csv_file in csv_files:
                all_records.extend(self.process_csv_file(csv_file))
            all_records.extend(api_records)
            if api_records:
                self.logger.info("Merged %d records from API", len(api_records))

            self.store_data(all_records)

            report = self.generate_report()
            if report:
                self.send_email_report(report)

            self.logger.info("Daily processing completed successfully")
            return 0
        except Exception:
            self.logger.exception("Daily processing failed")
            return 1
        finally:
            if self.db_connection:
                try:
                    self.db_connection.close()
                except Exception:
                    pass
                self.db_connection = None


def main() -> int:
    processor = DataFlowProcessor()
    return processor.run_daily_process()


if __name__ == "__main__":
    sys.exit(main())
