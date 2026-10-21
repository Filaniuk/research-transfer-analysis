import re

from report_generator.evidence.service import separate_pages
from report_generator.llm import web
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction import prompts
from report_generator.sections.phase_02_introduction.schemas import Introduction

URL = re.compile(r"https?://[^\s,;)]+")
DATE = re.compile(r"\d{2}/\d{4}")


def build(documents: list[Document], overview: Overview) -> Introduction:
    """Short values for the three figures, each source checked against the documents and search results."""
    material = separate_pages(documents)
    task = prompts.INTRODUCTION_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        period=overview.period or "unknown",
        kpis=", ".join(f"{kpi.label} {kpi.value}" for kpi in overview.kpis) or "none",
        documents=material,
    )
    introduction, seen = web.research(task, Introduction, 10)
    material += web.results_text(seen)
    names = [document.name for document in documents]
    sources = dict.fromkeys(cleaned(source) for source in introduction.sources)
    introduction.sources = [source for source in sources if exists(source, names, material)]
    return tidy(introduction)


def tidy(introduction: Introduction) -> Introduction:
    """The word limits and formats the figures need, enforced instead of trusted to the model."""
    logic = introduction.logic
    for field in ("situation", "approach", "goal", "status"):
        setattr(logic, field, shorten(getattr(logic, field), 12))
    milestones = [milestone for milestone in introduction.milestones if DATE.fullmatch(milestone.date)][:4]
    for milestone in milestones:
        milestone.text = shorten(milestone.text, 5)
    introduction.milestones = sorted(milestones, key=lambda milestone: milestone.date[3:] + milestone.date[:2])
    introduction.areas = introduction.areas[:3]
    for area in introduction.areas:
        area.title = shorten(area.title, 3)
        area.items = [shorten(item, 4) for item in area.items[:3]]
    return introduction


def shorten(text: str, words: int) -> str:
    parts = text.split()
    return " ".join(parts[:words]) + (" …" if len(parts) > words else "")


def cleaned(source: str) -> str:
    """A source naming a site and a URL keeps only the URL."""
    url = URL.search(source)
    return url.group().rstrip(".") if url else source.strip()


def exists(source: str, names: list[str], material: str) -> bool:
    if source.startswith("http"):
        return source.rstrip("/") in material
    return any(name in source for name in names)
