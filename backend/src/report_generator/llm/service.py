import functools
import logging
import threading
import time

import httpx2
from openai import DefaultHttpxClient, OpenAI, Timeout
from pydantic import BaseModel, Field, ValidationError

from report_generator import config
from report_generator.llm import prompts

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
REQUEST_TIMEOUT = 240

client_lock = threading.Lock()


def client() -> OpenAI:
    """The one shared client: its connection pool caps parallel gateway requests at LLM_WORKERS across threads."""
    with client_lock:
        return create_client()


@functools.cache
def create_client() -> OpenAI:
    if not config.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY is not set: add it to backend/.env or the environment")
    return OpenAI(
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL,
        max_retries=2,
        timeout=Timeout(REQUEST_TIMEOUT, connect=10),
        http_client=DefaultHttpxClient(limits=httpx2.Limits(max_connections=config.LLM_WORKERS)),
    )


def complete[T: BaseModel](
    messages: list[dict], schema: type[T], model: str | None = None, timeout: float = REQUEST_TIMEOUT
) -> T:
    """Schema-bound chat completion; invalid output goes back to the model with the error to correct it."""
    model = model or config.LLM_BASE_MODEL
    messages = list(messages)
    for attempt in range(1, MAX_ATTEMPTS + 1):
        content = generate(messages, schema, model, timeout)
        result = validate(content, schema)
        if isinstance(result, schema):
            return result
        log.warning("invalid output from %s (attempt %d/%d): %s", model, attempt, MAX_ATTEMPTS, result)
        # at temperature 0 a plain retry repeats the same output; the error lets the model correct it
        messages += [
            {"role": "assistant", "content": content},
            {"role": "user", "content": prompts.CORRECTION_PROMPT.format(error=result)},
        ]
    raise result


def generate(messages: list[dict], schema: type[BaseModel], model: str, timeout: float) -> str:
    """One gateway call with the schema as JSON response format; returns the raw text."""
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
    }
    log.info("llm: waiting for %s to answer as %s", model, schema.__name__)
    start = time.monotonic()
    # streamed: the timeout then means no new text for that long, so a long answer is never cut off
    stream = client().chat.completions.create(
        model=model, messages=messages, response_format=response_format, temperature=0, timeout=timeout, stream=True
    )
    content = "".join(chunk.choices[0].delta.content or "" for chunk in stream if chunk.choices)
    log.info("llm: %s answered as %s in %.1f s", model, schema.__name__, time.monotonic() - start)
    return content


class Condensed(BaseModel):
    texts: list[str] = Field(description="The shortened texts, in the given order")


def condense(texts: list[tuple[str, int]]) -> list[str]:
    """Each text within its word limit: the model rewrites the ones that are too long, never cut off with '…'."""
    long = [(index, text, words) for index, (text, words) in enumerate(texts) if len(text.split()) > words]
    result = [text for text, _ in texts]
    if not long:
        return result
    listed = "\n".join(f"{number}. (at most {words} words) {text}" for number, (_, text, words) in enumerate(long, 1))
    rewritten = complete([{"role": "user", "content": prompts.CONDENSE_PROMPT.format(texts=listed)}], Condensed).texts
    for (index, text, words), shorter in zip(long, rewritten):
        result[index] = shorter.strip() or text
        if len(result[index].split()) > words:
            log.info("condense: %r still has more than %d words", result[index], words)
    return result


def validate[T: BaseModel](content: str, schema: type[T]) -> T | ValidationError:
    try:
        return schema.model_validate_json(content)
    except ValidationError as error:
        return error
