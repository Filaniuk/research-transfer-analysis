from pydantic import BaseModel, Field


class Kpi(BaseModel):
    label: str
    value: str
    note: str = ""


class Overview(BaseModel):
    kicker: str = Field(description="Series and reporting period, e.g. 'Forschungsradar 02/2026 · Berichtszeitraum …'")
    title: str
    subtitle: str
    kpis: list[Kpi] = []
    summary: list[str] = Field(description="Short paragraphs; **bold** marks the key phrases")
