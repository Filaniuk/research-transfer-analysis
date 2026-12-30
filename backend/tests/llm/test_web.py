import io
import json
import logging
import re
import socket
import ssl
import threading
import time
from urllib.error import HTTPError, URLError

import openai
import pymupdf
import pytest
from pydantic import BaseModel

from report_generator import config
from report_generator.llm import utils, web

RISCV = {"url": "https://riscv.org/about", "title": "About RISC-V", "content": "free to use without license fees"}


class Answer(BaseModel):
    royalty_free: bool
    urls: list[str]


FETCHED = web.fetched


def offline(url, limit=web.MAX_FETCH_BYTES):
    raise OSError("offline")


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    monkeypatch.setattr(web, "pages_read", {})
    monkeypatch.setattr(web, "fetched", offline)


def test_the_first_round_keeps_a_third_of_the_searches_and_a_round_that_plans_nothing_ends_the_research(monkeypatch):
    searched, asked = [], []

    def complete(messages, schema, thinking=True, temperature=None):
        [prompt] = messages
        assert thinking == (schema is not web.Plan)
        asked.append((schema, prompt["content"]))
        if schema is web.Plan:
            found = RISCV["url"] in prompt["content"]
            return web.Plan() if found else web.Plan(queries=["RISC-V license", "RISC-V maintainer"])
        return Answer(royalty_free=True, urls=[RISCV["url"]])

    monkeypatch.setattr(web.llm, "complete", complete)
    monkeypatch.setattr(web, "search", lambda query, results, domains: searched.append(query) or [RISCV])

    answer, seen = web.research("Is RISC-V royalty-free?", Answer, 3)

    assert sorted(searched) == ["RISC-V license", "RISC-V maintainer"]
    assert [schema for schema, _ in asked] == [web.Plan, web.Plan, Answer]
    assert "up to 2 web search queries" in asked[0][1]
    assert "# Search results so far\nNone." in asked[0][1]
    assert "up to 1 web search queries" in asked[1][1]
    assert asked[2][1].startswith("Complete the task below.")
    assert "[https://riscv.org/about] About RISC-V\nfree to use" in asked[2][1]
    assert answer == Answer(royalty_free=True, urls=[RISCV["url"]])
    assert list(seen) == [RISCV["url"]]


@pytest.mark.parametrize("option", [{"thinking": False}, {"temperature": 0.65}])
def test_an_option_of_the_research_counts_for_its_plan_and_its_answer(monkeypatch, option):
    asked = []

    def complete(messages, schema, thinking=True, temperature=None):
        asked.append((schema, {"thinking": thinking, "temperature": temperature}))
        return web.Plan() if schema is web.Plan else Answer(royalty_free=True, urls=[])

    monkeypatch.setattr(web.llm, "complete", complete)
    monkeypatch.setattr(web, "search", lambda query, results, domains: pytest.fail("no search planned"))

    assert web.research("Is RISC-V royalty-free?", Answer, 3, **option) == (Answer(royalty_free=True, urls=[]), {})

    options = {"thinking": True, "temperature": None} | option
    assert asked == [(web.Plan, options | {"thinking": False}), (Answer, options)]


