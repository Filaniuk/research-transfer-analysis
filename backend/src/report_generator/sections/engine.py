import logging
from collections.abc import Callable

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.sections.phase_00_profile import service as phase_00_profile
from report_generator.sections.phase_01_overview import service as phase_01_overview
from report_generator.sections.phase_02_introduction import service as phase_02_introduction
from report_generator.sections.phase_03_relevant_articles import service as phase_03_relevant_articles
from report_generator.sections.phase_04_problems import service as phase_04_problems
from report_generator.sections.phase_05_business_models import service as phase_05_business_models
from report_generator.sections.phase_06_competition import service as phase_06_competition
from report_generator.sections.phase_07_market_path import service as phase_07_market_path

log = logging.getLogger(__name__)

SECTIONS = {
    "profile": phase_00_profile,
    "overview": phase_01_overview,
    "introduction": phase_02_introduction,
    "relevant_articles": phase_03_relevant_articles,
    "problems": phase_04_problems,
    "business_models": phase_05_business_models,
    "competition": phase_06_competition,
    "market_path": phase_07_market_path,
}


def run(context: Context, report: Report, save: Callable[[Report], None], last: int | None = None) -> Report:
    """Builds every section still missing from the report, in order, saving after each one; with last, only the
    phases up to that number (profile is 0)."""
    for number, (field, section) in enumerate(SECTIONS.items()):
        if last is not None and number > last:
            break
        if getattr(report, field) is None:
            log.info("report: building %s", field)
            setattr(report, field, section.build(context, report))
            save(report)
    return report
