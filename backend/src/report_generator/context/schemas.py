from typing import Literal

from pydantic import BaseModel

from report_generator.retrieval.schemas import Document

Status = Literal["processing", "done", "failed"]


class Context(BaseModel):
    id: str
    title: str
    project_url: str | None = None
    project_page: str | None = None
    context_urls: list[str] = []
    files: list[str]
    context_status: Status = "processing"
    context_error: str | None = None
    documents: list[Document] | None = None


class ContextSummary(BaseModel):
    id: str
    title: str
    project_url: str | None
    context_status: Status
    context_error: str | None
    created_at: str
    lengths: dict[str, int]
