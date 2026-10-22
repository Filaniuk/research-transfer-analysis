from report_generator import config, db
from report_generator.context.schemas import Context
from report_generator.report import service
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction, Logic

OVERVIEW = Overview(title="ISOLDE", subtitle="Sichere RISC-V-Systeme")
LOGIC = Logic(problem="a", approach="b", goal="c")
INTRODUCTION = Introduction(summary="s", logic=LOGIC, status="t")


def test_build_runs_missing_phases_saves_after_each_and_resumes(tmp_path, monkeypatch):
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
    monkeypatch.setattr(
        service.phase_02_introduction, "build", lambda documents, overview: runs.append(2) or INTRODUCTION
    )

    report = service.build("c1")
    assert service.saved("c1") == report
    assert (report.overview, report.introduction) == (OVERVIEW, INTRODUCTION)

    service.build("c1")
    service.build("c1", fresh=True)
    assert runs == [1, 2, 1, 2]
