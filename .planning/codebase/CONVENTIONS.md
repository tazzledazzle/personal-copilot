# Code conventions

## Style and tooling

- **Linter/formatter:** Ruff. Config in `pyproject.toml`: `line-length = 100`, `target-version = "py311"`.
- **Type hints:** Used on public APIs and tests. Docstrings for public APIs (see `CLAUDE.md`).

## Naming

- **Modules/packages:** `localgpt`, `agent`, `session`, `providers` — lowercase, no underscores in package names.
- **Classes:** PascalCase — `Agent`, `AgentConfig`, `Session`, `SessionMessage`, `EchoProvider`, `LLMProvider`.
- **Dataclasses / types:** PascalCase — `Message`, `Role`, `ToolCall`, `Usage`, `LLMResponse`.
- **Methods/functions:** `snake_case` — `add_message`, `messages_for_llm`, `token_count`, `export_markdown`. Private helpers: leading underscore optional (e.g. `_add_usage`, `_handle_response`, `_estimate_tokens`).
- **Constants/enums:** `Role` enum values are lowercase (`system`, `user`, `assistant`, `tool`) for API compatibility.

## Patterns

- **Protocol for pluggable backends:** `LLMProvider` is a `@runtime_checkable` `Protocol` in `localgpt/agent/providers.py`; `EchoProvider` implements it. Agent depends on the protocol, not a concrete class.
- **Dataclasses for config and DTOs:** `AgentConfig`, `Message`, `ToolCall`, `Usage`, `LLMResponse`, `SessionMessage`, `Session` (stateful session is still a dataclass with mutable list).
- **Factory/class methods:** `Session.new()`, `SessionMessage.from_message()`, `LLMResponse.text()`, `LLMResponse.tool_calls_response()` — used for clear construction and optional fields.
- **Async for I/O:** `Agent.chat()` and `LLMProvider.chat()` are async; sync where not needed (e.g. `reset_session`, token counting).

## Error handling

- No custom exception hierarchy yet. Tool calls from provider are handled by returning a placeholder string (no tool execution in agent pet). No explicit validation of message content or token limits in the current slice.

## Documentation

- Module-level docstrings describe purpose and Rust alignment (e.g. “ported from Rust agent/mod.rs”).
- Public classes and important methods have docstrings. `CLAUDE.md` asks for type hints and docstrings on public APIs and to add/extend pytest when adding features or fixing bugs.

## Rust alignment

- Keep behavior and file formats compatible with `../localgpt` (MEMORY.md, HEARTBEAT.md, SOUL.md, session JSONL, config.toml). Read Rust equivalents in `../localgpt/src/` before changing. Document intentional deviations (e.g. no Landlock; subprocess allowlists only).
