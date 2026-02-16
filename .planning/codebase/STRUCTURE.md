# Directory structure

## Layout

```
personal-copilot/
├── pyproject.toml          # Project, deps, Ruff, pytest
├── CLAUDE.md                # Project guidance and Rust sync points
├── README.md                # (if present)
├── .gitignore
├── localgpt/                # Main package (name: personal-copilot, package: localgpt*)
│   ├── __init__.py          # Public API: Agent, AgentConfig, Message, Role, Usage
│   └── agent/
│       ├── __init__.py      # Agent, AgentConfig, Session, providers, etc.
│       ├── agent.py         # Agent, AgentConfig, chat loop
│       ├── session.py       # Session, SessionMessage
│       └── providers.py     # Message, Role, ToolCall, Usage, LLMResponse, LLMProvider, EchoProvider
├── tests/
│   ├── __init__.py
│   ├── conftest.py          # Fixtures: agent_config, echo_provider, agent
│   ├── test_agent.py        # Agent and AgentConfig tests
│   ├── test_session.py      # Session and SessionMessage tests
│   ├── test_providers.py    # Provider types and EchoProvider tests
│   └── test_agent_integration.py  # Multi-turn, usage, export, new_session
├── examples/
│   └── agent_pet_demo.py    # Async demo script
└── workspace/               # Canonical memory/persona files (not code)
    ├── SOUL.md              # Persona / “who you are”
    └── HEARTBEAT.md         # Pending tasks (heartbeat format)
```

## Key locations

| Concern | Path |
|---------|------|
| Package root | `localgpt/` |
| Agent core | `localgpt/agent/agent.py` |
| Session state | `localgpt/agent/session.py` |
| LLM types and protocol | `localgpt/agent/providers.py` |
| Public exports | `localgpt/__init__.py`, `localgpt/agent/__init__.py` |
| Tests | `tests/` (pytest; pythonpath includes `.`) |
| Fixtures | `tests/conftest.py` |
| Demo | `examples/agent_pet_demo.py` |
| Workspace (memory/persona) | `workspace/SOUL.md`, `workspace/HEARTBEAT.md` |
| Project config | `pyproject.toml` |
| Guidance | `CLAUDE.md` |

## Planned layout (from CLAUDE.md)

To mirror Rust `../localgpt/src/`: `memory/`, `config/`, `heartbeat/`, `server/`, `security/`, `commands/`. Not present yet; only `agent/` is implemented.

## Naming

- **Package:** `localgpt` (setuptools `include = ["localgpt*"]`). Project name is `personal-copilot`.
- **Modules:** `agent`, `session`, `providers` under `localgpt/agent/`.
- **Tests:** `test_<module>.py` and `test_agent_integration.py`; classes `Test*` for grouping.