def test_a_later_round_reads_pages_of_the_results_in_full_once_and_searches_again(monkeypatch, caplog):
    team = {"url": "https://riscv.org/team", "title": "Team", "content": "Our board"}
    plans = iter(
        [
            web.Plan(queries=["RISC-V"]),
            web.Plan(queries=["RISC-V board"], pages=[1, 9]),
            web.Plan(pages=[1]),
        ]
    )
    prompts, read = [], []

    def complete(messages, schema, thinking=True, temperature=None):
        prompts.append(messages[0]["content"])
        return next(plans) if schema is web.Plan else Answer(royalty_free=True, urls=[])

    monkeypatch.setattr(web.llm, "complete", complete)
    monkeypatch.setattr(web, "search", lambda query, results, domains: [RISCV] if query == "RISC-V" else [team])
    monkeypatch.setattr(
        web, "extract_pages", lambda urls: read.append(urls) or {url: "Free for anyone." for url in urls}
    )

    with caplog.at_level(logging.DEBUG, logger=web.log.name):
        _, seen = web.research("Is RISC-V royalty-free?", Answer, 4)

    assert read == [[RISCV["url"]]]
    assert "# Search results so far\n1. [https://riscv.org/about] About RISC-V\nfree to use" in prompts[1]
    assert "pages to read ['https://riscv.org/about'], left out [9]" in caplog.text
    assert "pages to read [], left out ['https://riscv.org/about']" in caplog.text
    assert re.search(r"'RISC-V board' found https://riscv.org/team in \d+\.\d s", caplog.text)
    assert list(seen) == [RISCV["url"], team["url"]]
    assert seen[RISCV["url"]]["content"] == "Free for anyone."
    assert "[https://riscv.org/about] About RISC-V\nFree for anyone." in prompts[-1]
    assert "[https://riscv.org/team] Team\nOur board" in prompts[-1]


def test_a_round_may_read_links_inside_the_results_to_pages_and_documents_but_not_to_images_or_media(monkeypatch):
    home = {
        "url": "https://riscv.org/",
        "title": "RISC-V",
        "content": '[Members](https://riscv.org/members "Members") ![Logo](https://riscv.org/logo.png) '
        "[Specification](https://riscv.org/spec.pdf) [Video](https://riscv.org/intro.mp4)",
    }
    plans = iter([web.Plan(queries=["RISC-V"]), web.Plan(pages=[2, 3, 4]), web.Plan()])
    prompts, read = [], []

    def complete(messages, schema, thinking=True, temperature=None):
        prompts.append(messages[0]["content"])
        return next(plans) if schema is web.Plan else Answer(royalty_free=True, urls=[])

    monkeypatch.setattr(web.llm, "complete", complete)
    monkeypatch.setattr(web, "search", lambda query, results, domains: [home])
    monkeypatch.setattr(web, "extract_pages", lambda urls: read.append(urls) or {url: f"Text of {url}" for url in urls})

    _, seen = web.research("Is RISC-V royalty-free?", Answer, 3)

    assert prompts[1].endswith("\n\n# Links in them\n2. https://riscv.org/members\n3. https://riscv.org/spec.pdf")
    assert read == [["https://riscv.org/members", "https://riscv.org/spec.pdf"]]
    assert seen["https://riscv.org/members"] == {
        "url": "https://riscv.org/members",
        "title": "https://riscv.org/members",
        "content": "Text of https://riscv.org/members",
    }


def test_a_search_batch_waits_no_longer_than_its_deadline_and_keeps_what_came_in(monkeypatch, caplog):
    monkeypatch.setattr(web, "TIMEOUT", 0.2)
    answered, released = threading.Event(), threading.Event()

    def search(query, results, domains):
        if query == "slow":
            released.wait(2)
            answered.set()
        return [{**RISCV, "url": f"https://riscv.org/{query}"}]

    monkeypatch.setattr(web, "search", search)
    start = time.monotonic()

    found = web.gather(["fast", "slow"])

    assert time.monotonic() - start < 1
    assert list(found) == ["https://riscv.org/fast"]
    assert "skipped searching ['slow'], no answer within 0.2 s" in caplog.text
    # let the skipped search end inside the test
    released.set()
    answered.wait(2)
    time.sleep(0.05)


def test_a_batch_larger_than_the_parallel_searches_gets_a_deadline_per_wave(monkeypatch):
    monkeypatch.setattr(web, "TIMEOUT", 0.2)
    monkeypatch.setattr(web, "PARALLEL_SEARCHES", 2)
    monkeypatch.setattr(web, "search", lambda query, results, domains: time.sleep(0.15) or [{**RISCV, "url": query}])

    found = web.gather(["a", "b", "c"])

    assert list(found) == ["a", "b", "c"]


