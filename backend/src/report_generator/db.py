import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from report_generator import config

SCHEMA_VERSION = 14
SCHEMA = """
CREATE TABLE contexts (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    project_url TEXT,
    project_page TEXT,
    context_urls TEXT,
    files TEXT NOT NULL,
    context_status TEXT NOT NULL,
    context_error TEXT,
    user_text_json TEXT,
    user_visuals_json TEXT,
    user_context_json TEXT,
    report_state_json TEXT,
    report_status TEXT,
    report_error TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""
# version -> statement that upgrades it by one, keeping the rows
MIGRATIONS = {
    4: "ALTER TABLE contexts ADD COLUMN report_state_json TEXT",
    5: "ALTER TABLE contexts ADD COLUMN url TEXT",
    6: "ALTER TABLE contexts RENAME COLUMN url TO project_url",
    7: "ALTER TABLE contexts ADD COLUMN context_urls TEXT",
    8: "ALTER TABLE contexts DROP COLUMN claims_json",
    9: "ALTER TABLE contexts ADD COLUMN project_page TEXT",
    10: "ALTER TABLE contexts ADD COLUMN report_status TEXT",
    11: "ALTER TABLE contexts ADD COLUMN report_error TEXT",
    12: "ALTER TABLE contexts RENAME COLUMN status TO context_status",
    13: "ALTER TABLE contexts RENAME COLUMN error TO context_error",
}


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Commits on success, rolls back on error, always closes."""
    config.LOCAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(config.LOCAL_DATA_DIR / "sqlite3.db")
    connection.row_factory = sqlite3.Row
    try:
        migrate(connection)
        with connection:
            yield connection
    finally:
        connection.close()


def migrate(connection: sqlite3.Connection) -> None:
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    while version in MIGRATIONS:
        connection.execute(MIGRATIONS[version])
        version += 1
    if version != SCHEMA_VERSION:
        connection.executescript(f"DROP TABLE IF EXISTS contexts; {SCHEMA}")
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
