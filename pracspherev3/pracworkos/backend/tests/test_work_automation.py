"""Shared work automation: channel normalisation, deliver(), adapters, delivery processing, runner."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.event_workflows import notifications as wf_notifications
from app.modules.event_workflows.constants import DeliveryStatus
from app.modules.event_workflows.models import NotificationDelivery
from app.modules.global_productivity.models import Notification
from app.modules.work_automation import channels, delivery, runner


class _Result:
    def __init__(self, value=None, rows=None):
        self._value = value
        self._rows = rows or []

    def scalar_one_or_none(self):
        return self._value

    def scalars(self):
        return iter(self._rows)


class FakeSession:
    """Answers every SELECT with ``answer`` (None = nothing found) and records added rows."""

    def __init__(self, answer=None, rows=None, users=None):
        self.answer = answer
        self.rows = rows
        self.users = users or {}
        self.added: list = []

    async def execute(self, _stmt):
        return _Result(self.answer, self.rows)

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        return None

    async def get(self, _model, key):
        return self.users.get(key)


def run(coro):
    return asyncio.run(coro)


def test_normalize_channels_accepts_labels_and_csv():
    assert delivery.normalize_channels(None) == ["IN_APP"]
    assert delivery.normalize_channels("Email, sms;WhatsApp") == ["EMAIL", "SMS", "WHATSAPP"]
    assert delivery.normalize_channels(["in-app", "E-mail", "bogus", "EMAIL"]) == ["IN_APP", "EMAIL"]
    assert delivery.normalize_channels(["bogus"]) == ["IN_APP"]


def test_deliver_writes_in_app_and_queues_external_channels():
    session = FakeSession(answer=None)
    a, b, actor = uuid4(), uuid4(), uuid4()
    result = run(
        delivery.deliver(
            session,
            user_ids=[a, b, actor, None, a],
            kind="tasks.reminder",
            title="Reminder: file GST",
            channels=["IN_APP", "EMAIL", "SMS"],
            route="/tasks/details/1",
            dedupe_key="rem:1:20261016",
            skip_user_id=actor,
        )
    )
    assert result.in_app == 2
    assert result.queued == {"EMAIL": 2, "SMS": 2}
    notes = [o for o in session.added if isinstance(o, Notification)]
    queued = [o for o in session.added if isinstance(o, NotificationDelivery)]
    assert {n.user_id for n in notes} == {a, b}
    assert {(q.user_id, q.channel) for q in queued} == {(a, "EMAIL"), (a, "SMS"), (b, "EMAIL"), (b, "SMS")}
    assert all(q.route == "/tasks/details/1" for q in queued)
    # dedupe keys are stable per user/channel/occurrence
    again = FakeSession(answer=None)
    run(delivery.deliver(again, user_ids=[a], kind="tasks.reminder", title="x", channels="EMAIL", dedupe_key="rem:1:20261016"))
    assert again.added[0].dedupe_key == next(q.dedupe_key for q in queued if q.user_id == a and q.channel == "EMAIL")


def test_deliver_skips_existing_rows_and_opt_outs():
    existing = FakeSession(answer=uuid4())  # every lookup finds a row -> already delivered
    result = run(delivery.deliver(existing, user_ids=[uuid4()], kind="k", title="t", channels="IN_APP,EMAIL", dedupe_key="d"))
    assert result.in_app == 0 and result.queued == {} and existing.added == []
    opted_out = FakeSession(answer=False)  # NotificationPreference.enabled = False
    result = run(delivery.deliver(opted_out, user_ids=[uuid4()], kind="k", title="t", channels="EMAIL", dedupe_key="d"))
    assert result.opted_out == {"EMAIL": 1} and result.queued == {}


def _delivery(channel: str) -> NotificationDelivery:
    return NotificationDelivery(
        id=uuid4(), user_id=uuid4(), channel=channel, event_type="k", title="Title", body="Body",
        dedupe_key=uuid4().hex, status="PENDING", attempts=0, version=1, route="/x",
    )


@pytest.mark.parametrize(
    ("adapter", "code"),
    [
        (channels.email_adapter, "EMAIL_NOT_CONFIGURED"),
        (channels.sms_adapter, "SMS_NOT_CONFIGURED"),
        (channels.whatsapp_adapter, "WHATSAPP_NOT_CONFIGURED"),
    ],
)
def test_unconfigured_channels_skip_with_code(monkeypatch, adapter, code):
    from app.modules.prachub import hub_client

    monkeypatch.setattr(hub_client, "configured", lambda: False)  # no HUB_URL / HUB_SERVICE_KEY
    with pytest.raises(wf_notifications.DeliverySkipped) as exc:
        run(adapter(FakeSession(), _delivery("EMAIL")))
    assert exc.value.code == code


@pytest.fixture
def hub(monkeypatch):
    """gap1 P1-06: e-mail / SMS / WhatsApp go to PracHub communications; a mock PracHub records the calls."""
    import json

    import httpx

    from app.modules.prachub import comms, hub_client

    calls, answer = [], {"status": 201, "json": {"id": "m1", "status": "queued"}}

    def handle(req):
        calls.append((str(req.url), dict(req.headers), json.loads(req.content)))
        return httpx.Response(answer["status"], json=answer["json"])

    monkeypatch.setattr(hub_client, "configured", lambda: True)
    monkeypatch.setattr(comms, "configured", lambda: True)
    monkeypatch.setattr(comms, "hub_headers", lambda: {"X-Prac-Service-Key": "psk_t", "X-Prac-Tenant": "t1"})
    monkeypatch.setattr(comms, "get_platform_settings", lambda: SimpleNamespace(hub_url="http://hub.test"))
    comms.set_transport(httpx.MockTransport(handle))
    yield calls, answer
    comms.set_transport(None)


def test_email_adapter_requires_recipient_email(hub):
    row = _delivery("EMAIL")
    with pytest.raises(wf_notifications.DeliverySkipped) as exc:
        run(channels.email_adapter(FakeSession(users={row.user_id: SimpleNamespace(email=None)}), row))
    assert exc.value.code == "RECIPIENT_HAS_NO_EMAIL"


def test_email_adapter_sends_through_prachub_with_deep_link(monkeypatch, hub):
    calls, _ = hub
    monkeypatch.setattr(channels, "get_platform_settings", lambda: SimpleNamespace(pracworkos_public_web_url="https://app.example.com/"))
    row = _delivery("EMAIL")
    run(channels.email_adapter(FakeSession(users={row.user_id: SimpleNamespace(email="a@example.com")}), row))
    url, headers, body = calls[0]
    assert url == "http://hub.test/api/comms/messages" and headers["x-prac-service-key"] == "psk_t"
    assert body["channel"] == "email" and body["to"] == "a@example.com" and body["template_code"] == "WORKOS-NOTIFICATION"
    assert body["source_app"] == "pracworkos" and body["idempotency_key"] == f"wos-delivery:{row.id}"
    assert body["variables"]["subject"] == "Title" and "https://app.example.com/x" in body["variables"]["body"]


def test_prachub_refusal_is_a_skip_with_its_code(hub):
    _, answer = hub
    answer.update(status=409, json={"detail": {"code": "opted_out", "message": "opted out"}})
    row = _delivery("EMAIL")
    with pytest.raises(wf_notifications.DeliverySkipped) as exc:
        run(channels.email_adapter(FakeSession(users={row.user_id: SimpleNamespace(email="a@example.com")}), row))
    assert exc.value.code == "COMMS_OPTED_OUT"


def test_prachub_down_raises_so_the_delivery_is_retried(hub):
    from app.modules.prachub import comms

    _, answer = hub
    answer.update(status=503, json={})
    row = _delivery("EMAIL")
    with pytest.raises(comms.CommsUnavailable):
        run(channels.email_adapter(FakeSession(users={row.user_id: SimpleNamespace(email="a@example.com")}), row))


def test_no_smtp_or_twilio_code_left():
    from pathlib import Path

    src = Path(channels.__file__).read_text(encoding="utf-8")
    assert "smtplib" not in src and "twilio" not in src.lower()


def test_process_deliveries_marks_skipped_without_retry(monkeypatch):
    row = _delivery("SMS")

    async def skip(_session, _row):
        raise wf_notifications.DeliverySkipped("SMS_NOT_CONFIGURED")

    registry = wf_notifications.NotificationAdapterRegistry()
    registry.register("SMS", skip)
    monkeypatch.setattr(wf_notifications, "notification_adapter_registry", registry)
    counters = run(wf_notifications.process_notification_deliveries(FakeSession(rows=[row])))
    assert counters["skipped"] == 1 and counters["failed"] == 0
    assert row.status == DeliveryStatus.SKIPPED.value and row.error_code == "SMS_NOT_CONFIGURED"


def test_register_periodic_and_discovery():
    @runner.register_periodic("test.noop", interval_seconds=5)
    async def noop(session, organization_id, now):
        return 0

    assert "test.noop" in runner.registered_handlers()
    assert runner._HANDLERS["test.noop"].interval_seconds == 15  # floor
    runner._HANDLERS.pop("test.noop")
