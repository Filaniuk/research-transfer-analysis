from pydantic import BaseModel, ConfigDict, Field
from pydantic.json_schema import SkipJsonSchema

from report_generator.sections.schemas import all_required


class Article(BaseModel):
    relevance: str = Field(description="'very_high', 'high' or 'medium'")
    title: str = Field(description="The title exactly as published")
    year: str = Field("", description="The year it was published, 'YYYY'")
    why: str = Field(description="What it shows and what that helps with, one plain German sentence, at most 20 words")
    url: str = Field(description="Its page at the publisher, the DOI, arXiv or a repository, exactly as found")


class Picks(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    article_1: Article | None = None
    article_2: Article | None = None
    article_3: Article | None = None
    article_4: Article | None = None
    article_5: Article | None = None
    article_6: Article | None = None
    article_7: Article | None = None
    article_8: Article | None = None
    article_9: Article | None = None
    article_10: Article | None = None


class RelevantArticles(BaseModel):
    model_config = ConfigDict(json_schema_extra=all_required)

    # fields, not a list: a list made the model write on until it timed out
    picks: Picks | None = Field(
        None,
        description="The 9 or 10 most relevant articles by others, most relevant first, at most 3 on the same topic",
    )
    articles: SkipJsonSchema[list[Article]] = []
