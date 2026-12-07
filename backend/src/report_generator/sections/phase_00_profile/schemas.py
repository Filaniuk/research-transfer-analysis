from pydantic import BaseModel, ConfigDict, Field


class Source(BaseModel):
    # required for the model; the default only loads older reports
    model_config = ConfigDict(json_schema_extra=lambda schema: schema["required"].append("own"))

    name: str = Field(description="The document name as given")
    kind: str = Field(description="'proposal', 'report', 'paper', 'presentation', 'website' or 'other'")
    about: str = Field(description="What it is about, at most 12 words")
    own: bool = Field(
        True,
        description="true if it is about this project itself (its proposal, reports, slides, papers or page); false "
        "if it is background about other projects, companies, products or the field",
    )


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


class Profile(BaseModel):
    """The project fact sheet: checked facts with their sources and the gaps."""

    documents: list[Source] = []
    website: str | None = None
    facts: list[Fact] = []
    gaps: list[str] = []
