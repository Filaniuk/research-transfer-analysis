from pydantic import BaseModel, Field


class Logic(BaseModel):
    situation: str = Field(description="Why the project is needed, at most 12 words")
    approach: str = Field(description="How it works towards the goal, at most 12 words")
    goal: str = Field(description="What it wants to achieve, at most 12 words")
    status: str = Field(description="What has been reached so far, at most 12 words")


class Milestone(BaseModel):
    date: str = Field(description="'MM/YYYY'")
    text: str = Field(description="At most 5 words")


class Area(BaseModel):
    title: str = Field(description="Work area, at most 3 words")
    items: list[str] = Field(description="At most 3 topics, at most 4 words each")


class Introduction(BaseModel):
    logic: Logic
    milestones: list[Milestone] = Field([], description="At most 4, within the project duration")
    areas: list[Area] = Field([], description="Exactly 3 work areas")
    sources: list[str] = Field([], description="'file.pdf, S. 3' or the bare URL for everything above")
