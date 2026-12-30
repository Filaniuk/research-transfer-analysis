import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx2
import openai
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


def test_a_reply_is_logged_with_its_label_and_what_it_cost(monkeypatch, caplog):
    chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
    usage = {"prompt_tokens": 1200, "completion_tokens": 34, "total_tokens": 1234}
    events = [
        {**chunk, "choices": [{"index": 0, "delta": {"content": '{"value": 7}'}}]},
        {**chunk, "choices": [], "usage": usage},
    ]
    payload = "".join(f"data: {json.dumps(event)}\n\n" for event in events).encode() + b"data: [DONE]\n\n"
    headers = {"Content-Type": "text/event-stream"}
    requests = gateway(monkeypatch, [httpx2.Response(200, headers=headers, content=payload)])

    with caplog.at_level(logging.INFO, logger=service.log.name):
        service.complete([{"role": "user", "content": "hi"}], Answer, model="m")

    assert requests[0]["stream_options"] == {"include_usage": True}
    [line] = [message for message in caplog.messages if message.startswith("llm: m Answer took")]
    assert "waited 0.0 s" in line
    assert "1200 tokens in, 34 out" in line


def test_at_debug_level_a_reply_logs_the_whole_prompt_and_reply_but_no_image_data(monkeypatch, caplog):
    gateway(monkeypatch, [reply('{"value": 7}')])
    image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo"}}
    messages = [{"role": "user", "content": [{"type": "text", "text": "Read the chart."}, image]}]

    with caplog.at_level(logging.DEBUG, logger=service.log.name):
        service.complete(messages, Answer, model="m")

    logged = "\n".join(caplog.messages)
    assert "user:\nRead the chart.\n[image]" in logged
    assert '{"value": 7}' in logged
    assert "iVBORw0KGgo" not in logged


def test_a_reply_over_the_total_limit_logs_how_much_thinking_and_answer_came_and_how_it_ended(monkeypatch, caplog):
    chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
    deltas = [{"reasoning_content": "Let me think. "}, {"reasoning_content": "Still thinking."}, {"content": '{"value'}]
    events = [{**chunk, "choices": [{"index": 0, "delta": delta}]} for delta in deltas]
    payload = "".join(f"data: {json.dumps(event)}\n\n" for event in events).encode() + b"data: [DONE]\n\n"
    headers = {"Content-Type": "text/event-stream"}
    gateway(monkeypatch, [httpx2.Response(200, headers=headers, content=payload) for _ in range(2)])

    def overrun(stream, seconds):
        yield from stream
        raise TimeoutError(f"no complete reply within {seconds} s")

    monkeypatch.setattr(service, "within", overrun)

    with caplog.at_level(logging.WARNING, logger=service.log.name), pytest.raises(TimeoutError):
        service.complete([{"role": "user", "content": "hi"}], Answer, model="m")

    line, _ = [message for message in caplog.messages if "broke off" in message]
    assert "with 29 chars of thinking and 7 of answer" in line
    assert line.endswith("ending: 'Let me think. Still thinking.{\"value'")


RUNAWAY = '{"value": ' + " \n" * 150


def test_a_reply_running_away_in_whitespace_is_cut_and_asked_again_without_the_json_grammar(monkeypatch, caplog):
    requests = gateway(monkeypatch, [reply(RUNAWAY), reply('```json\n{"value": 7}\n```')])

    with caplog.at_level(logging.WARNING, logger=service.log.name):
        assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)

    grammar, plain = requests
    assert grammar["response_format"]["type"] == "json_schema"
    assert "response_format" not in plain
    assert plain["messages"][0] == {"role": "user", "content": "hi"}
    assert '"title": "Answer"' in plain["messages"][-1]["content"]
    assert any("ran away" in message for message in caplog.messages)


def test_a_reply_repeating_one_piece_without_end_is_cut_and_asked_again(monkeypatch, caplog):
    requests = gateway(monkeypatch, [reply('{"value": {' + " }" * 200), reply('{"value": 7}')])

    with caplog.at_level(logging.WARNING, logger=service.log.name):
        assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)

    assert len(requests) == 2
    assert any("ran away" in message for message in caplog.messages)