def test_reading_pages_waits_no_longer_than_its_deadline_and_keeps_what_came_in(monkeypatch, caplog):
    monkeypatch.setattr(web, "TIMEOUT", 0.2)
    answered, released = threading.Event(), threading.Event()

    def urlopen(request, timeout):
        [url] = json.loads(request.data)["urls"]
        if url.endswith("slow"):
            released.wait(2)
            answered.set()
        return io.BytesIO(json.dumps({"results": [{"url": url, "raw_content": f"Text of {url}"}]}).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)
    start = time.monotonic()

    texts = web.extract_pages(["https://acme.example/fast", "https://acme.example/slow"])

    assert time.monotonic() - start < 1
    assert texts == {"https://acme.example/fast": "Text of https://acme.example/fast"}
    assert "skipped reading ['https://acme.example/slow'], no answer within 0.2 s" in caplog.text
    # let the skipped read end inside the test
    released.set()
    answered.wait(2)
    time.sleep(0.05)


def test_merged_results_keep_a_page_read_in_full_over_a_later_excerpt():
    read = {"https://a.example": {"title": "A", "content": "The whole page with every name"}}
    excerpt = {"https://a.example": {"title": "A", "content": "The page"}, "https://b.example": {"content": ""}}

    assert web.merged(read, excerpt) == excerpt | read == web.merged(excerpt, read)


def test_queries_are_deduplicated_and_capped_at_the_allowed_number(monkeypatch):
    searched = []

    def complete(messages, schema, thinking=True, temperature=None):
        if schema is web.Plan:
            return web.Plan(queries=["a", " a ", "", "b", "c"])
        return Answer(royalty_free=True, urls=[])

    monkeypatch.setattr(web.llm, "complete", complete)
    monkeypatch.setattr(web, "search", lambda query, results, domains: searched.append(query) or [RISCV])

    web.research("Is RISC-V royalty-free?", Answer, 2)

    assert sorted(searched) == ["a", "b"]


def test_a_planning_call_without_reply_answers_from_the_results_so_far(monkeypatch):
    def complete(messages, schema, thinking=True, temperature=None):
        if schema is web.Plan:
            if RISCV["url"] in messages[0]["content"]:
                raise_timeout()
            return web.Plan(queries=["RISC-V license"])
        return Answer(royalty_free=True, urls=[])

    monkeypatch.setattr(web.llm, "complete", complete)
    monkeypatch.setattr(web, "search", lambda query, results, domains: [RISCV])

    answer = web.research("Is RISC-V royalty-free?", Answer, 4, rounds=2)

    assert answer == (Answer(royalty_free=True, urls=[]), {RISCV["url"]: RISCV})


def raise_timeout():
    raise openai.APITimeoutError(request=None)


def test_search_asks_siftdog_for_the_given_number_of_full_snippets_and_keeps_only_relevant_ones(monkeypatch):
    monkeypatch.setattr(config, "SEARCH_URL", "http://search.example")
    junk = {"url": "https://www.merriam-webster.com/dictionary/open", "score": 0.05}
    ad = {"url": "http:///go/v1/ASbKpv9", "score": 1.0}
    profile = {"url": "https://tavily.com/knowledge/company/yXrk", "score": 1.0}
    asked = []

    def urlopen(request, timeout):
        body = json.loads(request.data)
        asked.append(
            (request.full_url, body["max_results"], body["search_depth"], body.get("include_domains"), timeout)
        )
        return io.BytesIO(json.dumps({"results": [{**RISCV, "score": 0.9}, junk, ad, profile]}).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)
    web.search.cache_clear()

    assert [result["url"] for result in web.search("open ISA")] == [RISCV["url"]]
    web.search("open ISA", 10, ("riscv.org",))
    assert asked == [
        ("http://search.example/search", web.MAX_RESULTS, "advanced", None, web.TIMEOUT),
        ("http://search.example/search", 10, "advanced", ["riscv.org"], web.TIMEOUT),
    ]


