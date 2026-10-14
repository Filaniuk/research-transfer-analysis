import json

import httpx2
from openai import OpenAI
from pydantic import BaseModel

from report_generator.llm import service


class Answer(BaseModel):
    value: int


def reply(content):
    body = {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": "m",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
    }
    return httpx2.Response(200, json=body)


def test_complete_retries_server_errors_and_invalid_output(monkeypatch):
    responses = [
        httpx2.Response(500, json={"error": {"message": "Cannot connect to host"}}),
        reply("not json"),
        reply('{"value": 7}'),
    ]
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return responses.pop(0)

    fake = OpenAI(
        api_key="test", base_url="http://gateway/v1", http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    monkeypatch.setattr(service, "client", lambda: fake)

    assert service.complete([{"role": "user", "content": "hi"}], Answer, model="m") == Answer(value=7)
    assert len(requests) == 3
    assert requests[0]["response_format"]["type"] == "json_schema"
