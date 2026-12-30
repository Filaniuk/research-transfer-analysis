import json
import logging

from pydantic import ValidationError

from report_generator import db
from report_generator.context import service as contexts
from report_generator.context.schemas import Context
from report_generator.rendering.service import render
from report_generator.report.schemas import Phase, Report, ReportDetails, ReportSummary
from report_generator.sections import engine

log = logging.getLogger(__name__)


def claim(context_id: str, fresh: bool = False, rerun_last_phase: bool = False) -> bool:
    """Marks the report as processing, unless any already is; drops the saved one or only its last section."""
    with db.transaction() as connection:
        cursor = connection.execute(
            "UPDATE contexts SET report_status = 'processing', report_error = NULL,"
            " report_state_json = CASE WHEN ? THEN NULL ELSE report_state_json END"
            " WHERE id = ? AND NOT EXISTS (SELECT 1 FROM contexts WHERE report_status = 'processing')",
            (fresh, context_id),
        )
    claimed = cursor.rowcount == 1
    if claimed and rerun_last_phase:
        drop(context_id)
    return claimed


def status(context_id: str) -> tuple[str | None, str | None]:
    """The report's status and error."""
    with db.transaction() as connection:
        row = connection.execute(
            "SELECT report_status, report_error FROM contexts WHERE id = ?", (context_id,)
        ).fetchone()
    return row["report_status"], row["report_error"]


def process_report(context_id: str, fresh: bool = False) -> None:
    try:
        build(context_id, fresh=fresh)
        contexts.update(context_id, report_status="done")
    except Exception as error:
        log.exception("report failed for context %s", context_id)
        contexts.update(context_id, report_status="failed", report_error=str(error) or type(error).__name__)


def list_reports() -> list[ReportSummary]:
    """Lists the contexts with a started or saved report, newest first."""
    with db.transaction() as connection:
        rows = connection.execute(
            "SELECT id, title, report_status, report_error, created_at,"
            " COALESCE(LENGTH(report_state_json), 0) AS report_state_json,"
            " COALESCE(json_extract(report_state_json, '$.seconds'), '{}') AS seconds FROM contexts"
            " WHERE report_status IS NOT NULL OR report_state_json IS NOT NULL ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
    return [
        ReportSummary(
            **dict(row),
            lengths={"report_state_json": row["report_state_json"]},
            total_seconds=total(json.loads(row["seconds"])),
        )
        for row in rows
    ]


def details(context: Context) -> ReportDetails:
    report_status, report_error = status(context.id)
    report = saved(context.id)
    return ReportDetails(
        id=context.id,
        title=context.title,
        report_status=report_status,
        report_error=report_error,
        phases=phases(report, report_status),
        total_seconds=total(report.seconds) if report else None,
    )


def total(seconds: dict[str, float]) -> float | None:
    """The build time of the whole report; None until every section has one."""
    return round(sum(seconds.values()), 1) if seconds.keys() >= engine.SECTIONS.keys() else None


def phases(report: Report | None, report_status: str | None) -> list[Phase]:
    """The executed phases: saved sections are done, the first missing one is running or has failed."""
    current = report_status if report_status in ("processing", "failed") else None
    result = []
    for number, name in enumerate(engine.SECTIONS):
        if report and getattr(report, name) is not None:
            result.append(Phase(number=number, name=name, status="done", seconds=report.seconds.get(name)))
        elif current:
            result.append(Phase(number=number, name=name, status=current))
            current = None
    return result


def fail_interrupted() -> None:
    """Fails the reports a stopped server left processing."""
    with db.transaction() as connection:
        connection.execute(
            "UPDATE contexts SET report_status = 'failed', report_error = 'interrupted by a restart'"
            " WHERE report_status = 'processing'"
        )


def pdf(context_id: str) -> bytes | None:
    report = saved(context_id)
    return render(report) if report and report.overview else None


def build(context_id: str, fresh: bool = False, phase: int | None = None, rerun: bool = False) -> Report:
    """Builds the missing sections up to phase; rerun builds that phase again."""
    context = contexts.get_context(context_id)
    if context is None or not context.documents:
        raise ValueError(f"context {context_id} has no processed documents")
    if fresh:
        # or a running or failed fresh run would still show the old sections as done
        contexts.update(context_id, report_state_json=None)
    if fresh or context.project_url and context.project_page is None:
        contexts.read_pages(context)
    if rerun and phase is not None:
        drop(context_id, phase)
    report = (None if fresh else saved(context_id)) or Report()
    engine.run(context, report, lambda report: save(context_id, report), phase)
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


def drop(context_id: str, first: int | None = None) -> None:
    """Removes the sections from phase first on, or else the last saved one, with their build times."""
    with db.transaction() as connection:
        row = connection.execute("SELECT report_state_json FROM contexts WHERE id = ?", (context_id,)).fetchone()
    if row and row["report_state_json"]:
        state = json.loads(row["report_state_json"])
        done = [name for name in engine.SECTIONS if state.get(name) is not None]
        for field in done[-1:] if first is None else list(engine.SECTIONS)[first:]:
            state.pop(field, None)
            state.get("seconds", {}).pop(field, None)
        contexts.update(context_id, report_state_json=json.dumps(state))


def save(context_id: str, report: Report) -> None:
    contexts.update(context_id, report_state_json=report.model_dump_json())
