import json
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


SITE = "https://isolde-project.eu"


def stored_context(tmp_path, monkeypatch, read=None):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(
        service.contexts.retrieval.web,
        "extract",
        lambda url: (read if read is not None else []).append(url) or "neu",
    )
    context = Context(
        id="c1",
        title="ISOLDE",
        files=["antrag.pdf"],
        documents=[
            Document(name="antrag.pdf", pages=[Page(number=1, text="x")]),
            Document(name=SITE, pages=[Page(number=1, text="alt")]),
        ],
    )
    with db.transaction() as connection:
        connection.execute(
            "INSERT INTO contexts (id, title, project_url, files, context_status, user_context_json)"
            " VALUES (?, ?, ?, ?, ?, ?)",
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


def test_the_project_page_is_read_again_when_none_is_stored_and_on_a_fresh_run(tmp_path, monkeypatch):
    read, seen = [], []
    stored_context(tmp_path, monkeypatch, read)
    runs = []
    three_sections(monkeypatch, runs)
    monkeypatch.setitem(
        service.engine.SECTIONS,
        "profile",
        SimpleNamespace(
            build=lambda context, report: seen.append((context.project_page, context.documents)) or PROFILE
        ),
    )

    service.build("c1")
    service.build("c1", phase=2, rerun=True)
    service.build("c1", fresh=True)

    assert read == [SITE, SITE]
    page, documents = seen[0]
    assert page == "neu"
    assert [(it.name, it.pages[0].text) for it in documents] == [("antrag.pdf", "x"), (SITE, "neu")]
    assert service.contexts.get_context("c1").project_page == "neu"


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


def test_rerunning_the_last_phase_builds_it_again_drops_the_later_ones_and_keeps_the_earlier_ones(
    tmp_path, monkeypatch
):
    stored_context(tmp_path, monkeypatch)
    runs = []
    three_sections(monkeypatch, runs)
    service.build("c1")

    service.build("c1", phase=2, rerun=True)
    assert runs == [0, 1, 2, 2]

    report = service.build("c1", phase=1, rerun=True)
    assert runs == [0, 1, 2, 2, 1]
    assert (report.profile, report.overview, report.introduction) == (PROFILE, OVERVIEW, None)
    assert service.saved("c1") == report


def test_rerunning_without_a_phase_builds_the_last_saved_section_again_and_then_the_missing_ones(tmp_path, monkeypatch):
    stored_context(tmp_path, monkeypatch)
    runs = []
    three_sections(monkeypatch, runs)
    service.build("c1")

    assert service.claim("c1", rerun_last_phase=True)
    service.process_report("c1")
    assert runs == [0, 1, 2, 2]

    service.drop("c1", 2)
    assert service.claim("c1", rerun_last_phase=True)
    service.process_report("c1")
    assert runs == [0, 1, 2, 2, 1, 2]
    assert service.status("c1") == ("done", None)


def test_build_times_stay_on_resume_and_go_with_the_sections_a_rerun_drops(tmp_path, monkeypatch):
    stored_context(tmp_path, monkeypatch)
    three_sections(monkeypatch, [])
    service.build("c1")
    report = service.saved("c1")
    assert list(report.seconds) == ["profile", "overview", "introduction"]
    report.seconds = {"profile": 10.0, "overview": 20.0, "introduction": 30.0}
    service.save("c1", report)

    assert service.build("c1").seconds == report.seconds
    rebuilt = service.build("c1", phase=1, rerun=True).seconds

    assert list(rebuilt) == ["profile", "overview"]
    assert rebuilt["profile"] == 10.0
    assert rebuilt["overview"] < 20.0


def test_rerunning_a_phase_whose_saved_section_no_longer_fits_the_schema_keeps_the_earlier_phases(
    tmp_path, monkeypatch
):
    stored_context(tmp_path, monkeypatch)
    runs = []
    three_sections(monkeypatch, runs)
    service.build("c1")
    state = json.loads(service.saved("c1").model_dump_json())
    db_state = json.dumps({**state, "introduction": {"from_an_older_schema": True}})
    with db.transaction() as connection:
        connection.execute("UPDATE contexts SET report_state_json = ? WHERE id = ?", (db_state, "c1"))

    report = service.build("c1", phase=2, rerun=True)

    assert runs == [0, 1, 2, 2]
    assert (report.profile, report.overview, report.introduction) == (PROFILE, OVERVIEW, INTRODUCTION)
