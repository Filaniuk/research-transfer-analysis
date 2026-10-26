from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema


class Logic(BaseModel):
    problem: str = Field(description="The problem the project addresses, at most 12 words")
    approach: str = Field(description="How it solves it, at most 12 words")
    goal: str = Field(description="What it wants to achieve, at most 12 words")


class Step(BaseModel):
    title: str = Field(description="What happens, at most 4 words, e.g. 'Bewegungen aufnehmen'")
    text: str = Field(description="One plain sentence on what happens and why, at most 20 words")
    technologies: list[str] = Field([], description="At most 4 technologies used in this step, names as written")


class Beneficiary(BaseModel):
    group: str = Field(description="Who, 1 to 3 words, e.g. 'Autohersteller'")
    benefit: str = Field(description="What they gain, at most 8 words")


class Term(BaseModel):
    term: str = Field(description="A technical term exactly as it appears in the texts above")
    explanation: str = Field(description="What it means in plain words, at most 12 words")


class Glossary(BaseModel):
    terms: list[Term] = Field([], description="One per term, in the given order")


class Item(BaseModel):
    name: str = Field(description="Its short name exactly as in the sources, never translated, e.g. 'HABIT'")
    url: str | None = Field(None, description="Its own page, exactly as in the documents or search results")
    year: str = Field("", description="The year it was published or released, 'YYYY'")


class Output(BaseModel):
    label: str = Field(description="What kind, 1 to 3 plain words in the project's own terms, e.g. 'Datensätze'")
    planned: bool = Field(False, description="True if still planned, not yet achieved")
    items: list[Item] = Field([], description="Every single result of this kind, one entry each")


class Results(BaseModel):
    outputs: list[Output] = Field([], description="2 to 4 kinds of countable results, achieved or planned")


class Introduction(BaseModel):
    summary: str = Field(description="What the project is about in 1 or 2 short, plain sentences")
    logic: Logic
    status: str = Field(description="The current state of the project in 1 or 2 short, plain sentences")
    glossary: list[Term] = Field([], description="At most 5 technical terms the texts could not avoid")
    steps: list[Step] = Field([], description="The 2 to 6 most important steps, in the order the project works")
    beneficiaries: list[Beneficiary] = Field([], description="The 3 groups that profit most")
    outputs: SkipJsonSchema[list[Output]] = []
