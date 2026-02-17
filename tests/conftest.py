"""Pytest fixtures for agent pet tests."""

import pytest

from localgpt import Agent, AgentConfig
from localgpt.agent.providers import EchoProvider


@pytest.fixture
def agent_config() -> AgentConfig:
    return AgentConfig(
        model="echo",
        context_window=4096,
        reserve_tokens=512,
    )


@pytest.fixture
def echo_provider() -> EchoProvider:
    return EchoProvider(prefix="Echo: ")


@pytest.fixture
def agent(agent_config: AgentConfig, echo_provider: EchoProvider) -> Agent:
    return Agent(
        agent_config,
        echo_provider,
        system_context="You are a helpful assistant.",
    )
