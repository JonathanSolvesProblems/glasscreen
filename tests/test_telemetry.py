"""record_completion writes what Sentry's Agents integration leaves off a chat span."""
import asyncio
import json
from types import SimpleNamespace

from glasscreen import telemetry


class Span:
    def __init__(self):
        self.attrs = {}

    def set_attribute(self, k, v):
        self.attrs[k] = v


def answer(finish: str, **extra):
    msg = SimpleNamespace(model_extra=extra)
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason=finish, message=msg)])


def test_finish_reason_and_reasoning_on_the_span(monkeypatch):
    span = Span()
    monkeypatch.setattr(telemetry.sentry_sdk, "get_current_span", lambda: span)
    telemetry.record_completion(answer("stop", reasoning="The fight is over, so I narrate."))
    assert json.loads(span.attrs["gen_ai.response.finish_reasons"]) == ["stop"]
    assert span.attrs["game.reasoning"] == "The fight is over, so I narrate."
    assert span.attrs["game.reasoning_field"] == "reasoning"
    assert span.attrs["game.reasoning_chars"] == 32


def test_long_reasoning_is_cut_but_its_length_kept(monkeypatch):
    span = Span()
    monkeypatch.setattr(telemetry.sentry_sdk, "get_current_span", lambda: span)
    telemetry.record_completion(answer("length", reasoning_content="x" * 9000))
    assert len(span.attrs["game.reasoning"]) == telemetry.REASONING_CHARS
    assert span.attrs["game.reasoning_chars"] == 9000
    assert span.attrs["game.reasoning_field"] == "reasoning_content"


def test_no_reasoning_says_so(monkeypatch):
    span = Span()
    monkeypatch.setattr(telemetry.sentry_sdk, "get_current_span", lambda: span)
    telemetry.record_completion(answer("tool_calls"))
    assert span.attrs["game.reasoning_field"] == "none" and span.attrs["game.reasoning_chars"] == 0


def test_traced_client_returns_the_answer_even_when_recording_fails(monkeypatch):
    sent = answer("stop", reasoning="r")

    async def create(*a, **k):
        return sent

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(telemetry.sentry_sdk, "get_current_span", lambda: (_ for _ in ()).throw(RuntimeError("no span")))
    telemetry.traced_client(client)
    assert asyncio.run(client.chat.completions.create(model="m", messages=[])) is sent


def test_a_copy_of_the_client_records_too(monkeypatch):
    """The Agents SDK calls client.with_options(max_retries=0) on some requests: a new client object."""
    import httpx
    import openai

    body = {"id": "c1", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "", "reasoning": "Roll next."}}]}
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=body))
    client = openai.AsyncOpenAI(api_key="k", base_url="https://api.example/v1",
                                http_client=httpx.AsyncClient(transport=transport))
    span = Span()
    monkeypatch.setattr(telemetry.sentry_sdk, "get_current_span", lambda: span)
    telemetry.traced_client(client)
    for c in (client, client.with_options(max_retries=0), client.copy(timeout=5)):
        span.attrs.clear()
        asyncio.run(c.chat.completions.create(model="m", messages=[{"role": "user", "content": "go"}]))
        assert json.loads(span.attrs["gen_ai.response.finish_reasons"]) == ["stop"]
        assert span.attrs["game.reasoning"] == "Roll next."


def test_a_broken_recorder_warns_once_and_keeps_the_turn(monkeypatch, caplog):
    """record_completion failing must not end the turn, and must not fail silently either."""
    class Completions:
        async def create(self, *args, **kwargs):
            return "a reply the recorder cannot read"

    class Chat:
        completions = Completions()

    class Client:
        chat = Chat()

    def broken(response):
        raise RuntimeError("recorder broke")

    captured = []
    monkeypatch.setattr(telemetry, "record_completion", broken)
    monkeypatch.setattr(telemetry, "_RECORDER_WARNED", False)
    monkeypatch.setattr(telemetry.sentry_sdk, "capture_exception", lambda *a, **k: captured.append(1))
    client = telemetry.traced_client(Client())
    with caplog.at_level("WARNING", logger=telemetry.__name__):
        for _ in range(3):
            assert asyncio.run(client.chat.completions.create()) == "a reply the recorder cannot read"
    warned = [r for r in caplog.records if "record_completion failed" in r.getMessage()]
    assert len(warned) == 1 and warned[0].exc_info
    assert captured == [1]   # one issue in Sentry, not one per call
