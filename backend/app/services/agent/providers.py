
"""Provider-neutral model interfaces and OpenAI/Groq/Gemini adapters."""

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Protocol
from uuid import uuid4

import httpx
from google import genai
from google.genai import types
from google.genai.errors import APIError as GeminiAPIError
from openai import APIError as OpenAIAPIError
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProviderTool:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ProviderToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    arguments_valid: bool = True
    thought_signature: bytes | None = None


@dataclass(frozen=True)
class ProviderResponse:
    text: str | None
    tool_calls: tuple[ProviderToolCall, ...] = ()


class ProviderError(RuntimeError):
    """The model provider could not produce a usable response."""


class GeminiRequestPacer:
    """Serialize Gemini calls and enforce a minimum request interval."""

    def __init__(
        self,
        *,
        interval_seconds: float = 6.0,
        clock=time.monotonic,
        sleep=asyncio.sleep,
    ) -> None:
        self._interval_seconds = interval_seconds
        self._clock = clock
        self._sleep = sleep
        self._next_allowed = 0.0
        self._lock = asyncio.Lock()

    async def wait(self, *, delay: float = 0.0) -> None:
        async with self._lock:
            now = self._clock()
            wait_seconds = max(self._next_allowed - now, delay)

            if wait_seconds > 0:
                await self._sleep(wait_seconds)
                now = self._clock()

            self._next_allowed = (
                max(now, self._next_allowed) + self._interval_seconds
            )


_gemini_request_pacer = GeminiRequestPacer()


class ModelProvider(Protocol):
    async def generate(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[ProviderTool],
        tool_choice: str,
    ) -> ProviderResponse:
        ...


class OpenAIProvider:
    """Provider adapter for OpenAI-compatible Chat Completions APIs."""

    def __init__(
        self,
        api_key: str,
        model: str,
        client: Any | None = None,
    ) -> None:
        self._model = model
        self._client = client or AsyncOpenAI(api_key=api_key)

    async def generate(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[ProviderTool],
        tool_choice: str,
    ) -> ProviderResponse:
        openai_tools = [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in tools
        ]

        try:
            completion = await self._client.chat.completions.create(
                model=self._model,
                messages=_openai_messages(messages),
                tools=openai_tools or None,
                tool_choice=tool_choice if openai_tools else "none",
            )

        except OpenAIAPIError as exc:
            logger.exception(
                "OpenAI-compatible provider request failed: %s",
                type(exc).__name__,
            )
            raise ProviderError(
                "OpenAI-compatible provider request failed."
            ) from exc

        if not completion.choices:
            raise ProviderError(
                "OpenAI-compatible provider returned no choices."
            )

        message = completion.choices[0].message
        calls: list[ProviderToolCall] = []

        for call in message.tool_calls or []:
            raw_arguments = call.function.arguments or "{}"

            try:
                arguments = json.loads(raw_arguments)
                arguments_valid = isinstance(arguments, dict)
            except (TypeError, ValueError):
                arguments = {}
                arguments_valid = False

            if not arguments_valid:
                arguments = {}

            calls.append(
                ProviderToolCall(
                    id=call.id,
                    name=call.function.name,
                    arguments=arguments,
                    arguments_valid=arguments_valid,
                )
            )

        return ProviderResponse(
            text=message.content,
            tool_calls=tuple(calls),
        )


class GroqProvider(OpenAIProvider):
    """Groq adapter using its OpenAI-compatible API."""

    def __init__(
        self,
        api_key: str,
        model: str,
        client: Any | None = None,
    ) -> None:
        groq_client = client or AsyncOpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
            timeout=60.0,
            max_retries=1,
        )

        super().__init__(
            api_key=api_key,
            model=model,
            client=groq_client,
        )


class OllamaProvider(OpenAIProvider):
    """Ollama adapter using its local OpenAI-compatible chat endpoint."""

    def __init__(
        self,
        model: str,
        base_url: str = "http://localhost:11434/v1",
        client: Any | None = None,
    ) -> None:
        ollama_client = client or AsyncOpenAI(
            api_key="ollama-local",
            base_url=f"{base_url.rstrip('/')}/",
            timeout=120.0,
            max_retries=0,
        )

        super().__init__(
            api_key="ollama-local",
            model=model,
            client=ollama_client,
        )


