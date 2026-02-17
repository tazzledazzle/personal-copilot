"""Tests for agent tools."""

import json
from pathlib import Path

import pytest

from localgpt.agent.tools import (
    ReadFileTool,
    WriteFileTool,
    EditFileTool,
    SearchTool,
    create_default_tools,
    _under_workspace,
)


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "a").write_text("line1\nline2\nline3\n")
    (tmp_path / "b").write_text("hello world\n")
    return tmp_path


@pytest.fixture
def read_tool(workspace: Path) -> ReadFileTool:
    return ReadFileTool(workspace)


@pytest.mark.asyncio
async def test_read_file_full(read_tool: ReadFileTool, workspace: Path) -> None:
    out = await read_tool.execute(json.dumps({"path": "a"}))
    assert "line1" in out
    assert "line2" in out


@pytest.mark.asyncio
async def test_read_file_offset_limit(read_tool: ReadFileTool) -> None:
    out = await read_tool.execute(json.dumps({"path": "a", "offset": 1, "limit": 1}))
    assert "line2" in out
    assert "line1" not in out


@pytest.mark.asyncio
async def test_read_file_outside_workspace(read_tool: ReadFileTool) -> None:
    out = await read_tool.execute(json.dumps({"path": "/etc/passwd"}))
    assert "not under workspace" in out or "Error" in out


@pytest.mark.asyncio
async def test_write_file(workspace: Path) -> None:
    tool = WriteFileTool(workspace)
    out = await tool.execute(json.dumps({"path": "new.txt", "content": "written"}))
    assert "Successfully" in out
    assert (workspace / "new.txt").read_text() == "written"


@pytest.mark.asyncio
async def test_edit_file(workspace: Path) -> None:
    tool = EditFileTool(workspace)
    out = await tool.execute(
        json.dumps({"path": "b", "old_string": "world", "new_string": "earth"})
    )
    assert "Replaced" in out
    assert (workspace / "b").read_text() == "hello earth\n"


@pytest.mark.asyncio
async def test_search_tool(workspace: Path) -> None:
    tool = SearchTool(workspace)
    out = await tool.execute(json.dumps({"query": "line2", "limit": 5}))
    assert "line2" in out or "No results" in out


def test_create_default_tools(workspace: Path) -> None:
    class ToolsConfig:
        bash_timeout_ms = 30000
        web_fetch_max_bytes = 10000
        bash_allowlist = []

    tools = create_default_tools(workspace, ToolsConfig())
    names = [t.name() for t in tools]
    assert "read_file" in names
    assert "write_file" in names
    assert "search" in names
    assert "web_fetch" in names
    assert "apply_patch" in names


def test_under_workspace(workspace: Path) -> None:
    assert _under_workspace(workspace, workspace / "a")
    assert not _under_workspace(workspace, Path("/etc/passwd"))
