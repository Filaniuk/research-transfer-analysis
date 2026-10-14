from typing import Literal

from pydantic import BaseModel, Field

type Images = list[tuple[int, bytes]]


class Visual(BaseModel):
    kind: Literal["chart", "diagram", "table", "photo", "screenshot", "map", "other"]
    title: str = Field(description="Title or caption as written, empty if none")
    lines: list[str] = Field(min_length=1, description="The Markdown transcription, one line per item")


class PageVisuals(BaseModel):
    visuals: list[Visual]


class Page(BaseModel):
    number: int
    text: str
    visuals: list[Visual] = []
    vision_error: str | None = None


class Document(BaseModel):
    name: str
    pages: list[Page] = []
    error: str | None = None
