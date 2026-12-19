import functools
import hashlib
import html
import json
import logging
import re
import shutil
import socket
import ssl
import time
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

import pymupdf
from pydantic import BaseModel, Field

from report_generator import config
from report_generator.llm import prompts
from report_generator.llm import service as llm
from report_generator.llm.utils import format_result, html_text

log = logging.getLogger(__name__)

MAX_RESULTS = 5
PARALLEL_SEARCHES = 10
PARALLEL_READS = 8
READ_PAGES = 5
READ_CHARS = 12_000
MIN_SCORE = 0.3
MAX_PAGE_CHARS = 30_000
TIMEOUT = 20
MAP_LIMIT = 80
MAX_FETCH_BYTES = 2_000_000
MAX_PDF_BYTES = 20_000_000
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
    task: str, schema: type[T], max_searches: int, results: int = MAX_RESULTS, rounds: int = 3, thinking: bool = True
) -> tuple[T, dict[str, dict]]:
    """Researches the task on the web, or returns the cached answer."""
    key = hashlib.sha256(f"{schema.__name__}\n{max_searches}\n{results}\n{rounds}\n{task}".encode()).hexdigest()
    path = config.LOCAL_DATA_DIR / "research" / f"{key}.json"
    if path.exists():
        log.info("web %s: reusing the answer of an earlier run", schema.__name__)
        kept = json.loads(path.read_text())
        return schema.model_validate(kept["answer"]), kept["seen"]
    answer, seen = investigate(task, schema, max_searches, results, rounds, thinking)
    if seen:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"answer": answer.model_dump(mode="json"), "seen": seen}, ensure_ascii=False))
    return answer, seen


def forget() -> None:
    """Deletes the cached research answers."""
    shutil.rmtree(config.LOCAL_DATA_DIR / "research", ignore_errors=True)


def investigate[T: BaseModel](
    task: str, schema: type[T], max_searches: int, results: int = MAX_RESULTS, rounds: int = 3, thinking: bool = True
) -> tuple[T, dict[str, dict]]:
    """Searches and reads pages for a few rounds, then answers the task."""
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
    answer = llm.complete([{"role": "user", "content": prompt}], schema, thinking=thinking)
    log.info(
        "web %s: answered after %d searches and %d pages in %.1f s", name, searches, len(read), time.monotonic() - start
    )
    return answer, seen


def gather(queries: list[str], results: int = MAX_RESULTS) -> dict[str, dict]:
    """Runs the queries in parallel and returns all results by URL."""
    start = time.monotonic()
    found = [hits or [] for hits in in_time(lambda query: searched(query, results), queries, "searching")]
    log.info(
        "web: searched %s, found %s results in %.1f s", queries, [len(hits) for hits in found], time.monotonic() - start
    )
    return {hit["url"]: hit for hits in found for hit in hits}


