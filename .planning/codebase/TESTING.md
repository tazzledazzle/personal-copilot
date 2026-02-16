# Testing

## Framework and config

- **Runner:** pytest. Config in `pyproject.toml`: `testpaths = ["tests"]`, `pythonpath = ["."]`, `asyncio_mode = "auto"`, `asyncio_default_fixture_loop_scope = "function"`.
- **Async:** `pytest-asyncio`; tests use `@pytest.mark.asyncio` for async test methods (e.g. `test_returns_echoed_content`, `test_echoes_last_user_message`).

## Structure

- **Location:** All tests under `tests/`.
- **Files:** `test_agent.py`, `test_session.py`, `test_providers.py`, `test_agent_integration.py` — plus `conftest.py` for shared fixtures.
- **Fixtures:** In `tests/conftest.py`: `agent_config` (AgentConfig), `echo_provider` (EchoProvider), `agent` (Agent built from config + provider + system context). Tests receive these by name.

## Test organization

- **Unit-style:** `TestAgentConfig`, `TestAgentProperties`, `TestAgentChat`, etc. in `test_agent.py`; `TestSessionMessage`, `TestSession` in `test_session.py`; `TestRole`, `TestMessage`, `TestEchoProvider`, etc. in `test_providers.py`.
- **Integration:** `test_agent_integration.py` — multi-turn conversation, usage accumulation, context_usage, export_markdown, new_session, agent without system context, public API imports. Uses same `agent` fixture from conftest.

## Mocking and doubles

- **In-process double:** `EchoProvider` in `localgpt/agent/providers.py` — no network, no API key; echoes last user message. Used by default in `agent` fixture and in integration tests.
- **Ad-hoc provider:** In `test_agent.py` (tool-calls test), a small `ToolCallProvider` class is defined inline that returns `LLMResponse.tool_calls_response(...)` to assert agent’s placeholder behavior. No external mocks.

## Running tests

- From repo root: `pytest` or `pytest tests/`. Asyncio tests run without extra flags due to `asyncio_mode = "auto"`.
- Dev deps: `pytest`, `pytest-asyncio`, `ruff` (optional for lint). Install with e.g. `pip install -e ".[dev]"`.

## Coverage

- No coverage tool configured in `pyproject.toml`. `CLAUDE.md` encourages adding or extending pytest when adding features or fixing bugs; coverage can be added later (e.g. pytest-cov).

## Key file paths

| File | Purpose |
|------|---------|
| `tests/conftest.py` | Fixtures: agent_config, echo_provider, agent |
| `tests/test_agent.py` | Agent and AgentConfig unit and chat tests |
| `tests/test_session.py` | Session and SessionMessage tests |
| `tests/test_providers.py` | Types and EchoProvider tests |
| `tests/test_agent_integration.py` | Multi-turn and export integration tests |
