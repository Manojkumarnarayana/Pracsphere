"""In-process fake of PracHub's party API and events ingest (PLATFORM-CONTRACTS.md contracts 1 and 2)."""
from __future__ import annotations

import json
import uuid
from typing import Any

import httpx


class FakeHub:
    def __init__(self) -> None:
        self.parties: dict[str, dict[str, Any]] = {}
        self.relationships: list[dict[str, Any]] = []
        self.events: list[dict[str, Any]] = []
        self.down = False
        self.ingest_status = 202
        self.catalogue: list[dict[str, Any]] = []
        self.catalogue_tokens: list[str] = []

    def add_party(self, display_name: str, entity_type: str = "individual", **attrs: Any) -> str:
        pid = str(uuid.uuid4())
        idents = [{"type": t.upper(), "value": attrs.pop(t)} for t in ("pan", "cin", "gstin", "llpin", "din") if attrs.get(t)]
        primary = next((i for i in idents if i["type"] in ("CIN", "LLPIN")), idents[0] if idents else None)
        addresses = []
        for kind in ("residential", "registered_office"):
            if attrs.get(kind):
                addresses.append({"kind": kind, "line1": attrs.pop(kind), "city": "Hyderabad", "state_code": "36",
                                  "pincode": "500081", "country": "IN", "is_primary": True})
        self.parties[pid] = {"id": pid, "display_name": display_name, "legal_name": attrs.pop("legal_name", display_name),
                             "entity_type": entity_type, "status": "active", "merged_into_id": None,
                             "primary_identifier": primary, "identifiers": idents, "addresses": addresses,
                             "contacts": [], "version": 1, **attrs}
        return pid

    def relate(self, from_id: str, rel_type: str, to_id: str) -> None:
        self.relationships.append({"id": str(uuid.uuid4()), "from_party_id": from_id, "rel_type": rel_type,
                                   "to_party_id": to_id})

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, req: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("hub down")
        p = req.url.path
        if p == "/api/catalogue":
            auth = req.headers.get("authorization") or ""
            if not auth.startswith("Bearer "):
                return httpx.Response(401, json={"detail": "not signed in"})
            self.catalogue_tokens.append(auth[7:])
            return httpx.Response(200, json={"tiles": self.catalogue, "available": []})
        if p == "/api/events/ingest" and req.method == "POST":
            if req.headers.get("x-prac-service-key") != "hub-key-for-tests":
                return httpx.Response(401, json={"detail": "bad key"})
            if not req.headers.get("x-prac-tenant"):  # as PracHub does for a key not bound to one firm
                return httpx.Response(400, json={"code": "tenant_required"})
            if self.ingest_status in (200, 202):
                self.events.extend(json.loads(req.content)["events"])
            return httpx.Response(self.ingest_status, json={"accepted": len(self.events)})
        if p == "/api/parties/search":
            q = (req.url.params.get("q") or "").lower()
            et = req.url.params.get("entity_type")
            items = [x for x in self.parties.values() if q in x["display_name"].lower() and (not et or x["entity_type"] == et)]
            return httpx.Response(200, json={"items": items})
        if p == "/api/parties" and req.method == "POST":
            body = json.loads(req.content)
            pid = self.add_party(body.get("display_name") or body.get("name") or "", body.get("entity_type", "individual"),
                                 **{k: v for k, v in body.items() if k not in ("display_name", "name", "entity_type")})
            return httpx.Response(201, json=self.parties[pid])
        if p.startswith("/api/parties/") and p.endswith("/relationships"):
            pid = p.split("/")[3]
            rt = req.url.params.get("rel_type")
            items = []
            for r in self.relationships:
                if (r["from_party_id"] == pid or r["to_party_id"] == pid) and (not rt or r["rel_type"] == rt):
                    other = r["from_party_id"] if r["to_party_id"] == pid else r["to_party_id"]
                    items.append({**r, "other_party": self.parties.get(other)})
            return httpx.Response(200, json={"items": items})
        if p.startswith("/api/parties/"):
            pid = p.split("/")[3]
            if pid in self.parties:
                return httpx.Response(200, json=self.parties[pid])
            return httpx.Response(404, json={"detail": "not found"})
        return httpx.Response(404, json={"detail": "not found"})
