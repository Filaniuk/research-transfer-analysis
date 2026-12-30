from pydantic import BaseModel, ConfigDict, Field
from pydantic.json_schema import SkipJsonSchema

from report_generator.sections.schemas import Term, all_required


class Problem(BaseModel):
    title: str = Field(description="2 to 5 everyday German words, e.g. 'Formate passen nicht zusammen'")
    impact: str = Field(description="Why it is a problem and what it affects, one plain sentence, at most 20 words")
    severity: int = Field(description="How much it threatens the project's goal, 1 (minor) to 5 (blocks it)")
    step: int | None = Field(None, description="The number of the project step it affects, null if all of them")
    evidence: str = Field(description="One passage copied exactly in the source's language, never translated")
    found_in: str = Field("", description="Where the evidence stands: the document's name or the page's URL, as given")
    status: str = Field(description="'solved', 'partial' or 'open'")
    reason: str = Field(description="Why it is solved, only partly solved or still open, at most 15 words")
    done: str = Field("", description="How the project solved it, at most 20 words; empty if open")
    done_quote: str = Field("", description="One passage that shows how, copied exactly, never translated")
    approach: str = Field("", description="The approach of the project's solution in 1 to 4 words; empty if open")
    affects: SkipJsonSchema[str] = ""
    origin: SkipJsonSchema[str] = ""
    suggestion: SkipJsonSchema[str] = ""
    source: SkipJsonSchema[str | None] = None
    url: SkipJsonSchema[str | None] = None


class Risk(BaseModel):
    title: str = Field(description="2 to 5 everyday German words")
    impact: str = Field(description="What it would affect, one plain sentence, at most 20 words")
    severity: int = Field(description="How much it would threaten the project's goal, 1 (minor) to 5 (block it)")
    step: int | None = Field(None, description="The number of the project step it would affect, null if all of them")
    basis: str = Field(description="One passage that points to it, copied exactly, never translated")
    found_in: str = Field("", description="Where the basis stands: the document's name or the page's URL, as given")
    affects: SkipJsonSchema[str] = ""
    origin: SkipJsonSchema[str] = ""
    suggestion: SkipJsonSchema[str] = ""
    approach: SkipJsonSchema[str] = ""
    source: SkipJsonSchema[str | None] = None
    url: SkipJsonSchema[str | None] = None


class Problems(BaseModel):
    problems: list[Problem] = []
    risks: list[Risk] = []
    glossary: list[Term] = []


class Findings(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    problems: list[Problem] = Field([], description="At most 13 real problems the sources show, most important first")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class Difficulties(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    risks: list[Risk] = Field([], description="At most 4, the most likely difficulties the sources point to")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class Remaining(BaseModel):
    key: str = Field(description="The key of the problem, e.g. 'P1'")
    partial: bool = Field(description="True only if the sources show it is partly solved")
    reason: str = Field("", description="What still remains, at most 15 words")
    done: str = Field("", description="For an open problem: what the project already did, at most 20 words")
    approach: str = Field("", description="For an open problem: that approach in 1 to 4 words")
    quote: str = Field("", description="One passage that shows the other half, copied exactly, never translated")
    same_as: str = Field("", description="The key of an earlier problem with the same cause, e.g. 'P1'; else empty")


class Original(BaseModel):
    passage: str = Field(description="The passage copied exactly; empty if the source does not say it")


class Review(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    items: list[Remaining] = Field([], description="One per problem")


class Advice(BaseModel):
    key: str = Field(description="The key of the problem or risk, e.g. 'P1' or 'R2'")
    suggestion: str = Field(description="What the project should do next, concrete, at most 25 words")
    approach: str = Field(description="The core of the solution in 1 to 4 plain German words")
    source: str | None = Field(None, description="Who reports this practice, e.g. 'BASt 2023', at most 5 words")
    url: str | None = Field(None, description="The search result's page that shows it, exactly as found")


class Advices(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    advice: list[Advice] = Field([], description="One per problem and risk")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")
