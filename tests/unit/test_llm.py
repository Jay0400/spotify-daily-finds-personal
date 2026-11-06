import pytest

from dailyfinds import llm


@pytest.mark.parametrize(
    "env, ranker, expected",
    [
        ({}, "auto", "none"),
        ({"GEMINI_API_KEY": "x"}, "auto", "gemini"),
        ({"GROQ_API_KEY": "x", "GEMINI_API_KEY": "x"}, "auto", "groq"),
        ({"ANTHROPIC_API_KEY": "x"}, "auto", "claude"),
        ({"GROQ_API_KEY": "x", "ANTHROPIC_API_KEY": "x"}, "auto", "groq"),  # free first
        ({}, "groq", "none"),  # asked for groq without a key
        ({}, "ollama", "ollama"),  # local, no key needed
        ({}, "claude", "none"),
    ],
)
def test_pick_ranker(monkeypatch, env, ranker, expected):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert llm.pick_ranker({"ranker": ranker}) == expected


class FakeResponse:
    def __init__(self, status, payload=None, text=""):
        self.status_code, self._payload, self.text = status, payload, text

    def json(self):
        return self._payload


def ok(content, finish="stop"):
    return FakeResponse(200, {"choices": [{"message": {"content": content}, "finish_reason": finish}]})


def test_chat_retries_without_json_mode(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "x")
    bodies = []

    def post(url, headers, timeout, json):
        bodies.append(dict(json))
        return FakeResponse(400, text="json_validate_failed") if len(bodies) == 1 else ok('{"a": 1}')

    monkeypatch.setattr(llm.requests, "post", post)
    out = llm.chat("groq", "openai/gpt-oss-120b", "sys", "hi", temperature=0, max_tokens=10, timeout_s=1)
    assert out == '{"a": 1}'
    assert "response_format" in bodies[0] and "response_format" not in bodies[1]
    assert bodies[0]["reasoning_effort"] == "low"


def test_chat_raises_when_cut_off(monkeypatch):
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: ok("{", finish="length"))
    with pytest.raises(RuntimeError, match="cut off"):
        llm.chat("ollama", "qwen3:8b", "s", "p", temperature=0, max_tokens=1, timeout_s=1)


def test_chat_raises_on_http_error(monkeypatch):
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResponse(413, text="too large"))
    with pytest.raises(RuntimeError, match="HTTP 413"):
        llm.chat("ollama", "qwen3:8b", "s", "p", temperature=0, max_tokens=1, timeout_s=1)


@pytest.mark.parametrize(
    "text, expected",
    [
        ('{"picks": []}', {"picks": []}),
        ('<think>{"no": 1}</think>\n```json\n{"picks": [1]}\n```', {"picks": [1]}),
        ("no json here", None),
    ],
)
def test_extract_json(text, expected):
    assert llm.extract_json(text) == expected
