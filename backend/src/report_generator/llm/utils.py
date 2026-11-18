import logging
import re
import time
from collections.abc import Iterable, Iterator

from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

SCHEME = re.compile(r"^https?://(www\.)?")
FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def within[T](chunks: Iterable[T], seconds: float) -> Iterator[T]:
    """The chunks of a streamed reply, until it has taken longer than seconds in all."""
    deadline = time.monotonic() + seconds
    for chunk in chunks:
        if time.monotonic() > deadline:
            raise TimeoutError(f"no complete reply within {seconds} s")
        yield chunk


def validate[T: BaseModel](content: str, schema: type[T]) -> T | ValidationError:
    """The content in schema, also inside a ```json fence, which a reply without the JSON grammar may add."""
    fenced = FENCE.match(content)
    try:
        return schema.model_validate_json(fenced.group(1) if fenced else content)
    except ValidationError as error:
        return error


def format_result(result: dict) -> str:
    """A search result as the model reads it."""
    published = f" (published {result['published_date']})" if result.get("published_date") else ""
    return f"[{result['url']}] {result['title']}{published}\n{result['content']}"


def results_text(seen: dict[str, dict]) -> str:
    """Every result as 'url title content', to check model output against what it was shown."""
    return "\n".join(f"{url} {result.get('title', '')} {result['content']}" for url, result in seen.items())


def host(url: str) -> str:
    """The site of a web address, in lower case, without scheme and www."""
    return SCHEME.sub("", url).split("/")[0].casefold()


def shown(url: str | None, text: str) -> bool:
    """A web address the model was actually shown; text is the material in lower case with single spaces."""
    if not url:
        return False
    found = url.startswith("http") and SCHEME.sub("", url).rstrip("/").casefold() in text
    if not found:
        log.info("web: dropped link %s, not in the documents or search results", url)
    return found
