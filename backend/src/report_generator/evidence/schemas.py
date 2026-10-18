from typing import Literal

from pydantic import BaseModel, Field

type Status = Literal["supported", "partial", "contradicted", "not_found"]
type Stance = Literal["supports", "contradicts"]


class Evidence(BaseModel):
    kind: Literal["document", "web"]
    title: str
    locator: str
    quote: str
    stance: Stance


class Claim(BaseModel):
    id: str
    text: str
    web_query: str | None = None
    status: Status | None = None
    evidence: list[Evidence] = []


class ExtractedClaim(BaseModel):
    text: str
    web_query: str | None = Field(
        description="Search query to check the claim on the public web; null when only the project itself can confirm it"
    )


class ExtractedClaims(BaseModel):
    claims: list[ExtractedClaim]


class Passage(BaseModel):
    document: str
    page: int
    quote: str = Field(description="Passage copied verbatim from that page")
    stance: Stance


class Verdict(BaseModel):
    claim_id: str
    status: Status
    passages: list[Passage] = Field(description="Passages that support or contradict the claim, empty if not found")


class Verdicts(BaseModel):
    verdicts: list[Verdict]
