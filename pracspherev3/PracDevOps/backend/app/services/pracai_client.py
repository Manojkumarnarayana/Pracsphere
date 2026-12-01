"""pracAI client: the PracDevOps assistant reaches a model only through pracAI (gap1 P0-06; pracSI/SUITE-CONTRACTS.md s6).

pracAI is the only PracSphere service that calls a model. The assistant sends a request it could not understand on its own
to pracAI task `structured_json` with its instructions, the request and the list of stacks, and the JSON Schema of the
answer; pracAI picks the model, logs the run and validates the answer against that schema. Every request carries data
class `internal` (stack names and states; no client data) and purpose `internal_ops`.
Auth: PracDevOps' service key (`PRACAI_SERVICE_KEY`, scope `tasks`) and `X-Prac-Tenant` (the PracAuth firm).
When pracAI is not configured, unreachable or refuses, `PracAiUnavailable` is raised and the assistant says so; the
commands it understands by itself keep working.
"""
from __future__ import annotations

from typing import Any

import httpx

from ..config import get_settings

TASK = "structured_json"
DATA_CLASS = "internal"
PURPOSE = "internal_ops"

_transport: httpx.BaseTransport | None = None  # tests inject an httpx.MockTransport


def set_transport(transport: httpx.BaseTransport | None) -> None:
    global _transport
    _transport = transport


class PracAiUnavailable(RuntimeError):
    """pracAI is not configured, could not be reached, or did not give a usable answer."""


def configured() -> bool:
    s = get_settings()
    return bool(s.pracai_url.strip() and s.pracai_service_key.strip())


def _tenant() -> str:
    s = get_settings()
    return (s.pracai_tenant or s.pracauth_tenant_id or s.pracauth_tenant or "pracsphere").strip()


def structured(instructions: str, text: str, output_schema: dict[str, Any]) -> dict[str, Any]:
    """One pracAI run of `structured_json`; returns the answer object (already valid against `output_schema`)."""
    s = get_settings()
    if not configured():
        raise PracAiUnavailable("pracAI is not connected (PRACAI_SERVICE_KEY is not set on the server)")
    body = {"input": {"instructions": instructions, "text": text, "output_schema": output_schema},
            "data_class": DATA_CLASS, "purpose": PURPOSE}
    headers = {"X-Prac-Service-Key": s.pracai_service_key.strip(), "X-Prac-Tenant": _tenant()}
    try:
        with httpx.Client(base_url=s.pracai_url.rstrip("/"), timeout=s.pracai_timeout_s, transport=_transport) as client:
            response = client.post(f"/api/tasks/{TASK}/run", json=body, headers=headers)
    except httpx.HTTPError as error:
        raise PracAiUnavailable(f"pracAI could not be reached ({error.__class__.__name__})") from error
    if response.status_code != 200:
        code = ""
        try:
            detail = response.json().get("detail")
            if isinstance(detail, dict) and detail.get("code"):
                code = f", {str(detail['code'])[:60]}"
        except ValueError:
            pass
        # Never echo the request: it carries the service key.
        raise PracAiUnavailable(f"pracAI returned HTTP {response.status_code}{code}")
    try:
        output = response.json()["output"]
    except (KeyError, TypeError, ValueError) as error:
        raise PracAiUnavailable("pracAI returned an unexpected response") from error
    if not isinstance(output, dict):
        raise PracAiUnavailable("pracAI returned an unexpected response")
    return output
