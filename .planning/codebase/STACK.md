# Codebase Stack

## Languages and runtime

- **Language:** Python 3.11+
- **Runtime:** CPython (no special runtime; stdlib + async via `asyncio`)
- **Package manager / build:** `pyproject.toml` (setuptools), `requires-python = ">=3.11"`

## Frameworks and core dependencies

- **Production dependencies:** None listed in `[project]` (stdlib-only for current agent pet).
- **Dev dependencies:** `pytest`, `pytest-asyncio`, `ruff` (see `pyproject.toml` `[project.optional-dependencies] dev`).

Planned stack per `CLAUDE.md`: prefer stdlib + minimal deps; use `httpx` for HTTP, `toml` for config, `aiosqlite`/SQLite for memory index when those modules are added.

## Configuration

- **Project config:** `pyproject.toml` — project metadata, setuptools package discovery (`include = ["localgpt*"]`), Ruff (line-length 100, target py311), pytest (testpaths `tests`, pythonpath `.`, asyncio_mode auto).
- **Application config:** Not yet implemented. Target: single `Config` from TOML with env expansion (`${VAR}`), aligned with Rust `../localgpt/config.example.toml` and `../localgpt/src/config/mod.rs`.
- **Workspace files (canonical paths):** `workspace/MEMORY.md`, `workspace/HEARTBEAT.md`, `workspace/SOUL.md` — markdown-based memory/persona/tasks; formats must stay compatible with Rust.

## Key file paths

| Purpose | Path |
|--------|------|
| Project definition | `pyproject.toml` |
| Package root | `localgpt/` |
| Agent core | `localgpt/agent/agent.py`, `localgpt/agent/session.py`, `localgpt/agent/providers.py` |
| Public API | `localgpt/__init__.py`, `localgpt/agent/__init__.py` |
| Workspace (memory/persona) | `workspace/SOUL.md`, `workspace/HEARTBEAT.md` |
| Guidance | `CLAUDE.md` |

## Tooling

- **Linting/formatting:** Ruff (`[tool.ruff]` in `pyproject.toml`).
- **Tests:** Pytest with asyncio plugin; tests under `tests/`, `conftest.py` for shared fixtures.
