import json

import pymupdf
from fastapi.testclient import TestClient

from report_generator import config, db
from report_generator.context import service
from report_generator.main import app
from report_generator.retrieval import service as retrieval
from report_generator.retrieval.schemas import PageVisuals, Visual

PHOTO = Visual(kind="photo", title="", lines=["crack in concrete"])
SITE = "https://isolde-project.eu/"
SHOWN = {"id", "title", "project_url", "context_urls", "files", "context_status"}


def test_upload_stores_files_then_text_visuals_and_context(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(retrieval.llm, "complete", lambda messages, schema, **_: PageVisuals(visuals=[PHOTO]))
    monkeypatch.setattr(retrieval.web, "extract", lambda url: "ISOLDE baut sichere Chips.")
    client = TestClient(app)

    response = client.post(
        "/contexts",
        data={"title": "RISC-V", "project_url": SITE},
        files=[("files", ("../../notes.md", b"# Notes")), ("files", ("photo.png", png()))],
    )

    assert response.status_code == 202
    context_id = response.json()["id"]
    assert response.json()["files"] == ["0_notes.md", "1_photo.png"]
    assert set(response.json()) == SHOWN
    assert not (tmp_path / "contexts" / context_id).exists()

    body = client.get(f"/contexts/{context_id}").json()
    assert (body["context_status"], set(body)) == ("done", SHOWN)
    notes, photo, site = service.get_context(context_id).documents
    assert site.name == SITE
    assert notes.pages[0].text == "# Notes"
    assert photo.pages[0].visuals[0].lines == ["crack in concrete"]

    with db.transaction() as connection:
        row = connection.execute("SELECT * FROM contexts WHERE id = ?", (context_id,)).fetchone()
    assert json.loads(row["user_text_json"])[0]["pages"] == [{"number": 1, "text": "# Notes"}]
    assert json.loads(row["user_visuals_json"]) == [
        {"document": "1_photo.png", "number": 1, "visuals": [PHOTO.model_dump()], "vision_error": None}
    ]
    assert len(json.loads(row["user_context_json"])["documents"]) == 3
    assert row["project_page"] == "ISOLDE baut sichere Chips."


def test_a_failed_context_shows_its_error(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)

    def broken(paths):
        raise RuntimeError("PDF damaged")

    monkeypatch.setattr(retrieval, "read_files", broken)
    client = TestClient(app)

    response = client.post(
        "/contexts", data={"title": "ISOLDE", "project_url": SITE}, files=[("files", ("a.pdf", b"x"))]
    )

    body = client.get(f"/contexts/{response.json()['id']}").json()
    assert (body["context_status"], body["context_error"]) == ("failed", "PDF damaged")


def test_upload_keeps_the_project_page_and_rejects_a_bad_or_missing_one(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(service, "process_context", lambda context_id: None)
    client = TestClient(app)
    upload = [("files", ("notes.md", b"# Notes"))]

    response = client.post("/contexts", data={"title": "ISOLDE", "project_url": SITE}, files=upload)
    bad = client.post("/contexts", data={"title": "ISOLDE", "project_url": "isolde"}, files=upload)
    missing = client.post("/contexts", data={"title": "ISOLDE"}, files=upload)

    assert response.json()["project_url"] == SITE
    assert client.get(f"/contexts/{response.json()['id']}").json()["project_url"] == SITE
    assert (bad.status_code, missing.status_code) == (422, 422)


def test_context_urls_are_read_as_documents_and_files_become_optional(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    pages = {"https://hm.edu/project": "AInspect2Twin läuft seit 2024.", "https://gone.example/": ""}
    monkeypatch.setattr(retrieval.web, "extract", lambda url: pages.get(url, "Projektseite"))
    client = TestClient(app)
    project = {"title": "AInspect2Twin", "project_url": SITE}

    response = client.post("/contexts", data={**project, "context_urls": list(pages)})
    empty = client.post("/contexts", data=project)
    too_many = client.post("/contexts", data={**project, "context_urls": ["https://a.example/"] * 11})

    body = client.get(f"/contexts/{response.json()['id']}").json()
    assert (body["context_status"], body["context_urls"]) == ("done", list(pages))
    _, page, gone = service.get_context(response.json()["id"]).documents
    assert (page.name, page.pages[0].text) == ("https://hm.edu/project", "AInspect2Twin läuft seit 2024.")
    assert (gone.name, gone.pages, gone.error) == ("https://gone.example/", [], "not readable")
    assert (empty.status_code, too_many.status_code) == (422, 422)


def test_the_project_page_is_read_as_a_document_first_and_only_once(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    site, news = "https://hm.edu/project", "https://news.example/a"
    pages = {site: "AInspect2Twin läuft seit 2024.", news: "Neuigkeiten"}
    read = []
    monkeypatch.setattr(retrieval.web, "extract", lambda url: read.append(url) or pages[url])
    client = TestClient(app)

    response = client.post(
        "/contexts", data={"title": "AInspect2Twin", "project_url": site, "context_urls": [news, site]}
    )

    context = service.get_context(response.json()["id"])
    assert [document.name for document in context.documents] == [site, news]
    assert read == [site, news]
    assert context.project_page == "AInspect2Twin läuft seit 2024."


def test_only_one_context_is_processed_at_a_time(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(service, "process_context", lambda context_id: None)
    client = TestClient(app)
    upload = {"data": {"title": "ISOLDE", "project_url": SITE}, "files": [("files", ("notes.md", b"# Notes"))]}

    first = client.post("/contexts", **upload)
    second = client.post("/contexts", **upload)

    assert (first.status_code, second.status_code) == (202, 409)
    assert [it.name for it in (tmp_path / "contexts").iterdir()] == [first.json()["id"]]
    with TestClient(app):
        pass
    assert client.get(f"/contexts/{first.json()['id']}").json()["context_error"] == "interrupted by a restart"
    assert client.post("/contexts", **upload).status_code == 202


def test_a_context_whose_files_cannot_be_stored_fails_and_blocks_no_other(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(service, "process_context", lambda context_id: None)
    client = TestClient(app, raise_server_exceptions=False)
    upload = {"data": {"title": "ISOLDE", "project_url": SITE}, "files": [("files", ("notes.md", b"# Notes"))]}

    def full(source, target):
        raise OSError("disk full")

    with monkeypatch.context() as patched:
        patched.setattr(service.shutil, "copyfileobj", full)
        broken = client.post("/contexts", **upload)

    (listed,) = client.get("/contexts").json()
    assert (broken.status_code, listed["context_status"], listed["context_error"]) == (500, "failed", "disk full")
    assert client.post("/contexts", **upload).status_code == 202


def test_unknown_context_is_404(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    assert TestClient(app).get("/contexts/missing").status_code == 404


def png():
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 300, 300), False)
    pixmap.clear_with(90)
    return pixmap.tobytes("png")
