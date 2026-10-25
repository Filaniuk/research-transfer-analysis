import json

import pymupdf
from fastapi.testclient import TestClient

from report_generator import config, db
from report_generator.context import service
from report_generator.main import app
from report_generator.retrieval import service as retrieval
from report_generator.retrieval.schemas import PageVisuals, Visual

PHOTO = Visual(kind="photo", title="", lines=["crack in concrete"])


def test_upload_stores_files_then_text_visuals_and_context_without_claims(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(retrieval.llm, "complete", lambda messages, schema, model=None: PageVisuals(visuals=[PHOTO]))
    client = TestClient(app)

    response = client.post(
        "/contexts",
        data={"title": "RISC-V"},
        files=[("files", ("../../notes.md", b"# Notes")), ("files", ("photo.png", png()))],
    )

    assert response.status_code == 202
    context_id = response.json()["id"]
    assert response.json()["files"] == ["0_notes.md", "1_photo.png"]
    assert not (tmp_path / "contexts" / context_id).exists()

    body = client.get(f"/contexts/{context_id}").json()
    assert body["status"] == "done"
    notes, photo = body["documents"]
    assert notes["pages"][0]["text"] == "# Notes"
    assert photo["pages"][0]["visuals"][0]["lines"] == ["crack in concrete"]

    with db.transaction() as connection:
        row = connection.execute("SELECT * FROM contexts WHERE id = ?", (context_id,)).fetchone()
    assert json.loads(row["user_text_json"])[0]["pages"] == [{"number": 1, "text": "# Notes"}]
    assert json.loads(row["user_visuals_json"]) == [
        {"document": "1_photo.png", "number": 1, "visuals": [PHOTO.model_dump()], "vision_error": None}
    ]
    assert json.loads(row["user_context_json"])["documents"] == body["documents"]
    assert row["claims_json"] is None


def test_upload_keeps_the_optional_project_page_and_rejects_a_bad_one(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(service, "process_context", lambda context_id: None)
    client = TestClient(app)
    upload = [("files", ("notes.md", b"# Notes"))]

    site = "https://isolde-project.eu/"
    response = client.post("/contexts", data={"title": "ISOLDE", "project_url": site}, files=upload)
    bad = client.post("/contexts", data={"title": "ISOLDE", "project_url": "isolde"}, files=upload)

    assert response.json()["project_url"] == site
    assert client.get(f"/contexts/{response.json()['id']}").json()["project_url"] == site
    assert bad.status_code == 422


def test_context_urls_are_read_as_documents_and_files_become_optional(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    pages = {"https://hm.edu/project": "AInspect2Twin läuft seit 2024.", "https://gone.example/": ""}
    monkeypatch.setattr(retrieval.web, "extract", lambda url: pages[url])
    client = TestClient(app)

    response = client.post("/contexts", data={"title": "AInspect2Twin", "context_urls": list(pages)})
    empty = client.post("/contexts", data={"title": "AInspect2Twin"})
    too_many = client.post("/contexts", data={"title": "AInspect2Twin", "context_urls": ["https://a.example/"] * 11})

    body = client.get(f"/contexts/{response.json()['id']}").json()
    assert (body["status"], body["context_urls"]) == ("done", list(pages))
    page, gone = body["documents"]
    assert (page["name"], page["pages"][0]["text"]) == ("https://hm.edu/project", "AInspect2Twin läuft seit 2024.")
    assert (gone["name"], gone["pages"], gone["error"]) == ("https://gone.example/", [], "not readable")
    assert (empty.status_code, too_many.status_code) == (422, 422)


def test_unknown_context_is_404(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    assert TestClient(app).get("/contexts/missing").status_code == 404


def png():
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 300, 300), False)
    pixmap.clear_with(90)
    return pixmap.tobytes("png")
