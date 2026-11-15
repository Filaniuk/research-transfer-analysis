from pydantic import BaseModel, Field, field_validator

from report_generator.sections.phase_02_introduction.schemas import Term


class Feature(BaseModel):
    name: str = Field(description="A capability an offer either has or not, 1 or 2 plain German words")
    meaning: str = Field(description="What exactly counts as having it, one plain German sentence")
    kind: str = Field(description="'asset' if the core asset does it, 'market' if established offers provide it")


class Finding(BaseModel):
    feature: int = Field(description="The number of the feature in the list")
    quote: str = Field(description="The sentence or phrase that shows it, copied verbatim, at most 30 words")


class Findings(BaseModel):
    checks: list[Finding] = Field([], description="One or two per listed feature the material shows is offered")


class Check(Finding):
    """A feature shown as offered, with the quote and its source; the context is for the review only, never saved."""

    url: str = ""
    document: str = ""
    page: int = 0
    context: str = Field("", exclude=True)


class Candidate(BaseModel):
    name: str = Field(description="Its usual short name, at most 4 words")
    url: str = Field(description="Its own page, exactly as found")
    business_model: str = Field(description="How it earns money, 1 to 3 plain German words")
    country: str = Field("", description="The ISO 3166-1 alpha-2 code of the country of its head office, e.g. 'DE'")


class Market(BaseModel):
    features: list[Feature] = Field(description="The 6 to 8 capabilities customers compare offers in this field on")
    competitors: list[Candidate] = Field(min_length=1, description="The 6 to 10 most important competitors")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")

    @field_validator("features")
    @classmethod
    def defined(cls, features: list[Feature]) -> list[Feature]:
        """A feature without its meaning cannot be checked against a quote."""
        if missing := [feature.name for feature in features if not feature.meaning.strip()]:
            raise ValueError(f"every feature needs its meaning, missing for: {', '.join(missing)}")
        return features


class Plan(BaseModel):
    urls: list[str] = Field([], description="The pages to read next, best first, copied exactly from the list")
    queries: list[str] = Field([], description="Searches of its site, 2 to 5 words each, for single features")


class Verdict(BaseModel):
    claim: int = Field(description="The number of the claim")
    verdict: str = Field(description="'offered' or 'unclear'")


class Verdicts(BaseModel):
    verdicts: list[Verdict] = Field([], description="One per claim")


class Profile(BaseModel):
    country: str = Field("", description="The ISO 3166-1 alpha-2 code of the country of its head office, e.g. 'DE'")
    headquarters: str = Field(description="City and country of its head office in German, e.g. 'Wien, Österreich'")
    founded: int = Field(0, description="The year it was founded, 0 if no result states it")
    offer: str = Field(description="What it offers, for what and for whom, one plain German sentence, at most 22 words")
    customers: str = Field(description="Who buys it, plain German, at most 8 words")


class Competitor(BaseModel):
    name: str
    url: str
    business_model: str
    country: str = ""
    region: str = "other"
    flag: str = ""
    logo: str = ""
    headquarters: str = ""
    founded: int = 0
    offer: str = ""
    customers: str = ""
    pages: int = 0
    checks: list[Check] = []


class Competition(BaseModel):
    features: list[Feature] = []
    competitors: list[Competitor] = []
    project: list[Check] = []
    glossary: list[Term] = []
