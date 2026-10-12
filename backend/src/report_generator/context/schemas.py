from pydantic import BaseModel


class Context(BaseModel):
    id: str
    title: str
    files: list[str]
