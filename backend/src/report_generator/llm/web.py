import functools
import hashlib
import json
import logging
import shutil
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from pydantic import BaseModel, ValidationError

from report_generator import config
from report_generator.llm import prompts
from report_generator.llm import service as llm
from report_generator.llm.utils import format_result

log = logging.getLogger(__name__)

MAX_RESULTS = 5
PARALLEL_SEARCHES = 2
MIN_SCORE = 0.3
MAX_PAGE_CHARS = 30_000
TAVILY_TIMEOUT = 60

SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the public web; returns titles, URLs and relevant passages",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
}
FINAL = {"type": "function", "function": {"name": "final_answer"}}


def research[T: BaseModel](
    task: str, schema: type[T], max_searches: int, results: int = MAX_RESULTS
) -> tuple[T, dict[str, dict]]:
    """investigate() once per task: answers are kept until forget(), so a rerun repeats only the calls that failed."""
    key = hashlib.sha256(f"{schema.__name__}\n{max_searches}\n{results}\n{task}".encode()).hexdigest()
    path = config.LOCAL_DATA_DIR / "research" / f"{key}.json"
    if path.exists():
        log.info("web %s: reusing the answer of an earlier run", schema.__name__)
        kept = json.loads(path.read_text())
        return schema.model_validate(kept["answer"]), kept["seen"]
    answer, seen = investigate(task, schema, max_searches, results)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"answer": answer.model_dump(mode="json"), "seen": seen}, ensure_ascii=False))
    return answer, seen


def forget() -> None:
    """Drops the kept research answers, once a report is done or starts over."""
    shutil.rmtree(config.LOCAL_DATA_DIR / "research", ignore_errors=True)


def investigate[T: BaseModel](
    task: str, schema: type[T], max_searches: int, results: int = MAX_RESULTS
) -> tuple[T, dict[str, dict]]:
    """Model plans, runs at most max_searches searches of up to results results each and answers in schema; also
    returns every result seen, by URL."""
    prompt = prompts.RESEARCH_PROMPT.format(
        today=datetime.now(UTC).date(),
        parallel=PARALLEL_SEARCHES,
        max_searches=max_searches,
        turns=-(-max_searches // PARALLEL_SEARCHES),
    )
    messages = [{"role": "system", "content": prompt}, {"role": "user", "content": task}]
    final_answer = {"name": "final_answer", "description": "Submit the final answer; ends the research"}
    tools = [SEARCH_TOOL, {"type": "function", "function": {**final_answer, "parameters": schema.model_json_schema()}}]
    seen: dict[str, dict] = {}
    searches = 0
    start = time.monotonic()
    name = schema.__name__
    log.info("web %s: researching with up to %d searches", name, max_searches)
    while True:
        # with no searches left the model answers in the same conversation: faster than starting over with all of it
        last = searches >= max_searches
        if last:
            messages.append({"role": "user", "content": prompts.ANSWER_NOW})
        log.info("web %s: waiting for the model (%d searches done)", name, searches)
        try:
            message = llm.reply(messages, tools=tools[1:] if last else tools, tool_choice=FINAL if last else "auto")
        except llm.FAILED as error:
            log.warning("web %s: no reply (%r), answering from the results so far", name, error)
            break
        if not message.tool_calls:
            break
        if final := next((c for c in message.tool_calls if c.function.name == "final_answer"), None):
            try:
                answer = schema.model_validate_json(final.function.arguments)
                log.info("web %s: answered after %d searches in %.1f s", name, searches, time.monotonic() - start)
                return answer, seen
            except ValidationError as error:
                log.warning("web %s: invalid final_answer, answering separately: %s", name, error)
                break
        if last:
            break
        messages.append(message.model_dump(include={"role", "content", "tool_calls"}, exclude_none=True))

        calls = message.tool_calls[: min(PARALLEL_SEARCHES, max_searches - searches)]
        queries = [json.loads(call.function.arguments).get("query", "") for call in calls]
        searches += len(queries)
        log.info("web %s: searching %s", name, queries)
        with ThreadPoolExecutor(PARALLEL_SEARCHES) as pool:
            found = list(pool.map(searched, queries, [results] * len(queries)))
        log.info("web %s: found %s results", name, [len(hits) for hits in found])
        left = prompts.SEARCHES_LEFT.format(left=max_searches - searches)
        for call, hits in zip(calls, found):
            seen |= {hit["url"]: hit for hit in hits}
            content = "\n\n".join(map(format_result, hits)) or "No relevant results."
            messages.append({"role": "tool", "tool_call_id": call.id, "content": f"{content}\n\n{left}"})
        for call in message.tool_calls[len(calls) :]:
            messages.append({"role": "tool", "tool_call_id": call.id, "content": f"{prompts.SEARCH_SKIPPED} {left}"})

    results = "\n\n".join(map(format_result, seen.values())) or "None."
    prompt = prompts.ANSWER_PROMPT.format(task=task, results=results)
    answer = llm.complete([{"role": "user", "content": prompt}], schema)
    log.info("web %s: answered separately after %d searches in %.1f s", name, searches, time.monotonic() - start)
    return answer, seen


def searched(query: str, results: int = MAX_RESULTS) -> list[dict]:
    """search(), with no results when the query is empty or the search fails."""
    try:
        return search(query, results) if query else []
    except OSError as error:
        log.warning("web: search %r failed: %s", query, error)
        return []


@functools.lru_cache(maxsize=1024)
def search(query: str, results: int = MAX_RESULTS) -> list[dict]:
    """Tavily - relevant results only."""
    found = tavily("search", {"query": query, "max_results": results, "include_published_date": True})
    return [result for result in found["results"] if result.get("score", 0) >= MIN_SCORE]


def extract(url: str) -> str:
    """Tavily - the full text of one page, cut to MAX_PAGE_CHARS; empty if it cannot be read."""
    try:
        found = tavily("extract", {"urls": [url]})
    except OSError as error:
        found = {"results": [], "failed_results": [{"error": str(error)}]}
    if not found["results"]:
        log.warning("web: could not read %s: %s", url, found.get("failed_results"))
        return ""
    log.info("web: read %s (%d chars)", url, len(found["results"][0]["raw_content"]))
    return found["results"][0]["raw_content"][:MAX_PAGE_CHARS]


def tavily(endpoint: str, payload: dict) -> dict:
    if not config.TAVILY_API_KEY:
        raise RuntimeError("TAVILY_API_KEY is not set: add it to backend/.env or the environment")
    request = urllib.request.Request(
        f"https://api.tavily.com/{endpoint}",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {config.TAVILY_API_KEY}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=TAVILY_TIMEOUT) as response:
        return json.load(response)