def test_a_reply_repeating_one_word_without_end_is_cut_and_asked_again(monkeypatch):
    requests = gateway(monkeypatch, [reply('{"value": "' + "Demonstrator-" * 60), reply('{"value": 7}')])

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    grammar, plain = requests
    assert "response_format" in grammar
    assert "response_format" not in plain


def test_a_long_list_of_alike_entries_is_no_runaway():
    entries = ", ".join(f'"Prüft Bauwerk {n} auf Risse"' for n in range(20))

    assert len(entries) > service.RUNAWAY_TAIL
    assert not service.looping(entries)
    assert service.looping(entries + ' "Risse",' * 40)


def thought(reasoning, content):
    """A streamed reply that thinks the reasoning in one chunk, then answers the content."""
    chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
    deltas = [{"reasoning_content": reasoning}, {"content": content}]
    events = [{**chunk, "choices": [{"index": 0, "delta": delta}]} for delta in deltas]
    payload = "".join(f"data: {json.dumps(event)}\n\n" for event in events).encode() + b"data: [DONE]\n\n"
    return httpx2.Response(200, headers={"Content-Type": "text/event-stream"}, content=payload)


def test_a_reply_over_the_character_limit_is_asked_again_unchanged(monkeypatch):
    requests = gateway(monkeypatch, [thought("Let me think a long while.", '{"value": 1}'), reply('{"value": 7}')])
    monkeypatch.setattr(service, "MAX_REPLY_CHARS", 30)

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    assert len(requests) == 2
    assert requests[0] == requests[1]


def test_a_reply_over_the_character_limit_a_second_time_is_given_up(monkeypatch):
    requests = gateway(monkeypatch, [thought("Let me think a long while.", '{"value": 1}') for _ in range(3)])
    monkeypatch.setattr(service, "MAX_REPLY_CHARS", 30)

    with pytest.raises(TimeoutError):
        service.complete([{"role": "user", "content": "hi"}], Answer, model="m")
    assert len(requests) == 2


def test_thinking_that_repeats_a_sentence_without_end_is_asked_again_unchanged(monkeypatch):
    loop = "I'll use `https://www.example.de`? I'll just use `https://www.example.de`? " * 10
    requests = gateway(monkeypatch, [thought(loop, '{"value": 1}'), reply('{"value": 7}')])

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    assert len(requests) == 2
    assert requests[0] == requests[1]


def test_a_reply_running_away_without_the_json_grammar_too_is_given_up(monkeypatch):
    requests = gateway(monkeypatch, [reply(RUNAWAY), reply(RUNAWAY), reply('{"value": 7}')])

    with pytest.raises(TimeoutError):
        service.complete([{"role": "user", "content": "hi"}], Answer, model="m")
    assert len(requests) == 2


@pytest.mark.parametrize("outages", [2, 4])
def test_an_outage_of_the_gateway_is_waited_out_but_not_for_ever(monkeypatch, outages):
    pauses, down = [], [True] * outages

    def streamed(messages, model, label, **options):
        if down:
            down.pop()
            raise openai.APIConnectionError(request=httpx2.Request("POST", "http://gateway/v1"))
        return "reply"

    monkeypatch.setattr(service, "streamed", streamed)
    monkeypatch.setattr(service.time, "sleep", pauses.append)

    if outages > len(service.OUTAGE_PAUSES):
        with pytest.raises(openai.APIConnectionError):
            service.reply([], "m", "Answer")
        assert pauses == list(service.OUTAGE_PAUSES)
    else:
        assert service.reply([], "m", "Answer") == "reply"
        assert pauses == list(service.OUTAGE_PAUSES[:outages])


