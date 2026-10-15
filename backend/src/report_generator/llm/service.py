import functools
import logging

from openai import OpenAI, Timeout
from pydantic import BaseModel, ValidationError

from report_generator import config

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3


@functools.cache
def client() -> OpenAI:
    if not config.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY is not set: add it to backend/.env or the environment")
    return OpenAI(
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL,
        max_retries=6,
        timeout=Timeout(1800, connect=10),
    )


def complete[T: BaseModel](messages: list[dict], schema: type[T], model: str | None = None) -> T:
    """Schema-bound chat completion; output that fails validation is requested again."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client().chat.completions.parse(
                model=model or config.LLM_BASE_MODEL, messages=messages, response_format=schema, temperature=0
            )
            message = response.choices[0].message
            if message.parsed is not None:
                return message.parsed
            error: Exception = ValueError(f"no structured output: {message.refusal or message.content!r:.300}")
        except ValidationError as exc:
            error = exc
        log.warning(
            "invalid output from %s (attempt %d/%d): %s", model or config.LLM_BASE_MODEL, attempt, MAX_ATTEMPTS, error
        )
    raise error
