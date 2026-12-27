"""Per-request MCP bearer authentication and context isolation."""

import json
from contextvars import ContextVar
from uuid import UUID

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import TokenError, decode_access_token
from app.models.entities import User

current_mcp_user_id: ContextVar[UUID | None] = ContextVar("current_mcp_user_id", default=None)


def _unauthorized_response() -> tuple[bytes, list[tuple[bytes, bytes]]]:
    body = json.dumps({"error": {"code": "unauthorized", "message": "A valid Bearer access token is required."}}).encode()
    headers = [
        (b"content-type", b"application/json"),
        (b"www-authenticate", b"Bearer"),
        (b"content-length", str(len(body)).encode()),
        (b"cache-control", b"no-store"),
    ]
    return body, headers


class MCPBearerAuth:
    """ASGI middleware that authenticates every MCP HTTP request independently."""

    def __init__(self, app, endpoint_path: str = "/mcp"):
        self.app = app
        self.endpoint_path = endpoint_path.rstrip("/")

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or not (
            path == self.endpoint_path or path.startswith(f"{self.endpoint_path}/")
        ):
            await self.app(scope, receive, send)
            return
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        authorization = headers.get(b"authorization", b"").decode("latin-1")
        scheme, separator, token = authorization.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token.strip():
            await self._reject(send)
            return
        try:
            user_id = decode_access_token(token.strip())
        except TokenError:
            await self._reject(send)
            return
        with SessionLocal() as db:
            user_is_active = db.scalar(
                select(User.id).where(User.id == user_id, User.is_active.is_(True))
            )
        if user_is_active is None:
            await self._reject(send)
            return

        context_token = current_mcp_user_id.set(user_id)
        try:
            if path == self.endpoint_path:
                scope = dict(scope)
                scope["path"] = f"{self.endpoint_path}/"
                scope["raw_path"] = f"{self.endpoint_path}/".encode("ascii")
            await self.app(scope, receive, send)
        finally:
            current_mcp_user_id.reset(context_token)

    @staticmethod
    async def _reject(send) -> None:
        body, headers = _unauthorized_response()
        await send({"type": "http.response.start", "status": 401, "headers": headers})
        await send({"type": "http.response.body", "body": body})
