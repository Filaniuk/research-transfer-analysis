from report_generator import config, db
from report_generator.context.schemas import Context
from report_generator.report import service
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_01_overview.schemas import Overview

OVERVIEW = Overview(title="ISOLDE", subtitle="Sichere RISC-V-Systeme")


def test_build_saves_the_report_state_and_resumes_from_it(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    context = Context(
        id="c1",
        title="ISOLDE",
        files=["antrag.pdf"],
        documents=[Document(name="antrag.pdf", pages=[Page(number=1, text="x")])],
    )
    with db.transaction() as connection:
        connection.execute(
            "INSERT INTO contexts (id, title, files, status, user_context_json) VALUES (?, ?, ?, ?, ?)",
            ("c1", "ISOLDE", '["antrag.pdf"]', "done", context.model_dump_json()),
        )
    runs = []
    monkeypatch.setattr(service.phase_01_overview, "build", lambda documents: runs.append(1) or OVERVIEW)

    report = service.build("c1")
    assert service.saved("c1") == report
    assert report.overview == OVERVIEW

    service.build("c1")
    service.build("c1", fresh=True)
    assert runs == [1, 1]
