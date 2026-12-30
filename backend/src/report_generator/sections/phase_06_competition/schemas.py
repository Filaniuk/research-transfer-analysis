from typing import NamedTuple

from pydantic import BaseModel, Field, field_validator

from report_generator.sections.schemas import Term
from report_generator.sections.utils import NOTHING, absolute


def emptied(text: str) -> str:
    """Empties a placeholder such as '0' or 'unbekannt'."""
    return "" if NOTHING.fullmatch(text) else text


class Capability(BaseModel):
    name: str = Field(description="A capability an offer either has or not, 1 or 2 plain German words")
    meaning: str = Field(description="What counts as having it, one capability, at most 10 plain German words")
    test: str = Field(
        "", description="What a page must state for a tick and what does not count, at most 25 English words"
    )


class Feature(Capability):
    kind: str = Field("asset", description="'asset' if the core asset does it, 'market' if offers on the market do")


class Offered(Capability):
    offered_by: list[int] = Field([], description="The numbers of the competitors whose list names it")


class MarketFeatures(BaseModel):
    features: list[Offered] = Field(description="The capabilities beyond the core features, most offered first")
    core: list[Capability] = Field([], description="The core features in their order, worded as broadly as the lists")


class Overlaps(BaseModel):
    repeats: list[int] = Field([], description="The numbers of the rows an earlier row already covers")


class Rivals(BaseModel):
    names: list[str] = Field(
        [], max_length=20, description="The offers or companies the documents compare the project with, at most 20"
    )


class Capabilities(BaseModel):
    capabilities: list[str] = Field(
        [], max_length=30, description="Every professional capability the texts state, 1 to 4 words each, at most 30"
    )


class Finding(BaseModel):
    feature: int = Field(description="The number of the question")
    offered: bool = Field(True, description="Whether the material shows the capability is offered")
    quote: str = Field("", description="If offered, the sentence or phrase that shows it, verbatim, at most 30 words")
    translation: str = Field("", description="An English translation if the quote is neither German nor English")


class Findings(BaseModel):
    checks: list[Finding] = Field([], description="One answer per question, in its order")


class Check(Finding):
    """A feature shown as offered, with the quote and its source."""

    url: str = ""
    document: str = ""
    page: int = 0


class Candidate(BaseModel):
    name: str = Field(description="Its usual short name, at most 4 words")
    url: str = Field(description="Its home page or the page of its competing offer, exactly as found")
    country: str = Field("", description="The ISO 3166-1 alpha-2 code of the country of its head office, e.g. 'DE'")

    _absolute = field_validator("url")(absolute)


class Market(BaseModel):
    features: list[Capability] = Field(description="The 5 capabilities of the core asset")
    competitors: list[Candidate] = Field(min_length=1, description="The 8 to 12 closest competitors")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")

    @field_validator("features")
    @classmethod
    def defined(cls, features: list[Capability]) -> list[Capability]:
        """Checks that every feature has its meaning."""
        if missing := [feature.name for feature in features if not feature.meaning.strip()]:
            raise ValueError(f"every feature needs its meaning, missing for: {', '.join(missing)}")
        return features


class Scouted(BaseModel):
    competitors: list[Candidate] = Field([], max_length=20, description="Up to 12 competitors, the closest first")


class Plan(BaseModel):
    urls: list[str] = Field([], description="The pages to read, best first, copied exactly from the list")


class Profile(BaseModel):
    site: str = Field("", description="The home page of its own website, exactly as found; empty if no result shows it")
    country: str = Field("", description="The ISO 3166-1 alpha-2 code of the country of its head office, e.g. 'DE'")
    country_quote: str = Field("", description="A passage of a result that shows this country, copied exactly")
    headquarters: str = Field(
        "", description="City and country of its head office in German, e.g. 'Wien, Österreich'; empty if not stated"
    )
    founded: int = Field(0, description="The year it was founded, 0 if no result states it")
    founded_quote: str = Field("", description="A passage of a result that states that year, copied exactly")
    business_model: str = Field("", description="How it earns money with its offer, 1 to 3 plain German words")
    offer: str = Field(description="Its offer closest to the core asset, one plain German sentence, at most 22 words")
    customers: str = Field(description="Who buys it, plain German, at most 8 words")
    closed: str = Field("", description="A passage of a result that says it closed or is insolvent, copied exactly")
    maker: int = Field(0, description="The number of the project's institute or person that develops it, 0 if none")
    maker_quote: str = Field("", description="A passage of a result that says who develops it, copied exactly")

    _stated = field_validator(
        "headquarters", "founded_quote", "business_model", "offer", "customers", "closed", "maker_quote"
    )(emptied)

    @field_validator("offer")
    @classmethod
    def described(cls, offer: str) -> str:
        """Rejects an empty offer."""
        if not offer.strip():
            raise ValueError("offer must describe its offer closest to the core asset, it is empty")
        return offer


class Description(BaseModel):
    offer: str = Field("", description="What it offers, for what and for whom, one plain German sentence")
    customers: str = Field("", description="Who uses or buys it, plain German, at most 8 words")
    business_model: str = Field("", description="How it earns money with it, 1 to 3 plain German words")
    unfinished: str = Field("", description="A passage that says it is not finished or only planned, copied exactly")

    _stated = field_validator("offer", "customers", "business_model", "unfinished")(emptied)


class Competitor(BaseModel):
    name: str
    url: str
    business_model: str = ""
    country: str = ""
    region: str = "other"
    flag: str = ""
    logo: str = ""
    headquarters: str = ""
    founded: int = 0
    offer: str = ""
    customers: str = ""
    pages: int = 0
    closed: str = Field("", exclude=True)
    unverified: bool = Field(False, exclude=True)
    unfinished: str = Field("", exclude=True)
    checks: list[Check] = []


class Competition(BaseModel):
    features: list[Feature] = []
    competitors: list[Competitor] = []
    project: list[Check] = []
    glossary: list[Term] = []


class Lead(NamedTuple):
    """A competitor before the comparison."""

    profile: Profile
    seen: dict[str, dict]
    listed: list[str]
    capabilities: list[str]
