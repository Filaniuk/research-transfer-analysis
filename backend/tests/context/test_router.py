import zipfile

from fastapi.testclient import TestClient

from report_generator import config
from report_generator.main import app


def test_create_context_archives_files_into_one_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    response = TestClient(app).post(
        "/contexts",
        data={"title": "RISC-V"},
        files=[("files", ("../../evil.pdf", b"a")), ("files", ("evil.pdf", b"b"))],
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "RISC-V"
    assert body["files"] == ["0_evil.pdf", "1_evil.pdf"]

    folder = tmp_path / "contexts"
    assert [p.name for p in folder.iterdir()] == [f"{body['id']}.zip"]
    with zipfile.ZipFile(folder / f"{body['id']}.zip") as archive:
        assert archive.namelist() == ["0_evil.pdf", "1_evil.pdf"]
        assert archive.read("1_evil.pdf") == b"b"
