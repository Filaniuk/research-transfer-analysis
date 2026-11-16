import io
import json

import openai
import pytest
from openai.types.chat import ChatCompletionMessage
from pydantic import BaseModel

from report_generator import config
from report_generator.llm import utils, web

RISCV = {"url": "https://riscv.org/about", "title": "About RISC-V", "content": "free to use without license fees"}


class Answer(BaseModel):
    royalty_free: bool
    urls: list[str]


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_DATA_DIR", tmp_path)


def test_model_searches_in_parallel_and_finishes_early_with_final_answer(monkeypatch):
    queries = []

    def turn(messages, tools, tool_choice):
        assert [tool["function"]["name"] for tool in tools] == ["web_search", "final_answer"]
        if messages[-1]["role"] == "tool":
            return reply(("final_answer", {"royalty_free": True, "urls": [RISCV["url"]]}))
        return reply(("web_search", {"query": "RISC-V license"}), ("web_search", {"query": "RISC-V maintainer"}))

    monkeypatch.setattr(web.llm, "reply", turn)
    monkeypatch.setattr(web, "search", lambda query, results, domains: queries.append(query) or [RISCV])
    monkeypatch.setattr(web.llm, "complete", lambda messages, schema: pytest.fail("no separate answer call"))

    answer, seen = web.research("Is RISC-V royalty-free?", Answer, 3)

    assert sorted(queries) == ["RISC-V license", "RISC-V maintainer"]
    assert answer == Answer(royalty_free=True, urls=[RISCV["url"]])
    assert list(seen) == [RISCV["url"]]


def test_search_cap_falls_back_to_a_separate_answer(monkeypatch):
    queries = []

    def complete(messages, schema):
        [prompt] = messages
        assert prompt["content"].startswith("Complete the task below.")
        assert "[https://riscv.org/about] About RISC-V\nfree to use" in prompt["content"]
        return schema(royalty_free=True, urls=[])

    def turn(messages, tools, tool_choice):
        assert "3 searches in total" in messages[0]["content"]
        assert "at most 2 turns" in messages[0]["content"]
        return reply(*[("web_search", {"query": f"q{len(queries) + i}"}) for i in range(3)])

    monkeypatch.setattr(web.llm, "reply", turn)
    monkeypatch.setattr(web, "search", lambda query, results, domains: queries.append(query) or [RISCV])
    monkeypatch.setattr(web.llm, "complete", complete)

    answer, _ = web.research("Is RISC-V royalty-free?", Answer, 3)

    assert queries == ["q0", "q1", "q2"]
    assert answer.royalty_free


def test_with_no_searches_left_the_model_answers_in_the_same_conversation(monkeypatch):
    def turn(messages, tools, tool_choice):
        if tool_choice == "auto":
            return reply(("web_search", {"query": "RISC-V license"}))
        assert messages[-1]["content"].startswith("No searches are left.")
        assert [tool["function"]["name"] for tool in tools] == ["final_answer"]
        assert tool_choice["function"]["name"] == "final_answer"
        return reply(("final_answer", {"royalty_free": True, "urls": [RISCV["url"]]}))

    monkeypatch.setattr(web.llm, "reply", turn)
    monkeypatch.setattr(web, "search", lambda query, results, domains: [RISCV])
    monkeypatch.setattr(web.llm, "complete", lambda messages, schema: pytest.fail("no separate answer"))

    answer, _ = web.research("Is RISC-V royalty-free?", Answer, 1)

    assert answer == Answer(royalty_free=True, urls=[RISCV["url"]])


def test_a_turn_without_reply_answers_from_the_results_so_far_and_a_rerun_reuses_the_answer(monkeypatch):
    def turn(messages, tools, tool_choice):
        if messages[-1]["role"] == "tool":
            raise openai.APITimeoutError(request=None)
        return reply(("web_search", {"query": "RISC-V license"}))

    monkeypatch.setattr(web.llm, "reply", turn)
    monkeypatch.setattr(web, "search", lambda query, results, domains: [RISCV])
    monkeypatch.setattr(web.llm, "complete", lambda messages, schema: schema(royalty_free=True, urls=[]))

    first = web.research("Is RISC-V royalty-free?", Answer, 3)
    monkeypatch.setattr(web.llm, "reply", lambda messages, tools, tool_choice: pytest.fail("kept answer reused"))
    again = web.research("Is RISC-V royalty-free?", Answer, 3)
    web.forget()

    assert first == again == (Answer(royalty_free=True, urls=[]), {RISCV["url"]: RISCV})
    assert not (config.LOCAL_DATA_DIR / "research").exists()


