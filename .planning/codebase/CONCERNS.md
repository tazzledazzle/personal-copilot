# Technical debt and concerns

## Incomplete port (by design)

- **Memory:** No `memory/` module. MEMORY.md format and memory index (embeddings, aiosqlite) not implemented. Rust: `../localgpt/src/memory/`.
- **Config:** No TOML config loading or env expansion. Rust: `../localgpt/src/config/mod.rs`, `config.example.toml`. Risk of drift when adding features without a single `Config`.
- **Heartbeat:** No `heartbeat/` runner. HEARTBEAT.md exists in `workspace/` but is not consumed by code. Rust: `../localgpt/src/heartbeat/runner.rs`.
- **Server / HTTP / Telegram:** Optional server and Telegram mentioned in CLAUDE.md; no `server/` or `commands/` yet. No CLI or slash commands.
- **Security:** No `security/` module (signed LocalGPT.md, audit log, content boundaries). Python cannot use Landlock; subprocess allowlists are the intended mitigation — not yet implemented.

## Fragile or placeholder behavior

- **Tool calls:** Agent does not execute tools. When the provider returns `tool_calls`, the agent returns a placeholder string (see `_handle_response` in `localgpt/agent/agent.py`). Any real tool use will require a full tool loop and schema handling.
- **Token estimation:** `_estimate_tokens` in `localgpt/agent/session.py` uses a rough heuristic (len/4). Rust uses tiktoken; long conversations may misestimate and there is no compaction or context-window enforcement yet.
- **Session persistence:** Session is in-memory only. JSONL persistence is documented as Pi-compatible but not implemented; no file I/O in session layer.

## Consistency and sync risk

- **Rust as source of truth:** Behavior and file formats must stay compatible with `../localgpt`. Changes to agent loop, compaction, tool schema, memory API, heartbeat, or config in Rust should be reflected in Python; easy to drift if not checking Rust before changes (see CLAUDE.md).
- **workspace/MEMORY.md:** Referenced in CLAUDE.md as canonical; not all workspace files may exist yet (e.g. MEMORY.md might be missing). Code does not read workspace files yet.

## Testing and quality

- **Coverage:** No coverage tool configured. Adding features or fixing bugs should add/extend pytest (per CLAUDE.md); coverage would help catch untested paths.
- **Test coupling to internals:** Some tests assert on `agent._session` (e.g. `agent._session.messages`, `agent._session.system_context`). If Session becomes private or refactored, tests may break. Prefer testing through public API where possible.

## Security and operations

- **Secrets:** No API keys in repo. When real LLM providers are added, keys must not be hardcoded; use config/env and keep secrets out of generated docs (e.g. `.planning/codebase/`).
- **Dependencies:** Production deps are empty; adding httpx, toml, aiosqlite, etc. will expand attack surface. Keep minimal and pin versions when the time comes.

## Summary

| Area | Concern | Severity |
|------|----------|----------|
| Port completeness | memory, config, heartbeat, server, security missing | Expected for current slice |
| Tool execution | Placeholder only | High when adding tools |
| Token estimation | Heuristic only; no compaction | Medium for long sessions |
| Persistence | Session not persisted | Medium when adding history |
| Rust sync | Drift risk if not checking Rust | Ongoing |
| Tests | Some use of private attributes | Low |
| Secrets | None in codebase; keep docs clean | Reminder for future |
