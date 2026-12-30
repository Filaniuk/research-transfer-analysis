from fastapi import APIRouter, BackgroundTasks, HTTPException, Response

from report_generator.context.router import get_context
from report_generator.report import service
from report_generator.report.schemas import ReportDetails, ReportSummary

router = APIRouter(tags=["report"])
REPORT = "/contexts/{context_id}/report"


@router.get("/reports")
def list_reports() -> list[ReportSummary]:
    return service.list_reports()


@router.get(f"{REPORT}/status")
def get_report_status(context_id: str) -> ReportDetails:
    return service.details(get_context(context_id))


@router.post(REPORT, status_code=202)
def create_report(
    context_id: str, background: BackgroundTasks, fresh: bool = False, rerun_last_phase: bool = False
) -> ReportDetails:
    context = get_context(context_id)
    if context.context_status != "done":
        raise HTTPException(409, "context is not done")
    if not service.claim(context_id, fresh, rerun_last_phase):
        raise HTTPException(409, "a report is still processing")
    background.add_task(service.process_report, context_id, fresh)
    return service.details(context)


@router.get(REPORT, response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def download_report(context_id: str) -> Response:
    get_context(context_id)
    pdf = service.pdf(context_id) if service.status(context_id)[0] == "done" else None
    if pdf is None:
        raise HTTPException(409, "report is not done")
    disposition = f'inline; filename="report-{context_id}.pdf"'
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": disposition})
