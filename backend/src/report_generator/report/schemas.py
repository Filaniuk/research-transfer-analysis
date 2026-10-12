from datetime import date
from typing import Literal

from pydantic import BaseModel


class Source(BaseModel):
    id: str
    title: str
    url: str | None = None
    published: date | None = None
    accessed: date


class Evidence(BaseModel):
    id: str
    source_id: str
    quote: str
    locator: str | None = None


class Claim(BaseModel):
    id: str
    text: str
    evidence_ids: list[str]


class Section(BaseModel):
    key: str
    title: str
    body: str = ""
    claim_ids: list[str] = []
    skipped_reason: str | None = None


class Report(BaseModel):
    schema_version: int = 1
    project: str
    language: Literal["de", "en"]
    period_start: date | None = None
    period_end: date | None = None
    sources: list[Source] = []
    evidence: list[Evidence] = []
    claims: list[Claim] = []
    sections: list[Section] = []
