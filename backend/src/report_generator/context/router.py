from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import HttpUrl

from report_generator.context import service
from report_generator.context.schemas import Context

router = APIRouter(prefix="/contexts", tags=["context"])


@router.post("", status_code=202)
def create_context(
    background: BackgroundTasks,
    title: str = Form(min_length=1),
    url: HttpUrl | None = Form(None, description="The project's web page, if known; it anchors the web research"),
    files: list[UploadFile] = File(),
) -> Context:
    context = service.save_context(title, str(url) if url else None, files)
    background.add_task(service.process_context, context.id)
    return context


@router.get("/{context_id}")
def get_context(context_id: str) -> Context:
    context = service.get_context(context_id)
    if context is None:
        raise HTTPException(404, "context not found")
    return context
