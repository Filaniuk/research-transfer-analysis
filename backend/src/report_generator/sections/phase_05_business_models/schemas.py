from pydantic import BaseModel, Field, model_validator

from report_generator.sections.phase_02_introduction.schemas import Term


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


class Link(BaseModel):
    name: str = Field(description="Who reports it or the company, at most 5 words, as in the search results")
    url: str = Field(description="The search result's page, exactly as found")


class Rationale(BaseModel):
    score: int = Field(description="1 (weak) to 5 (strong)")
    why: str = Field(description="One concrete fact that explains the score, plain German, at most 20 words")
    sources: list[Link] = Field([], description="1 to 3 search results that show it")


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
    categories: list[Category] = Field(description="The 6 to 10 business models that fit this research, software first")
    models: list[Model] = Field(description="4 different categories with the strongest potential, always the first")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")

    @model_validator(mode="after")
    def comparable(self) -> "Models":
        """6 to 10 listed, 4 different rated, software among them."""
        if not 6 <= len(self.categories) <= 10:
            raise ValueError(f"name 6 to 10 business models, not {len(self.categories)}")
        rated = {model.category for model in self.models if 1 <= model.category <= len(self.categories)}
        if len(rated) < 4 or 1 not in rated:
            raise ValueError("rate 4 different categories of your list, always the first, software")
        return self


class Support(BaseModel):
    key: str = Field(description="The key of the reason and its source, e.g. 'S1'")
    quote: str = Field("", description="A passage of the source that states the reason, copied exactly; else empty")


class Supports(BaseModel):
    items: list[Support] = Field([], description="One per reason and source")


class BusinessModels(BaseModel):
    asset: Asset | None = None
    categories: list[Category] = []
    models: list[Model] = []
    glossary: list[Term] = []
