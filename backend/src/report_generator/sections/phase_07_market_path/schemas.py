from pydantic import BaseModel, Field

from report_generator.sections.phase_02_introduction.schemas import Term


class Pick(BaseModel):
    name: str = Field(description="Its usual short name, at most 4 words")
    url: str = Field(description="Its own page, exactly as found")
    country: str = Field(
        description="The ISO 3166-1 alpha-2 code of the country of its head office, 'EU' for an EU body"
    )
    kind: str = Field("organisation", description="'organisation' or 'programme'")
    steps: list[int] = Field([], description="The numbers of the steps it helps with")
    does: str = Field(description="What it does or offers here, one plain German sentence, at most 20 words")
    quote: str = Field(description="The sentence or phrase of the results that shows it, at most 30 words, verbatim")


class Bodies(BaseModel):
    entries: list[Pick] = Field(min_length=1, description="The 5 to 10 most important, the most important first")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class Firms(BaseModel):
    entries: list[Pick] = Field(min_length=1, description="The 10 to 16 companies most likely to use the product")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class Standing(BaseModel):
    stage: int = Field(description="The number of the step the project is in, 0 if no fact shows it")
    fact: int = Field(description="The number of the fact that shows it, 0 if none")


class Entry(BaseModel):
    name: str
    url: str
    kind: str
    country: str
    logo: str = ""
    steps: list[int] = []
    does: str
    quote: str
    source: str


class Here(BaseModel):
    stage: int = 0
    quote: str = ""
    source: str = ""


class MarketPath(BaseModel):
    here: Here = Here()
    bodies: list[Entry] = []
    investors: list[Entry] = []
    companies: list[Entry] = []
    glossary: list[Term] = []
