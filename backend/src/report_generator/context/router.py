from fastapi import APIRouter, File, Form, UploadFile

from report_generator.context import service
from report_generator.context.schemas import Context

router = APIRouter(prefix="/contexts", tags=["context"])


@router.post("", status_code=201)
def create_context(title: str = Form(min_length=1), files: list[UploadFile] = File()) -> Context:
    return service.archive_context(title, files)
