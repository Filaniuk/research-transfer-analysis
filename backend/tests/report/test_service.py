from types import SimpleNamespace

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


def stored_context(tmp_path, monkeypatch):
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


def three_sections(monkeypatch, runs):
    def profile(context, report):
        assert (context.title, context.project_url) == ("ISOLDE", "https://isolde-project.eu")
        return runs.append(0) or PROFILE

    sections = {
        "profile": SimpleNamespace(build=profile),
        "overview": SimpleNamespace(build=lambda context, report: runs.append(1) or OVERVIEW),
        "introduction": SimpleNamespace(build=lambda context, report: runs.append(2) or INTRODUCTION),
    }
    monkeypatch.setattr(service.engine, "SECTIONS", sections)


def test_build_runs_missing_phases_saves_after_each_and_resumes(tmp_path, monkeypatch):
    stored_context(tmp_path, monkeypatch)
    runs = []
    three_sections(monkeypatch, runs)

    report = service.build("c1")
    assert service.saved("c1") == report
    assert (report.profile, report.overview, report.introduction) == (PROFILE, OVERVIEW, INTRODUCTION)

    service.build("c1")
    service.build("c1", fresh=True)
    assert runs == [0, 1, 2, 0, 1, 2]


def test_build_with_a_phase_stops_after_it_and_a_later_run_builds_the_rest(tmp_path, monkeypatch):
    stored_context(tmp_path, monkeypatch)
    runs = []
    three_sections(monkeypatch, runs)

    report = service.build("c1", phase=1)

    assert (report.profile, report.overview, report.introduction) == (PROFILE, OVERVIEW, None)
    assert service.saved("c1") == report
    assert runs == [0, 1]

    service.build("c1", phase=1)
    assert runs == [0, 1]

    assert service.build("c1").introduction == INTRODUCTION
    assert runs == [0, 1, 2]
