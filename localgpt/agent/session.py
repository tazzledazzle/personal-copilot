"""
Session state and persistence (ported from Rust agent/session.rs).

Pi-compatible JSONL format: header line + message lines.
This module keeps in-memory session and message types; persistence can be added later.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

from localgpt.agent.providers import Message, Role, Usage


@dataclass
class SessionMessage:
    """One message with metadata for persistence (Pi-compatible)."""
    message: Message
    provider: str | None = None
    model: str | None = None
    usage: Usage | None = None
    stop_reason: str | None = None
    timestamp: int = field(default_factory=lambda: int(time.time() * 1000))

    @classmethod
    def from_message(
        cls,
        message: Message,
        *,
        provider: str | None = None,
        model: str | None = None,
        usage: Usage | None = None,
        stop_reason: str | None = None,
    ) -> SessionMessage:
        return cls(
            message=message,
            provider=provider,
            model=model,
            usage=usage,
            stop_reason=stop_reason,
        )


def _estimate_tokens(text: str) -> int:
    """Rough token estimate (Rust uses tiktoken; 4 chars ≈ 1 token for now)."""
    return max(1, len(text) // 4)


@dataclass
class Session:
    """
    In-memory session: id, messages, and token count.
    Matches Rust Session behavior for the agent pet (no file I/O yet).
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    messages: list[SessionMessage] = field(default_factory=list)
    system_context: str | None = None
    _token_count: int = 0

    def add_message(self, message: Message, usage: Usage | None = None) -> None:
        """Append a message and update token count."""
        self.messages.append(
            SessionMessage.from_message(message, usage=usage)
        )
        self._token_count += _estimate_tokens(message.content)
        if usage:
            self._token_count += usage.total()

    def token_count(self) -> int:
        return self._token_count

    def messages_for_llm(self) -> list[Message]:
        """Messages in API order (system first if set, then conversation)."""
        out: list[Message] = []
        if self.system_context:
            out.append(Message(role=Role.SYSTEM, content=self.system_context))
        for sm in self.messages:
            out.append(sm.message)
        return out

    def set_system_context(self, content: str) -> None:
        self.system_context = content

    @classmethod
    def new(cls) -> Session:
        """Create a fresh session (Rust: Session::new())."""
        return cls()