def answering(monkeypatch, answers):
    """Answers each request with the next answer; returns the requests."""
    asked = []

    def urlopen(request, timeout):
        asked.append((request.full_url, json.loads(request.data), request.get_header("Authorization")))
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(json.dumps(answer).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(config, "SEARCH_URL", "http://search.example")
    web.search.cache_clear()
    return asked


@pytest.mark.parametrize("reason", [ConnectionRefusedError(61, "Connection refused"), socket.gaierror(-2, "unknown")])
def test_a_search_that_is_not_running_stops_the_run_at_once_instead_of_finding_nothing(monkeypatch, reason):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    asked = answering(monkeypatch, [URLError(reason)])

    with pytest.raises(RuntimeError, match="docker compose up"):
        web.search("open ISA")
    assert len(asked) == 1


def test_with_a_tavily_key_a_search_asks_only_tavily_whose_engines_do_not_block_a_burst(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "k3y")
    junk = {"url": "https://www.merriam-webster.com/dictionary/open", "score": 0.05}
    asked = answering(monkeypatch, [{"results": [{**RISCV, "score": 0.9}, junk]}])

    assert [it["url"] for it in web.search("open ISA", 10, ("riscv.org",))] == [RISCV["url"]]
    assert [(url, body["query"], body["max_results"], body["include_domains"], key) for url, body, key in asked] == [
        ("https://api.tavily.com/search", "open ISA", 10, ["riscv.org"], "Bearer k3y"),
    ]


def test_without_a_tavily_key_a_search_siftdog_cannot_answer_is_asked_once_and_finds_nothing(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    refused = HTTPError("http://search.example/search", 502, "Bad Gateway", {}, None)
    asked = answering(monkeypatch, [refused, {"results": [RISCV]}])

    assert web.searched("open ISA") == []
    assert len(asked) == 1


def test_read_pages_lose_their_images_and_each_address_is_read_once(monkeypatch):
    page = {"url": "https://acme.example/a", "raw_content": 'Intro ![Logo](https://acme.example/logo.png "Logo") text'}
    asked = []

    def urlopen(request, timeout):
        asked.append(json.loads(request.data)["urls"])
        return io.BytesIO(json.dumps({"results": [page]}).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)

    assert web.extract_pages(["https://acme.example/a"]) == {"https://acme.example/a": "Intro  text"}
    assert web.extract_pages(["https://acme.example/a"]) == {"https://acme.example/a": "Intro  text"}
    assert web.extract("https://acme.example/a") == "Intro  text"
    assert asked == [["https://acme.example/a"], ["https://acme.example/a"]]


def test_crawled_pages_and_extract_pages_return_nothing_when_siftdog_fails(monkeypatch):
    pages = {"results": [{"url": "https://acme.example/a", "raw_content": "x" * 40_000}], "failed_results": []}
    responses = {"map": {"results": ["https://acme.example/a"]}, "extract": pages}

    def urlopen(request, timeout):
        endpoint = request.full_url.rsplit("/", 1)[1]
        if endpoint == "map":
            assert json.loads(request.data) == {
                "url": "https://acme.example/",
                "allow_external": False,
                "limit": web.MAP_LIMIT,
                "max_depth": 2,
            }
        return io.BytesIO(json.dumps(responses[endpoint]).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)
    assert web.crawled_pages("https://acme.example/products/twin") == ["https://acme.example/a"]
    assert web.extract_pages(["https://acme.example/a"]) == {"https://acme.example/a": "x" * web.MAX_PAGE_CHARS}

    def refused(request, timeout):
        raise OSError("connection refused")

    monkeypatch.setattr(web.urllib.request, "urlopen", refused)
    assert web.crawled_pages("https://acme.example/") == []
    assert web.extract_pages(["https://acme.example/b"]) == {}


def test_sitemap_pages_follow_robots_and_sitemap_indexes(monkeypatch):
    files = {
        "https://acme.example/robots.txt": b"User-agent: *\nSitemap: https://acme.example/index.xml\n",
        "https://acme.example/index.xml": b"<sitemapindex><sitemap><loc>https://acme.example/pages.xml</loc></sitemap>"
        b"</sitemapindex>",
        "https://acme.example/pages.xml": b"<urlset><url><loc>https://acme.example/a?x=1&amp;y=2</loc></url>"
        b"<url><loc> https://acme.example/b </loc></url></urlset>",
    }

    def fetched(url):
        if url not in files:
            raise OSError("404")
        return files[url]

    monkeypatch.setattr(web, "fetched", fetched)

    assert web.sitemap_pages("https://acme.example/products/twin") == [
        "https://acme.example/a?x=1&y=2",
        "https://acme.example/b",
    ]


def test_extract_returns_the_page_text_or_nothing_when_the_page_cannot_be_read(monkeypatch):
    monkeypatch.setattr(config, "SEARCH_URL", "http://search.example")
    responses = {
        "https://hm.edu/project": {"results": [{"url": "https://hm.edu/project", "raw_content": "x" * 40_000}]},
        "https://hm.edu/gone": {"results": [], "failed_results": [{"error": "HTTP 404"}]},
    }

    def urlopen(request, timeout):
        assert request.full_url == "http://search.example/extract"
        return io.BytesIO(json.dumps(responses[json.loads(request.data)["urls"][0]]).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)

    assert web.extract("https://hm.edu/project") == "x" * web.MAX_PAGE_CHARS
    assert web.extract("https://hm.edu/gone") == ""


PROJECT_HTML = b"""<html><head><title>Projekt</title><style>.x{color:red}</style></head><body>
<nav><a href="/">Start</a></nav><script>var tracking = 1;</script>
<h1>MUSTER</h1><dl><dt>Laufzeit:</dt><dd>01.03.2024 - 28.02.2030</dd>
<dt>Projektleitung:</dt><dd>Prof. Dr. Erika Muster</dd></dl>
<p>Das Projekt baut offene Prozessoren &amp; Werkzeuge.</p>
<h2>Projektpartner</h2><ul><li>Universit&auml;t Beispielstadt</li><li>Muster GmbH</li></ul></body></html>"""


def test_a_page_is_read_from_its_html_without_asking_siftdog(monkeypatch):
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda *args, **kwargs: pytest.fail("asked Siftdog"))
    monkeypatch.setattr(web, "fetched", lambda url, limit=web.MAX_FETCH_BYTES: PROJECT_HTML)

    text = web.extract("https://uni.example/p")

    assert "Laufzeit:\n01.03.2024 - 28.02.2030" in text
    assert "Projektleitung:\nProf. Dr. Erika Muster" in text
    assert "Das Projekt baut offene Prozessoren & Werkzeuge." in text
    assert "Universität Beispielstadt\nMuster GmbH" in text
    assert "tracking" not in text
    assert "color" not in text


def test_a_page_without_text_in_its_html_is_read_by_siftdog_in_depth(monkeypatch):
    asked = answering(monkeypatch, [{"results": [{"url": "https://uni.example/p", "raw_content": "Partner"}]}])
    monkeypatch.setattr(web, "fetched", lambda url, limit=web.MAX_FETCH_BYTES: b"<body><script>app()</script></body>")

    assert web.extract("https://uni.example/p") == "Partner"
    assert [(url, body["extract_depth"]) for url, body, _ in asked] == [("http://search.example/extract", "advanced")]


@pytest.mark.parametrize(
    ("head", "encoding"),
    [('<meta charset="iso-8859-1">', "latin-1"), ('<meta charset="made-up">', "utf-8"), ("", "utf-8")],
)
def test_a_page_is_decoded_as_it_declares(monkeypatch, head, encoding):
    html = f"<html><head>{head}</head><body>Universität Köln</body></html>".encode(encoding)
    monkeypatch.setattr(web, "fetched", lambda url, limit=web.MAX_FETCH_BYTES: html)

    assert web.extract("https://uni.example/p") == "Universität Köln"


@pytest.mark.parametrize("url", ["none", "", "/relative/page", "mailto:info@hm.edu"])
def test_something_that_is_no_web_address_is_not_sent_to_siftdog(monkeypatch, url):
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda *args, **kwargs: pytest.fail("asked Siftdog"))

    assert web.extract(url) == ""


