import base64
import hashlib
import hmac
import os
import secrets
from datetime import timedelta

import jwt

from .config import get_settings
from .models import utcnow

_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, s, h = stored.split("$")
        if scheme != "scrypt":
            return False
        salt, expected = base64.b64decode(s), base64.b64decode(h)
        got = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
        return hmac.compare_digest(got, expected)
    except Exception:
        return False


DUMMY_HASH = hash_password("dummy-password-for-timing")


def create_access_token(user_id: int, role: str) -> str:
    s = get_settings()
    exp = utcnow() + timedelta(minutes=s.token_expire_minutes)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": exp}, s.secret_key, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])


def new_share_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def digests_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