class GeminiProvider:
    """Provider adapter for Google Gemini."""

    def __init__(
        self,
        api_key: str,
        model: str,
        client: Any | None = None,
        pacer: GeminiRequestPacer | None = None,
    ) -> None:
        self._model = model
        self._client = client or genai.Client(api_key=api_key).aio
        self._pacer = pacer or _gemini_request_pacer

    async def generate(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[ProviderTool],
        tool_choice: str,
    ) -> ProviderResponse:
        contents, system_instruction = _gemini_contents(messages)

        config = _gemini_config(
            tools=tools,
            tool_choice=tool_choice,
            system_instruction=system_instruction,
        )

        response = await self._generate_with_retry(
            contents=contents,
            config=config,
        )

        text_parts: list[str] = []
        calls: list[ProviderToolCall] = []
        candidates = response.candidates or []

        if candidates:
            for part in candidates[0].content.parts or []:
                if part.text:
                    text_parts.append(part.text)

                if part.function_call is not None:
                    call = part.function_call

                    if not call.name:
                        raise ProviderError(
                            "Gemini returned a function call without a name."
                        )

                    calls.append(
                        ProviderToolCall(
                            id=call.id or f"gemini_{uuid4().hex}",
                            name=call.name,
                            arguments=dict(call.args or {}),
                            thought_signature=part.thought_signature,
                        )
                    )

        return ProviderResponse(
            text="".join(text_parts) or None,
            tool_calls=tuple(calls),
        )

    async def _generate_with_retry(
        self,
        *,
        contents: list[types.Content],
        config: types.GenerateContentConfig,
    ) -> types.GenerateContentResponse:
        retry_delay = 0.0

        for attempt in range(5):
            await self._pacer.wait(delay=retry_delay)

            try:
                return await self._client.models.generate_content(
                    model=self._model,
                    contents=contents,
                    config=config,
                )

            except GeminiAPIError as exc:
                if exc.code != 429 or attempt == 4:
                    raise ProviderError(
                        "Gemini request failed."
                    ) from exc

                retry_delay = _retry_after_seconds(exc)

                if retry_delay is None:
                    retry_delay = float(2**attempt)

            except (
                httpx.TimeoutException,
                httpx.ConnectError,
            ) as exc:
                raise ProviderError(
                    "Gemini request timed out or could not connect."
                ) from exc

        raise ProviderError("Gemini request failed after retries.")


def _retry_after_seconds(
    exc: GeminiAPIError,
) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    value = headers.get("retry-after") if headers is not None else None

    if value:
        try:
            return max(float(value), 0.0)

        except (TypeError, ValueError):
            try:
                retry_at = parsedate_to_datetime(value)

            except (TypeError, ValueError):
                return None

            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=UTC)

            return max(
                (retry_at - datetime.now(UTC)).total_seconds(),
                0.0,
            )

    return None


def _openai_messages(
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []

    for message in messages:
        role = message.get("role")

        if role == "assistant" and message.get("tool_calls"):
            output.append(
                {
                    "role": "assistant",
                    "content": message.get("content"),
                    "tool_calls": [
                        {
                            "id": call["id"],
                            "type": "function",
                            "function": {
                                "name": call["name"],
                                "arguments": json.dumps(
                                    call["arguments"],
                                    ensure_ascii=False,
                                    default=str,
                                ),
                            },
                        }
                        for call in message["tool_calls"]
                    ],
                }
            )

        elif role == "tool":
            output.append(
                {
                    "role": "tool",
                    "tool_call_id": message["tool_call_id"],
                    "content": message["content"],
                }
            )

        else:
            output.append(
                {
                    "role": role,
                    "content": message.get("content"),
                }
            )

    return output


def _gemini_contents(
    messages: list[dict[str, Any]],
) -> tuple[list[types.Content], str | None]:
    contents: list[types.Content] = []
    system_instruction = None

    for message in messages:
        role = message.get("role")
        content = message.get("content")

        if role == "system":
            system_instruction = content

        elif role == "user":
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=str(content or "")
                        )
                    ],
                )
            )

        elif role == "assistant":
            parts = []

            if content:
                parts.append(
                    types.Part.from_text(text=str(content))
                )

            for call in message.get("tool_calls", []):
                parts.append(
                    types.Part(
                        function_call=types.FunctionCall(
                            id=call["id"],
                            name=call["name"],
                            args=call["arguments"],
                        ),
                        thought_signature=call.get(
                            "thought_signature"
                        ),
                    )
                )

            contents.append(
                types.Content(role="model", parts=parts)
            )

        elif role == "tool":
            try:
                response = json.loads(content)

            except (TypeError, ValueError):
                response = {"message": str(content)}

            if not isinstance(response, dict):
                response = {"result": response}

            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_function_response(
                            name=message["tool_name"],
                            response=response,
                            id=message["tool_call_id"],
                        )
                    ],
                )
            )

    return contents, system_instruction


def _gemini_config(
    *,
    tools: list[ProviderTool],
    tool_choice: str,
    system_instruction: str | None,
) -> types.GenerateContentConfig:
    config: dict[str, Any] = {}

    if system_instruction:
        config["system_instruction"] = system_instruction

    if tools and tool_choice != "none":
        config["tools"] = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=tool.name,
                        description=tool.description,
                        parameters_json_schema=tool.parameters,
                    )
                    for tool in tools
                ]
            )
        ]

        config["automatic_function_calling"] = (
            types.AutomaticFunctionCallingConfig(
                disable=True
            )
        )

        config["tool_config"] = types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode=types.FunctionCallingConfigMode.AUTO
            )
        )

    return types.GenerateContentConfig(**config)
