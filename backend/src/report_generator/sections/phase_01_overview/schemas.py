from pydantic import BaseModel, Field


class Kpi(BaseModel):
    label: str = Field(description="1 to 3 words")
    value: str = Field(
        description="Only a number as written in the source, optionally with %, € or Mio./Mrd./Tsd.; e.g. '8', '38,7 Mio. €'"
    )
    source: str = Field("", description="Document name and page, or the URL the value comes from")


class Person(BaseModel):
    name: str = Field(description="A natural person, never an organization")
    institution: str | None = Field(None, description="The one university or company, e.g. 'Hochschule München'")
    position: str | None = Field(None, description="The position there, e.g. 'Professor für Rechnerarchitektur'")
    email: str | None = Field(None, description="Only as written in the documents or search results")
    linkedin: str | None = Field(None, description="LinkedIn profile URL exactly as found in the search results")


class Institution(BaseModel):
    name: str
    coordinator: bool = Field(False, description="True only for the institution that coordinates the project")
    description: str = Field(description="What it does in general, its field, at most 5 words; never its project role")
    email: str | None = Field(None, description="Only as written in the documents or search results")
    linkedin: str | None = Field(None, description="LinkedIn page URL exactly as found in the search results")


class Overview(BaseModel):
    period: str | None = Field(None, description="Project duration as 'MM/YYYY – MM/YYYY'")
    title: str = Field(description="The project, at most 10 words")
    subtitle: str = Field(description="The essence of the project in 5 to 7 words, a phrase, not a sentence")
    kpis: list[Kpi] = Field(
        [], description="3 to 5 performance indicators, numbers only, that best represent the project"
    )
    leads: list[Person] = Field([], description="The people who lead the project, at most 6")
    institutions: list[Institution] = Field([], description="Coordinator first, then the main partners, at most 9")
