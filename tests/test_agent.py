"""Comprehensive tests for localgpt.agent.agent (Agent and AgentConfig)."""

import pytest

from localgpt import Agent, AgentConfig
from localgpt.agent.providers import (
    LLMResponse,
    Role,
    ToolCall,
    Usage,
)


class TestAgentConfig:
    """Tests for AgentConfig dataclass."""

    def test_required_model(self) -> None:
        c = AgentConfig(model="test-model")
        assert c.model == "test-model"

    def test_default_context_window_and_reserve(self) -> None:
        c = AgentConfig(model="x")
        assert c.context_window == 128_000
        assert c.reserve_tokens == 8_000

    def test_custom_values(self) -> None:
        c = AgentConfig(
            model="gpt-4",
            context_window=4096,
            reserve_tokens=512,
        )
        assert c.context_window == 4096
        assert c.reserve_tokens == 512


class TestAgentProperties:
    """Tests for Agent read-only properties."""

    def test_model(self, agent: Agent) -> None:
        assert agent.model == "echo"

    def test_context_window(self, agent: Agent) -> None:
        assert agent.context_window == 4096

    def test_reserve_tokens(self, agent: Agent) -> None:
        assert agent.reserve_tokens == 512

    def test_usage_initial(self, agent: Agent) -> None:
        u = agent.usage()
        assert u.input_tokens == 0
        assert u.output_tokens == 0

    def test_context_usage_initial(self, agent: Agent) -> None:
        used, usable, available = agent.context_usage()
        assert used == 0
        assert available == 4096
        assert usable == 4096 - 512


class TestAgentChat:
    """Tests for Agent.chat() (async)."""

    @pytest.mark.asyncio
    async def test_returns_echoed_content(self, agent: Agent) -> None:
        reply = await agent.chat("Hello, world!")
        assert reply == "Echo: Hello, world!"

    @pytest.mark.asyncio
    async def test_empty_message(self, agent: Agent) -> None:
        reply = await agent.chat("")
        assert "Echo:" in reply

    @pytest.mark.asyncio
    async def test_session_contains_user_and_assistant(self, agent: Agent) -> None:
        await agent.chat("Test message")
        assert len(agent._session.messages) == 2
        assert agent._session.messages[0].message.role == Role.USER
        assert agent._session.messages[0].message.content == "Test message"
        assert agent._session.messages[1].message.role == Role.ASSISTANT
        assert agent._session.messages[1].message.content == "Echo: Test message"

    @pytest.mark.asyncio
    async def test_usage_accumulates(self, agent: Agent) -> None:
        await agent.chat("One")
        await agent.chat("Two")
        u = agent.usage()
        assert u.input_tokens >= 0
        assert u.output_tokens >= 0


class TestAgentNewSession:
    """Tests for Agent.new_session()."""

    @pytest.mark.asyncio
    async def test_new_session_clears_messages(self, agent: Agent) -> None:
        await agent.chat("Before")
        agent.new_session(system_context="New system")
        assert len(agent._session.messages) == 0
        assert agent._session.system_context == "New system"

    @pytest.mark.asyncio
    async def test_new_session_resets_usage(self, agent: Agent) -> None:
        await agent.chat("Hi")
        agent.new_session()
        u = agent.usage()
        assert u.input_tokens == 0
        assert u.output_tokens == 0

    @pytest.mark.asyncio
    async def test_new_session_without_system_context(self, agent: Agent) -> None:
        await agent.chat("Hi")
        agent.new_session()
        assert agent._session.system_context is None


class TestAgentExportMarkdown:
    """Tests for Agent.export_markdown()."""

    def test_contains_header(self, agent: Agent) -> None:
        md = agent.export_markdown()
        assert "# LocalGPT Session Export" in md
        assert "Model: echo" in md
        assert "Session ID:" in md
        assert "---" in md

    @pytest.mark.asyncio
    async def test_contains_conversation_after_chat(self, agent: Agent) -> None:
        await agent.chat("Question")
        md = agent.export_markdown()
        assert "**User**" in md
        assert "**Assistant**" in md
        assert "Question" in md
        assert "Echo: Question" in md


class TestAgentToolCallsHandling:
    """Tests for Agent behavior when provider returns tool_calls (agent pet placeholder)."""

    @pytest.mark.asyncio
    async def test_tool_calls_return_placeholder_text(self) -> None:
        """When provider returns tool_calls, agent pet returns a placeholder string."""

        class ToolCallProvider:
            async def chat(self, messages, tools=None):
                return LLMResponse.tool_calls_response(
                    [ToolCall(id="1", name="bash", arguments='{"cmd":"ls"}')],
                    usage=Usage(0, 0),
                )

            def reset_session(self) -> None:
                pass

        config = AgentConfig(model="tool", context_window=4096)
        agent = Agent(config, ToolCallProvider())
        reply = await agent.chat("Run ls")
        assert "Tool calls not implemented" in reply
        assert "bash" in reply
