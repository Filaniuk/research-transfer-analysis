import html
import logging
import re
import time
from collections.abc import Iterable, Iterator

from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

SCHEME = re.compile(r"^https?://(www\.)?")
FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)
HIDDEN = re.compile(r"<!--.*?-->|<(script|style|noscript|svg|template|head)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
BLOCK = re.compile(
    r"<(?:br|/?(?:p|div|li|ul|ol|dl|dt|dd|tr|td|th|table|h[1-6]|section|article|header|footer|nav|main|aside))\b[^>]*>",
    re.IGNORECASE,
)
TAG = re.compile(r"<[^>]+>")


def html_text(page: str) -> str:
    """The visible text of an HTML page."""
    text = html.unescape(TAG.sub(" ", BLOCK.sub("\n", HIDDEN.sub(" ", page))))
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def within[T](chunks: Iterable[T], seconds: float) -> Iterator[T]:
    """Yields the reply's chunks until the time is up."""
    deadline = time.monotonic() + seconds
    for chunk in chunks:
        if time.monotonic() > deadline:
            raise TimeoutError(f"no complete reply within {seconds} s")
        yield chunk


def validate[T: BaseModel](content: str, schema: type[T]) -> T | ValidationError:
    """Parses the content into the schema, also inside a ```json fence."""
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
    """All results as one text, to check the model's output against."""
    return "\n".join(f"{url} {result.get('title', '')} {result['content']}" for url, result in seen.items())


def host(url: str) -> str:
    """The site of a web address, in lower case, without scheme and www."""
    return SCHEME.sub("", url).split("/")[0].casefold()


def shown(url: str | None, text: str) -> bool:
    """Whether the model was shown this web address."""
    if not url:
        return False
    found = url.startswith("http") and SCHEME.sub("", url).rstrip("/").casefold() in text
    if not found:
        log.info("web: dropped link %s, not in the documents or search results", url)
    return found
