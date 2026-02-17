# Claude guidance – personal-copilot

This repo is the **Python port** of LocalGPT: a local AI assistant with markdown-based memory, heartbeat tasks, and optional HTTP/Telegram. Use this file when working on the codebase.

## Project context

- **Source of truth (Rust):** `../localgpt` — behavior and file formats should stay compatible (MEMORY.md, HEARTBEAT.md, SOUL.md, session JSONL, config.toml).
- **Stack:** Python 3.11+, type hints, `pyproject.toml` for deps and entry points. Prefer stdlib + minimal deps; use `httpx` for HTTP, `toml` for config, `aiosqlite`/SQLite for memory index.
- **Layout:** Package under `localgpt/` (or `personal_copilot/`) with `agent/`, `memory/`, `config/`, `heartbeat/`, `server/`, `security/`, `commands/` — mirror the Rust crate structure.

## How to work here

1. **Read before changing:** Check the Rust equivalent in `../localgpt/src/` (e.g. `agent/mod.rs`, `memory/mod.rs`, `config/mod.rs`) so Python behavior and config stay aligned.
2. **Types and tests:** Use type hints and docstrings for public APIs. Add or extend pytest tests when adding features or fixing bugs.
3. **Config:** Single `Config` loaded from TOML; support env expansion (`${VAR}`). Match keys and defaults to Rust `config.example.toml` where relevant.
4. **Workspace files:** `workspace/MEMORY.md`, `workspace/HEARTBEAT.md`, `workspace/SOUL.md` are the canonical memory/persona/task files. Don’t break their format or semantics when changing the Python code.
5. **Security:** If you touch policy or signing, preserve the intent of the Rust security module (signed LocalGPT.md, audit log, content boundaries). Don’t weaken safeguards.

## Key files to keep in sync with Rust

- Config schema and defaults → `../localgpt/src/config/mod.rs`, `../localgpt/config.example.toml`
- Agent loop, compaction, tool schema → `../localgpt/src/agent/mod.rs`, `../localgpt/src/agent/tools.rs`
- Memory manager API, index, embeddings → `../localgpt/src/memory/mod.rs`, `../localgpt/src/memory/index.rs`
- Heartbeat runner and HEARTBEAT.md usage → `../localgpt/src/heartbeat/runner.rs`
- Slash commands (CLI/Telegram) → `../localgpt/src/commands.rs`

## When adding features

- Prefer small, reviewable PRs. One logical change per commit.
- Document any intentional deviation from Rust (e.g. “Python has no Landlock sandbox; we only do subprocess allowlists”).
- Update this file if you add new conventions or entry points that Claude should know about.
