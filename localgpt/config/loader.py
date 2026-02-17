"""
Load TOML config with ${VAR} env expansion and ~ path expansion.

Aligned with Rust ../localgpt/src/config/mod.rs.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import toml


def _expand_env(s: str) -> str:
    """Expand ${VAR} or $VAR to environment variable value."""
    if not isinstance(s, str):
        return s
    # ${VAR}
    match = re.match(r"^\$\{([^}]+)\}$", s.strip())
    if match:
        return os.environ.get(match.group(1), s)
    # $VAR
    if s.startswith("$") and len(s) > 1 and s[1].isalnum():
        return os.environ.get(s[1:], s)
    # Inline ${VAR}
    def repl(m: re.Match[str]) -> str:
        return os.environ.get(m.group(1), m.group(0))

    return re.sub(r"\$\{([^}]+)\}", repl, s)


def _expand_tilde(p: str) -> str:
    """Expand ~ to home directory."""
    if not p or not p.startswith("~"):
        return p
    if p == "~":
        return os.path.expanduser("~")
    if p.startswith("~/"):
        return os.path.join(os.path.expanduser("~"), p[2:])
    if p.startswith("~"):
        # ~user form
        return os.path.expanduser(p)
    return p


def _expand_value(value: Any) -> Any:
    """Recursively expand env vars in strings and dicts/lists."""
    if isinstance(value, str):
        return _expand_env(value)
    if isinstance(value, dict):
        return {k: _expand_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_value(v) for v in value]
    return value


@dataclass
class AgentConfig:
    """Agent section: model, context window, reserves."""

    default_model: str = "ollama/llama3"
    context_window: int = 128_000
    reserve_tokens: int = 8_000
    max_tokens: int = 4_096


@dataclass
class OllamaConfig:
    """Ollama provider."""

    endpoint: str = "http://localhost:11434"
    model: str = "llama3"


@dataclass
class OpenAIConfig:
    """OpenAI-compatible API provider."""

    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"


@dataclass
class ProvidersConfig:
    """LLM provider settings."""

    ollama: OllamaConfig | None = None
    openai: OpenAIConfig | None = None


@dataclass
class ToolsConfig:
    """Tools section: timeouts, allowlists."""

    bash_timeout_ms: int = 30_000
    web_fetch_max_bytes: int = 10_000
    bash_allowlist: list[str] = field(default_factory=list)  # empty = allow all for MVP


@dataclass
class MemoryConfig:
    """Memory/workspace section."""

    workspace: str = "~/.localgpt/workspace"


@dataclass
class ServerConfig:
    """HTTP server section."""

    enabled: bool = True
    port: int = 31327
    bind: str = "127.0.0.1"


@dataclass
class SkillsConfig:
    """Skills section: path to SKILL.md directory."""

    path: str = ""


@dataclass
class Config:
    """Root config; workspace_path() resolves workspace directory."""

    agent: AgentConfig = field(default_factory=AgentConfig)
    providers: ProvidersConfig = field(default_factory=ProvidersConfig)
    tools: ToolsConfig = field(default_factory=ToolsConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    skills: SkillsConfig = field(default_factory=SkillsConfig)

    def workspace_path(self) -> Path:
        """
        Resolve workspace path. Order:
        1. LOCALGPT_WORKSPACE env
        2. LOCALGPT_PROFILE env -> ~/.localgpt/workspace-{profile}
        3. memory.workspace from config
        """
        workspace = os.environ.get("LOCALGPT_WORKSPACE", "").strip()
        if workspace:
            return Path(_expand_tilde(workspace)).resolve()
        profile = os.environ.get("LOCALGPT_PROFILE", "").strip().lower()
        if profile and profile != "default":
            home = Path.home()
            return (home / ".localgpt" / f"workspace-{profile}").resolve()
        return Path(_expand_tilde(self.memory.workspace)).resolve()


def _get(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    d = data
    for k in keys:
        d = d.get(k) if isinstance(d, dict) else None
        if d is None:
            return default
    return d


def load_config(path: str | Path | None = None) -> Config:
    """
    Load config from TOML file. If path is None, use LOCALGPT_CONFIG env
    or ~/.localgpt/config.toml. Expands ${VAR} in string values.
    """
    if path is None:
        path = os.environ.get("LOCALGPT_CONFIG", "")
        if path:
            path = Path(_expand_tilde(path))
        else:
            path = Path.home() / ".localgpt" / "config.toml"
    path = Path(path)
    raw: dict[str, Any] = {}
    if path.exists():
        raw = toml.load(path)
    raw = _expand_value(raw)

    agent_data = raw.get("agent") or {}
    agent = AgentConfig(
        default_model=str(agent_data.get("default_model", "ollama/llama3")),
        context_window=int(agent_data.get("context_window", 128_000)),
        reserve_tokens=int(agent_data.get("reserve_tokens", 8_000)),
        max_tokens=int(agent_data.get("max_tokens", 4_096)),
    )

    tools_data = raw.get("tools") or {}
    tools = ToolsConfig(
        bash_timeout_ms=int(tools_data.get("bash_timeout_ms", 30_000)),
        web_fetch_max_bytes=int(tools_data.get("web_fetch_max_bytes", 10_000)),
        bash_allowlist=list(tools_data.get("bash_allowlist", [])),
    )

    memory_data = raw.get("memory") or {}
    memory = MemoryConfig(
        workspace=str(memory_data.get("workspace", "~/.localgpt/workspace")),
    )

    server_data = raw.get("server") or {}
    server = ServerConfig(
        enabled=bool(server_data.get("enabled", True)),
        port=int(server_data.get("port", 31327)),
        bind=str(server_data.get("bind", "127.0.0.1")),
    )

    skills_data = raw.get("skills") or {}
    skills = SkillsConfig(
        path=str(skills_data.get("path", "")),
    )

    providers = ProvidersConfig()
    prov_data = raw.get("providers") or {}
    if "ollama" in prov_data:
        o = prov_data["ollama"]
        providers.ollama = OllamaConfig(
            endpoint=str(o.get("endpoint", "http://localhost:11434")),
            model=str(o.get("model", "llama3")),
        )
    if "openai" in prov_data:
        o = prov_data["openai"]
        providers.openai = OpenAIConfig(
            api_key=str(o.get("api_key", "")),
            base_url=str(o.get("base_url", "https://api.openai.com/v1")),
        )

    return Config(
        agent=agent,
        providers=providers,
        tools=tools,
        memory=memory,
        server=server,
        skills=skills,
    )
