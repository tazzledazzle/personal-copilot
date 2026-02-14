"""
Agent core: config, session, and chat loop (ported from Rust agent/mod.rs).

Agent holds AgentConfig, an LLMProvider, a Session, and cumulative usage.
chat() adds user message, calls provider, adds assistant message, returns text.
Tool handling and memory context are omitted in this "agent pet" for a single clean commit.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from localgpt.agent.providers import (
    LLMProvider,
    LLMResponse,
    Message,
    Role,
    Usage,
)
from localgpt.agent.session import Session


@dataclass
class AgentConfig:
    """Per-agent model and context settings (Rust: AgentConfig)."""
    model: str
    context_window: int = 128_000
    reserve_tokens: int = 8_000


class Agent:
    """
    Single-session agent: chat with an LLM using a Session and optional system context.
    Ported from Rust Agent; no memory manager, tools, or security in this pet.
    """

    def __init__(
        self,
        config: AgentConfig,
        provider: LLMProvider,
        *,
        system_context: str | None = None,
    ):
        self._config = config
        self._provider = provider
        self._session = Session.new()
        self._cumulative_usage = Usage()

        if system_context:
            self._session.set_system_context(system_context)

    @property
    def model(self) -> str:
        return self._config.model

    @property
    def context_window(self) -> int:
        return self._config.context_window

    @property
    def reserve_tokens(self) -> int:
        return self._config.reserve_tokens

    def usage(self) -> Usage:
        return self._cumulative_usage

    def context_usage(self) -> tuple[int, int, int]:
        """Return (used, usable, available) token counts."""
        used = self._session.token_count()
        available = self._config.context_window
        reserve = self._config.reserve_tokens
        usable = max(0, available - reserve)
        return (used, usable, available)

    def _add_usage(self, usage: Usage | None) -> None:
        if usage:
            self._cumulative_usage.input_tokens += usage.input_tokens
            self._cumulative_usage.output_tokens += usage.output_tokens

    def _handle_response(self, response: LLMResponse) -> str:
        self._add_usage(response.usage)
        if response.tool_calls:
            # Agent pet: no tool execution; treat as error text
            return f"[Tool calls not implemented in agent pet: {[t.name for t in response.tool_calls]}]"
        return response.content

    async def chat(self, message: str) -> str:
        """
        Append user message, call LLM, append assistant message, return assistant text.
        Matches Rust Agent::chat() flow without tools or compaction.
        """
        self._session.add_message(
            Message(role=Role.USER, content=message)
        )
        messages = self._session.messages_for_llm()
        response = await self._provider.chat(messages, tools=None)
        text = self._handle_response(response)
        self._session.add_message(
            Message(role=Role.ASSISTANT, content=text),
            usage=response.usage,
        )
        return text

    def new_session(self, system_context: str | None = None) -> None:
        """Start a fresh session (Rust: new_session)."""
        self._provider.reset_session()
        self._session = Session.new()
        self._cumulative_usage = Usage()
        if system_context:
            self._session.set_system_context(system_context)

    def export_markdown(self) -> str:
        """Export session as markdown (Rust: export_markdown)."""
        lines = [
            "# LocalGPT Session Export",
            f"Model: {self._config.model}",
            f"Session ID: {self._session.id}",
            "",
            "---",
            "",
        ]
        for sm in self._session.messages:
            role_label = sm.message.role.value.capitalize()
            lines.append(f"**{role_label}**")
            lines.append("")
            lines.append(sm.message.content)
            lines.append("")
            lines.append("---")
            lines.append("")
        return "\n".join(lines)
