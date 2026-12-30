from pydantic import BaseModel, Field, field_validator

from report_generator.sections.schemas import Term
from report_generator.sections.utils import absolute


class Help(BaseModel):
    step: int = Field(description="The number of the step it helps with")
    quote: str = Field(description="The sentence of the results that shows this help, at most 30 words, verbatim")


class Pick(BaseModel):
    name: str = Field(description="Its usual short name as the results write it, at most 4 words")
    url: str = Field(description="The home page of its own website, exactly as found")
    country: str = Field(
        description="The ISO 3166-1 alpha-2 code of the country of its head office, 'EU' for an EU body"
    )
    kind: str = Field("organisation", description="'organisation' or 'programme'")
    steps: list[Help] = Field([], description="At most 3 steps it helps with most, the most important first")
    does: str = Field(description="What it does or offers here, one plain German sentence, at most 20 words")
    quote: str = Field(description="The sentence or phrase of the results that shows it, at most 30 words, verbatim")

    _absolute = field_validator("url")(absolute)


class Bodies(BaseModel):
    entries: list[Pick] = Field(min_length=1, description="5 to 10 if the results hold as many, best first")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class Firms(BaseModel):
    entries: list[Pick] = Field(min_length=1, description="8 to 14 large companies most likely to use the product")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class Requote(BaseModel):
    quote: str = Field(
        "", description="The sentence of the page that shows it, at most 30 words, verbatim; empty if none"
    )


class Reached(BaseModel):
    stage: int = Field(description="The number of the step the project is in, 1 to 6")
    quote: str = Field("", description="The sentence of the facts or results that shows it, at most 30 words, verbatim")


class Standing(Reached):
    others: list[Reached] = Field([], description="Every other step such a sentence shows, each with its sentence")


class Verdict(BaseModel):
    fits: bool = Field(description="Whether the quote shows that the project is in this step")
    reason: str = Field("", description="Why, at most 20 words")
    summary: str = Field(
        "", description="What the passage says about the project's state, 1 or 2 plain German sentences"
    )


class Claim(BaseModel):
    fits: bool = Field(description="Whether the passage supports listing it")
    does: str = Field("", description="What it does as the passage states it, one German sentence, at most 20 words")


class Entry(BaseModel):
    name: str
    url: str
    kind: str
    country: str
    logo: str = ""
    own: bool = Field(True, description="Whether url is on its own site, whose logo it may show")
    contact: bool = Field(False, description="Whether the project's documents name it")
    steps: list[int] = []
    does: str
    quote: str
    source: str


class Here(BaseModel):
    """The current step; without one, only the state as section 2 tells it."""

    stage: int = 0
    status: str = ""
    quote: str = ""
    source: str = ""


class MarketPath(BaseModel):
    here: Here = Here()
    bodies: list[Entry] = []
    investors: list[Entry] = []
    companies: list[Entry] = []
    glossary: list[Term] = []
