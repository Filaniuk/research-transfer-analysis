from typing import Literal

from pydantic import BaseModel

from report_generator.sections.phase_01_overview.schemas import Overview


class Section(BaseModel):
    title: str
    subtitle: str
    paragraphs: list[str]


class Report(BaseModel):
    language: Literal["de", "en"] = "de"
    footer: str
    overview: Overview
    sections: list[Section] = []
