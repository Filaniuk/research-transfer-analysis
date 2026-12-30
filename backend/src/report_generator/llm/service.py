import functools
import json
import logging
import threading
import time

import httpx2
import openai
from openai import OpenAI, Timeout
from openai.types.chat import ChatCompletionMessage
from pydantic import BaseModel, Field, ValidationError

from report_generator import config
from report_generator.llm import prompts
from report_generator.llm.utils import validate, within

log = logging.getLogger(__name__)

CHUNK_SILENCE_SECONDS = 90
CHUNK_REPLY_SECONDS = 400
MAX_RETRIES = 2
OVERRUN_RETRIES = 1
MAX_CORRECTIONS = 2
OUTAGE_PAUSES = (30, 120, 300)
ENDING_CHARS = 300
RUNAWAY_SPACES = 200
RUNAWAY_TAIL = 300
RUNAWAY_PIECE = 100
MAX_REPLY_CHARS = 70_000
NO_THINKING = {"chat_template_kwargs": {"enable_thinking": False}}
NO_SWITCH = ("mistral", "magistral")
FAILED = (openai.APIError, httpx2.TransportError, TimeoutError)
OUTAGE = (openai.APIConnectionError, openai.InternalServerError)


class RunawayError(TimeoutError):
    """The answer repeats whitespace or one piece endlessly."""


@functools.cache
def client() -> OpenAI:
    if not config.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY is not set: add it to backend/.env or the environment")
    return OpenAI(
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL,
        max_retries=MAX_RETRIES,
        timeout=Timeout(CHUNK_SILENCE_SECONDS, connect=10),
    )


@functools.cache
def slots() -> threading.BoundedSemaphore:
    """Limits the number of parallel gateway requests."""
    return threading.BoundedSemaphore(config.LLM_WORKERS)


def complete[T: BaseModel](
    messages: list[dict],
    schema: type[T],
    model: str | None = None,
    thinking: bool = True,
    temperature: float | None = None,
) -> T:
    """Asks the model for an answer in the schema and lets it correct invalid output."""
    options = {
        "temperature": config.MAIN_TEMPERATURE if temperature is None else temperature,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
        },
    }
    model = model or config.LLM_BASE_MODEL
    # Mistral tokenizers refuse the switch with a 400; those models have none
    if not thinking and not any(name in model.casefold() for name in NO_SWITCH):
        options["extra_body"] = NO_THINKING
    messages = list(messages)
    for attempt in range(1, MAX_CORRECTIONS + 2):
        try:
            content = reply(messages, model, schema.__name__, **options).content or ""
        except RunawayError:
            if "response_format" not in options:
                raise
            log.warning("llm: %s %s asking again without the JSON grammar", model, schema.__name__)
            del options["response_format"]
            schema_text = json.dumps(schema.model_json_schema(), ensure_ascii=False)
            messages.append({"role": "user", "content": prompts.SCHEMA_PROMPT.format(schema=schema_text)})
            continue
        result = validate(content, schema)
        if isinstance(result, schema):
            return result
        log.warning("llm: invalid %s (attempt %d/%d): %s", schema.__name__, attempt, MAX_CORRECTIONS + 1, result)
        # the error lets the model correct its mistake
        messages += [
            {"role": "assistant", "content": content},
            {"role": "user", "content": prompts.CORRECTION_PROMPT.format(error=result)},
        ]
    raise result


def attempt[T: BaseModel](task: str | list[dict], schema: type[T], failure: str, **options) -> T | None:
    """complete(), but a failed call is logged and gives None."""
    messages = [{"role": "user", "content": task}] if isinstance(task, str) else task
    try:
        return complete(messages, schema, **options)
    except (*FAILED, ValidationError) as error:
        log.warning("%s (%r)", failure, error)
        return None


def reply(messages: list[dict], model: str, label: str, **options) -> ChatCompletionMessage:
    """Asks for one reply, again after a pause while the gateway is down."""
    for pause in OUTAGE_PAUSES:
        try:
            return streamed(messages, model, label, **options)
        except OUTAGE as error:
            log.warning("llm: %s %s the gateway does not answer (%r), next try in %d s", model, label, error, pause)
            time.sleep(pause)
    return streamed(messages, model, label, **options)


