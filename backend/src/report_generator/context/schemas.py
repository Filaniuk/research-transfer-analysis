from typing import Literal

from pydantic import BaseModel

from report_generator.retrieval.schemas import Document


class Context(BaseModel):
    id: str
    title: str
    project_url: str | None = None
    project_page: str | None = None
    context_urls: list[str] = []
    files: list[str]
    status: Literal["processing", "done", "failed"] = "processing"
    error: str | None = None
    documents: list[Document] | None = None
