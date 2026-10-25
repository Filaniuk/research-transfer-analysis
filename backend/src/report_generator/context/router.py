from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import HttpUrl

from report_generator.context import service
from report_generator.context.schemas import Context

router = APIRouter(prefix="/contexts", tags=["context"])


@router.post("", status_code=202)
def create_context(
    background: BackgroundTasks,
    title: str = Form(min_length=1),
    project_url: HttpUrl | None = Form(None, description="The project's web page, if known; anchors the web research"),
    context_urls: list[HttpUrl] = Form([], max_length=10, description="Web pages read as more documents"),
    files: list[UploadFile] = File([]),
) -> Context:
    if not files and not context_urls:
        raise HTTPException(422, "send files or context_urls")
    urls = [str(url) for url in context_urls]
    context = service.save_context(title, str(project_url) if project_url else None, urls, files)
    background.add_task(service.process_context, context.id)
    return context


@router.get("/{context_id}")
def get_context(context_id: str) -> Context:
    context = service.get_context(context_id)
    if context is None:
        raise HTTPException(404, "context not found")
    return context
