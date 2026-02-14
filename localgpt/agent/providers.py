"""
LLM provider protocol and types (ported from Rust agent/providers.rs).

Message, Role, ToolCall, Usage, LLMResponse match the Rust API surface.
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
