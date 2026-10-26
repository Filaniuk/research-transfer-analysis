import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx2
import pytest
from openai import OpenAI
from pydantic import BaseModel

from report_generator import config
from report_generator.llm import service, utils


class Answer(BaseModel):
    value: int


def body(content):
    """A streamed reply: the content in two chunks, then the end."""
    chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
    halves = (content[: len(content) // 2], content[len(content) // 2 :])
    events = [{**chunk, "choices": [{"index": 0, "delta": {"content": half}}]} for half in halves]
    return "".join(f"data: {json.dumps(event)}\n\n" for event in events).encode() + b"data: [DONE]\n\n"


def reply(content):
    return httpx2.Response(200, headers={"Content-Type": "text/event-stream"}, content=body(content))


def gateway(monkeypatch, responses):
    """A fake gateway answering with responses in turn; returns the requests it got."""
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return responses.pop(0)

    fake = OpenAI(
        api_key="test", base_url="http://gateway/v1", http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    monkeypatch.setattr(service, "client", lambda: fake)
    return requests


def test_complete_retries_server_errors_and_returns_invalid_output_to_the_model(monkeypatch):
    responses = [
        httpx2.Response(500, json={"error": {"message": "Cannot connect to host"}}),
        reply("not json"),
        reply('{"value": 7}'),
    ]
    requests = gateway(monkeypatch, responses)

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    assert len(requests) == 3
    assert requests[0]["response_format"]["type"] == "json_schema"
    assert requests[0]["stream"]
    assistant, correction = requests[2]["messages"][-2:]
    assert assistant == {"role": "assistant", "content": "not json"}
    assert "This output is invalid" in correction["content"]


def test_a_reply_that_stalls_midway_is_asked_again(monkeypatch):
    def stalled():
        yield body('{"value": 7}').split(b"\n\n")[0] + b"\n\n"
        raise httpx2.ReadTimeout("no text for 90 s")

    responses = [httpx2.Response(200, headers={"Content-Type": "text/event-stream"}, content=stalled())]
    requests = gateway(monkeypatch, [*responses, reply('{"value": 7}')])

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    assert len(requests) == 2
    assert requests[0] == requests[1]


def test_a_reply_over_the_total_limit_is_not_asked_again(monkeypatch):
    requests = gateway(monkeypatch, [reply('{"value": 7}'), reply('{"value": 7}')])
    monkeypatch.setattr(service, "REPLY_SECONDS", -1)

    with pytest.raises(TimeoutError):
        service.complete([{"role": "user", "content": "hi"}], Answer, model="m")
    assert len(requests) == 1


def test_client_caps_parallel_requests_at_llm_workers(monkeypatch):
    lock, active, peak = threading.Lock(), [0], [0]

    class Gateway(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            time.sleep(0.2)
            with lock:
                active[0] -= 1
            payload = body('{"value": 1}')
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "LLM_WORKERS", 2)
    monkeypatch.setattr(config, "LLM_API_KEY", "test")
    monkeypatch.setattr(config, "LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    service.create_client.cache_clear()
    try:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda _: service.complete([{"role": "user", "content": "hi"}], Answer, model="m"), range(6)))
    finally:
        server.shutdown()
        service.create_client.cache_clear()

    assert peak[0] == 2


def test_a_reply_that_keeps_streaming_too_long_is_given_up():
    def slow():
        yield "a"
        time.sleep(0.05)
        yield "b"

    assert list(utils.within(slow(), 1)) == ["a", "b"]
    with pytest.raises(TimeoutError):
        list(utils.within(slow(), 0.01))


def test_condense_rewrites_only_the_texts_that_are_too_long(monkeypatch):
    def complete(messages, schema):
        [message] = messages
        assert "1. (at most 3 words) Ein viel zu langer Satz hier" in message["content"]
        assert "Kurz" not in message["content"]
        return schema(texts=["Ein kurzer Satz"])

    monkeypatch.setattr(service, "complete", complete)

    assert service.condense([("Kurz", 3), ("Ein viel zu langer Satz hier", 3)]) == ["Kurz", "Ein kurzer Satz"]
    assert service.condense([("Kurz", 3)]) == ["Kurz"]
