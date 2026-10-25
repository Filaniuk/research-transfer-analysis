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
        connection.execute("UPDATE contexts SET report_state_json = '{}', context_urls = '[]' WHERE id = 'c1'")
        row = connection.execute("SELECT title, report_state_json, project_url, context_urls FROM contexts").fetchone()
        version = connection.execute("PRAGMA user_version").fetchone()[0]

    assert (*row, version) == ("RISC-V", "{}", None, "[]", db.SCHEMA_VERSION)


def test_the_project_url_of_an_existing_context_survives_the_rename(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    with sqlite3.connect(tmp_path / "sqlite3.db") as old:
        old.executescript(
            "CREATE TABLE contexts (id TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT, files TEXT NOT NULL);"
            "INSERT INTO contexts VALUES ('c1', 'RISC-V', 'https://x.eu', '[]'); PRAGMA user_version = 6;"
        )

    with db.transaction() as connection:
        assert connection.execute("SELECT project_url FROM contexts").fetchone()[0] == "https://x.eu"
