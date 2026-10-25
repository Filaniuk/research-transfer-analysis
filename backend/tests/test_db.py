import sqlite3

from report_generator import config, db


def test_migrations_add_report_state_and_url_columns_and_keep_contexts(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    with sqlite3.connect(tmp_path / "sqlite3.db") as old:
        old.executescript(
            "CREATE TABLE contexts (id TEXT PRIMARY KEY, title TEXT NOT NULL, files TEXT NOT NULL, status TEXT NOT NULL);"
            "INSERT INTO contexts VALUES ('c1', 'RISC-V', '[]', 'done'); PRAGMA user_version = 4;"
        )

    with db.transaction() as connection:
        connection.execute("UPDATE contexts SET report_state_json = '{}', url = 'https://x.eu' WHERE id = 'c1'")
        row = connection.execute("SELECT title, report_state_json, url FROM contexts").fetchone()
        version = connection.execute("PRAGMA user_version").fetchone()[0]

    assert (*row, version) == ("RISC-V", "{}", "https://x.eu", db.SCHEMA_VERSION)