def test_a_page_siftdog_cannot_read_is_read_by_tavily(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "k3y")
    blocked = {"results": [], "failed_results": [{"url": "https://g2.example/a", "error": "HTTP 403"}]}
    asked = answering(monkeypatch, [blocked, {"results": [{"url": "https://g2.example/a", "raw_content": "Text"}]}])

    assert web.extract("https://g2.example/a") == "Text"
    assert [(url, body["urls"], body.get("extract_depth"), key) for url, body, key in asked] == [
        ("http://search.example/extract", ["https://g2.example/a"], "advanced", None),
        ("https://api.tavily.com/extract", ["https://g2.example/a"], None, "Bearer k3y"),
    ]


def test_a_site_siftdog_cannot_crawl_is_crawled_by_tavily(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "k3y")
    down = HTTPError("http://search.example/map", 502, "Bad Gateway", {}, None)
    asked = answering(monkeypatch, [down, {"results": ["https://acme.example/a"]}])

    assert web.crawled_pages("https://acme.example/products") == ["https://acme.example/a"]
    assert [(url, body["url"], key) for url, body, key in asked] == [
        ("http://search.example/map", "https://acme.example/", None),
        ("https://api.tavily.com/map", "https://acme.example/", "Bearer k3y"),
    ]


def test_a_pdf_siftdog_cannot_read_is_read_directly_and_costs_no_tavily_credit(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "k3y")
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Jahresbericht 2025: 33.000 km Gleise.")
    files = {"https://bahn.example/bericht.pdf": document.tobytes()}
    failed = {"url": "https://bahn.example/bericht.pdf", "error": "unsupported content type: application/pdf"}
    asked = answering(monkeypatch, [{"results": [], "failed_results": [failed]}])
    monkeypatch.setattr(web, "fetched", lambda url, limit=web.MAX_FETCH_BYTES: files[url])

    assert "Jahresbericht 2025: 33.000 km Gleise." in web.extract("https://bahn.example/bericht.pdf")
    assert [url for url, _, _ in asked] == ["http://search.example/extract"]


