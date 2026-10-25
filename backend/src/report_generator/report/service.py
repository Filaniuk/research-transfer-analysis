import logging

from pydantic import ValidationError

from report_generator import db
from report_generator.context import service as contexts
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections.phase_00_profile import service as phase_00_profile
from report_generator.sections.phase_01_overview import service as phase_01_overview
from report_generator.sections.phase_02_introduction import service as phase_02_introduction

log = logging.getLogger(__name__)


def build(context_id: str, fresh: bool = False) -> Report:
    """Runs the phases still missing from the saved state, saving after each; fresh starts over."""
    context = contexts.get_context(context_id)
    if context is None or not context.documents:
        raise ValueError(f"context {context_id} has no processed documents")
    if fresh:
        web.forget()
    report = (None if fresh else saved(context_id)) or Report()
    if report.profile is None:
        log.info("report: phase 0 profile")
        report.profile = phase_00_profile.build(context.documents, context.title, context.project_url)
        save(context_id, report)
    if report.overview is None:
        log.info("report: phase 1 overview")
        report.overview = phase_01_overview.build(context.documents, report.profile)
        report.footer = report.overview.title
        save(context_id, report)
    if report.introduction is None:
        log.info("report: phase 2 introduction")
        report.introduction = phase_02_introduction.build(context.documents, report.overview, report.profile)
        save(context_id, report)
    web.forget()
    log.info("report: all phases saved")
    return report


def saved(context_id: str) -> Report | None:
    with db.transaction() as connection:
        row = connection.execute("SELECT report_state_json FROM contexts WHERE id = ?", (context_id,)).fetchone()
    try:
        return Report.model_validate_json(row["report_state_json"]) if row["report_state_json"] else None
    except ValidationError:
        log.info("report: saved state of %s no longer matches the schema, starting over", context_id)
        return None


def save(context_id: str, report: Report) -> None:
    contexts.update(context_id, report_state_json=report.model_dump_json())
