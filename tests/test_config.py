"""Tests for config loading and env expansion."""

import os
from pathlib import Path


from localgpt.config import load_config
from localgpt.config.loader import _expand_env, _expand_tilde


def test_expand_env_full_var() -> None:
    os.environ["TEST_VAR"] = "expanded"
    try:
        assert _expand_env("${TEST_VAR}") == "expanded"
    finally:
        os.environ.pop("TEST_VAR", None)


def test_expand_env_inline() -> None:
    os.environ["X"] = "yes"
    try:
        assert _expand_env("prefix ${X} suffix") == "prefix yes suffix"
    finally:
        os.environ.pop("X", None)


def test_expand_tilde() -> None:
    assert _expand_tilde("~/foo").endswith("foo")
    assert _expand_tilde("/abs/path") == "/abs/path"


def test_load_config_defaults(tmp_path: Path) -> None:
    """Load with no file gives defaults."""
    os.environ.pop("LOCALGPT_CONFIG", None)
    config = load_config(tmp_path / "nonexistent.toml")
    assert config.agent.default_model == "ollama/llama3"
    assert config.agent.context_window == 128_000
    assert config.memory.workspace == "~/.localgpt/workspace"
    assert config.workspace_path() == Path(_expand_tilde("~/.localgpt/workspace"))


def test_load_config_from_file(tmp_path: Path) -> None:
    toml_path = tmp_path / "config.toml"
    toml_path.write_text("""
[agent]
default_model = "openai/gpt-4o"
context_window = 64000

[memory]
workspace = "."
""")
    config = load_config(toml_path)
    assert config.agent.default_model == "openai/gpt-4o"
    assert config.agent.context_window == 64_000
    assert config.memory.workspace == "."
    assert config.workspace_path() == Path(".").resolve()


def test_workspace_path_env_override(tmp_path: Path) -> None:
    config = load_config(tmp_path / "nonexistent.toml")
    override = str(tmp_path / "custom_workspace")
    os.environ["LOCALGPT_WORKSPACE"] = override
    try:
        assert config.workspace_path() == Path(override)
    finally:
        os.environ.pop("LOCALGPT_WORKSPACE", None)
