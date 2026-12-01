"""E-signature adapter (gap1 P2-07, decision D-34).

PracDraftDesk ships **no** e-sign provider: which one (Aadhaar eSign through an ASP, or DSC signing) is open question
Q-07/Q-15 for Sai. A provider is a class with `name` and `send(...)`, registered under a name and switched on with
`ESIGN_PROVIDER=<name>`. With no provider configured, `send` refuses with `esign_not_configured` and staff record
signatures by hand and upload the signed copy (no fake signing, ever).

Providers report outcomes to `POST /api/service/esign/events` (service key scope `esign`) with the `provider_ref`
returned by `send`; the event marks the signatory `signed` or `declined`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..config import get_settings


@dataclass(frozen=True)
class SignRequest:
    draft_id: str
    draft_no: str
    title: str
    signatory_id: str
    signer_name: str
    capacity: str
    order: int
    pdf: bytes


class EsignProvider(Protocol):
    name: str
    method: str  # "esign" (Aadhaar eSign) or "dsc"

    def send(self, req: SignRequest) -> str:
        """Start a signing request; returns the provider's reference for this signer."""


class EsignError(Exception):
    pass


_registry: dict[str, EsignProvider] = {}


def register(provider: EsignProvider) -> None:
    _registry[provider.name] = provider


def unregister(name: str) -> None:
    _registry.pop(name, None)


def provider() -> EsignProvider | None:
    """The configured provider, or None (manual recording only)."""
    name = (get_settings().esign_provider or "").strip()
    return _registry.get(name) if name else None


def status() -> dict:
    p = provider()
    return {"configured": p is not None, "provider": p.name if p else "", "method": p.method if p else "manual",
            "message": "" if p else "No e-sign provider is set up. Record signatures by hand and upload the signed copy."}
