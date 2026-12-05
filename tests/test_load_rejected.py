"""
test_load_rejected.py
What: Tests for the rejected applications loader.
Run:  pytest -v
"""

import gzip

import pytest
from psycopg2 import sql

import load_rejected

TEST_TABLE = sql.Identifier("raw", "test_rejected_applications")
COLUMNS = ["Amount Requested", "State"]


@pytest.fixture(autouse=True)
def use_test_table(monkeypatch):
    monkeypatch.setattr(load_rejected, "TABLE", TEST_TABLE)


@pytest.fixture
def rejected_file(tmp_path):
    path = tmp_path / "test_rejected.csv.gz"
    with gzip.open(path, "wt", encoding="utf-8", newline="") as file:
        file.write("Amount Requested,State\n1000,TX\n2000,NY\n")
    return path


def test_read_header_from_gzip(rejected_file):
    assert load_rejected.read_header(rejected_file) == COLUMNS


def test_load_file_loads_rows_and_writes_log(cursor, rejected_file):
    load_rejected.create_load_log(cursor)
    load_rejected.create_table(cursor, COLUMNS)

    assert load_rejected.load_file(cursor, rejected_file, COLUMNS) == 2
    assert rejected_file.name in load_rejected.get_loaded_files(cursor)