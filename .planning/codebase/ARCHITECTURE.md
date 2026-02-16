# Architecture

## High-level pattern

- **Python port of LocalGPT (Rust).** Behavior and file formats are kept compatible with `../localgpt` (MEMORY.md, HEARTBEAT.md, SOUL.md, session JSONL, config.toml). See `CLAUDE.md`.
- **Layered agent-centric design:** Config → Provider (LLM) → Session → Agent. No memory manager, tools, or security in the current “agent pet” slice.

## Layers and data flow

1. **Entry / CLI:** No CLI yet. Demo entry: `examples/agent_pet_demo.py` — builds `AgentConfig`, `EchoProvider`, `Agent`, runs `agent.chat()` in asyncio.
2. **Agent:** `localgpt/agent/agent.py` — `Agent` holds `AgentConfig`, an `LLMProvider`, a `Session`, and cumulative `Usage`. `chat(message)` appends user message, calls provider, appends assistant message, returns text. Tool calls are not executed; agent returns a placeholder string.
3. **Session:** `localgpt/agent/session.py` — `Session` holds id, list of `SessionMessage`, optional `system_context`, and approximate token count. `messages_for_llm()` returns messages in API order (system first, then conversation). No persistence yet.
4. **Provider:** `localgpt/agent/providers.py` — `LLMProvider` protocol; `EchoProvider` implementation. Types: `Message`, `Role`, `ToolCall`, `Usage`, `LLMResponse`.

**Data flow (chat):** User string → `Session.add_message(USER)` → `Session.messages_for_llm()` → `provider.chat(messages, tools=None)` → `LLMResponse` → `_handle_response()` (usage accumulation; tool_calls → placeholder) → `Session.add_message(ASSISTANT)` → return content.

## Abstractions

- **LLMProvider (Protocol):** Async `chat(messages, tools)`, sync `reset_session()`. Allows swapping EchoProvider for real API backends without changing Agent.
- **Session:** Decouples conversation state and token accounting from the provider. Ready for future JSONL persistence (Pi-compatible).
- **AgentConfig:** Dataclass for model name, context_window, reserve_tokens — no global config yet.

## Entry points

| Entry | File | Purpose |
|-------|------|---------|
| Demo | `examples/agent_pet_demo.py` | Async main: create agent, two chats, export markdown |
| Package API | `localgpt/__init__.py` | Exports: Agent, AgentConfig, Message, Role, Usage |
| Agent subpackage | `localgpt/agent/__init__.py` | Exports agent, session, provider types |

No `__main__`, no setuptools console_scripts yet. Planned layout per CLAUDE: `agent/`, `memory/`, `config/`, `heartbeat/`, `server/`, `security/`, `commands/` — only `agent/` exists.

## Omissions (by design in agent pet)

- No memory manager or memory context injection.
- No tool execution (tool_calls from provider yield placeholder text).
- No compaction or context-window management beyond token counting.
- No config file loading, no server, no security module.
