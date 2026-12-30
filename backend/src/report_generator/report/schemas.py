from typing import Literal

from pydantic import BaseModel

from report_generator.context.schemas import Status
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction
from report_generator.sections.phase_03_relevant_articles.schemas import RelevantArticles
from report_generator.sections.phase_04_problems.schemas import Problems
from report_generator.sections.phase_05_business_models.schemas import BusinessModels
from report_generator.sections.phase_06_competition.schemas import Competition
from report_generator.sections.phase_07_market_path.schemas import MarketPath


class Report(BaseModel):
    """The report state; each phase fills its field."""

    language: Literal["de", "en"] = "de"
    profile: Profile | None = None
    overview: Overview | None = None
    introduction: Introduction | None = None
    relevant_articles: RelevantArticles | None = None
    problems: Problems | None = None
    business_models: BusinessModels | None = None
    competition: Competition | None = None
    market_path: MarketPath | None = None
    seconds: dict[str, float] = {}


class Phase(BaseModel):
    number: int
    name: str
    status: Literal["processing", "done", "failed"]
    seconds: float | None = None


class ReportSummary(BaseModel):
    id: str
    title: str
    report_status: Status | None
    report_error: str | None
    created_at: str
    lengths: dict[str, int]
    total_seconds: float | None


class ReportDetails(BaseModel):
    id: str
    title: str
    report_status: Status | None
    report_error: str | None
    phases: list[Phase]
    total_seconds: float | None
