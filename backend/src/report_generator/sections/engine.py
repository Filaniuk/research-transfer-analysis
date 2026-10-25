import logging
from collections.abc import Callable

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.sections.phase_00_profile import service as phase_00_profile
from report_generator.sections.phase_01_overview import service as phase_01_overview
from report_generator.sections.phase_02_introduction import service as phase_02_introduction

log = logging.getLogger(__name__)

SECTIONS = {"profile": phase_00_profile,
            "overview": phase_01_overview,
            "introduction": phase_02_introduction}


def run(context: Context, report: Report, save: Callable[[Report], None]) -> Report:
    """Builds every section still missing from the report, in order, saving after each one."""
    for field, section in SECTIONS.items():
        if getattr(report, field) is None:
            log.info("report: building %s", field)
            setattr(report, field, section.build(context, report))
            save(report)
    return report
