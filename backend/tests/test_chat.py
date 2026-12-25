import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import chat, config
from app.main import app

client = TestClient(app)
ASK = {"messages": [{"role": "user", "content": "Why is VIX low?"}], "page": "digest"}


def read(response):
    return [json.loads(line) for line in response.text.splitlines()]


def stream(*events):
    return iter([f"data: {json.dumps(e)}" for e in events])


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "sk-ant-secret")
    monkeypatch.setattr(chat, "context", lambda page: f"numbers for {page}")
    chat._asked.clear()


def test_without_a_key_it_says_so(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "")
    assert client.get("/api/chat").json() == {"ready": False}
    assert "no Claude API key" in read(client.post("/api/chat", json=ASK))[0]["error"]


def test_context_covers_the_market_and_the_open_page(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    text = chat.context("company-nvda")
    assert "page for Nvidia" in text and "Macro picture" in text and "DEMO MODE" in text
    assert "S&P 500" in text and len(text) < chat.MAX_CONTEXT
    assert "Digest page" in chat.context("company-nonsense")


def test_text_and_sources_come_through_in_order():
    found = {"type": "web_search_result_location", "url": "https://ft.com/x", "title": "A story"}
    out = list(chat.events(stream(
        {"type": "message_start", "message": {}},
        {"type": "content_block_start", "content_block": {"type": "thinking"}},
        {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "hidden"}},
        {"type": "content_block_start", "content_block": {"type": "server_tool_use"}},
        {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Calm."}},
        {"type": "content_block_delta", "delta": {"type": "citations_delta", "citation": found}},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn"}})))
    assert out == [{"status": "Searching the web"}, {"text": "Calm."},
                   {"sources": [{"url": "https://ft.com/x", "title": "A story"}]}]


def test_a_broken_stream_is_reported():
    assert "interrupted" in list(chat.events(stream({"type": "ping"})))[-1]["error"]


def _answer(monkeypatch, status, body):
    sent = []

    class Reply(httpx.Response):
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def fake(method, url, **options):
        sent.append(options)
        return Reply(status, content=body)
    monkeypatch.setattr(chat.httpx, "stream", fake)
    return sent


def test_a_refused_key_is_explained_without_showing_it(real, monkeypatch):
    _answer(monkeypatch, 401, b'{"error": {"message": "invalid x-api-key"}}')
    text = client.post("/api/chat", json=ASK).text
    assert "refused the key" in text and "secret" not in text


def test_the_daily_limit_protects_the_bill(real, monkeypatch):
    done = b'data: {"type": "message_delta", "delta": {"stop_reason": "end_turn"}}\n'
    sent = _answer(monkeypatch, 200, done)
    monkeypatch.setattr(config, "CHAT_DAILY_LIMIT", 1)
    client.post("/api/chat", json=ASK)
    assert "limit" in read(client.post("/api/chat", json=ASK))[0]["error"]
    assert len(sent) == 1 and sent[0]["json"]["messages"] == ASK["messages"]


def test_only_well_formed_questions_are_sent():
    assert client.post("/api/chat", json={"messages": []}).status_code == 422
    assert client.post("/api/chat", json={"messages": [
        {"role": "system", "content": "x"}]}).status_code == 422
    assert client.post("/api/chat", json={"messages": [
        {"role": "assistant", "content": "x"}]}).status_code == 422
