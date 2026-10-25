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
    # their staff page, shown when no email is found (some institutions hide addresses behind scripts)
    page: SkipJsonSchema[str | None] = None


class Institution(BaseModel):
    name: str
    coordinator: bool = Field(False, description="True only for the institution that coordinates the project")
    description: str = Field(description="What it does in general, its field, at most 5 words; never its project role")
    email: str | None = Field(None, description="Only as written in the documents or search results")


class Kpis(BaseModel):
    kpis: list[Kpi]


class Contact(BaseModel):
    institution: str | None = None
    position: str | None = None
    email: str | None = Field(None, description="Exactly as shown in the search results")
    linkedin: str | None = Field(None, description="LinkedIn URL exactly as given in the search results")
    page: str | None = Field(None, description="Their staff or contact page, URL exactly as in the search results")


class Overview(BaseModel):
    period: str | None = Field(None, description="Project duration as 'MM/YYYY – MM/YYYY'")
    title: str = Field(description="The project's short name or acronym as written, e.g. 'AInspect2Twin'")
    subtitle: str = Field(description="The essence of the project in 5 to 7 words, a phrase, not a sentence")
    kpis: list[Kpi] = Field(
        [], description="3 to 5 performance indicators, numbers only, that best represent the project"
    )
    leads: list[Person] = Field([], description="The people who lead the project, at most 6")
    institutions: list[Institution] = Field([], description="Coordinator first, then the main partners, at most 9")
    # the project page of the fact sheet, not asked from the model again
    website: SkipJsonSchema[str | None] = None
