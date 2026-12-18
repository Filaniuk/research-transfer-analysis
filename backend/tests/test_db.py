import sqlite3

from report_generator import config, db


def test_migrations_add_report_state_and_url_columns_and_keep_contexts(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    with sqlite3.connect(tmp_path / "sqlite3.db") as old:
        old.executescript(
            "CREATE TABLE contexts (id TEXT PRIMARY KEY, title TEXT NOT NULL, files TEXT NOT NULL, status TEXT NOT NULL,"
            " error TEXT, claims_json TEXT);"
            "INSERT INTO contexts VALUES ('c1', 'RISC-V', '[]', 'done', NULL, NULL); PRAGMA user_version = 4;"
        )

    with db.transaction() as connection:
        connection.execute("UPDATE contexts SET report_state_json = '{}', context_urls = '[]' WHERE id = 'c1'")
        row = connection.execute(
            "SELECT title, context_status, report_state_json, project_url, context_urls FROM contexts"
        ).fetchone()
        version = connection.execute("PRAGMA user_version").fetchone()[0]

    assert (*row, version) == ("RISC-V", "done", "{}", None, "[]", db.SCHEMA_VERSION)


def test_a_context_loses_its_claims_and_gets_a_project_page_column(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    with sqlite3.connect(tmp_path / "sqlite3.db") as old:
        old.executescript(
            "CREATE TABLE contexts (id TEXT PRIMARY KEY, title TEXT NOT NULL, claims_json TEXT, status TEXT,"
            " error TEXT);"
            "INSERT INTO contexts (id, title, claims_json) VALUES ('c1', 'RISC-V', '[]'); PRAGMA user_version = 8;"
        )

    with db.transaction() as connection:
        connection.execute("UPDATE contexts SET project_page = 'Laufzeit: 2024-2030'")
        columns = [row["name"] for row in connection.execute("PRAGMA table_info(contexts)")]
        row = connection.execute("SELECT title, project_page FROM contexts").fetchone()

    assert "claims_json" not in columns
    assert tuple(row) == ("RISC-V", "Laufzeit: 2024-2030")


def test_the_project_url_of_an_existing_context_survives_the_rename(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    with sqlite3.connect(tmp_path / "sqlite3.db") as old:
        old.executescript(
            "CREATE TABLE contexts (id TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT, files TEXT NOT NULL,"
            " claims_json TEXT, status TEXT, error TEXT);"
            "INSERT INTO contexts (id, title, url, files) VALUES ('c1', 'RISC-V', 'https://x.eu', '[]');"
            "PRAGMA user_version = 6;"
        )

    with db.transaction() as connection:
        assert connection.execute("SELECT project_url FROM contexts").fetchone()[0] == "https://x.eu"
