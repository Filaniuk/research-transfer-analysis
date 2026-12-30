import logging
import time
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
    for field in list(SECTIONS)[: None if last is None else last + 1]:
        if getattr(report, field) is not None:
            continue
        log.info("report: building %s", field)
        start = time.monotonic()
        setattr(report, field, SECTIONS[field].build(context, report))
        report.seconds[field] = round(time.monotonic() - start, 1)
        save(report)
        log.info("report: built %s in %.1f s", field, report.seconds[field])
    return report