def streamed(messages: list[dict], model: str, label: str, **options) -> ChatCompletionMessage:
    """Streams one reply and asks again if it stalls, breaks off or takes too long."""
    prompt = conversation(messages)
    log.debug("llm: %s %s prompt, %d chars:\n%s", model, label, len(prompt), prompt)
    overruns = 0
    for attempt in range(1, MAX_RETRIES + 2):
        queued = time.monotonic()
        with slots():
            start = time.monotonic()
            request = client().chat.completions.stream(
                model=model,
                messages=messages,
                stream_options={"include_usage": True},
                **options,
            )
            with request as stream:
                first = content = None
                thought = answered = blank = 0
                ending = tail = thinking_tail = ""
                try:
                    for event in within(stream, CHUNK_REPLY_SECONDS):
                        first = first or time.monotonic()
                        if content is None and event.type == "content.delta":
                            content = time.monotonic()
                        if event.type == "chunk" and event.chunk.choices:
                            delta = event.chunk.choices[0].delta
                            reasoning = getattr(delta, "reasoning_content", None) or getattr(delta, "reasoning", None)
                            piece = delta.content or ""
                            thought, answered = thought + len(reasoning or ""), answered + len(piece)
                            ending = (ending + (reasoning or "") + piece)[-ENDING_CHARS:]
                            blank = blank + len(piece) if not piece.strip() else len(piece) - len(piece.rstrip())
                            tail = (tail + piece)[-RUNAWAY_TAIL:]
                            thinking_tail = (thinking_tail + (reasoning or ""))[-RUNAWAY_TAIL:]
                            if blank >= RUNAWAY_SPACES:
                                raise RunawayError(f"{blank} whitespace characters in a row")
                            if looping(tail):
                                raise RunawayError(f"{tail[-20:]!r} repeated")
                            if looping(thinking_tail):
                                raise TimeoutError("the thinking repeats itself")
                            if thought + answered > MAX_REPLY_CHARS:
                                raise TimeoutError(f"more than {MAX_REPLY_CHARS} characters")
                    completion = stream.get_final_completion()
                except RunawayError:
                    log.warning(
                        "llm: %s %s ran away after %.1f s: whitespace or one piece without end, %d chars of thinking "
                        "and %d of answer",
                        model,
                        label,
                        time.monotonic() - start,
                        thought,
                        answered,
                    )
                    raise
                except FAILED as error:
                    log.warning(
                        "llm: %s %s broke off after %.1f s (%r) with %d chars of thinking and %d of answer, ending: %r",
                        model,
                        label,
                        time.monotonic() - start,
                        error,
                        thought,
                        answered,
                        ending,
                    )
                    overruns += isinstance(error, TimeoutError)
                    if attempt > MAX_RETRIES or overruns > OVERRUN_RETRIES:
                        raise
                    log.warning("llm: %s %s asking again (%d/%d)", model, label, attempt, MAX_RETRIES)
                    continue
        usage = completion.usage
        thinking = getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", None)
        log.info(
            "llm: %s %s took %.1f s (waited %.1f s, first chunk %s s, first content %s s), %s tokens in, %s out, %s thinking",
            model,
            label,
            time.monotonic() - start,
            start - queued,
            since(start, first),
            since(start, content),
            getattr(usage, "prompt_tokens", None),
            getattr(usage, "completion_tokens", None),
            thinking,
        )
        log.debug("llm: %s %s reply:\n%s", model, label, completion.choices[0].message.content)
        return completion.choices[0].message


def looping(tail: str) -> bool:
    """Whether the text ends in one short piece repeated over and over."""
    return len(tail) >= RUNAWAY_TAIL and any(
        tail[-RUNAWAY_TAIL + size :] == tail[-RUNAWAY_TAIL:-size] for size in range(1, RUNAWAY_PIECE + 1)
    )


def since(start: float, moment: float | None) -> str:
    return "-" if moment is None else f"{moment - start:.1f}"


def conversation(messages: list[dict]) -> str:
    """The messages for the debug log, without image data."""
    return "\n\n".join(
        f"{message['role']}:\n"
        + (
            message["content"]
            if isinstance(message["content"], str)
            else "\n".join(part["text"] if part["type"] == "text" else "[image]" for part in message["content"])
        )
        for message in messages
    )


class Condensed(BaseModel):
    texts: list[str] = Field(description="The shortened texts, in the given order")


def condense(texts: list[tuple[str, int]]) -> list[str]:
    """Has the model shorten the texts over their word limit."""
    long = [(index, text, words) for index, (text, words) in enumerate(texts) if len(text.split()) > words]
    result = [text for text, _ in texts]
    if not long:
        return result
    listed = "\n".join(f"{number}. (at most {words} words) {text}" for number, (_, text, words) in enumerate(long, 1))
    task = [{"role": "user", "content": prompts.CONDENSE_PROMPT.format(texts=listed)}]
    rewritten = complete(task, Condensed, thinking=False).texts
    for (index, text, words), shorter in zip(long, rewritten):
        result[index] = shorter.strip() or text
        if len(result[index].split()) > words:
            log.info("condense: %r still has more than %d words", result[index], words)
    return result
