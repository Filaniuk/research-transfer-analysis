import threading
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


def test_sections_that_do_not_depend_on_each_other_are_built_at_the_same_time(monkeypatch):
    meeting = threading.Barrier(2, timeout=2)

    def meets(section):
        def build(context, report):
            meeting.wait()
            return section

        return build

    install(
        monkeypatch,
        {
            "profile": done(Profile()),
            "overview": done(OVERVIEW),
            "introduction": done(INTRODUCTION),
            "relevant_articles": meets(RelevantArticles()),
            "problems": meets(Problems()),
        },
    )

    report = engine.run(CONTEXT, Report(), lambda report: None)

    assert (report.relevant_articles, report.problems) == (RelevantArticles(), Problems())


def test_a_section_starts_only_once_the_one_it_depends_on_is_saved(monkeypatch):
    events = []

    def introduction(context, report):
        events.append("introduction starts")
        time.sleep(0.1)
        events.append("introduction ends")
        return INTRODUCTION

    def problems(context, report):
        events.append("problems starts")
        assert report.introduction == INTRODUCTION
        return Problems()

    install(
        monkeypatch,
        {
            "profile": done(Profile()),
            "overview": done(OVERVIEW),
            "introduction": introduction,
            "problems": problems,
        },
    )

    engine.run(CONTEXT, Report(), lambda report: events.append("saved"))

    assert events == [
        "saved",
        "saved",
        "introduction starts",
        "introduction ends",
        "saved",
        "problems starts",
        "saved",
    ]


def test_a_failed_section_stops_the_ones_after_it_but_not_the_ones_beside_it(monkeypatch):
    built, saved = [], []

    def fails(context, report):
        raise ValueError("gateway down")

    def articles(context, report):
        time.sleep(0.1)
        built.append("relevant_articles")
        return RelevantArticles()

    install(
        monkeypatch,
        {
            "profile": done(Profile()),
            "overview": done(OVERVIEW),
            "introduction": done(INTRODUCTION),
            "relevant_articles": articles,
            "business_models": fails,
            "competition": lambda context, report: built.append("competition"),
        },
    )

    with pytest.raises(ValueError, match="gateway down"):
        engine.run(CONTEXT, Report(), lambda report: saved.append(report.relevant_articles))

    assert built == ["relevant_articles"]
    assert saved[-1] == RelevantArticles()
