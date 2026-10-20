from report_generator import config, db
from report_generator.context.schemas import Context
from report_generator.report import service
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_01_overview.schemas import Overview


def test_build_runs_phase_01_and_saves_the_report_state(tmp_path, monkeypatch):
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
    overview = Overview(title="ISOLDE", subtitle="Sichere RISC-V-Systeme")
    monkeypatch.setattr(service.phase_01_overview, "build", lambda documents: overview)

    report = service.build("c1")

    with db.transaction() as connection:
        state = connection.execute("SELECT report_state_json FROM contexts WHERE id = 'c1'").fetchone()[0]
    assert report.overview == overview
    assert type(report).model_validate_json(state) == report
