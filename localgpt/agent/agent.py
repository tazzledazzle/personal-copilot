"""
Agent core: config, session, and chat loop (ported from Rust agent/mod.rs).

Agent holds AgentConfig, an LLMProvider, a Session, optional tools, and cumulative usage.
chat() adds user message, calls provider; on tool_calls executes tools and re-calls until text.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from localgpt.agent.providers import (
    LLMProvider,
    Message,
    Role,
    ToolCall,
    Usage,
)
from localgpt.agent.session import Session

if TYPE_CHECKING:
    from localgpt.agent.tools import Tool


@dataclass
class AgentConfig:
    """Per-agent model and context settings (Rust: AgentConfig)."""
    model: str
    context_window: int = 128_000
    reserve_tokens: int = 8_000


MAX_TOOL_ROUNDS = 10


class Agent:
    """
    Single-session agent: chat with an LLM using a Session, optional system context, and tools.
    When the provider returns tool_calls, executes tools and re-calls until text or max rounds.
    """

    def __init__(
        self,
        config: AgentConfig,
        provider: LLMProvider,
        *,
        system_context: str | None = None,
        tools: list[Tool] | None = None,
    ):
        self._config = config
        self._provider = provider
        self._session = Session.new()
        self._cumulative_usage = Usage()
        self._tools = list(tools) if tools else []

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

    def _tool_schemas(self) -> list[dict[str, Any]]:
        """OpenAI-style tool list for provider.chat(messages, tools=...)."""
        out: list[dict[str, Any]] = []
        for t in self._tools:
            s = t.schema()
            out.append({
                "type": "function",
                "function": {
                    "name": s["name"],
                    "description": s.get("description", ""),
                    "parameters": s.get("parameters", {"type": "object"}),
                },
            })
        return out

    async def _execute_tool(self, call: ToolCall) -> str:
        """Execute one tool call and return output string."""
        for t in self._tools:
            if t.name() == call.name:
                try:
                    return await t.execute(call.arguments)
                except Exception as e:
                    return f"Error: {e}"
        return f"Error: unknown tool {call.name}"

    async def chat(self, message: str) -> str:
        """
        Append user message, call LLM. On tool_calls: execute tools, append messages, re-call.
        Return assistant text when done or after max tool rounds.
        """
        self._session.add_message(Message(role=Role.USER, content=message))
        schemas = self._tool_schemas() if self._tools else None
        for _ in range(MAX_TOOL_ROUNDS):
            messages = self._session.messages_for_llm()
            response = await self._provider.chat(messages, tools=schemas)
            self._add_usage(response.usage)
            if response.tool_calls:
                if not self._tools:
                    placeholder = (
                        f"[Tool calls not implemented: {[t.name for t in response.tool_calls]}]"
                    )
                    self._session.add_message(
                        Message(role=Role.ASSISTANT, content=placeholder),
                        usage=response.usage,
                    )
                    return placeholder
                results: list[tuple[ToolCall, str]] = []
                for call in response.tool_calls:
                    output = await self._execute_tool(call)
                    results.append((call, output))
                self._session.add_message(
                    Message(role=Role.ASSISTANT, content="", tool_calls=response.tool_calls),
                    usage=response.usage,
                )
                for call, output in results:
                    self._session.add_message(
                        Message(role=Role.TOOL, content=output, tool_call_id=call.id)
                    )
                continue
            self._session.add_message(
                Message(role=Role.ASSISTANT, content=response.content),
                usage=response.usage,
            )
            return response.content
        return "[Max tool rounds reached; stopping.]"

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
