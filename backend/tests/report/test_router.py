from fastapi.testclient import TestClient

from report_generator import config
from report_generator.context import service as contexts
from report_generator.main import app
from report_generator.report import service
from report_generator.report.schemas import Report
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview.schemas import Overview

REPORT = Report(overview=Overview(title="ISOLDE", subtitle="Sichere RISC-V-Systeme"))


def stored_context(tmp_path, monkeypatch, status="done"):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(contexts, "process_context", lambda context_id: None)
    client = TestClient(app)
    context_id = uploaded(client, status)
    return client, f"/contexts/{context_id}/report", context_id


def uploaded(client, status="done"):
    data = {"title": "ISOLDE", "project_url": "https://isolde-project.eu/"}
    context_id = client.post("/contexts", data=data, files=[("files", ("a.md", b"x"))]).json()["id"]
    contexts.update(context_id, context_status=status)
    return context_id


def test_report_is_built_and_downloaded_only_once_done(tmp_path, monkeypatch):
    client, url, context_id = stored_context(tmp_path, monkeypatch)
    monkeypatch.setattr(service, "build", lambda context_id, fresh: service.save(context_id, REPORT))
    monkeypatch.setattr(service, "render", lambda report: b"%PDF")

    early = client.get(url)
    started = client.post(url)
    body = client.get(f"{url}/status").json()
    pdf = client.get(url)

    assert (early.status_code, started.status_code, started.json()["report_status"]) == (409, 202, "processing")
    assert body["report_status"] == "done"
    assert not {"report_status", "report_error"} & set(client.get(f"/contexts/{context_id}").json())
    assert (pdf.content, pdf.headers["content-type"]) == (b"%PDF", "application/pdf")


def test_report_needs_a_done_context_and_runs_only_once_at_a_time(tmp_path, monkeypatch):
    client, url, context_id = stored_context(tmp_path, monkeypatch, status="processing")

    assert client.post(url).status_code == 409
    contexts.update(context_id, context_status="done", report_status="processing")
    assert client.post(url).status_code == 409
    assert client.post(f"/contexts/{uploaded(client)}/report").status_code == 409
    assert client.post("/contexts/missing/report").status_code == 404
    assert client.get("/contexts/missing/report").status_code == 404


def test_a_failed_or_interrupted_report_shows_its_error_and_can_start_again(tmp_path, monkeypatch):
    client, url, context_id = stored_context(tmp_path, monkeypatch)

    def broken(context_id, fresh):
        raise RuntimeError("web search is not running")

    monkeypatch.setattr(service, "build", broken)
    client.post(url)
    failed = client.get(f"{url}/status").json()
    assert (failed["report_status"], failed["report_error"]) == ("failed", "web search is not running")

    contexts.update(context_id, report_status="processing")
    with TestClient(app):
        pass
    assert client.get(f"{url}/status").json()["report_error"] == "interrupted by a restart"
    assert client.post(url).status_code == 202

    service.save(context_id, REPORT)
    contexts.update(context_id, report_status="done")
    assert [it["status"] for it in client.post(f"{url}?fresh=true").json()["phases"]] == ["processing"]


def test_the_last_phase_is_rerun_on_request_but_never_while_a_report_is_processing(tmp_path, monkeypatch):
    client, url, context_id = stored_context(tmp_path, monkeypatch)
    monkeypatch.setattr(service, "build", lambda context_id, fresh: None)
    service.save(context_id, REPORT.model_copy(update={"profile": Profile()}))

    def started(query=""):
        return [phase["status"] for phase in client.post(url + query).json()["phases"]]

    contexts.update(context_id, report_status="processing")
    assert client.post(f"{url}?rerun_last_phase=true").status_code == 409
    contexts.update(context_id, report_status="done")

    assert started() == ["done", "done", "processing"]
    assert started("?rerun_last_phase=true") == ["done", "processing"]


def test_contexts_and_reports_are_listed_apart(tmp_path, monkeypatch):
    client, _, context_id = stored_context(tmp_path, monkeypatch)
    contexts.update(context_id, user_text_json="[12]")

    assert client.get("/reports").json() == []
    contexts.update(context_id, report_state_json="{}", report_status="failed", report_error="boom")
    (context,) = client.get("/contexts").json()
    (report,) = client.get("/reports").json()

    assert (context["id"], context["title"], context["context_status"]) == (context_id, "ISOLDE", "done")
    assert not {"report_status", "report_error"} & set(context)
    assert context["lengths"] == {
        "user_text_json": 4,
        "user_visuals_json": 0,
        "user_context_json": 0,
        "project_page": 0,
    }
    assert (report["id"], report["report_status"], report["report_error"]) == (context_id, "failed", "boom")
    assert report["lengths"] == {"report_state_json": 2}


def test_the_status_shows_the_time_of_each_phase_and_the_list_only_the_total(tmp_path, monkeypatch):
    client, url, context_id = stored_context(tmp_path, monkeypatch)
    sections = {"profile": None, "overview": None}
    monkeypatch.setattr(service.engine, "SECTIONS", sections)
    half = REPORT.model_copy(update={"profile": Profile(), "overview": None, "seconds": {"profile": 60.3}})
    whole = half.model_copy(update={"overview": REPORT.overview, "seconds": {"profile": 60.3, "overview": 30.4}})

    def shown(report, status):
        service.save(context_id, report)
        contexts.update(context_id, report_status=status)
        body, (listed,) = client.get(f"{url}/status").json(), client.get("/reports").json()
        assert "phases" not in listed
        return [phase["seconds"] for phase in body["phases"]], body["total_seconds"], listed["total_seconds"]

    assert shown(half, "processing") == ([60.3, None], None, None)
    assert shown(whole, "done") == ([60.3, 30.4], 90.7, 90.7)
    assert shown(whole.model_copy(update={"seconds": {}}), "done") == ([None, None], None, None)


def test_the_status_shows_only_the_executed_phases(tmp_path, monkeypatch):
    client, url, context_id = stored_context(tmp_path, monkeypatch)

    def shown():
        body = client.get(f"{url}/status").json()
        return body, [phase["status"] for phase in body["phases"]]

    body, states = shown()
    assert (body["report_status"], states) == (None, [])
    assert "report_state" not in body

    service.save(context_id, REPORT)
    contexts.update(context_id, report_status="processing")
    body, states = shown()
    assert states == ["processing", "done"]

    contexts.update(context_id, report_status="failed", report_error="boom")
    body, states = shown()
    assert (body["report_error"], states) == ("boom", ["failed", "done"])
    assert client.get("/contexts/missing/report/status").status_code == 404
