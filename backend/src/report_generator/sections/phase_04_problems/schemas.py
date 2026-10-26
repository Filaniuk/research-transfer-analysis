from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from report_generator.sections.phase_02_introduction.schemas import Term


class Problem(BaseModel):
    title: str = Field(description="2 to 5 everyday German words, e.g. 'Formate passen nicht zusammen'")
    impact: str = Field(description="Why it is a problem and what it affects, one plain sentence, at most 20 words")
    severity: int = Field(description="How much it threatens the project's goal, 1 (minor) to 5 (blocks it)")
    step: int | None = Field(None, description="The number of the project step it affects, null if all of them")
    evidence: str = Field(description="Words copied verbatim from the documents that show the problem")
    status: str = Field(description="'solved', 'partial' or 'open'")
    reason: str = Field(description="Why it is solved, only partly solved or still open, at most 15 words")
    done: str = Field("", description="How the project solved it, at most 20 words; empty if open")
    done_quote: str = Field("", description="Words copied verbatim from the documents that show how")
    approach: str = Field("", description="The approach of the project's solution in 1 to 4 words; empty if open")
    # the title of that step, set in code
    affects: SkipJsonSchema[str] = ""
    # from the web research, for problems not completely solved
    suggestion: SkipJsonSchema[str] = ""
    source: SkipJsonSchema[str | None] = None
    url: SkipJsonSchema[str | None] = None


class Risk(BaseModel):
    title: str = Field(description="2 to 5 everyday German words")
    impact: str = Field(description="What it would affect, one plain sentence, at most 20 words")
    severity: int = Field(description="How much it would threaten the project's goal, 1 (minor) to 5 (block it)")
    step: int | None = Field(None, description="The number of the project step it would affect, null if all of them")
    basis: str = Field(description="Words copied verbatim from the documents about the planned work it comes from")
    # the title of that step, set in code
    affects: SkipJsonSchema[str] = ""
    # from the web research
    suggestion: SkipJsonSchema[str] = ""
    approach: SkipJsonSchema[str] = ""
    source: SkipJsonSchema[str | None] = None
    url: SkipJsonSchema[str | None] = None


class Problems(BaseModel):
    problems: list[Problem] = Field([], description="The 3 to 6 most essential problems, most severe first")
    risks: list[Risk] = Field([], description="2 to 4 likely future difficulties, most severe first")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class Advice(BaseModel):
    key: str = Field(description="The key of the problem or risk, e.g. 'P1' or 'R2'")
    suggestion: str = Field(description="What the project should do next, concrete, at most 25 words")
    approach: str = Field(description="The core of the solution in 1 to 4 plain German words")
    source: str | None = Field(None, description="Who reports this practice, e.g. 'BASt 2023', at most 5 words")
    url: str | None = Field(None, description="The search result's page that shows it, exactly as found")


class Advices(BaseModel):
    advice: list[Advice] = Field([], description="One per problem and risk")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")
