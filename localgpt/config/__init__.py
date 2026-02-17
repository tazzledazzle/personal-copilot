"""
Configuration loading from TOML with env expansion.

Schema aligned with Rust ../localgpt/src/config/mod.rs.
"""

from localgpt.config.loader import (
    Config,
    AgentConfig,
    ToolsConfig,
    MemoryConfig,
    ProvidersConfig,
    OllamaConfig,
    OpenAIConfig,
    ServerConfig,
    load_config,
)

__all__ = [
    "Config",
    "AgentConfig",
    "ToolsConfig",
    "MemoryConfig",
    "ProvidersConfig",
    "OllamaConfig",
    "OpenAIConfig",
    "ServerConfig",
    "load_config",
]
