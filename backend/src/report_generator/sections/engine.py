import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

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

DEPENDENCIES = {
    "overview": ["profile"],
    "introduction": ["overview"],
    "relevant_articles": ["introduction"],
    "problems": ["introduction"],
    "business_models": ["introduction"],
    "competition": ["business_models"],
    "market_path": ["competition"],
}


def run(context: Context, report: Report, save: Callable[[Report], None], last: int | None = None) -> Report:
    """Builds the missing sections up to phase last (profile is 0), each as soon as the ones it depends on exist, and
    saves after each. A failure starts no more and is raised once the running ones finish."""
    pending = [
        field for field in list(SECTIONS)[: None if last is None else last + 1] if getattr(report, field) is None
    ]
    saving = threading.Lock()

    def build(field: str) -> None:
        log.info("report: building %s", field)
        start = time.monotonic()
        section = SECTIONS[field].build(context, report)
        with saving:
            setattr(report, field, section)
            save(report)
        log.info("report: built %s in %.1f s", field, time.monotonic() - start)

    running, failure = set(), None
    with ThreadPoolExecutor(len(pending) or 1) as pool:
        while pending or running:
            ready = [
                field for field in pending if all(getattr(report, it) is not None for it in DEPENDENCIES.get(field, []))
            ]
            for field in ready if failure is None else []:
                pending.remove(field)
                running.add(pool.submit(build, field))
            if not running:
                break
            finished, running = wait(running, return_when=FIRST_COMPLETED)
            failure = failure or next((it.exception() for it in finished if it.exception()), None)
    if failure:
        raise failure
    return report
