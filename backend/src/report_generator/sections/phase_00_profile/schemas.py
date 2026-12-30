from pydantic import BaseModel, ConfigDict, Field

from report_generator.sections.schemas import all_required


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
    model_config = ConfigDict(json_schema_extra=all_required)

    documents: list[Source] = []
    facts: list[Fact] = []


class Findings(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    facts: list[Fact] = []


class Rejection(BaseModel):
    number: int = Field(description="The number of the fact")
    reason: str = Field(description="Why its quote does not state it, at most 12 words")


class Check(BaseModel):
    rejected: list[Rejection] = Field([], description="Only the facts whose quote does not state them")


class Part(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    name: str = Field(description="What this part of the project is or does, at most 10 English words")
    partner: str = Field("", description="The institution that builds it, as named in the partner facts; or empty")
    tool: str = Field("", description="The named software, model or device this part is or builds on; or empty")
    quote: str = Field(description="The sentence describing this part, copied verbatim from the source")


class Concept(BaseModel):
    """How the project works as a whole and what is new about it."""

    model_config = ConfigDict(json_schema_extra=all_required)

    parts: list[Part] = Field([], description="Every part of the project's work, one entry each")
    flow: str = Field("", description="How the parts work together, what feeds what, at most 40 English words")
    flow_quote: str = Field("", description="The sentence stating how the parts connect, copied verbatim")
    novelty: str = Field("", description="What the project does that was not done before, at most 30 English words")
    novelty_quote: str = Field("", description="The sentence stating what is new, copied verbatim")
    tools: list[str] = Field([], description="The named software and models the project builds on or develops")


class Profile(BaseModel):
    """The project fact sheet: checked facts with their sources and the gaps."""

    documents: list[Source] = []
    website: str | None = None
    facts: list[Fact] = []
    gaps: list[str] = []
    concept: Concept | None = None