def test_an_answer_made_without_any_search_result_is_not_kept(monkeypatch):
    monkeypatch.setattr(web.llm, "reply", lambda messages, tools, tool_choice: raise_timeout())
    monkeypatch.setattr(web.llm, "complete", lambda messages, schema: schema(royalty_free=True, urls=[]))

    answer, seen = web.research("Is RISC-V royalty-free?", Answer, 3)

    assert (answer, seen) == (Answer(royalty_free=True, urls=[]), {})
    assert not (config.LOCAL_DATA_DIR / "research").exists()


def raise_timeout():
    raise openai.APITimeoutError(request=None)


def test_search_asks_for_the_given_number_of_results_and_keeps_only_relevant_ones(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "test")
    junk = {"url": "https://www.merriam-webster.com/dictionary/open", "score": 0.05}
    asked = []

    def urlopen(request, timeout):
        body = json.loads(request.data)
        asked.append((body["max_results"], body.get("include_domains")))
        return io.BytesIO(json.dumps({"results": [{**RISCV, "score": 0.9}, junk]}).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)
    web.search.cache_clear()

    assert [result["url"] for result in web.search("open ISA")] == [RISCV["url"]]
    web.search("open ISA", 10, ("riscv.org",))
    assert asked == [(web.MAX_RESULTS, None), (10, ["riscv.org"])]


def test_crawled_pages_and_extract_pages_return_nothing_when_tavily_fails(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "test")
    pages = {"results": [{"url": "https://acme.example/a", "raw_content": "x" * 40_000}], "failed_results": []}
    responses = {"map": {"results": ["https://acme.example/a"]}, "extract": pages}

    def urlopen(request, timeout):
        endpoint = request.full_url.rsplit("/", 1)[1]
        if endpoint == "map":
            assert json.loads(request.data) | {"timeout": 0, "limit": 0, "max_depth": 0} == {
                "url": "https://acme.example/",
                "allow_external": False,
                "timeout": 0,
                "limit": 0,
                "max_depth": 0,
            }
        return io.BytesIO(json.dumps(responses[endpoint]).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)
    assert web.crawled_pages("https://acme.example/products/twin") == ["https://acme.example/a"]
    assert web.extract_pages(["https://acme.example/a"]) == {"https://acme.example/a": "x" * web.MAX_PAGE_CHARS}

    def refused(request, timeout):
        raise OSError("connection refused")

    monkeypatch.setattr(web.urllib.request, "urlopen", refused)
    assert web.crawled_pages("https://acme.example/") == []
    assert web.extract_pages(["https://acme.example/a"]) == {}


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
    monkeypatch.setattr(config, "TAVILY_API_KEY", "test")
    responses = {
        "https://hm.edu/project": {"results": [{"url": "https://hm.edu/project", "raw_content": "x" * 40_000}]},
        "https://hm.edu/gone": {"results": [], "failed_results": [{"error": "404 page not found"}]},
    }

    def urlopen(request, timeout):
        assert request.full_url == "https://api.tavily.com/extract"
        return io.BytesIO(json.dumps(responses[json.loads(request.data)["urls"][0]]).encode())

    monkeypatch.setattr(web.urllib.request, "urlopen", urlopen)

    assert web.extract("https://hm.edu/project") == "x" * web.MAX_PAGE_CHARS
    assert web.extract("https://hm.edu/gone") == ""


def test_shown_accepts_a_link_only_if_the_material_contains_it():
    text = "siehe https://hm.edu/ainspect2twin/ und mehr".casefold()
    assert utils.shown("https://www.hm.edu/ainspect2twin", text)
    assert not utils.shown("https://hm.edu/other", text)
    assert not utils.shown(None, text)


def reply(*calls):
    tool_calls = [
        {"id": f"call{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}
        for i, (name, arguments) in enumerate(calls)
    ]
    return ChatCompletionMessage.model_validate({"role": "assistant", "content": "Plan.", "tool_calls": tool_calls})
