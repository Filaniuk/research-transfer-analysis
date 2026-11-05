from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from report_generator.sections.phase_02_introduction.schemas import Term


class Asset(BaseModel):
    name: str = Field(description="The core asset in 2 to 5 plain German words, e.g. 'KI-Bauwerkszwilling'")
    product: str = Field(description="What a customer could buy and in what form, plain German, at most 20 words")
    solution: str = Field(
        description="What work, cost or risk it removes for customers, plain German, at most 20 words"
    )
    quote: str = Field(description="Words copied verbatim from the documents that show the asset")
    access: str = Field(description="'open' (open source or open data), 'protected' or 'unclear'")
    access_quote: str = Field("", description="Words copied verbatim from the documents that show the access")


class Category(BaseModel):
    name: str = Field(description="A way of earning money in this field, 1 to 3 plain German words")


class Link(BaseModel):
    name: str = Field(description="Who reports it or the company, at most 5 words, as in the search results")
    url: str = Field(description="The search result's page, exactly as found")


class Rationale(BaseModel):
    score: int = Field(description="1 (weak) to 3 (strong)")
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
    competition: Rationale = Field(description="How much room the market leaves; sources are the competitors")
    example_offer: str = Field(description="An example offer sold under this model, at most 12 words")
    verdict: str = Field(description="When this is the right first choice or why not, one sentence, at most 25 words")
    # set in code
    score: SkipJsonSchema[int] = 0
    potential: SkipJsonSchema[str] = ""
    best: SkipJsonSchema[bool] = False


class Models(BaseModel):
    categories: list[Category] = Field([], description="The 6 to 10 ways companies earn money in this field")
    models: list[Model] = Field([], description="The 3 or 4 categories with the strongest potential")
    glossary: list[Term] = Field([], description="At most 3 terms the texts could not avoid")


class BusinessModels(BaseModel):
    asset: Asset | None = None
    categories: list[Category] = []
    models: list[Model] = []
    glossary: list[Term] = []
    # set in code
    weights: dict[str, int] = {}
