import functools
import hashlib
import html
import json
import logging
import re
import shutil
import ssl
import time
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from pydantic import BaseModel, Field

from report_generator import config
from report_generator.llm import prompts
from report_generator.llm import service as llm
from report_generator.llm.utils import format_result

log = logging.getLogger(__name__)

MAX_RESULTS = 5
PARALLEL_SEARCHES = 10
ROUNDS = 3
READ_PAGES = 5
READ_CHARS = 12_000
MIN_SCORE = 0.3
MAX_PAGE_CHARS = 30_000
TAVILY_TIMEOUT = 60
SEARCH_TIMEOUT = 15
WAIT_SECONDS = 20
TAVILY_ATTEMPTS = 3
MAP_LIMIT = 80
MAP_TIMEOUT = 50
MAX_SITEMAPS = 6
FETCH_TIMEOUT = 10
MAX_FETCH_BYTES = 2_000_000
REFUSED = {401, 403, 429}
LOCATION = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
DECLARED = re.compile(r"^\s*sitemap:\s*(\S+)", re.IGNORECASE | re.MULTILINE)
LINK = re.compile(r"\]\((https?://[^\s)]+)")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
NOT_A_PAGE = re.compile(
    r"\.(?:jpe?g|png|gif|svg|webp|ico|bmp|tiff?|css|js|json|xml|mp[34]|m4a|wav|avi|mov|webm|zip|gz|rar|7z|exe|dmg|woff2?)$",
    re.IGNORECASE,
)
pages_read: dict[str, str] = {}


class Plan(BaseModel):
    queries: list[str] = Field([], description="Web search queries, the most important first")
    pages: list[int] = Field([], description="Numbers of the results or links to read in full")


def research[T: BaseModel](
    task: str, schema: type[T], max_searches: int, results: int = MAX_RESULTS, rounds: int = ROUNDS
) -> tuple[T, dict[str, dict]]:
    """investigate() once per task: answers are kept until forget(), so a rerun repeats only the calls that failed.
    An answer without a single search result was made from memory and is not kept."""
    key = hashlib.sha256(f"{schema.__name__}\n{max_searches}\n{results}\n{rounds}\n{task}".encode()).hexdigest()
    path = config.LOCAL_DATA_DIR / "research" / f"{key}.json"
    if path.exists():
        log.info("web %s: reusing the answer of an earlier run", schema.__name__)
        kept = json.loads(path.read_text())
        return schema.model_validate(kept["answer"]), kept["seen"]
    answer, seen = investigate(task, schema, max_searches, results, rounds)
    if seen:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"answer": answer.model_dump(mode="json"), "seen": seen}, ensure_ascii=False))
    return answer, seen


def forget() -> None:
    """Drops the kept research answers, once a report is done or starts over."""
    shutil.rmtree(config.LOCAL_DATA_DIR / "research", ignore_errors=True)


