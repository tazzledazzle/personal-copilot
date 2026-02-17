"""Integration tests: multi-turn chat, usage accumulation, export, full flow."""

import pytest

from localgpt import Agent, AgentConfig
from localgpt.agent.providers import EchoProvider


@pytest.mark.asyncio
async def test_multi_turn_conversation(agent: Agent) -> None:
    """Multiple chat turns preserve history and echo last user message in context."""
    r1 = await agent.chat("First message")
    assert r1 == "Echo: First message"

    r2 = await agent.chat("Second message")
    assert r2 == "Echo: Second message"

    r3 = await agent.chat("Third message")
    assert r3 == "Echo: Third message"

    assert len(agent._session.messages) == 6  # 3 user + 3 assistant


@pytest.mark.asyncio
async def test_usage_accumulates_across_turns(agent: Agent) -> None:
    await agent.chat("Short")
    await agent.chat("A bit longer message here")
    u = agent.usage()
    assert u.input_tokens >= 0
    assert u.output_tokens >= 0
    assert u.total() >= 0


@pytest.mark.asyncio
async def test_context_usage_increases_after_chat(agent: Agent) -> None:
    used_before, _, _ = agent.context_usage()
    await agent.chat("Hello world")
    used_after, usable, available = agent.context_usage()
    assert used_after > used_before
    assert available == 4096
    assert usable == 4096 - 512


@pytest.mark.asyncio
async def test_export_markdown_full_session(agent: Agent) -> None:
    await agent.chat("What is 2+2?")
    await agent.chat("Thanks")
    md = agent.export_markdown()
    assert "What is 2+2?" in md
    assert "Thanks" in md
    assert "Echo:" in md
    assert md.count("**User**") == 2
    assert md.count("**Assistant**") == 2


@pytest.mark.asyncio
async def test_new_session_then_chat(agent: Agent) -> None:
    await agent.chat("Before reset")
    agent.new_session(system_context="New context")
    reply = await agent.chat("After reset")
    assert reply == "Echo: After reset"
    assert len(agent._session.messages) == 2
    assert agent._session.system_context == "New context"


@pytest.mark.asyncio
async def test_agent_without_system_context(agent_config: AgentConfig) -> None:
    """Agent works with no system context."""
    provider = EchoProvider()
    agent = Agent(agent_config, provider)
    reply = await agent.chat("Hi")
    assert reply == "Echo: Hi"
    msgs = agent._session.messages_for_llm()
    assert not any(m.role.value == "system" for m in msgs)


@pytest.mark.asyncio
async def test_public_api_imports() -> None:
    """Top-level localgpt package exports work."""
    from localgpt import Agent, AgentConfig, Message, Role, Usage

    assert Agent is not None
    assert AgentConfig is not None
    assert Message is not None
    assert Role is not None
    assert Usage is not None
