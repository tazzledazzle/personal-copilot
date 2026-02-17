"""Comprehensive tests for localgpt.agent.session."""


from localgpt.agent.providers import Message, Role, Usage
from localgpt.agent.session import Session, SessionMessage


class TestSessionMessage:
    """Tests for SessionMessage."""

    def test_from_message_minimal(self) -> None:
        msg = Message(role=Role.USER, content="Hi")
        sm = SessionMessage.from_message(msg)
        assert sm.message == msg
        assert sm.provider is None
        assert sm.model is None
        assert sm.usage is None
        assert sm.stop_reason is None
        assert sm.timestamp > 0

    def test_from_message_with_metadata(self) -> None:
        msg = Message(role=Role.ASSISTANT, content="Hello")
        u = Usage(input_tokens=5, output_tokens=3)
        sm = SessionMessage.from_message(
            msg, provider="echo", model="echo", usage=u, stop_reason="end_turn"
        )
        assert sm.provider == "echo"
        assert sm.model == "echo"
        assert sm.usage == u
        assert sm.stop_reason == "end_turn"


class TestSession:
    """Tests for Session."""

    def test_new_has_uuid_id(self) -> None:
        s = Session.new()
        assert s.id
        assert len(s.id) == 36  # UUID string length
        assert s.messages == []
        assert s.system_context is None
        assert s.token_count() == 0

    def test_new_ids_unique(self) -> None:
        s1 = Session.new()
        s2 = Session.new()
        assert s1.id != s2.id

    def test_add_message_increases_token_count(self) -> None:
        s = Session.new()
        assert s.token_count() == 0
        s.add_message(Message(role=Role.USER, content="Hi"))  # 2 chars -> 1 token (min 1)
        assert s.token_count() >= 1
        s.add_message(Message(role=Role.ASSISTANT, content="Hello there"))  # 11 chars -> 2
        assert s.token_count() >= 3

    def test_add_message_with_usage_adds_to_token_count(self) -> None:
        s = Session.new()
        s.add_message(
            Message(role=Role.USER, content="x"),
            usage=Usage(input_tokens=100, output_tokens=50),
        )
        assert s.token_count() >= 150  # 1 from content + 100 + 50

    def test_messages_for_llm_empty_without_system(self) -> None:
        s = Session.new()
        assert s.messages_for_llm() == []

    def test_messages_for_llm_system_first(self) -> None:
        s = Session.new()
        s.set_system_context("You are helpful.")
        s.add_message(Message(role=Role.USER, content="Hi"))
        msgs = s.messages_for_llm()
        assert len(msgs) == 2
        assert msgs[0].role == Role.SYSTEM
        assert msgs[0].content == "You are helpful."
        assert msgs[1].role == Role.USER
        assert msgs[1].content == "Hi"

    def test_messages_for_llm_order(self) -> None:
        s = Session.new()
        s.set_system_context("System")
        s.add_message(Message(role=Role.USER, content="U1"))
        s.add_message(Message(role=Role.ASSISTANT, content="A1"))
        s.add_message(Message(role=Role.USER, content="U2"))
        msgs = s.messages_for_llm()
        roles = [m.role for m in msgs]
        assert roles == [Role.SYSTEM, Role.USER, Role.ASSISTANT, Role.USER]
        contents = [m.content for m in msgs]
        assert contents == ["System", "U1", "A1", "U2"]

    def test_set_system_context(self) -> None:
        s = Session.new()
        assert s.system_context is None
        s.set_system_context("New context")
        assert s.system_context == "New context"
