"""
LLM provider protocol and types (ported from Rust agent/providers.rs).

Message, Role, ToolCall, Usage, LLMResponse match the Rust API surface.
Concrete providers: EchoProvider, OllamaProvider, OpenAICompatibleProvider.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol, runtime_checkable


class Role(str, Enum):
    """Message role (lowercase for API)."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class ToolCall:
    """A single tool invocation from the model."""
    id: str
    name: str
    arguments: str


@dataclass
class Message:
    """One message in the conversation."""
    role: Role
    content: str
    tool_calls: list[ToolCall] | None = None
    tool_call_id: str | None = None
    images: list[dict[str, str]] = field(default_factory=list)

    def to_api_dict(self) -> dict[str, Any]:
        """Serialize for LLM API (role lowercase, omit empty)."""
        out: dict[str, Any] = {
            "role": self.role.value,
            "content": self.content,
        }
        if self.tool_calls:
            out["tool_calls"] = [
                {"id": t.id, "name": t.name, "arguments": t.arguments}
                for t in self.tool_calls
            ]
        if self.tool_call_id:
            out["tool_call_id"] = self.tool_call_id
        if self.images:
            out["images"] = self.images
        return out


@dataclass
class Usage:
    """Token usage from API response."""
    input_tokens: int = 0
    output_tokens: int = 0

    def total(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class LLMResponse:
    """Response from an LLM call. Either text or tool_calls."""
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage | None = None

    @classmethod
    def text(cls, content: str, usage: Usage | None = None) -> LLMResponse:
        return cls(content=content, tool_calls=[], usage=usage)

    @classmethod
    def tool_calls_response(
        cls, calls: list[ToolCall], usage: Usage | None = None
    ) -> LLMResponse:
        return cls(content="", tool_calls=calls, usage=usage)


@runtime_checkable
class LLMProvider(Protocol):
    """
    Protocol for an LLM backend (Rust: async_trait LLMProvider).
    chat() and reset_session() are the minimal surface for the agent pet.
    """

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Send messages and optional tool schemas; return response."""
        ...

    def reset_session(self) -> None:
        """Clear any provider-side session state (e.g. Claude CLI session id)."""
        ...


class EchoProvider:
    """
    Minimal in-process provider for tests and demos (no API key).
    Echoes the last user message with a prefix.
    """

    def __init__(self, prefix: str = "Echo: "):
        self.prefix = prefix

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        last_user = ""
        for m in reversed(messages):
            if m.role == Role.USER:
                last_user = m.content
                break
        return LLMResponse.text(
            self.prefix + last_user if last_user else self.prefix + "(no message)",
            usage=Usage(input_tokens=0, output_tokens=0),
        )

    def reset_session(self) -> None:
        pass


def _messages_to_ollama(messages: list[Message]) -> list[dict[str, Any]]:
    """Convert our Message list to Ollama /api/chat format."""
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.role == Role.TOOL:
            continue
        out.append({"role": m.role.value, "content": m.content or ""})
    return out


def _parse_ollama_response(data: dict[str, Any]) -> LLMResponse:
    """Parse Ollama /api/chat JSON response into LLMResponse."""
    msg = data.get("message") or {}
    content = msg.get("content") or ""
    usage = data.get("eval_count")
    usage_obj = Usage(output_tokens=usage) if usage is not None else None
    tool_calls_raw = msg.get("tool_calls")
    if tool_calls_raw:
        calls = [
            ToolCall(
                id=t.get("id", ""),
                name=t.get("function", {}).get("name", ""),
                arguments=t.get("function", {}).get("arguments", "{}"),
            )
            for t in tool_calls_raw
        ]
        return LLMResponse.tool_calls_response(calls, usage=usage_obj)
    return LLMResponse.text(content, usage=usage_obj)


def _messages_to_openai(messages: list[Message]) -> list[dict[str, Any]]:
    """Convert our Message list to OpenAI chat completions format."""
    out: list[dict[str, Any]] = []
    for m in messages:
        d: dict[str, Any] = {"role": m.role.value, "content": m.content or ""}
        if m.tool_calls:
            d["tool_calls"] = [
                {"id": t.id, "type": "function", "function": {"name": t.name, "arguments": t.arguments}}
                for t in m.tool_calls
            ]
        if m.tool_call_id:
            d["tool_call_id"] = m.tool_call_id
        out.append(d)
    return out


def _tools_to_openai(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure tool items have type + function with name/description/parameters."""
    out: list[dict[str, Any]] = []
    for t in tools:
        if "type" in t and t["type"] == "function":
            out.append(t)
        else:
            out.append({"type": "function", "function": t})
    return out


def _parse_openai_response(data: dict[str, Any]) -> LLMResponse:
    """Parse OpenAI-style chat completion response into LLMResponse."""
    choices = data.get("choices") or []
    if not choices:
        return LLMResponse.text("", usage=None)
    msg = choices[0].get("message") or {}
    content = msg.get("content") or ""
    usage_data = data.get("usage")
    usage_obj = None
    if usage_data:
        usage_obj = Usage(
            input_tokens=int(usage_data.get("input_tokens", usage_data.get("prompt_tokens", 0))),
            output_tokens=int(usage_data.get("output_tokens", usage_data.get("completion_tokens", 0))),
        )
    tool_calls_raw = msg.get("tool_calls")
    if tool_calls_raw:
        calls = [
            ToolCall(
                id=t.get("id", ""),
                name=(t.get("function") or {}).get("name", ""),
                arguments=(t.get("function") or {}).get("arguments", "{}"),
            )
            for t in tool_calls_raw
        ]
        return LLMResponse.tool_calls_response(calls, usage=usage_obj)
    return LLMResponse.text(content, usage=usage_obj)


class OllamaProvider:
    """LLM provider for Ollama (local models)."""

    def __init__(self, endpoint: str, model: str):
        self.endpoint = endpoint.rstrip("/")
        self.model = model

    def reset_session(self) -> None:
        pass

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        import httpx

        body: dict[str, Any] = {
            "model": self.model,
            "messages": _messages_to_ollama(messages),
            "stream": False,
        }
        if tools:
            body["tools"] = _tools_to_openai(tools)
        url = f"{self.endpoint}/api/chat"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
        return _parse_ollama_response(data)


class OpenAICompatibleProvider:
    """LLM provider for OpenAI-compatible APIs (base_url + /v1/chat/completions)."""

    def __init__(self, base_url: str, model: str, api_key: str = ""):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def reset_session(self) -> None:
        pass

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        import httpx

        body: dict[str, Any] = {
            "model": self.model,
            "messages": _messages_to_openai(messages),
        }
        if tools:
            body["tools"] = _tools_to_openai(tools)
        url = f"{self.base_url}/v1/chat/completions"
        headers: dict[str, str] = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, json=body, headers=headers or None)
            resp.raise_for_status()
            data = resp.json()
        return _parse_openai_response(data)


def create_provider(config: Any, model_id: str) -> LLMProvider:
    """
    Create an LLMProvider from config and model id.
    model_id format: "ollama/llama3", "openai/gpt-4o", etc.
    config must have .providers with .ollama and .openai (optional).
    """
    if not hasattr(config, "providers"):
        raise ValueError("config must have providers (use load_config())")
    parts = model_id.split("/", 1)
    provider_name = (parts[0] or "ollama").lower()
    model = parts[1] if len(parts) > 1 else "llama3"
    if provider_name == "ollama":
        ollama = getattr(config.providers, "ollama", None)
        if not ollama:
            raise ValueError("Ollama requested but [providers.ollama] not in config")
        return OllamaProvider(endpoint=ollama.endpoint, model=model or ollama.model)
    if provider_name == "openai":
        openai = getattr(config.providers, "openai", None)
        if not openai:
            raise ValueError("OpenAI requested but [providers.openai] not in config")
        return OpenAICompatibleProvider(
            base_url=openai.base_url,
            model=model or "gpt-4o",
            api_key=openai.api_key or "",
        )
    raise ValueError(f"Unknown provider: {provider_name}. Use ollama/... or openai/...")
