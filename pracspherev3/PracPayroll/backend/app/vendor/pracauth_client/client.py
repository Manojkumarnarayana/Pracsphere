"""PracAuth client: JWKS-cached EdDSA verification, introspection and a pass-through login helper.

Security notes: the algorithm is pinned to EdDSA (HS256/none confusion is rejected), iss/aud/exp/sub are required,
tokens and passwords are never logged, and an unknown `kid` triggers one JWKS refetch (rate limited so garbage
tokens cannot make this service hammer PracAuth).
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import httpx
import jwt
from jwt.algorithms import OKPAlgorithm

AUDIENCE = "pracsphere"


class AuthError(Exception):
    """The token is missing, malformed, expired or otherwise not acceptable."""


class PracAuthUnavailable(Exception):
    """PracAuth could not be reached or answered with a server error. Callers answer 503 and never fall open."""


@dataclass(frozen=True)
class Principal:
    sub: str  # PracAuth user id
    tenant_id: str
    session_id: str
    roles: tuple[str, ...] = ()
    amr: tuple[str, ...] = ()
    scope: str = ""
    claims: dict[str, Any] = field(default_factory=dict, compare=False, repr=False)

    def has_role(self, *roles: str) -> bool:
        return any(r in self.roles for r in roles)

    def app_level(self, app_key: str) -> str | None:
        """Standard governance level for an app (spec 09): admin|manager|member|viewer, or None = no access."""
        from .governance import app_level
        return app_level(self.roles, app_key)


@dataclass(frozen=True)
class LoginOutcome:
    """PracAuth's login answer, unchanged: 200 body.status 'authenticated' | 'mfa_enrollment_required' (tokens present),
    202 'mfa_required' (body.mfa_url), 401 invalid_credentials, 429 rate_limited."""

    status_code: int
    body: dict[str, Any]

    @property
    def status(self) -> str:
        return str(self.body.get("status", ""))

    @property
    def mfa_required(self) -> bool:
        return self.status == "mfa_required"

    @property
    def mfa_url(self) -> str | None:
        return self.body.get("mfa_url") if self.mfa_required else None

    @property
    def authenticated(self) -> bool:
        return self.status_code == 200 and self.status == "authenticated"

    @property
    def tokens(self) -> dict[str, Any] | None:
        return self.body.get("tokens")


class PracAuthClient:
    def __init__(
        self,
        base_url: str,
        *,
        issuer: str | None = None,
        audience: str = AUDIENCE,
        tenant: str | None = None,
        admin_key: str | None = None,
        jwks_ttl: float = 300.0,
        jwks_min_refetch: float = 10.0,
        timeout: float = 5.0,
        leeway: int = 10,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        # PracAuth's PUBLIC_ORIGIN; differs from base_url behind a proxy or the docker network.
        self.issuer = (issuer or base_url).rstrip("/")
        self.audience = audience
        self.tenant = tenant
        self._admin_key = admin_key
        self._ttl, self._min_refetch, self._leeway = jwks_ttl, jwks_min_refetch, leeway
        self._http = httpx.Client(base_url=self.base_url, timeout=timeout, transport=transport)
        self._lock = threading.Lock()
        self._keys: dict[str, Any] = {}
        self._fetched_at = 0.0
        self._last_attempt = 0.0

    @classmethod
    def from_env(cls, **kw: Any) -> "PracAuthClient":
        """Reads PRACAUTH_URL, PRACAUTH_ISSUER, PRACAUTH_TENANT, PRACAUTH_ADMIN_KEY."""
        return cls(
            os.environ["PRACAUTH_URL"],
            issuer=os.getenv("PRACAUTH_ISSUER") or None,
            tenant=os.getenv("PRACAUTH_TENANT") or None,
            admin_key=os.getenv("PRACAUTH_ADMIN_KEY") or None,
            **kw,
        )

    def close(self) -> None:
        self._http.close()

    # ---- JWKS ----
    def _refresh_keys(self, force: bool) -> None:
        now = time.monotonic()
        if not force and self._keys and now - self._fetched_at < self._ttl:
            return
        if self._keys and now - self._last_attempt < self._min_refetch:
            return  # throttle: also protects PracAuth from tokens carrying random kids
        self._last_attempt = now
        try:
            r = self._http.get("/.well-known/jwks.json")
            r.raise_for_status()
            data = r.json()
        except (httpx.HTTPError, ValueError) as e:
            if self._keys:
                return  # keep serving with the keys we already have
            raise PracAuthUnavailable("cannot fetch PracAuth JWKS") from e
        keys: dict[str, Any] = {}
        for jwk in data.get("keys", []):
            if jwk.get("kty") == "OKP" and jwk.get("crv") == "Ed25519" and jwk.get("kid"):
                keys[jwk["kid"]] = OKPAlgorithm.from_jwk(jwk)
        self._keys, self._fetched_at = keys, now

    def _key_for(self, kid: str) -> Any:
        with self._lock:
            self._refresh_keys(force=False)
            key = self._keys.get(kid)
            if key is None:  # rotation: a new kid shows up before our cache expires
                self._refresh_keys(force=True)
                key = self._keys.get(kid)
            return key

    # ---- verification ----
    def verify(self, token: str, *, allow_enrollment_scope: bool = False) -> Principal:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as e:
            raise AuthError("malformed token") from e
        if header.get("alg") != "EdDSA" or not isinstance(header.get("kid"), str):
            raise AuthError("unacceptable token header")
        key = self._key_for(header["kid"])
        if key is None:
            raise AuthError("unknown signing key")
        try:
            c = jwt.decode(
                token, key, algorithms=["EdDSA"], audience=self.audience, issuer=self.issuer, leeway=self._leeway,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError as e:
            raise AuthError("invalid token") from e
        scope = c.get("scp", "") or ""
        if scope and not allow_enrollment_scope:
            raise AuthError("restricted token")  # mfa_enroll tokens only work against PracAuth itself
        return Principal(
            sub=c["sub"], tenant_id=c.get("tid", ""), session_id=c.get("sid", ""), roles=tuple(c.get("roles") or ()),
            amr=tuple(c.get("amr") or ()), scope=scope, claims=c,
        )

    def introspect(self, token: str) -> dict[str, Any]:
        """Strict check including live session state (needs admin_key). {'active': False} when revoked."""
        if not self._admin_key:
            raise PracAuthUnavailable("admin_key is required for introspection")
        r = self._call("POST", "/v1/admin/introspect", json={"token": token}, headers={"X-PracAuth-Admin-Key": self._admin_key})
        if r.status_code != 200:
            raise PracAuthUnavailable(f"introspection failed ({r.status_code})")
        return r.json()

    # ---- pass-through endpoints ----
    def _call(self, method: str, path: str, **kw: Any) -> httpx.Response:
        try:
            r = self._http.request(method, path, **kw)
        except httpx.HTTPError as e:
            raise PracAuthUnavailable("PracAuth unreachable") from e
        if r.status_code >= 500 and r.status_code != 503:
            raise PracAuthUnavailable(f"PracAuth error {r.status_code}")
        return r

    @staticmethod
    def _body(r: httpx.Response) -> dict[str, Any]:
        try:
            b = r.json()
        except ValueError:
            return {}
        return b if isinstance(b, dict) else {}

    def login(self, email: str, password: str, *, tenant: str | None = None, return_to: str | None = None,
              client_ip: str | None = None) -> LoginOutcome:
        """POST /v1/auth/login; the answer is returned unchanged (including 401, 429 and 202 mfa_required)."""
        t = tenant or self.tenant
        if not t:
            raise ValueError("tenant is required")
        payload: dict[str, Any] = {"tenant": t, "email": email, "password": password}
        if return_to:
            payload["return_to"] = return_to
        headers = {"X-Forwarded-For": client_ip} if client_ip else None
        r = self._call("POST", "/v1/auth/login", json=payload, headers=headers)
        return LoginOutcome(r.status_code, self._body(r))

    def exchange_ticket(self, ticket: str) -> LoginOutcome:
        """After MFA PracAuth redirects the browser to return_to#ticket=...; trade the single-use ticket for tokens."""
        r = self._call("POST", "/v1/auth/exchange", json={"ticket": ticket})
        if r.status_code == 200:
            return LoginOutcome(200, {"status": "authenticated", "tokens": self._body(r)})
        return LoginOutcome(r.status_code, self._body(r))

    def refresh(self, refresh_token: str) -> tuple[int, dict[str, Any]]:
        r = self._call("POST", "/v1/auth/refresh", json={"refresh_token": refresh_token})
        return r.status_code, self._body(r)

    def logout(self, access_token: str, *, all_sessions: bool = False) -> int:
        r = self._call("POST", "/v1/auth/logout", json={"all": all_sessions}, headers={"Authorization": f"Bearer {access_token}"})
        return r.status_code

    # ---- self-service sessions ----
    def list_sessions(self, access_token: str) -> tuple[int, dict[str, Any]]:
        r = self._call("GET", "/v1/me/sessions", headers={"Authorization": f"Bearer {access_token}"})
        return r.status_code, self._body(r)

    def revoke_session(self, access_token: str, session_id: str) -> int:
        return self._call("DELETE", f"/v1/me/sessions/{session_id}", headers={"Authorization": f"Bearer {access_token}"}).status_code

    def me(self, access_token: str) -> tuple[int, dict[str, Any]]:
        r = self._call("GET", "/v1/me", headers={"Authorization": f"Bearer {access_token}"})
        return r.status_code, self._body(r)

    # ---- password flows (user-facing, no admin key) ----
    def change_password(self, access_token: str, current_password: str, new_password: str) -> tuple[int, dict[str, Any]]:
        """POST /v1/me/password with the caller's access token: 204 (returned as 204, empty body), 400/401/422 on a wrong current or weak new password."""
        r = self._call("POST", "/v1/me/password", json={"current_password": current_password, "new_password": new_password},
                       headers={"Authorization": f"Bearer {access_token}"})
        return r.status_code, self._body(r)

    def forgot_password(self, email: str, *, tenant: str | None = None) -> int:
        """POST /v1/auth/password/forgot: PracAuth answers 202 whether or not the account exists."""
        t = tenant or self.tenant
        if not t:
            raise ValueError("tenant is required")
        return self._call("POST", "/v1/auth/password/forgot", json={"tenant": t, "email": email}).status_code

    def reset_password(self, token: str, new_password: str) -> tuple[int, dict[str, Any]]:
        """POST /v1/auth/password/reset with the single-use token from the e-mail (also an invitation token)."""
        r = self._call("POST", "/v1/auth/password/reset", json={"token": token, "new_password": new_password})
        return r.status_code, self._body(r)

    # ---- admin API (needs admin_key) ----
    def create_user(self, tenant_id: str, email: str, *, display_name: str = "", roles: list[str] | None = None, invite: bool = True,
                    password: str | None = None) -> tuple[int, dict[str, Any]]:
        """POST /v1/admin/tenants/{id}/users. 201 created with body {"user": {"id", "email", "roles", ...}}; 409 when the e-mail already exists (callers that want idempotence treat 409 as success).
        With invite=True and no password PracAuth e-mails a single-use link to choose a password."""
        if not self._admin_key:
            raise PracAuthUnavailable("admin_key is required to create users")
        payload: dict[str, Any] = {"email": email, "display_name": display_name, "roles": roles or [], "invite": invite and not password}
        if password:
            payload["password"] = password
        r = self._call("POST", f"/v1/admin/tenants/{tenant_id}/users", json=payload, headers={"X-PracAuth-Admin-Key": self._admin_key})
        return r.status_code, self._body(r)


    def _admin(self, method: str, path: str, **kw: Any) -> httpx.Response:
        if not self._admin_key:
            raise PracAuthUnavailable("admin_key is required for the admin API")
        return self._call(method, path, headers={"X-PracAuth-Admin-Key": self._admin_key}, **kw)

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        """PracAuth's view of one person (id, status, roles, ...) by id; None when there is no such user (needs admin_key)."""
        r = self._admin("GET", f"/v1/admin/users/{user_id}")
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise PracAuthUnavailable(f"user lookup failed: HTTP {r.status_code}")
        return self._body(r)

    # ---- governance (spec 09) ----
    def find_user(self, tenant_id: str, email: str) -> dict[str, Any] | None:
        """Look a person up by e-mail; None when PracAuth has no such user in the tenant."""
        r = self._admin("GET", f"/v1/admin/tenants/{tenant_id}/users", params={"email": email})
        if r.status_code != 200:
            raise PracAuthUnavailable(f"user lookup failed: HTTP {r.status_code}")
        users = self._body(r).get("users") or []
        return users[0] if users else None

    def grant_roles(self, user_id: str, roles: list[str]) -> tuple[int, dict[str, Any]]:
        r = self._admin("POST", f"/v1/admin/users/{user_id}/roles/grant", json={"roles": roles})
        return r.status_code, self._body(r)

    def revoke_roles(self, user_id: str, roles: list[str]) -> tuple[int, dict[str, Any]]:
        r = self._admin("POST", f"/v1/admin/users/{user_id}/roles/revoke", json={"roles": roles})
        return r.status_code, self._body(r)

    def set_app_level(self, user_id: str, app_key: str, level: str | None, current_roles: list[str]) -> tuple[int, dict[str, Any]]:
        """Replace the person's grant for one app (None removes access) without touching other apps' grants."""
        from .governance import grant
        stale = [r for r in current_roles if r.startswith(f"app:{app_key}:")]
        if level is not None:
            want = grant(app_key, level)
            stale = [r for r in stale if r != want]
            code, body = self.grant_roles(user_id, [want])
            if code != 200:
                return code, body
        if stale:
            return self.revoke_roles(user_id, stale)
        return 200, {}

    def set_status(self, user_id: str, status: str) -> int:
        """ACTIVE or DISABLED; disabling revokes every session in every app (leaver)."""
        return self._admin("PATCH", f"/v1/admin/users/{user_id}/status", json={"status": status}).status_code
