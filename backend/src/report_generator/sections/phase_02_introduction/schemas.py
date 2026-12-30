from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.json_schema import SkipJsonSchema

from report_generator.sections.schemas import Term, all_required

Kind = Literal["publications", "datasets", "software", "prototypes", "awards", "patents"]
KINDS: tuple[Kind, ...] = Kind.__args__


class Logic(BaseModel):
    problem: str = Field(description="The problem the project addresses, at most 12 words")
    approach: str = Field(description="How it solves it, at most 12 words")
    goal: str = Field(description="What it wants to achieve, at most 12 words")


class Step(BaseModel):
    title: str = Field(description="What happens, at most 4 words, e.g. 'Bewegungen aufnehmen'")
    text: str = Field(description="One plain sentence on what happens and why, at most 20 words")
    technologies: list[str] = Field([], description="At most 4 technologies used in this step, names as written")


class Beneficiary(BaseModel):
    group: str = Field(description="Who exactly profits most, 1 to 5 words, e.g. 'Kommunen und Verkehrsbehörden'")
    benefits: list[str] = Field([], description="3 or 4 concrete gains the results bring them, each at most 10 words")
    kind: SkipJsonSchema[str] = ""


class Stakeholders(BaseModel):
    government: Beneficiary = Field(description="The state: ministries, cities and public authorities")
    organizations: Beneficiary = Field(description="Companies, research institutions and associations")
    people: Beneficiary = Field(description="Citizens, road users, patients or workers")


class Item(BaseModel):
    kind: Kind = Field(description="What kind of result it is")
    name: str = Field(
        description="A publication's full title exactly as on its page; otherwise its own name exactly as in the "
        "sources, without words for its kind, e.g. 'HABIT', not 'HABIT dataset'"
    )
    about: str = Field("", description="Not for publications: what it is, a plain German phrase of at most 5 words")
    url: str | None = Field(None, description="Its own page, exactly as in the documents or search results")
    year: str = Field("", description="The year it was published or released, 'YYYY'")
    planned: bool = Field(False, description="True if still planned, not yet achieved")
    documented: SkipJsonSchema[bool] = False


class Results(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    items: list[Item] = Field([], description="Every single result of the project, one entry each")


class Owned(BaseModel):
    items: list[Item] = Field([], description="Every result of the project the documents name, one entry each")


class Paper(BaseModel):
    title: str = Field(description="The full title exactly as written")
    url: str | None = Field(None, description="The link given with it to the paper itself, exactly as written")
    year: str = Field("", description="The year given with it, 'YYYY'")


class Listing(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    papers: list[Paper] = Field([], description="Every entry of the list, one each, in its order")


class Output(BaseModel):
    kind: Kind
    items: list[Item] = []


class Verdict(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "required": ["number", "own_page", "by_others", "ours", "tool", "general", "same_as", "reason", "about"]
        }
    )

    number: int = Field(description="The number of the result")
    own_page: bool = Field(description="True if the page is this very result's own page and shows a result of its kind")
    by_others: bool = Field(description="True if the page shows that others made it and the project only uses it")
    ours: bool = Field(
        True, description="False if the text shows it is no result of this project, e.g. of a namesake project"
    )
    tool: bool = Field(False, description="True if it is a tool, library or technique of others the project only uses")
    general: bool = Field(
        False, description="True if the name is a general term or a subject of study, no single thing"
    )
    same_as: int = Field(0, description="The number of an earlier result that is the same thing, 0 if none")
    reason: str = Field(description="Why, at most 12 words")
    about: str = Field("", description="Not for publications: what the result is, at most 5 plain German words")


class Verdicts(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    verdicts: list[Verdict] = Field([], description="One per result")


class State(BaseModel):
    # a field named 'status' was answered with 'success'
    sentences: str = Field(description="The current state of the project in 1 or 2 short, plain German sentences")


class Introduction(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    summary: str = Field(description="What the project is about in 1 or 2 short, plain sentences")
    logic: Logic
    status: str = Field(description="The current state of the project in 1 or 2 short, plain sentences")
    glossary: list[Term] = Field([], description="At most 5 technical terms the texts could not avoid")
    steps: list[Step] = Field([], description="The 2 to 6 most important steps, in the order the project works")
    # fields, not a list: a list made the model add groups until it timed out
    stakeholders: Stakeholders | None = Field(None, description="The 3 groups of stakeholders that profit most")
    beneficiaries: SkipJsonSchema[list[Beneficiary]] = []
    outputs: SkipJsonSchema[list[Output]] = []
