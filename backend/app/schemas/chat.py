"""Chat API request and response types."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None


class ToolExecutionEvent(BaseModel):
    tool_name: str
    input_summary: dict[str, Any]
    status: Literal["succeeded", "failed", "blocked"]
    result_summary: str | None = None
    error_code: str | None = None
    error: str | None = None


class ChatResponse(BaseModel):
    conversation_id: UUID
    response: str
    tool_events: list[ToolExecutionEvent]