def in_time[T, R](function: Callable[[T], R], items: list[T], what: str) -> list[R | None]:
    """Runs function on all items in parallel; an item that takes too long gets None."""
    pool = ThreadPoolExecutor(PARALLEL_SEARCHES)
    running = [pool.submit(function, item) for item in items]
    deadline = TIMEOUT * -(-len(items) // PARALLEL_SEARCHES)
    finished, _ = wait(running, timeout=deadline)
    pool.shutdown(wait=False, cancel_futures=True)
    if late := [item for item, future in zip(items, running) if future not in finished]:
        log.warning("web: skipped %s %s, no answer within %s s", what, late, deadline)
    return [future.result() if future in finished else None for future in running]


def readable(seen: dict[str, dict]) -> list[str]:
    """Lists the result URLs and the page links found inside the results."""
    links = (
        url
        for hit in seen.values()
        for url in LINK.findall(hit["content"])
        if not NOT_A_PAGE.search(urlsplit(url).path)
    )
    return list(dict.fromkeys([*seen, *links]))


def numbered(seen: dict[str, dict], addresses: list[str]) -> str:
    """Numbers the results and links so the model can pick pages by number."""
    results = "\n\n".join(f"{number}. {format_result(hit)}" for number, hit in enumerate(seen.values(), 1)) or "None."
    links = "\n".join(f"{number}. {url}" for number, url in enumerate(addresses[len(seen) :], len(seen) + 1))
    return f"{results}\n\n# Links in them\n{links}" if links else results


def searched(query: str, results: int = MAX_RESULTS, domains: tuple[str, ...] = ()) -> list[dict]:
    """Searches the query; returns no results if it is empty or the search fails."""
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
    """Searches the web and returns the relevant results."""
    payload = {"query": query, "max_results": results, "include_published_date": True}
    if domains:
        payload["include_domains"] = list(domains)
    # Siftdog's free engines block a run's burst of searches; Tavily's do not
    if config.TAVILY_API_KEY:
        found = tavily("search", payload)
    else:
        found = answered("search", payload, {"search_depth": "advanced"})
    return [result for result in found["results"] if result.get("score", 0) >= MIN_SCORE]


def crawled_pages(url: str) -> list[str]:
    """Lists the pages of the site by following its links; empty if that fails."""
    payload = {"url": home(url), "max_depth": 2, "limit": MAP_LIMIT, "allow_external": False}
    try:
        found = answered("map", payload)
    except OSError as error:
        log.warning("web: could not crawl %s: %s", url, error)
        return []
    log.info("web: crawled %s (%d pages)", url, len(found.get("results", [])))
    return found.get("results", [])


def sitemap_pages(url: str, files: int = 6) -> list[str]:
    """Lists the pages from the site's sitemaps."""
    root = home(url)
    try:
        queue = DECLARED.findall(fetched(f"{root}robots.txt").decode("utf-8", "replace"))
    except (OSError, ValueError):
        queue = []
    queue.append(f"{root}sitemap.xml")
    visited: set[str] = set()
    pages: list[str] = []
    while queue and len(visited) < files:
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
    """Returns the home page URL of the site."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/"


def fetched(url: str, limit: int = MAX_FETCH_BYTES) -> bytes:
    """Downloads a page or file of at most limit bytes."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; report-generator)"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("larger than allowed")
    return data


def opened(url: str) -> str | None:
    """Downloads a page as text; '' if the page exists but blocks us, None if it is dead."""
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
    """Reads up to 20 pages in parallel and returns their text by URL."""
    in_time(read_page, [url for url in urls[:20] if url not in pages_read], "reading")
    return {url: pages_read[url] for url in urls[:20] if url in pages_read}


def read_results(urls: list[str], seen: dict[str, dict]) -> dict[str, str]:
    """Reads each page, with its search result in front."""
    with ThreadPoolExecutor(PARALLEL_READS) as pool:
        texts = list(pool.map(extract, urls))
    found = {url: f"{seen[url].get('title', '')}\n{seen[url]['content']}" for url in urls if url in seen}
    return {
        url: "\n".join(filter(None, [found.get(url), text])) for url, text in zip(urls, texts) if text or url in found
    }


def read_page(url: str) -> None:
    """Reads one page and stores its text in pages_read."""
    if text := extract(url):
        pages_read[url] = text


def extract(url: str) -> str:
    """Returns the text of a web page or PDF."""
    if not url.startswith(("http://", "https://")):
        return ""
    text, failed = raw(siftdog, url)
    if "pdf" not in failed.lower() and len(own := html_page(url)) > len(text):
        log.info("web: read %s from its HTML, Siftdog gave %d chars", url, len(text))
        text = own
    if not text and "pdf" in failed.lower():
        text = read_pdf(url)
    if not text and config.TAVILY_API_KEY:
        text, failed = raw(tavily, url)
    if not text:
        log.warning("web: could not read %s: %s", url, failed)
        return ""
    log.info("web: read %s (%d chars)", url, len(text))
    return page_text(text)


def raw(service: Callable[[str, dict], dict], url: str) -> tuple[str, str]:
    """Asks an extract endpoint for the page; returns its content and the error."""
    try:
        found = service("extract", {"urls": [url]})
    except OSError as error:
        return "", str(error)
    failed = " ".join(str(it.get("error", "")) for it in found.get("failed_results", []))
    return (found["results"][0]["raw_content"] if found["results"] else ""), failed


def html_page(url: str) -> str:
    """The visible text of a page's HTML; '' if it fails."""
    try:
        data = fetched(url)
    except (OSError, ValueError) as error:
        log.info("web: could not download %s: %s", url, error)
        return ""
    return "" if data.startswith(b"%PDF") else html_text(data.decode("utf-8", "replace"))


def read_pdf(url: str) -> str:
    """Downloads a PDF and returns its text; '' if that fails."""
    try:
        with pymupdf.open(stream=fetched(url, MAX_PDF_BYTES), filetype="pdf") as document:
            return "\n".join(page.get_text() for page in document)
    except (OSError, ValueError, RuntimeError) as error:
        log.info("web: could not read the PDF %s: %s", url, error)
        return ""


def page_text(content: str) -> str:
    """Removes images from the text and cuts it to MAX_PAGE_CHARS."""
    return IMAGE.sub("", content)[:MAX_PAGE_CHARS]


def answered(endpoint: str, payload: dict, extra: dict | None = None) -> dict:
    """Asks Siftdog; if that fails and a Tavily key is set, asks Tavily."""
    try:
        return siftdog(endpoint, payload | (extra or {}))
    except OSError as error:
        if not config.TAVILY_API_KEY:
            raise
        log.info("web: Siftdog %s failed (%s), asking Tavily", endpoint, error)
        return tavily(endpoint, payload)


def siftdog(endpoint: str, payload: dict) -> dict:
    """Sends one request to Siftdog; stops the run if Siftdog is not running."""
    try:
        return posted(f"{config.SEARCH_URL}/{endpoint}", payload)
    except URLError as error:
        if isinstance(error.reason, (ConnectionRefusedError, socket.gaierror)):
            hint = "check SEARCH_URL, or start it with `docker compose up -d siftdog`"
            raise RuntimeError(f"no web search at {config.SEARCH_URL}: {hint}")
        raise


def tavily(endpoint: str, payload: dict) -> dict:
    """Sends one request to Tavily."""
    return posted(f"https://api.tavily.com/{endpoint}", payload, {"Authorization": f"Bearer {config.TAVILY_API_KEY}"})


def posted(url: str, payload: dict, headers: dict[str, str] | None = None) -> dict:
    """Posts JSON to url and returns the JSON answer."""
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", **(headers or {})}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)
