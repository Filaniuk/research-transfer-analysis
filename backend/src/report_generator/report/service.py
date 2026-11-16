import logging

from pydantic import ValidationError

from report_generator import db
from report_generator.context import service as contexts
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections import engine

log = logging.getLogger(__name__)


def build(context_id: str, fresh: bool = False, phase: int | None = None) -> Report:
    """Builds the sections still missing from the saved state, saving after each; fresh starts over; phase stops after
    that phase and keeps the research answers for the next run."""
    context = contexts.get_context(context_id)
    if context is None or not context.documents:
        raise ValueError(f"context {context_id} has no processed documents")
    if fresh:
        web.forget()
    report = (None if fresh else saved(context_id)) or Report()
    engine.run(context, report, lambda report: save(context_id, report), phase)
    if phase is None:
        web.forget()
    log.info("report: sections saved")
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
