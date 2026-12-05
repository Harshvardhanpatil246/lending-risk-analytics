"""
test_load_accepted.py
What: Tests for the monthly accepted loans loader.
Run:  pytest -v
"""

import psycopg2
import pytest
from psycopg2 import sql

import load_accepted

TEST_TABLE = sql.Identifier("raw", "test_accepted_loans")
# Year 2099 never clashes with a real file name in the load log.
FILE_NAME = "accepted_2099_01.csv"


@pytest.fixture(autouse=True)
def use_test_table(monkeypatch):
    """Point the loader at a test table so real data is never touched."""
    monkeypatch.setattr(load_accepted, "TABLE", TEST_TABLE)


@pytest.fixture
def loan_file(tmp_path):
    """Make a tiny monthly file with 2 loans."""
    path = tmp_path / FILE_NAME
    path.write_text("id,loan_amnt\n1,1000\n2,2000\n", encoding="utf-8")
    return path


def count_rows(cursor) -> int:
    cursor.execute(sql.SQL("SELECT count(*) FROM {}").format(TEST_TABLE))
    return cursor.fetchone()[0]


def test_read_header(loan_file):
    assert load_accepted.read_header(loan_file) == ["id", "loan_amnt"]


def test_load_file_loads_rows_and_writes_log(cursor, loan_file):
    load_accepted.create_tables(cursor, ["id", "loan_amnt"])

    assert load_accepted.load_file(cursor, loan_file) == 2
    assert count_rows(cursor) == 2
    cursor.execute("SELECT row_count FROM raw.load_log WHERE file_name = %s", (FILE_NAME,))
    assert cursor.fetchone()[0] == 2


def test_broken_file_leaves_nothing_behind(cursor, tmp_path):
    bad_file = tmp_path / FILE_NAME
    # The second row has one value too many.
    bad_file.write_text("id,loan_amnt\n1,1000\n2,2000,oops\n", encoding="utf-8")
    load_accepted.create_tables(cursor, ["id", "loan_amnt"])
    cursor.execute("SAVEPOINT before_load")

    with pytest.raises(psycopg2.DataError):
        load_accepted.load_file(cursor, bad_file)
    cursor.execute("ROLLBACK TO SAVEPOINT before_load")

    assert count_rows(cursor) == 0
    assert FILE_NAME not in load_accepted.get_loaded_files(cursor)


class NoCommitConnection:
    """Behaves like a connection, but never saves or closes."""

    def __init__(self, real):
        self.real = real

    def cursor(self):
        return self.real.cursor()

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def close(self):
        pass


def test_running_twice_does_not_duplicate(monkeypatch, connection, cursor, loan_file):
    monkeypatch.setattr(load_accepted, "LANDING_DIR", loan_file.parent)
    monkeypatch.setattr(load_accepted, "connect", lambda: NoCommitConnection(connection))

    load_accepted.main()
    load_accepted.main()

    assert count_rows(cursor) == 2