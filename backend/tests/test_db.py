import sqlite3

from report_generator import config, db


def test_migration_adds_report_state_column_and_keeps_contexts(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    with sqlite3.connect(tmp_path / "sqlite3.db") as old:
        old.executescript(
            "CREATE TABLE contexts (id TEXT PRIMARY KEY, title TEXT NOT NULL, files TEXT NOT NULL, status TEXT NOT NULL);"
            "INSERT INTO contexts VALUES ('c1', 'RISC-V', '[]', 'done'); PRAGMA user_version = 4;"
        )

    with db.transaction() as connection:
        connection.execute("UPDATE contexts SET report_state_json = '{}' WHERE id = 'c1'")
        row = connection.execute("SELECT title, report_state_json FROM contexts").fetchone()
        version = connection.execute("PRAGMA user_version").fetchone()[0]

    assert (row["title"], row["report_state_json"], version) == ("RISC-V", "{}", db.SCHEMA_VERSION)
