from pydantic import BaseModel, Field


class Article(BaseModel):
    relevance: str = Field(description="'very_high', 'high' or 'medium'")
    title: str = Field(description="The title exactly as published")
    year: str = Field("", description="The year it was published, 'YYYY'")
    why: str = Field(description="Why it is useful for this project, one plain German sentence, at most 20 words")
    authors: list[str] = Field([], description="The main authors as written, at most 3")
    url: str = Field(description="Its page at the publisher, the DOI, arXiv or a repository, exactly as found")


class RelevantArticles(BaseModel):
    articles: list[Article] = Field([], description="The 4 to 6 most relevant articles by others, most relevant first")