def test_shown_accepts_a_link_only_if_the_material_contains_it():
    text = "siehe https://hm.edu/ainspect2twin/ und mehr".casefold()
    assert utils.shown("https://www.hm.edu/ainspect2twin", text)
    assert not utils.shown("https://hm.edu/other", text)
    assert not utils.shown(None, text)


@pytest.mark.parametrize(
    ("error", "page"),
    [
        (HTTPError("https://site.example", 403, "Forbidden", {}, None), ""),
        (HTTPError("https://site.example", 404, "Not Found", {}, None), None),
        (URLError(ssl.SSLCertVerificationError("unable to get local issuer certificate")), ""),
        (URLError(ssl.SSLError("tlsv1 unrecognized name")), None),
        (URLError("Name or service not known"), None),
        (ValueError("larger than allowed"), ""),
    ],
)
def test_a_page_refusing_scripts_or_with_an_unverifiable_certificate_is_there_a_dead_one_is_not(
    monkeypatch, error, page
):
    def fetched(url):
        raise error

    monkeypatch.setattr(web, "fetched", fetched)

    assert web.opened("https://site.example") == page


def test_a_search_result_stands_in_for_a_page_that_blocks_us_not_for_one_that_is_gone(monkeypatch):
    gone, blocked, read = (f"https://site.example/{it}" for it in ("gone", "blocked", "read"))
    seen = {url: {"title": "Paper", "content": "excerpt"} for url in (gone, blocked, read)}
    monkeypatch.setattr(web, "extract", lambda url: "whole text" if url == read else "")
    monkeypatch.setattr(web, "opened", lambda url: None if url == gone else "")

    pages = web.read_results([gone, blocked, read], seen)

    assert pages == {blocked: "Paper\nexcerpt", read: "Paper\nexcerpt\nwhole text"}


def test_an_address_with_spaces_is_no_page_and_does_not_stop_the_report(monkeypatch):
    address = "https://DOI 10.1088/1742-6596/1"
    # refused before connecting, so the test stays offline
    monkeypatch.setattr(web, "fetched", FETCHED)

    with pytest.raises(URLError):
        web.fetched(address)
    assert web.html_page(address) == ""
    assert web.opened(address) is None
