from pydantic import BaseModel, Field


def all_required(schema: dict) -> None:
    """Makes the model fill in every field."""
    schema["required"] = list(schema["properties"])


class Term(BaseModel):
    term: str = Field(description="A technical term exactly as it appears in the texts above")
    explanation: str = Field(description="What it means in plain words, at most 12 words")


class Glossary(BaseModel):
    terms: list[Term] = Field([], description="One per term, in the given order")
