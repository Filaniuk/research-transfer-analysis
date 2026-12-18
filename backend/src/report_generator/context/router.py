from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import HttpUrl

from report_generator.context import service
from report_generator.context.schemas import Context, ContextSummary

router = APIRouter(prefix="/contexts", tags=["context"])
INTERNAL = {"documents", "project_page"}


@router.get("")
def list_contexts() -> list[ContextSummary]:
    return service.list_contexts()


@router.post("", status_code=202, response_model_exclude=INTERNAL, response_model_exclude_none=True)
def create_context(
    background: BackgroundTasks,
    title: str = Form(min_length=1),
    project_url: HttpUrl = Form(description="The project's web page; anchors the web research"),
    context_urls: list[HttpUrl] = Form([], max_length=10, description="Web pages read as more documents"),
    files: list[UploadFile] = File([]),
) -> Context:
    if not files and not context_urls:
        raise HTTPException(422, "send files or context_urls")
    urls = [str(url) for url in context_urls]
    context = service.save_context(title, str(project_url), urls, files)
    if context is None:
        raise HTTPException(409, "another context is still processing")
    background.add_task(service.process_context, context.id)
    return context


@router.get("/{context_id}", response_model_exclude=INTERNAL, response_model_exclude_none=True)
def get_context(context_id: str) -> Context:
    context = service.get_context(context_id)
    if context is None:
        raise HTTPException(404, "context not found")
    return context
