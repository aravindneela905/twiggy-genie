
"""Twiggy Genie FastAPI application."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.cart import router as cart_router
from app.api.routes.chat import router as chat_router
from app.api.routes.evaluation import router as evaluation_router
from app.api.routes.orders import router as orders_router
from app.api.routes.restaurants import router as restaurants_router
from app.core.config import get_settings
from app.mcp.auth import MCPBearerAuth
from app.mcp.server import mcp

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Twiggy Genie Commerce API",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "phase": "commerce-api"}


app.include_router(restaurants_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(evaluation_router, prefix="/api")
app.include_router(cart_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(orders_router, prefix="/api")
app.mount("/mcp", mcp.streamable_http_app())
app.add_middleware(MCPBearerAuth, endpoint_path="/mcp")
