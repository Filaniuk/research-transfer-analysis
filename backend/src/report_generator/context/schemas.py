from typing import Literal

from pydantic import BaseModel

from report_generator.retrieval.schemas import Document


class Context(BaseModel):
    id: str
    title: str
    url: str | None = None
    files: list[str]
    status: Literal["processing", "done", "failed"] = "processing"
    error: str | None = None
    documents: list[Document] | None = None
