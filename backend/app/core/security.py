"""Password hashing and compact HS256 access-token helpers."""

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from datetime import timedelta
from typing import Any

from app.core.config import get_settings

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_LENGTH = 64
_TOKEN_ISSUER = "twiggy-genie"


class TokenError(ValueError):
    """Raised when an access token is malformed, invalid, or expired."""


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_LENGTH,
    )
    encode = lambda value: base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${encode(salt)}${encode(derived)}"


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, n, r, p, salt_text, digest_text = encoded_hash.split("$")
        if algorithm != "scrypt" or (int(n), int(r), int(p)) != (_SCRYPT_N, _SCRYPT_R, _SCRYPT_P):
            return False
        decode = lambda value: base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        salt, expected = decode(salt_text), decode(digest_text)
        actual = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=len(expected)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _encode_segment(value: dict[str, Any]) -> str:
    raw = json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_segment(value: str) -> dict[str, Any]:
    try:
        raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        decoded = json.loads(raw)
    except (ValueError, UnicodeError, json.JSONDecodeError) as exc:
        raise TokenError("Malformed token") from exc
    if not isinstance(decoded, dict):
        raise TokenError("Malformed token")
    return decoded


def create_access_token(subject: uuid.UUID | str, *, expires_delta: timedelta | None = None) -> str:
    settings = get_settings()
    if settings.jwt_algorithm != "HS256":
        raise RuntimeError("Only HS256 JWT signing is supported by this service.")
    now = int(time.time())
    lifetime = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    header = _encode_segment({"alg": "HS256", "typ": "JWT"})
    payload = _encode_segment(
        {"iss": _TOKEN_ISSUER, "sub": str(subject), "iat": now, "exp": now + int(lifetime.total_seconds())}
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    secret = settings.jwt_secret_key.get_secret_value().encode("utf-8")
    signature = base64.urlsafe_b64encode(hmac.new(secret, signing_input, hashlib.sha256).digest()).decode("ascii").rstrip("=")
    return f"{header}.{payload}.{signature}"


def decode_access_token(token: str) -> uuid.UUID:
    settings = get_settings()
    if settings.jwt_algorithm != "HS256":
        raise TokenError("Unsupported token algorithm")
    try:
        header_part, payload_part, signature_part = token.split(".")
        header = _decode_segment(header_part)
        claims = _decode_segment(payload_part)
        if header.get("alg") != "HS256" or header.get("typ") != "JWT":
            raise TokenError("Unsupported token header")
        signing_input = f"{header_part}.{payload_part}".encode("ascii")
        secret = settings.jwt_secret_key.get_secret_value().encode("utf-8")
        expected = hmac.new(secret, signing_input, hashlib.sha256).digest()
        supplied = base64.urlsafe_b64decode(signature_part + "=" * (-len(signature_part) % 4))
        if not hmac.compare_digest(expected, supplied):
            raise TokenError("Invalid token signature")
        now = int(time.time())
        if claims.get("iss") != _TOKEN_ISSUER:
            raise TokenError("Invalid token issuer")
        if type(claims.get("exp")) is not int or claims["exp"] <= now:
            raise TokenError("Expired or invalid token expiry")
        if type(claims.get("iat")) is not int or claims["iat"] > now:
            raise TokenError("Invalid token issue time")
        subject = claims.get("sub")
        if not isinstance(subject, str):
            raise TokenError("Invalid token subject")
        return uuid.UUID(subject)
    except (ValueError, TypeError, UnicodeError) as exc:
        if isinstance(exc, TokenError):
            raise
        raise TokenError("Malformed token") from exc
