import json

import pymupdf
from fastapi.testclient import TestClient

from report_generator import config, db
from report_generator.context import service
from report_generator.evidence.schemas import ExtractedClaim, ExtractedClaims, Passage, Verdict, Verdicts
from report_generator.main import app
from report_generator.retrieval import service as retrieval
from report_generator.retrieval.schemas import PageVisuals, Visual

PHOTO = Visual(kind="photo", title="", lines=["crack in concrete"])


def test_upload_stores_files_then_text_visuals_context_and_claims(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(retrieval.llm, "complete", fake_complete)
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
    [claim] = json.loads(row["claims_json"])
    assert (claim["id"], claim["status"], claim["evidence"][0]["locator"]) == ("c1", "supported", "1_photo.png, p. 1")


def test_upload_keeps_the_optional_project_page_and_rejects_a_bad_one(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(service, "process_context", lambda context_id: None)
    client = TestClient(app)
    upload = [("files", ("notes.md", b"# Notes"))]

    response = client.post("/contexts", data={"title": "ISOLDE", "url": "https://isolde-project.eu/"}, files=upload)
    bad = client.post("/contexts", data={"title": "ISOLDE", "url": "isolde"}, files=upload)

    assert response.json()["url"] == "https://isolde-project.eu/"
    assert client.get(f"/contexts/{response.json()['id']}").json()["url"] == "https://isolde-project.eu/"
    assert bad.status_code == 422


def test_unknown_context_is_404(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    assert TestClient(app).get("/contexts/missing").status_code == 404


def fake_complete(messages, schema, model=None):
    if schema is PageVisuals:
        return PageVisuals(visuals=[PHOTO])
    if schema is ExtractedClaims:
        return ExtractedClaims(claims=[ExtractedClaim(text="The concrete is cracked", web_query=None)])
    passage = Passage(document="1_photo.png", page=1, quote="crack in concrete", stance="supports")
    return Verdicts(verdicts=[Verdict(claim_id="c1", status="supported", passages=[passage])])


def png():
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 300, 300), False)
    pixmap.clear_with(90)
    return pixmap.tobytes("png")
