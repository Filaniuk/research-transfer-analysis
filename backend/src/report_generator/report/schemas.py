from typing import Literal

from pydantic import BaseModel

from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction


class Report(BaseModel):
    """The report state; each phase fills its field, a missing field means the phase has not run yet."""

    language: Literal["de", "en"] = "de"
    footer: str = ""
    profile: Profile | None = None
    overview: Overview | None = None
    introduction: Introduction | None = None
