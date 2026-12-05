"""
load_rejected.py

What: Loads rejected applications into raw.rejected_applications.
Why:  Approval rate needs the people who were rejected too.
Run:  python ingestion/load_rejected.py
"""

import csv
import gzip
import logging
from pathlib import Path

from psycopg2 import sql

from load_accepted import PROJECT_ROOT, connect, create_load_log, get_loaded_files

REJECTED_FILE = PROJECT_ROOT / "data" / "download" / "rejected_2007_to_2018Q4.csv.gz"
TABLE = sql.Identifier("raw", "rejected_applications")

logger = logging.getLogger(__name__)


def open_gzip(file_path: Path):
    """Open a .gz file as text, without unzipping it to disk."""
    return gzip.open(file_path, "rt", encoding="utf-8", newline="")


def read_header(file_path: Path) -> list[str]:
    """Return the column names from the first line of the file."""
    with open_gzip(file_path) as file:
        return next(csv.reader(file))


def create_table(cursor, columns: list[str]) -> None:
    """Create the rejected applications table, if missing."""
    # Raw keeps source names and text values; staging cleans them later.
    column_list = sql.SQL(", ").join(
        sql.SQL("{} text").format(sql.Identifier(name)) for name in columns
    )
    cursor.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(TABLE, column_list))


def load_file(cursor, file_path: Path, columns: list[str]) -> int:
    """Copy the file into the table, write its log row, and return the row count."""
    copy_command = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT csv, HEADER true)").format(
        TABLE, sql.SQL(", ").join(map(sql.Identifier, columns))
    )
    with open_gzip(file_path) as file:
        cursor.copy_expert(copy_command.as_string(cursor), file)
    row_count = cursor.rowcount

    cursor.execute(
        "INSERT INTO raw.load_log (file_name, row_count) VALUES (%s, %s)",
        (file_path.name, row_count),
    )
    return row_count


def main() -> None:
    """Load the rejected file, unless the load log already has it."""
    if not REJECTED_FILE.exists():
        raise FileNotFoundError(f"{REJECTED_FILE} not found. Run the download script first.")

    columns = read_header(REJECTED_FILE)
    connection = connect()
    try:
        # One transaction: table rows and log row are saved together, or not at all.
        with connection, connection.cursor() as cursor:
            create_load_log(cursor)
            create_table(cursor, columns)

            if REJECTED_FILE.name in get_loaded_files(cursor):
                logger.info("%s is already loaded, skipping", REJECTED_FILE.name)
                return

            logger.info("Loading %s (takes a few minutes)", REJECTED_FILE.name)
            row_count = load_file(cursor, REJECTED_FILE, columns)

        logger.info("Loaded %s rows", f"{row_count:,}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()