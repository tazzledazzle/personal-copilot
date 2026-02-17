"""Comprehensive tests for localgpt.agent.providers."""

import pytest

from localgpt.agent.providers import (
    EchoProvider,
    LLMResponse,
    Message,
    Role,
    ToolCall,
    Usage,
)


class TestRole:
    """Tests for Role enum."""

    def test_values_are_lowercase(self) -> None:
        assert Role.SYSTEM.value == "system"
        assert Role.USER.value == "user"
        assert Role.ASSISTANT.value == "assistant"
        assert Role.TOOL.value == "tool"

    def test_all_roles_defined(self) -> None:
        assert len(Role) == 4


class TestToolCall:
    """Tests for ToolCall dataclass."""

    def test_fields(self) -> None:
        tc = ToolCall(id="call_1", name="run_bash", arguments='{"cmd": "ls"}')
        assert tc.id == "call_1"
        assert tc.name == "run_bash"
        assert tc.arguments == '{"cmd": "ls"}'


class TestMessage:
    """Tests for Message dataclass and to_api_dict()."""

    def test_minimal_message(self) -> None:
        msg = Message(role=Role.USER, content="Hello")
        assert msg.role == Role.USER
        assert msg.content == "Hello"
        assert msg.tool_calls is None
        assert msg.tool_call_id is None
        assert msg.images == []

    def test_to_api_dict_basic(self) -> None:
        msg = Message(role=Role.USER, content="Hi")
        d = msg.to_api_dict()
        assert d == {"role": "user", "content": "Hi"}

    def test_to_api_dict_with_tool_calls(self) -> None:
        msg = Message(
            role=Role.ASSISTANT,
            content="",
            tool_calls=[
                ToolCall(id="1", name="bash", arguments="{}"),
            ],
        )
        d = msg.to_api_dict()
        assert d["role"] == "assistant"
        assert d["content"] == ""
        assert len(d["tool_calls"]) == 1
        assert d["tool_calls"][0]["id"] == "1"
        assert d["tool_calls"][0]["name"] == "bash"
        assert d["tool_calls"][0]["arguments"] == "{}"

    def test_to_api_dict_with_tool_call_id(self) -> None:
        msg = Message(
            role=Role.TOOL,
            content="output",
            tool_call_id="call_abc",
        )
        d = msg.to_api_dict()
        assert d["tool_call_id"] == "call_abc"
        assert d["content"] == "output"

    def test_to_api_dict_with_images(self) -> None:
        msg = Message(
            role=Role.USER,
            content="See this",
            images=[{"data": "base64...", "media_type": "image/png"}],
        )
        d = msg.to_api_dict()
        assert d["images"] == [{"data": "base64...", "media_type": "image/png"}]


class TestUsage:
    """Tests for Usage dataclass."""

    def test_default_zero(self) -> None:
        u = Usage()
        assert u.input_tokens == 0
        assert u.output_tokens == 0
        assert u.total() == 0

    def test_total(self) -> None:
        u = Usage(input_tokens=100, output_tokens=50)
        assert u.total() == 150


class TestLLMResponse:
    """Tests for LLMResponse factory methods and fields."""

    def test_text_response(self) -> None:
        r = LLMResponse.text("Hello back")
        assert r.content == "Hello back"
        assert r.tool_calls == []
        assert r.usage is None

    def test_text_response_with_usage(self) -> None:
        u = Usage(input_tokens=10, output_tokens=5)
        r = LLMResponse.text("Hi", usage=u)
        assert r.content == "Hi"
        assert r.usage == u

    def test_tool_calls_response(self) -> None:
        calls = [ToolCall(id="1", name="bash", arguments="{}")]
        r = LLMResponse.tool_calls_response(calls)
        assert r.content == ""
        assert r.tool_calls == calls
        assert r.usage is None

    def test_tool_calls_response_with_usage(self) -> None:
        calls = [ToolCall(id="1", name="read_file", arguments="{}")]
        u = Usage(input_tokens=20, output_tokens=0)
        r = LLMResponse.tool_calls_response(calls, usage=u)
        assert r.usage == u


class TestEchoProvider:
    """Tests for EchoProvider (in-process test double)."""

    @pytest.mark.asyncio
    async def test_echoes_last_user_message(self) -> None:
        provider = EchoProvider(prefix="Echo: ")
        messages = [
            Message(role=Role.USER, content="First"),
            Message(role=Role.ASSISTANT, content="Echo: First"),
            Message(role=Role.USER, content="Second"),
        ]
        response = await provider.chat(messages, tools=None)
        assert response.content == "Echo: Second"
        assert response.usage is not None
        assert response.tool_calls == []

    @pytest.mark.asyncio
    async def test_empty_messages_returns_prefix_plus_placeholder(self) -> None:
        provider = EchoProvider(prefix="Echo: ")
        response = await provider.chat([], tools=None)
        assert response.content == "Echo: (no message)"

    @pytest.mark.asyncio
    async def test_no_user_message_uses_placeholder(self) -> None:
        provider = EchoProvider(prefix="Echo: ")
        messages = [Message(role=Role.SYSTEM, content="You are helpful.")]
        response = await provider.chat(messages, tools=None)
        assert response.content == "Echo: (no message)"

    @pytest.mark.asyncio
    async def test_custom_prefix(self) -> None:
        provider = EchoProvider(prefix="Reply: ")
        messages = [Message(role=Role.USER, content="Hi")]
        response = await provider.chat(messages, tools=None)
        assert response.content == "Reply: Hi"

    @pytest.mark.asyncio
    async def test_tools_ignored(self) -> None:
        provider = EchoProvider()
        messages = [Message(role=Role.USER, content="Hi")]
        response = await provider.chat(messages, tools=[{"name": "bash"}])
        assert response.content == "Echo: Hi"

    def test_reset_session_no_op(self) -> None:
        provider = EchoProvider()
        provider.reset_session()  # should not raise
