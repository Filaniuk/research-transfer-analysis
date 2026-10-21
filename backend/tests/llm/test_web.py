import io
import json

import pytest
from openai.types.chat import ChatCompletionMessage
from pydantic import BaseModel

from report_generator import config
from report_generator.llm import web

RISCV = {"url": "https://riscv.org/about", "title": "About RISC-V", "content": "free to use without license fees"}


class Answer(BaseModel):
    royalty_free: bool
    urls: list[str]


def test_model_searches_in_parallel_and_finishes_early_with_final_answer(monkeypatch):
    queries = []

    def turn(messages, tools):
        assert [tool["function"]["name"] for tool in tools] == ["web_search", "final_answer"]
        if messages[-1]["role"] == "tool":
            return reply(("final_answer", {"royalty_free": True, "urls": [RISCV["url"]]}))
        return reply(("web_search", {"query": "RISC-V license"}), ("web_search", {"query": "RISC-V maintainer"}))

    monkeypatch.setattr(web, "turn", turn)
    monkeypatch.setattr(web, "search", lambda query: queries.append(query) or [RISCV])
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

    def turn(messages, tools):
        assert "3 searches in total" in messages[0]["content"]
        assert "at most 2 turns" in messages[0]["content"]
        return reply(*[("web_search", {"query": f"q{len(queries) + i}"}) for i in range(3)])

    monkeypatch.setattr(web, "turn", turn)
    monkeypatch.setattr(web, "search", lambda query: queries.append(query) or [RISCV])
    monkeypatch.setattr(web.llm, "complete", complete)

    answer, _ = web.research("Is RISC-V royalty-free?", Answer, 3)

    assert queries == ["q0", "q1", "q2"]
    assert answer.royalty_free


def test_search_keeps_only_relevant_results(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "test")
    junk = {"url": "https://www.merriam-webster.com/dictionary/open", "score": 0.05}
    body = json.dumps({"results": [{**RISCV, "score": 0.9}, junk]}).encode()
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda request, timeout: io.BytesIO(body))
    web.search.cache_clear()

    assert [result["url"] for result in web.search("open ISA")] == [RISCV["url"]]


def reply(*calls):
    tool_calls = [
        {"id": f"call{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}
        for i, (name, arguments) in enumerate(calls)
    ]
    return ChatCompletionMessage.model_validate({"role": "assistant", "content": "Plan.", "tool_calls": tool_calls})
