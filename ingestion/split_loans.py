"""
split_loans.py

What: Splits the accepted loans file into one CSV per issue month in data/landing/.
Why:  Banks receive data in batches. Monthly files let the loader load only new months.
Run:  python ingestion/split_loans.py   (from the project folder, with .venv active)
"""

import logging
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_FILE = PROJECT_ROOT / "data" / "download" / "Loan_status_2007-2020Q3.gzip"
LANDING_DIR = PROJECT_ROOT / "data" / "landing"
CHUNK_SIZE = 100_000
EXPECTED_SKIPPED_ROWS = 1  # the title line found during profiling

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
logger = logging.getLogger(__name__)


def remove_old_files() -> None:
    """Delete earlier monthly files, because we append and must not duplicate rows."""
    for old_file in LANDING_DIR.glob("accepted_*.csv"):
        old_file.unlink()


def split_file() -> tuple[int, int, int]:
    """Write the monthly files. Return (rows read, rows written, files created)."""
    rows_read = 0
    rows_written = 0
    created_files = set()

    # The file is plain CSV despite its name. Text types keep every value unchanged.
    reader = pd.read_csv(
        SOURCE_FILE,
        compression=None,
        dtype=str,
        keep_default_na=False,
        chunksize=CHUNK_SIZE,
    )
    for chunk in reader:
        rows_read += len(chunk)
        issue_month = pd.to_datetime(chunk["issue_d"], format="%b-%Y", errors="coerce")

        # groupby drops rows without a date, such as the title line.
        for month, loans in chunk.groupby(issue_month.dt.strftime("%Y_%m")):
            target_file = LANDING_DIR / f"accepted_{month}.csv"
            is_new_file = target_file not in created_files
            loans.to_csv(target_file, mode="a", header=is_new_file, index=False)
            created_files.add(target_file)
            rows_written += len(loans)

        logger.info("Read %s rows so far", f"{rows_read:,}")

    return rows_read, rows_written, len(created_files)


def main() -> None:
    """Split the file, then check that no loans were lost."""
    LANDING_DIR.mkdir(parents=True, exist_ok=True)
    remove_old_files()

    rows_read, rows_written, file_count = split_file()
    skipped = rows_read - rows_written
    logger.info("Read %s, wrote %s, skipped %s, files %s", rows_read, rows_written, skipped, file_count)

    if skipped != EXPECTED_SKIPPED_ROWS:
        raise RuntimeError(f"Expected {EXPECTED_SKIPPED_ROWS} skipped row, found {skipped}.")


if __name__ == "__main__":
    main()