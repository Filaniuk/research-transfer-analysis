import functools
import logging
import threading
import time

import httpx2
import openai
from openai import DefaultHttpxClient, OpenAI, Timeout
from openai.types.chat import ChatCompletionMessage
from pydantic import BaseModel, Field

from report_generator import config
from report_generator.llm import prompts
from report_generator.llm.utils import validate, within

log = logging.getLogger(__name__)

SILENCE_SECONDS = 90
REPLY_SECONDS = 300
MAX_RETRIES = 2
MAX_CORRECTIONS = 2
FAILED = (openai.APIError, httpx2.TransportError, TimeoutError)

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
        max_retries=MAX_RETRIES,
        timeout=Timeout(SILENCE_SECONDS, connect=10),
        http_client=DefaultHttpxClient(limits=httpx2.Limits(max_connections=config.LLM_WORKERS)),
    )


def complete[T: BaseModel](messages: list[dict], schema: type[T], model: str | None = None) -> T:
    """Schema-bound chat completion; invalid output goes back to the model with the error to correct it."""
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
    }
    messages = list(messages)
    for attempt in range(1, MAX_CORRECTIONS + 2):
        content = reply(messages, model, response_format=response_format).content or ""
        result = validate(content, schema)
        if isinstance(result, schema):
            return result
        log.warning("llm: invalid %s (attempt %d/%d): %s", schema.__name__, attempt, MAX_CORRECTIONS + 1, result)
        # at temperature 0 a plain retry repeats the same output; the error lets the model correct it
        messages += [
            {"role": "assistant", "content": content},
            {"role": "user", "content": prompts.CORRECTION_PROMPT.format(error=result)},
        ]
    raise result


def reply(messages: list[dict], model: str | None = None, **options) -> ChatCompletionMessage:
    """One streamed model reply; asked again if it falls silent or breaks off, not if it runs over REPLY_SECONDS."""
    model = model or config.LLM_BASE_MODEL
    for attempt in range(1, MAX_RETRIES + 2):
        start = time.monotonic()
        with client().chat.completions.stream(model=model, messages=messages, temperature=0, **options) as stream:
            try:
                for _ in within(stream, REPLY_SECONDS):
                    pass
                message = stream.get_final_completion().choices[0].message
            except FAILED as error:
                if attempt > MAX_RETRIES or isinstance(error, TimeoutError):
                    raise
                log.warning("llm: %s stalled (%r), asking again (%d/%d)", model, error, attempt, MAX_RETRIES)
                continue
        log.info("llm: %s replied in %.1f s", model, time.monotonic() - start)
        return message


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
