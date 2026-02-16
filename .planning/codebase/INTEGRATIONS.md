# External integrations

## Current state

The codebase is an early “agent pet” port: no external services are wired yet. All integration points are **protocols and types** only.

### LLM providers

- **Protocol:** `localgpt/agent/providers.py` defines `LLMProvider` (Protocol): `chat(messages, tools=None) -> LLMResponse`, `reset_session()`.
- **In-process double:** `EchoProvider` in `localgpt/agent/providers.py` — no API key, echoes last user message; used in tests and `examples/agent_pet_demo.py`.
- **Real backends:** Not implemented. Rust source uses HTTP APIs (e.g. Claude); Python port will need concrete providers (e.g. httpx-based) later.

### Databases and persistence

- **Session:** In-memory only. `localgpt/agent/session.py` — `Session` holds messages and token count; no file or DB I/O. Pi-compatible JSONL format is documented for future persistence.
- **Memory index:** Not implemented. `CLAUDE.md` specifies `aiosqlite`/SQLite for memory index when the `memory/` module is added, aligned with `../localgpt/src/memory/`.

### HTTP / API

- **Current:** No HTTP client. Planned: `httpx` for HTTP when adding config, server, or real LLM providers.
- **Server:** Optional HTTP/Telegram mentioned in `CLAUDE.md`; no `server/` or HTTP entrypoints yet.

### Auth and security

- **Current:** No auth providers or API key handling in code. `EchoProvider` has no credentials.
- **Planned:** Rust has a security module (signed LocalGPT.md, audit log, content boundaries); Python should preserve intent when `security/` is ported. No Landlock; subprocess allowlists only.

### Webhooks and other

- **Webhooks:** None.
- **Telegram:** Mentioned as optional in project description; not implemented.

## Summary table

| Integration type | Status | Location / notes |
|------------------|--------|-------------------|
| LLM API (real) | Not implemented | Protocol in `localgpt/agent/providers.py` |
| Database | Not implemented | Target: aiosqlite for memory index |
| HTTP client | Not implemented | Planned: httpx |
| Config file | Not implemented | Target: TOML + env expansion |
| Auth/API keys | Not implemented | To align with Rust security when ported |