def test_a_reply_that_stalls_midway_is_asked_again(monkeypatch):
    def stalled():
        yield body('{"value": 7}').split(b"\n\n")[0] + b"\n\n"
        raise httpx2.ReadTimeout("no text for 90 s")

    responses = [httpx2.Response(200, headers={"Content-Type": "text/event-stream"}, content=stalled())]
    requests = gateway(monkeypatch, [*responses, reply('{"value": 7}')])

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    assert len(requests) == 2
    assert requests[0] == requests[1]


def test_a_reply_over_the_total_limit_is_asked_again_once(monkeypatch):
    requests = gateway(monkeypatch, [reply('{"value": 1}'), reply('{"value": 7}')])
    overruns = [True]

    def overrun_once(stream, seconds):
        yield from stream
        if overruns.pop() if overruns else False:
            raise TimeoutError(f"no complete reply within {seconds} s")

    monkeypatch.setattr(service, "within", overrun_once)

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    assert len(requests) == 2


def test_a_reply_over_the_total_limit_a_second_time_is_given_up(monkeypatch):
    requests = gateway(monkeypatch, [reply('{"value": 7}') for _ in range(3)])
    monkeypatch.setattr(service, "CHUNK_REPLY_SECONDS", -1)

    with pytest.raises(TimeoutError):
        service.complete([{"role": "user", "content": "hi"}], Answer, model="m")
    assert len(requests) == 2


def test_a_call_without_thinking_switches_it_off_and_a_normal_call_leaves_it_to_the_base_model(monkeypatch):
    monkeypatch.setattr(config, "LLM_BASE_MODEL", "Qwen/test")
    requests = gateway(monkeypatch, [reply('{"value": 1}'), reply('{"value": 2}')])

    assert service.complete([{"role": "user", "content": "hi"}], Answer, thinking=False) == Answer(value=1)
    assert service.complete([{"role": "user", "content": "hi"}], Answer) == Answer(value=2)

    off, on = requests
    assert off["model"] == on["model"] == "Qwen/test"
    assert off["temperature"] == on["temperature"] == service.config.MAIN_TEMPERATURE
    assert off["chat_template_kwargs"] == {"enable_thinking": False}
    assert "chat_template_kwargs" not in on


def test_a_call_with_its_own_temperature_sends_that_one(monkeypatch):
    requests = gateway(monkeypatch, [reply('{"value": 1}')])

    service.complete([{"role": "user", "content": "hi"}], Answer, model="m", temperature=0.7)

    assert requests[0]["temperature"] == 0.7


def test_a_mistral_model_without_a_thinking_switch_gets_no_switch_sent(monkeypatch):
    requests = gateway(monkeypatch, [reply('{"value": 1}')])

    service.complete([{"role": "user", "content": "hi"}], Answer, model="GaleneAI/Magistral-Small-2509", thinking=False)

    [request] = requests
    assert "chat_template_kwargs" not in request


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
    service.client.cache_clear()
    service.slots.cache_clear()
    try:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda _: service.complete([{"role": "user", "content": "hi"}], Answer, model="m"), range(6)))
    finally:
        server.shutdown()
        service.client.cache_clear()
        service.slots.cache_clear()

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
    def complete(messages, schema, thinking=True):
        assert not thinking
        [message] = messages
        assert "1. (at most 3 words) Ein viel zu langer Satz hier" in message["content"]
        assert "Kurz" not in message["content"]
        return schema(texts=["Ein kurzer Satz"])

    monkeypatch.setattr(service, "complete", complete)

    assert service.condense([("Kurz", 3), ("Ein viel zu langer Satz hier", 3)]) == ["Kurz", "Ein kurzer Satz"]
    assert service.condense([("Kurz", 3)]) == ["Kurz"]


def test_a_failed_attempt_is_logged_and_gives_nothing(monkeypatch, caplog):
    def complete(messages, schema, **options):
        assert (messages, options) == ([{"role": "user", "content": "hi"}], {"thinking": False})
        raise TimeoutError("no complete reply within 300 s")

    monkeypatch.setattr(service, "complete", complete)

    assert service.attempt("hi", Answer, "links not checked", thinking=False) is None
    assert "links not checked (TimeoutError('no complete reply within 300 s'))" in caplog.messages
