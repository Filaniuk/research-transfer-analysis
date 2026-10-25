from pydantic import BaseModel, Field


class Source(BaseModel):
    name: str = Field(description="The document name as given")
    kind: str = Field(description="'proposal', 'report', 'paper', 'presentation', 'website' or 'other'")
    about: str = Field(description="What it is about, at most 12 words")


class Fact(BaseModel):
    topic: str = Field(description="One of the topics listed in the task")
    value: str = Field(description="The fact in short, as stated in the source")
    source: str = Field(description="Document name and page, e.g. 'antrag.pdf, p. 3', or the URL")
    quote: str = Field(description="The sentence stating it, copied verbatim from the source")


class Reading(BaseModel):
    documents: list[Source] = []
    facts: list[Fact] = []


class Findings(BaseModel):
    facts: list[Fact] = []


class Rejection(BaseModel):
    number: int = Field(description="The number of the fact")
    reason: str = Field(description="Why its quote does not state it, at most 12 words")


class Check(BaseModel):
    rejected: list[Rejection] = Field([], description="Only the facts whose quote does not state them")


class ProjectPage(BaseModel):
    url: str | None = Field(None, description="The project's own web page, exactly as in the search results")


class Profile(BaseModel):
    """The project fact sheet every later phase reads: checked facts with their sources, and what stayed unknown."""

    documents: list[Source] = []
    website: str | None = None
    facts: list[Fact] = []
    gaps: list[str] = []
