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


class Start(BaseModel):
    date: str = Field(description="The month the project started, 'MM/YYYY'")
    project: str = Field(description="The project name as written, at most 4 words")
    quote: str = Field(description="The sentence stating this start, copied verbatim from the documents or results")


class Timeline(BaseModel):
    starts: list[Start] = Field([], description="Every project the documents are about, the main one first, at most 5")
    sure: bool = Field(description="True only if every start month is stated in a source; false if any is a guess")


class Item(BaseModel):
    name: str = Field(description="Its short name as written in the sources, at most 4 words, e.g. 'HABIT'")
    url: str | None = Field(None, description="Its own page, exactly as in the documents or search results")


class Output(BaseModel):
    label: str = Field(description="What kind, 1 to 3 plain words in the project's own terms, e.g. 'Datensätze'")
    planned: bool = Field(False, description="True if still planned, not yet achieved")
    items: list[Item] = Field([], description="Every single result of this kind, one entry each")


class Results(BaseModel):
    website: str | None = Field(None, description="The project's own web page, URL exactly as found")
    outputs: list[Output] = Field([], description="2 to 4 kinds of countable results, achieved or planned")


class Introduction(BaseModel):
    summary: str = Field(description="What the project is about in 1 or 2 short, plain sentences")
    logic: Logic
    status: str = Field(description="The current state of the project in 1 or 2 short, plain sentences")
    glossary: list[Term] = Field([], description="At most 5 technical terms the texts could not avoid")
    steps: list[Step] = Field([], description="The 2 to 6 most important steps, in the order the project works")
    beneficiaries: list[Beneficiary] = Field([], description="The 3 groups that profit most")
    starts: SkipJsonSchema[list[Start]] = []
    outputs: SkipJsonSchema[list[Output]] = []
    website: SkipJsonSchema[str | None] = None
