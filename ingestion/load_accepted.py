"""
load_accepted.py

What: Loads new monthly loan files from data/landing/ into raw.accepted_loans.
Why:  raw.load_log remembers loaded files, so re-running never duplicates rows.
Run:  python ingestion/load_accepted.py   (from the project folder, with .venv active)
"""

import csv
import logging
import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from psycopg2 import sql

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LANDING_DIR = PROJECT_ROOT / "data" / "landing"
TABLE = sql.Identifier("raw", "accepted_loans")

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
logger = logging.getLogger(__name__)


def connect():
    """Open a database connection using the values in .env."""
    load_dotenv(PROJECT_ROOT / ".env")
    connection = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    connection.set_client_encoding("UTF8")
    return connection


def read_header(file_path: Path) -> list[str]:
    """Return the column names from the first line of a CSV file."""
    with open(file_path, encoding="utf-8", newline="") as file:
        return next(csv.reader(file))


def create_load_log(cursor) -> None:
    """Create the raw schema and the load log, if missing."""
    cursor.execute("CREATE SCHEMA IF NOT EXISTS raw")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS raw.load_log (
            file_name text PRIMARY KEY,
            row_count integer NOT NULL,
            loaded_at timestamptz NOT NULL DEFAULT now()
        )
    """)


def create_tables(cursor, columns: list[str]) -> None:
    """Create the loans table and the load log, if missing."""
    create_load_log(cursor)

    # Every column is text: raw keeps the source as it is, staging fixes types.
    column_list = sql.SQL(", ").join(
        sql.SQL("{} text").format(sql.Identifier(name)) for name in columns
    )
    cursor.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(TABLE, column_list))



def get_loaded_files(cursor) -> set[str]:
    """Return the names of files that are already loaded."""
    cursor.execute("SELECT file_name FROM raw.load_log")
    return {row[0] for row in cursor.fetchall()}


def load_file(cursor, file_path: Path) -> int:
    """Copy one file into the table, write its log row, and return the row count."""
    column_list = sql.SQL(", ").join(map(sql.Identifier, read_header(file_path)))
    copy_command = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT csv, HEADER true)").format(
        TABLE, column_list
    )

    with open(file_path, encoding="utf-8", newline="") as file:
        cursor.copy_expert(copy_command.as_string(cursor), file)
    row_count = cursor.rowcount

    cursor.execute(
        "INSERT INTO raw.load_log (file_name, row_count) VALUES (%s, %s)",
        (file_path.name, row_count),
    )
    return row_count


def main() -> None:
    """Load every monthly file that is not in the load log yet."""
    files = sorted(LANDING_DIR.glob("accepted_*.csv"))
    if not files:
        raise FileNotFoundError(f"No monthly files in {LANDING_DIR}. Run split_loans.py first.")

    connection = connect()
    try:
        # "with connection" = one transaction: all of it is saved, or none of it.
        with connection, connection.cursor() as cursor:
            create_tables(cursor, read_header(files[0]))
            loaded = get_loaded_files(cursor)

        new_files = [file for file in files if file.name not in loaded]
        logger.info("Found %s files, %s are new", len(files), len(new_files))

        for file_path in new_files:
            with connection, connection.cursor() as cursor:
                row_count = load_file(cursor, file_path)
            logger.info("Loaded %s (%s rows)", file_path.name, f"{row_count:,}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()