def investigate[T: BaseModel](
    task: str, schema: type[T], max_searches: int, results: int = MAX_RESULTS, rounds: int = ROUNDS
) -> tuple[T, dict[str, dict]]:
    """Up to rounds planning calls pick searches and pages to read in full, run at once; a read page replaces its
    excerpt. Then one answer in schema; also returns every result seen, by URL."""
    seen: dict[str, dict] = {}
    read: set[str] = set()
    searches, start, name = 0, time.monotonic(), schema.__name__
    today = datetime.now(UTC).date()
    for number in range(rounds):
        allowed = max_searches - searches - (max_searches // 3 if number == 0 and rounds > 1 else 0)
        addresses = readable(seen)
        prompt = prompts.QUERIES_PROMPT.format(
            today=today, searches=allowed, pages=READ_PAGES, task=task, results=numbered(seen, addresses)
        )
        try:
            plan = llm.complete([{"role": "user", "content": prompt}], Plan, thinking=False)
        except llm.FAILED as error:
            log.warning("web %s: no plan (%r), answering from the results so far", name, error)
            break
        queries = list(dict.fromkeys(query.strip() for query in plan.queries if query.strip()))[:allowed]
        chosen = [addresses[it - 1] if 0 < it <= len(addresses) else it for it in dict.fromkeys(plan.pages)]
        pages = [it for it in chosen if isinstance(it, str) and it not in read][:READ_PAGES]
        left = [it for it in chosen if it not in pages]
        log.info("web %s round %d: queries %s, pages to read %s, left out %s", name, number + 1, queries, pages, left)
        if not queries and not pages:
            break
        searches, read = searches + len(queries), read | set(pages)
        with ThreadPoolExecutor(1) as pool:
            found = pool.submit(gather, queries, results) if queries else None
            texts = extract_pages(pages) if pages else {}
            seen |= {url: hit for url, hit in (found.result() if found else {}).items() if url not in seen}
        for url, text in texts.items():
            seen[url] = {**seen.get(url, {"url": url, "title": url}), "content": text[:READ_CHARS]}
    material = "\n\n".join(map(format_result, seen.values())) or "None."
    prompt = prompts.ANSWER_PROMPT.format(today=today, task=task, results=material)
    answer = llm.complete([{"role": "user", "content": prompt}], schema)
    log.info(
        "web %s: answered after %d searches and %d pages in %.1f s", name, searches, len(read), time.monotonic() - start
    )
    return answer, seen


def gather(queries: list[str], results: int = MAX_RESULTS) -> dict[str, dict]:
    """Runs the searches in parallel, without the model; every result by URL."""
    start = time.monotonic()
    found = [hits or [] for hits in in_time(lambda query: searched(query, results), queries, "searching")]
    log.info(
        "web: searched %s, found %s results in %.1f s", queries, [len(hits) for hits in found], time.monotonic() - start
    )
    return {hit["url"]: hit for hits in found for hit in hits}


def in_time[T, R](function: Callable[[T], R], items: list[T], what: str) -> list[R | None]:
    """function of every item in parallel, in order; None for an item unanswered after WAIT_SECONDS, since a socket
    timeout counts per read and alone could wait far longer."""
    pool = ThreadPoolExecutor(PARALLEL_SEARCHES)
    running = [pool.submit(function, item) for item in items]
    finished, _ = wait(running, timeout=WAIT_SECONDS)
    pool.shutdown(wait=False, cancel_futures=True)
    if late := [item for item, future in zip(items, running) if future not in finished]:
        log.warning("web: skipped %s %s, no answer within %s s", what, late, WAIT_SECONDS)
    return [future.result() if future in finished else None for future in running]


def readable(seen: dict[str, dict]) -> list[str]:
    """What a round may read: the results, then the links in them that can hold text."""
    links = (
        url
        for hit in seen.values()
        for url in LINK.findall(hit["content"])
        if not NOT_A_PAGE.search(urlsplit(url).path)
    )
    return list(dict.fromkeys([*seen, *links]))


def numbered(seen: dict[str, dict], addresses: list[str]) -> str:
    """The results and their links, numbered: the model picks pages by number, so it cannot make up an address."""
    results = "\n\n".join(f"{number}. {format_result(hit)}" for number, hit in enumerate(seen.values(), 1)) or "None."
    links = "\n".join(f"{number}. {url}" for number, url in enumerate(addresses[len(seen) :], len(seen) + 1))
    return f"{results}\n\n# Links in them\n{links}" if links else results


def searched(query: str, results: int = MAX_RESULTS, domains: tuple[str, ...] = ()) -> list[dict]:
    """search(), with no results when the query is empty or the search fails or is too slow."""
    start = time.monotonic()
    try:
        hits = search(query, results, domains) if query else []
    except OSError as error:
        log.warning("web: search %r failed after %.1f s: %s", query, time.monotonic() - start, error)
        return []
    found = ", ".join(hit["url"] for hit in hits) or "nothing"
    log.debug("web: %r found %s in %.1f s", query, found, time.monotonic() - start)
    return hits


@functools.lru_cache(maxsize=1024)
def search(query: str, results: int = MAX_RESULTS, domains: tuple[str, ...] = ()) -> list[dict]:
    """Tavily - relevant results only, from the given domains if any."""
    payload = {"query": query, "max_results": results, "include_published_date": True}
    if domains:
        payload["include_domains"] = list(domains)
    found = tavily("search", payload, SEARCH_TIMEOUT)
    return [result for result in found["results"] if result.get("score", 0) >= MIN_SCORE]


def crawled_pages(url: str) -> list[str]:
    """Tavily - the pages of the site of url, found by following its links; empty if it cannot be crawled."""
    payload = {"url": home(url), "max_depth": 2, "limit": MAP_LIMIT, "allow_external": False, "timeout": MAP_TIMEOUT}
    try:
        found = tavily("map", payload)
    except OSError as error:
        log.warning("web: could not crawl %s: %s", url, error)
        return []
    log.info("web: crawled %s (%d pages)", url, len(found.get("results", [])))
    return found.get("results", [])


def sitemap_pages(url: str) -> list[str]:
    """The pages the site of url lists in its own sitemap files, following sitemap indexes; empty if it has none."""
    root = home(url)
    try:
        queue = DECLARED.findall(fetched(f"{root}robots.txt").decode("utf-8", "replace"))
    except (OSError, ValueError):
        queue = []
    queue.append(f"{root}sitemap.xml")
    visited: set[str] = set()
    pages: list[str] = []
    while queue and len(visited) < MAX_SITEMAPS:
        address = queue.pop(0)
        if address in visited:
            continue
        visited.add(address)
        try:
            text = fetched(address).decode("utf-8", "replace")
        except (OSError, ValueError) as error:
            log.info("web: could not read sitemap %s: %s", address, error)
            continue
        found = [html.unescape(location) for location in LOCATION.findall(text)]
        if "<sitemapindex" in text:
            queue += found
        else:
            pages += found
    log.info("web: %d pages listed for %s", len(pages), root)
    return list(dict.fromkeys(pages))


def home(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/"


def fetched(url: str) -> bytes:
    """The body of a public page or file, read directly; ValueError if it is larger than MAX_FETCH_BYTES."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; report-generator)"})
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT) as response:
        data = response.read(MAX_FETCH_BYTES + 1)
    if len(data) > MAX_FETCH_BYTES:
        raise ValueError("larger than allowed")
    return data


def opened(url: str) -> str | None:
    """Page text; '' if refused, too large or certificate unverifiable (browsers open those); None if unreachable."""
    try:
        return fetched(url).decode("utf-8", "replace")
    except HTTPError as error:
        return "" if error.code in REFUSED else None
    except URLError as error:
        return "" if isinstance(error.reason, ssl.SSLCertVerificationError) else None
    except ValueError:
        return ""
    except OSError:
        return None


def extract_pages(urls: list[str]) -> dict[str, str]:
    """Tavily - up to 20 pages in parallel via page_text(); slow or unreadable ones are left out, ones read before in
    this run are not read again."""
    in_time(read_page, [url for url in urls[:20] if url not in pages_read], "reading")
    return {url: pages_read[url] for url in urls[:20] if url in pages_read}


def read_page(url: str) -> None:
    """Tavily - one page into pages_read, under the address asked for, which Tavily may return written otherwise."""
    try:
        found = tavily("extract", {"urls": [url]})
    except OSError as error:
        log.warning("web: could not read %s: %s", url, error)
        return
    for failed in found.get("failed_results", []):
        log.info("web: could not read %s: %s", url, failed.get("error"))
    for result in found["results"][:1]:
        log.info("web: read %s (%d chars)", url, len(result["raw_content"]))
        pages_read[url] = page_text(result["raw_content"])


def extract(url: str) -> str:
    """Tavily - the full text of one page, without images and cut to MAX_PAGE_CHARS; empty if it cannot be read."""
    try:
        found = tavily("extract", {"urls": [url]})
    except OSError as error:
        found = {"results": [], "failed_results": [{"error": str(error)}]}
    if not found["results"]:
        log.warning("web: could not read %s: %s", url, found.get("failed_results"))
        return ""
    log.info("web: read %s (%d chars)", url, len(found["results"][0]["raw_content"]))
    return page_text(found["results"][0]["raw_content"])


def page_text(content: str) -> str:
    return IMAGE.sub("", content)[:MAX_PAGE_CHARS]


def tavily(endpoint: str, payload: dict, timeout: int = TAVILY_TIMEOUT) -> dict:
    if not config.TAVILY_API_KEY:
        raise RuntimeError("TAVILY_API_KEY is not set: add it to backend/.env or the environment")
    request = urllib.request.Request(
        f"https://api.tavily.com/{endpoint}",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {config.TAVILY_API_KEY}", "Content-Type": "application/json"},
    )
    for attempt in range(1, TAVILY_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except OSError as error:
            if attempt == TAVILY_ATTEMPTS or not passing(error):
                raise
            told = error.headers.get("Retry-After", "") if isinstance(error, HTTPError) else ""
            pause = int(told) if told.isdigit() else 2**attempt
            log.warning("web: tavily %s failed (%s), asking again in %d s", endpoint, error, pause)
        time.sleep(pause)
    raise AssertionError("unreachable: the last attempt returns or raises")


def passing(error: OSError) -> bool:
    """Whether to ask Tavily again: busy (429), failing (5xx) or unreachable, but not after a timeout."""
    if isinstance(error, HTTPError):
        return error.code == 429 or error.code >= 500
    return isinstance(error, URLError) and not isinstance(error.reason, TimeoutError)
