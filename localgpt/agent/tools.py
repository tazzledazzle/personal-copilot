"""
Agent tools: read_file, write_file, edit_file, bash, search, web_fetch.

Aligned with Rust ../localgpt/src/agent/tools.rs. Tools are sandboxed to workspace.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

PROTECTED_FILES = {"MEMORY.md", "HEARTBEAT.md", "SOUL.md", "LocalGPT.md"}


@runtime_checkable
class Tool(Protocol):
    """Protocol for agent tools."""

    def name(self) -> str:
        ...

    def schema(self) -> dict[str, Any]:
        """OpenAI-style function schema: name, description, parameters (JSON Schema)."""
        ...

    async def execute(self, arguments: str) -> str:
        ...


def _resolve_path(workspace: Path, path_str: str) -> Path:
    """Resolve path relative to workspace; expand ~."""
    s = path_str.strip()
    if s.startswith("~"):
        s = os.path.expanduser(s)
    p = Path(s)
    if not p.is_absolute():
        p = workspace / p
    return p.resolve()


def _under_workspace(workspace: Path, resolved: Path) -> bool:
    try:
        resolved.resolve().relative_to(workspace.resolve())
        return True
    except ValueError:
        return False


def _is_protected(path: Path, workspace: Path) -> bool:
    try:
        rel = path.resolve().relative_to(workspace.resolve())
        return rel.name in PROTECTED_FILES
    except ValueError:
        return True


class ReadFileTool:
    """Read file contents with optional offset/limit."""

    def __init__(self, workspace: Path):
        self._workspace = workspace.resolve()

    def name(self) -> str:
        return "read_file"

    def schema(self) -> dict[str, Any]:
        return {
            "name": "read_file",
            "description": "Read the contents of a file",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file (relative to workspace or absolute)"},
                    "offset": {"type": "integer", "description": "Line number to start (0-indexed)"},
                    "limit": {"type": "integer", "description": "Max lines to read"},
                },
                "required": ["path"],
            },
        }

    async def execute(self, arguments: str) -> str:
        args = json.loads(arguments)
        path = _resolve_path(self._workspace, args["path"])
        if not _under_workspace(self._workspace, path):
            return f"Error: path not under workspace: {path}"
        if not path.exists():
            return f"Error: file not found: {path}"
        if not path.is_file():
            return f"Error: not a file: {path}"
        content = path.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines()
        offset = int(args.get("offset", 0))
        limit = args.get("limit")
        if limit is not None:
            limit = int(limit)
        start = min(offset, len(lines))
        end = start + limit if limit is not None else len(lines)
        end = min(end, len(lines))
        selected = lines[start:end]
        return "\n".join(f"{start + i + 1:4}\t{line}" for i, line in enumerate(selected))


class WriteFileTool:
    """Write content to a file (creates or overwrites)."""

    def __init__(self, workspace: Path):
        self._workspace = workspace.resolve()

    def name(self) -> str:
        return "write_file"

    def schema(self) -> dict[str, Any]:
        return {
            "name": "write_file",
            "description": "Write content to a file (creates or overwrites)",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file"},
                    "content": {"type": "string", "description": "Content to write"},
                },
                "required": ["path", "content"],
            },
        }

    async def execute(self, arguments: str) -> str:
        args = json.loads(arguments)
        path = _resolve_path(self._workspace, args["path"])
        if not _under_workspace(self._workspace, path):
            return f"Error: path not under workspace: {path}"
        if _is_protected(path, self._workspace):
            return f"Error: cannot write to protected file: {path.name}"
        content = args["content"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return f"Successfully wrote {len(content)} bytes to {path}"


class EditFileTool:
    """Edit file by replacing old_string with new_string."""

    def __init__(self, workspace: Path):
        self._workspace = workspace.resolve()

    def name(self) -> str:
        return "edit_file"

    def schema(self) -> dict[str, Any]:
        return {
            "name": "edit_file",
            "description": "Edit a file by replacing old_string with new_string",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file"},
                    "old_string": {"type": "string", "description": "The text to replace"},
                    "new_string": {"type": "string", "description": "The replacement text"},
                    "replace_all": {"type": "boolean", "description": "Replace all occurrences (default: false)"},
                },
                "required": ["path", "old_string", "new_string"],
            },
        }

    async def execute(self, arguments: str) -> str:
        args = json.loads(arguments)
        path = _resolve_path(self._workspace, args["path"])
        if not _under_workspace(self._workspace, path):
            return f"Error: path not under workspace: {path}"
        if _is_protected(path, self._workspace):
            return f"Error: cannot edit protected file: {path.name}"
        if not path.exists():
            return f"Error: file not found: {path}"
        content = path.read_text(encoding="utf-8", errors="replace")
        old = args["old_string"]
        new = args["new_string"]
        replace_all = bool(args.get("replace_all", False))
        if replace_all:
            count = content.count(old)
            new_content = content.replace(old, new)
        else:
            if old not in content:
                return "Error: old_string not found in file"
            count = 1
            new_content = content.replace(old, new, 1)
        path.write_text(new_content, encoding="utf-8")
        return f"Replaced {count} occurrence(s) in {path}"


class BashTool:
    """Execute a bash command (sandboxed by allowlist)."""

    def __init__(self, workspace: Path, timeout_ms: int = 30_000, allowlist: list[str] | None = None):
        self._workspace = workspace.resolve()
        self._timeout_ms = timeout_ms
        self._allowlist = allowlist or []

    def name(self) -> str:
        return "bash"

    def schema(self) -> dict[str, Any]:
        return {
            "name": "bash",
            "description": "Execute a bash command and return the output",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "The bash command to execute"},
                },
                "required": ["command"],
            },
        }

    def _allowed(self, command: str) -> bool:
        if not self._allowlist:
            return True
        cmd_first = command.strip().split()[0] if command.strip() else ""
        for pattern in self._allowlist:
            if re.match(pattern, command.strip()) or cmd_first == pattern:
                return True
        return False

    async def execute(self, arguments: str) -> str:
        args = json.loads(arguments)
        command = args.get("command", "")
        if not command:
            return "Error: missing command"
        if not self._allowed(command):
            return f"Error: command not in allowlist: {command[:60]}..."
        timeout_sec = self._timeout_ms / 1000.0
        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(self._workspace),
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=timeout_sec,
            )
            out = stdout.decode("utf-8", errors="replace")
            err = stderr.decode("utf-8", errors="replace")
            if err:
                out = out + "\n" + err
            if not out.strip():
                return f"Command completed with exit code {proc.returncode}"
            return out
        except asyncio.TimeoutError:
            return f"Error: command timed out after {timeout_sec}s"
        except Exception as e:
            return f"Error: {e}"


class SearchTool:
    """Search in repo using ripgrep or fallback to grep."""

    def __init__(self, workspace: Path):
        self._workspace = workspace.resolve()
        self._rg = shutil.which("rg")

    def name(self) -> str:
        return "search"

    def schema(self) -> dict[str, Any]:
        return {
            "name": "search",
            "description": "Search for text in the repository (lexical search)",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query (regex supported with rg)"},
                    "path": {"type": "string", "description": "Limit to path/glob (optional)"},
                    "limit": {"type": "integer", "description": "Max results (default: 20)"},
                },
                "required": ["query"],
            },
        }

    async def execute(self, arguments: str) -> str:
        args = json.loads(arguments)
        query = args.get("query", "")
        if not query:
            return "Error: missing query"
        path_filter = args.get("path", ".")
        limit = int(args.get("limit", 20))
        if self._rg:
            cmd = [
                self._rg,
                "-n",
                "--no-heading",
                query,
                path_filter,
            ]
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(self._workspace),
                )
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30.0)
                lines = stdout.decode("utf-8", errors="replace").strip().splitlines()[:limit]
                if not lines:
                    return "No results found"
                return "\n".join(lines)
            except Exception as e:
                return f"Error: {e}"
        # Fallback: simple grep in Python
        pattern = re.compile(re.escape(query), re.IGNORECASE)
        results: list[str] = []
        for p in self._workspace.rglob("*"):
            if not p.is_file() or results and len(results) >= limit:
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
                for i, line in enumerate(text.splitlines(), 1):
                    if pattern.search(line):
                        rel = p.relative_to(self._workspace)
                        results.append(f"{rel}:{i}:{line.strip()}")
                        if len(results) >= limit:
                            break
            except (OSError, UnicodeDecodeError):
                continue
        return "\n".join(results) if results else "No results found"


class WebFetchTool:
    """Fetch content from a URL."""

    def __init__(self, max_bytes: int = 10_000):
        self._max_bytes = max_bytes

    def name(self) -> str:
        return "web_fetch"

    def schema(self) -> dict[str, Any]:
        return {
            "name": "web_fetch",
            "description": "Fetch content from a URL",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The URL to fetch"},
                },
                "required": ["url"],
            },
        }

    async def execute(self, arguments: str) -> str:
        import httpx

        args = json.loads(arguments)
        url = args.get("url", "")
        if not url:
            return "Error: missing url"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url, headers={"User-Agent": "personal-copilot/0.1"})
                resp.raise_for_status()
                body = resp.text
        except Exception as e:
            return f"Error: {e}"
        if len(body) > self._max_bytes:
            body = body[: self._max_bytes] + f"\n\n[Truncated, {len(body)} bytes total]"
        return f"Status: {resp.status_code}\n\n{body}"


class ApplyPatchTool:
    """Apply a unified diff (patch) under the workspace."""

    def __init__(self, workspace: Path):
        self._workspace = workspace.resolve()

    def name(self) -> str:
        return "apply_patch"

    def schema(self) -> dict[str, Any]:
        return {
            "name": "apply_patch",
            "description": "Apply a unified diff (patch) to files in the workspace. Pass the full patch text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "patch": {"type": "string", "description": "Unified diff text to apply"},
                },
                "required": ["patch"],
            },
        }

    async def execute(self, arguments: str) -> str:
        args = json.loads(arguments)
        patch_text = args.get("patch", "")
        if not patch_text.strip():
            return "Error: missing patch"
        if ".." in patch_text and re.search(r"\.\./", patch_text):
            return "Error: patch may not reference paths outside workspace"
        patch_cmd = shutil.which("patch")
        if not patch_cmd:
            return "Error: patch command not found (install patch to use apply_patch)"
        tmp = self._workspace / ".patch_tmp.txt"
        try:
            tmp.write_text(patch_text, encoding="utf-8")
            proc = await asyncio.create_subprocess_exec(
                patch_cmd,
                "-p1",
                "--forward",
                "--input", str(tmp),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(self._workspace),
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30.0)
            out = stdout.decode("utf-8", errors="replace")
            err = stderr.decode("utf-8", errors="replace")
            if proc.returncode != 0:
                return f"Error: patch failed\n{err or out}"
            return (out + "\n" + err).strip() or "Patch applied successfully."
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)


def create_default_tools(workspace: Path, tools_config: Any) -> list[Tool]:
    """Create default tool instances from workspace and config."""
    timeout_ms = getattr(tools_config, "bash_timeout_ms", 30_000)
    web_max = getattr(tools_config, "web_fetch_max_bytes", 10_000)
    allowlist = getattr(tools_config, "bash_allowlist", []) or []
    return [
        ReadFileTool(workspace),
        WriteFileTool(workspace),
        EditFileTool(workspace),
        BashTool(workspace, timeout_ms=timeout_ms, allowlist=allowlist),
        SearchTool(workspace),
        WebFetchTool(max_bytes=web_max),
        ApplyPatchTool(workspace),
    ]
