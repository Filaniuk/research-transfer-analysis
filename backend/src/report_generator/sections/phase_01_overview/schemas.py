from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema


class Kpi(BaseModel):
    label: str = Field(description="1 to 3 words")
    value: str = Field(
        description="Only a number as written in the source, optionally with %, € or Mio./Mrd./Tsd.; e.g. '8', '38,7 Mio. €'"
    )
    source: str = Field("", description="Document name and page, or the URL the value comes from")


class Person(BaseModel):
    name: str = Field(description="A natural person, never an organization")
    institution: str | None = Field(None, description="The one university or company, e.g. 'Hochschule München'")
    position: str | None = Field(
        None, description="Their job there, e.g. 'Professor für Rechnerarchitektur'; never their role in the project"
    )
    email: str | None = Field(None, description="Only as written in the documents or search results")
    linkedin: str | None = Field(None, description="LinkedIn profile URL exactly as found in the search results")
    page: SkipJsonSchema[str | None] = None


class Institution(BaseModel):
    name: str
    role: str = Field(
        "partner",
        description="'coordinator' for the institution that coordinates the project, 'funder' for a body that only "
        "finances it, otherwise 'partner'",
    )
    description: str = Field(description="What it does in general, its field, at most 5 words; never its project role")
    units: list[str] = Field(
        [],
        description="The faculties, departments, institutes or chairs of it that take part, as the sources name them, "
        "at most 6",
    )
    email: str | None = Field(None, description="Only as written in the documents or search results")
    page: SkipJsonSchema[str | None] = None


class Team(BaseModel):
    people: list[Person] = Field([], description="Each person once; an empty list if there is none")


class Partners(BaseModel):
    institutions: list[Institution] = Field([], description="Each institution once; an empty list if there is none")


class Participants(BaseModel):
    leads: list[Person] = Field([], description="The people who lead the project, at most 8")
    researchers: list[Person] = Field(
        [],
        description="The scientific staff, doctoral students and co-authors of the project's papers who work on it, "
        "never the leads, at most 14",
    )
    institutions: list[Institution] = Field([], description="Coordinator first, then the partners, then the funders")


class Overview(Participants):
    period: str | None = Field(None, description="Project duration as 'MM/YYYY – MM/YYYY'")
    title: str = Field(description="The project's short name or acronym as written, e.g. 'AInspect2Twin'")
    subtitle: str = Field(description="The essence of the project in 5 to 7 words, a phrase, not a sentence")
    kpis: list[Kpi] = Field([], description="At most 2 organisational figures of the project, numbers only")
    website: SkipJsonSchema[str | None] = None
    partners: SkipJsonSchema[list[str]] = []
