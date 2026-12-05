"""
conftest.py
What: Shared test setup.
Why:  Every test gets a database cursor, and all its changes are undone.
"""

import pytest

from load_accepted import connect


@pytest.fixture
def connection():
    """Give a real connection, then roll back so nothing is saved."""
    conn = connect()
    yield conn
    conn.rollback()
    conn.close()


@pytest.fixture
def cursor(connection):
    """Give a cursor inside the same rolled-back transaction."""
    with connection.cursor() as cur:
        yield cur