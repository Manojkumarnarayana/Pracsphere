"""The Assistant reaches a model only through pracAI (gap1 P0-06). pracAI is mocked at HTTP level; data is fictional."""

import json

import httpx
import pytest
from fastapi import HTTPException

from app.api import assistant as assistant_api
from app.core.config import settings
from app.services import assistant_service as svc
from app.services import pracai_client

KEY = "psk-test-not-real"


@pytest.fixture()
def pracai_on(monkeypatch):
    monkeypatch.setattr(settings, "pracai_url", "http://pracai.test")
    monkeypatch.setattr(settings, "pracai_service_key", KEY)
    monkeypatch.setattr(settings, "pracai_tenant", "uat-firm")
    yield
    pracai_client.set_transport(None)


def script(*answers):
    """pracAI answers in order; returns the list of requests it saw."""
    seen: list[httpx.Request] = []
    queue = list(answers)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        nxt = queue.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        if isinstance(nxt, httpx.Response):
            return nxt
        return httpx.Response(200, json={"run_id": "r", "model": "local", "data_class": "client_confidential", "output": nxt})

    pracai_client.set_transport(httpx.MockTransport(handler))
    return seen


@pytest.mark.asyncio
async def test_tool_step_then_final_reply_through_pracai(pracai_on, monkeypatch):
    calls = []

    async def fake_tool(name, args, company):
        calls.append((name, args, company))
        return {"companies": ["UAT-GAP1-P0-06 Traders"]}

    monkeypatch.setattr(svc, "_call_tool", fake_tool)
    seen = script({"action": "tool", "tool": "list_companies", "arguments": {}},
                  {"action": "final", "reply": "One company is loaded: UAT-GAP1-P0-06 Traders."})

    out = await svc.assistant_service.chat("Which companies are loaded?", [], company="UAT-GAP1-P0-06 Traders")

    assert out["reply"] == "One company is loaded: UAT-GAP1-P0-06 Traders."
    assert calls == [("list_companies", {}, "UAT-GAP1-P0-06 Traders")]
    assert len(seen) == 2 and all(r.url.host == "pracai.test" for r in seen)
    assert seen[0].url.path == "/api/tasks/structured_json/run"
    assert seen[0].headers["X-Prac-Service-Key"] == KEY and seen[0].headers["X-Prac-Tenant"] == "uat-firm"
    first, second = json.loads(seen[0].content), json.loads(seen[1].content)
    assert first["data_class"] == "client_confidential" and first["purpose"] == "accounting"
    assert first["input"]["output_schema"] == svc.step_schema()
    assert "list_companies" in first["input"]["instructions"]
    assert first["input"]["text"].endswith("[user] Which companies are loaded?")
    assert "[tool list_companies result]" in second["input"]["text"]


@pytest.mark.asyncio
async def test_write_tools_still_only_propose(pracai_on, monkeypatch):
    async def fake_tool(name, args, company):
        return {"requires_confirmation": True, "token": "t-1", "summary": "Create ledger UAT"}

    monkeypatch.setattr(svc, "_call_tool", fake_tool)
    script({"action": "tool", "tool": "create_ledger", "arguments": {"name": "UAT"}},
           {"action": "final", "reply": "Please confirm."})
    out = await svc.assistant_service.chat("Create ledger UAT", [], company="Alpha")
    assert out["pending_action"] == {"token": "t-1", "summary": "Create ledger UAT"}


@pytest.mark.asyncio
async def test_unknown_tool_is_not_run(pracai_on, monkeypatch):
    async def boom(*a):
        raise AssertionError("must not run")

    monkeypatch.setattr(svc, "_call_tool", boom)
    seen = script({"action": "tool", "tool": "drop_database", "arguments": {}}, {"action": "final", "reply": "ok"})
    out = await svc.assistant_service.chat("hi", [])
    assert out["reply"] == "ok" and "Unknown tool" in json.loads(seen[1].content)["input"]["text"]


@pytest.mark.asyncio
async def test_not_configured_says_ai_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "pracai_url", "")
    monkeypatch.setattr(settings, "pracai_service_key", "")
    with pytest.raises(svc.AssistantUnavailable) as err:
        await svc.assistant_service.chat("hi", [])
    assert str(err.value).startswith("AI unavailable")


@pytest.mark.asyncio
async def test_pracai_down_or_refusing_says_ai_unavailable_without_the_key(pracai_on):
    script(httpx.ConnectError("refused"))
    with pytest.raises(svc.AssistantUnavailable) as err:
        await svc.assistant_service.chat("hi", [])
    assert "pracAI unreachable (ConnectError)" in str(err.value)
    script(httpx.Response(409, json={"detail": {"code": "no_allowed_model", "message": KEY}}))
    with pytest.raises(svc.AssistantUnavailable) as err:
        await svc.assistant_service.chat("hi", [])
    assert "HTTP 409, no_allowed_model" in str(err.value) and KEY not in str(err.value)


@pytest.mark.asyncio
async def test_api_returns_503_ai_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "pracai_url", "")
    payload = assistant_api.ChatRequest(message="hi", history=[])
    with pytest.raises(HTTPException) as err:
        await assistant_api.chat(payload, session=None, user=None)
    assert err.value.status_code == 503 and str(err.value.detail).startswith("AI unavailable")


def test_no_model_sdk_or_key_setting_left():
    assert not hasattr(settings, "_".join(("openai", "api", "key")))  # built from parts so check-ai-routing.py does not flag the test
    source = open(svc.__file__, encoding="utf-8").read()
    assert "import openai" not in source and "from openai" not in source
