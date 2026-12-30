from pydantic import BaseModel, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

from report_generator.sections.schemas import Term


class Asset(BaseModel):
    name: str = Field(description="The core asset in 2 to 5 plain German words, e.g. 'Offene Chiparchitektur'")
    product: str = Field(description="What a customer could buy and in what form, plain German, at most 20 words")
    solution: str = Field(
        description="What work, cost or risk it removes for customers, plain German, at most 20 words"
    )
    quote: str = Field(description="A passage copied character by character from the documents that shows the asset")
    access: str = Field(description="'open' (open source or open data), 'protected' or 'unclear'")
    access_quote: str = Field("", description="Words copied verbatim from the documents that show the access")


class Category(BaseModel):
    name: str = Field(description="A business model, named for this field, 1 to 3 plain German words")


class Bullet(BaseModel):
    text: str = Field(description="A fact behind the score, one plain German phrase, at most 15 words")
    quote: str = Field(description="The passage of the source that states it, copied exactly, never translated")
    source: str = Field(description="The search result's URL exactly as found, or the project document's name as given")


class Rationale(BaseModel):
    score: int = Field(description="1 (weak) to 5 (strong)")
    why: str = Field(description="The main reason for the score, plain German, at most 20 words")
    points: SkipJsonSchema[list[Bullet]] = []


class Model(BaseModel):
    category: int = Field(description="The number of its category in the list")
    meaning: str = Field(description="What customers get and in what form, plain German, at most 20 words")
    payer: str = Field(description="Who pays, 1 to 6 plain German words")
    revenue: str = Field(description="How the money flows, 1 to 6 plain German words")
    relevance: Rationale = Field(description="How well this model matches how its customers work and buy today")
    scalability: Rationale = Field(description="How revenue can grow without costs and staff growing as fast")
    fit: Rationale = Field(description="How well it fits the core asset, its access and the team")
    feasibility: Rationale = Field(description="How little must be built, integrated and run technically")
    entry: Rationale = Field(description="How fast the first paying customers can be won")
    example_offer: str = Field(description="An example offer sold under this model, at most 12 words")


class Models(BaseModel):
    categories: list[Category] = Field(description="The 6 to 10 business models that fit this research, best first")
    models: list[Model] = Field(description="4 different categories with the strongest potential")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")

    @model_validator(mode="after")
    def comparable(self) -> "Models":
        """Checks that 6 to 10 models are listed and 4 different ones rated."""
        if not 6 <= len(self.categories) <= 10:
            raise ValueError(f"name 6 to 10 business models, not {len(self.categories)}")
        rated = {model.category for model in self.models if 1 <= model.category <= len(self.categories)}
        if len(rated) < 4:
            raise ValueError("rate 4 different categories of your list")
        return self


class Evidence(BaseModel):
    # fields, not one list: each criterion gets its own short list
    relevance: list[Bullet] = Field([], description="2 or 3 sourced facts behind the relevance score")
    scalability: list[Bullet] = Field([], description="2 or 3 sourced facts behind the scalability score")
    fit: list[Bullet] = Field([], description="2 or 3 sourced facts behind the fit score")
    feasibility: list[Bullet] = Field([], description="2 or 3 sourced facts behind the feasibility score")
    entry: list[Bullet] = Field([], description="2 or 3 sourced facts behind the entry score")


class Revised(BaseModel):
    unproven: list[int] = Field([], description="The numbers of the facts their own quote does not state")
    against: list[int] = Field([], description="The numbers of the facts that say the opposite of the reason")
    why: str = Field("", description="A reason that agrees with them, at most 20 words; empty if none contradicts it")
    score: int = Field(0, description="The score that fits the new reason, one higher or lower at most")


class Revision(BaseModel):
    relevance: Revised = Revised()
    scalability: Revised = Revised()
    fit: Revised = Revised()
    feasibility: Revised = Revised()
    entry: Revised = Revised()


class BusinessModels(BaseModel):
    asset: Asset | None = None
    categories: list[Category] = []
    models: list[Model] = []
    glossary: list[Term] = []
