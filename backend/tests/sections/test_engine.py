import time
from types import SimpleNamespace

import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.sections import engine
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction, Logic
from report_generator.sections.phase_03_relevant_articles.schemas import RelevantArticles
from report_generator.sections.phase_04_problems.schemas import Problems

CONTEXT = Context(id="c1", title="ISOLDE", files=[])
OVERVIEW = Overview(title="ISOLDE", subtitle="Sichere RISC-V-Systeme")
INTRODUCTION = Introduction(summary="s", logic=Logic(problem="a", approach="b", goal="c"), status="t")


def install(monkeypatch, builds):
    monkeypatch.setattr(engine, "SECTIONS", {name: SimpleNamespace(build=build) for name, build in builds.items()})


def done(section):
    return lambda context, report: section


def test_sections_are_built_one_after_another_in_phase_order_each_saved_before_the_next_starts(monkeypatch):
    events = []

    def slow(name, section):
        def build(context, report):
            events.append(f"{name} starts")
            time.sleep(0.05)
            events.append(f"{name} ends")
            return section

        return build

    install(
        monkeypatch,
        {
            "profile": done(Profile()),
            "overview": done(OVERVIEW),
            "introduction": done(INTRODUCTION),
            "relevant_articles": slow("relevant_articles", RelevantArticles()),
            "problems": slow("problems", Problems()),
        },
    )

    engine.run(CONTEXT, Report(), lambda report: events.append("saved"))

    assert events == [
        "saved",
        "saved",
        "saved",
        "relevant_articles starts",
        "relevant_articles ends",
        "saved",
        "problems starts",
        "problems ends",
        "saved",
    ]


def test_each_section_is_saved_with_the_seconds_it_took(monkeypatch):
    clock, saved = iter([0.0, 12.34, 20.0, 25.0]), []
    monkeypatch.setattr(engine, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    install(monkeypatch, {"profile": done(Profile()), "overview": done(OVERVIEW)})

    engine.run(CONTEXT, Report(), lambda report: saved.append(dict(report.seconds)))

    assert saved == [{"profile": 12.3}, {"profile": 12.3, "overview": 5.0}]


def test_a_failed_section_stops_the_ones_after_it_and_keeps_the_saved_ones(monkeypatch):
    built, saved = [], []

    def fails(context, report):
        raise ValueError("gateway down")

    install(
        monkeypatch,
        {
            "profile": done(Profile()),
            "overview": done(OVERVIEW),
            "introduction": done(INTRODUCTION),
            "relevant_articles": done(RelevantArticles()),
            "business_models": fails,
            "competition": lambda context, report: built.append("competition"),
        },
    )

    with pytest.raises(ValueError, match="gateway down"):
        engine.run(CONTEXT, Report(), lambda report: saved.append(report.relevant_articles))

    assert built == []
    assert saved[-1] == RelevantArticles()
