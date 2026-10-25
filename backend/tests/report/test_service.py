from report_generator import config, db
from report_generator.context.schemas import Context
from report_generator.report import service
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction, Logic

PROFILE = Profile(website="https://isolde-project.eu")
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
            "INSERT INTO contexts (id, title, project_url, files, status, user_context_json) VALUES (?, ?, ?, ?, ?, ?)",
            ("c1", "ISOLDE", "https://isolde-project.eu", '["antrag.pdf"]', "done", context.model_dump_json()),
        )
    runs = []

    def profile(documents, title, url):
        assert (title, url) == ("ISOLDE", "https://isolde-project.eu")
        return runs.append(0) or PROFILE

    monkeypatch.setattr(service.phase_00_profile, "build", profile)
    monkeypatch.setattr(service.phase_01_overview, "build", lambda documents, profile: runs.append(1) or OVERVIEW)
    monkeypatch.setattr(
        service.phase_02_introduction, "build", lambda documents, overview, profile: runs.append(2) or INTRODUCTION
    )

    report = service.build("c1")
    assert service.saved("c1") == report
    assert (report.profile, report.overview, report.introduction) == (PROFILE, OVERVIEW, INTRODUCTION)
    assert report.footer == "ISOLDE"

    service.build("c1")
    service.build("c1", fresh=True)
    assert runs == [0, 1, 2, 0, 1, 2]
