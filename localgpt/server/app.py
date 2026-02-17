"""
Minimal HTTP server: POST /chat with JSON {"message": "..."} returns {"reply": "..."}.

Uses stdlib http.server. Run with: localgpt serve (or python -m localgpt.server.app).
"""

from __future__ import annotations

import asyncio
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any


def _create_agent():  # noqa: ANN202

    from localgpt.agent.agent import Agent, AgentConfig
    from localgpt.agent.providers import create_provider
    from localgpt.agent.skills import build_skills_prompt, get_skills_dir, load_skills_from_dir
    from localgpt.agent.tools import create_default_tools
    from localgpt.config import load_config

    config = load_config()
    workspace = config.workspace_path()
    workspace.mkdir(parents=True, exist_ok=True)
    provider = create_provider(config, config.agent.default_model)
    agent_config = AgentConfig(
        model=config.agent.default_model,
        context_window=config.agent.context_window,
        reserve_tokens=config.agent.reserve_tokens,
    )
    tools = create_default_tools(workspace, config.tools)
    system_parts = ["You are a helpful coding assistant with access to tools and the workspace."]
    skills_dir = get_skills_dir(config)
    if skills_dir:
        skills = load_skills_from_dir(skills_dir)
        if skills:
            system_parts.append(build_skills_prompt(skills))
    system_context = "\n\n".join(system_parts)
    return Agent(agent_config, provider, system_context=system_context, tools=tools)


_agent: Any = None


def _get_agent():  # noqa: ANN202
    global _agent
    if _agent is None:
        _agent = _create_agent()
    return _agent


def _run_async(coro: Any) -> Any:
    return asyncio.run(coro)


class ChatHandler(BaseHTTPRequestHandler):
    """Handle POST /chat."""

    def do_POST(self) -> None:
        if self.path == "/chat" or self.path == "/chat/":
            self._handle_chat()
        else:
            self.send_error(404)

    def _handle_chat(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            data = json.loads(body)
            message = data.get("message", "")
        except (ValueError, json.JSONDecodeError, KeyError):
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Invalid JSON or missing 'message'"}).encode())
            return
        try:
            agent = _get_agent()
            reply = _run_async(agent.chat(message))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"reply": reply}).encode())
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())

    def log_message(self, format: str, *args: Any) -> None:
        pass


def run_server(bind: str = "127.0.0.1", port: int = 31327) -> None:
    server = HTTPServer((bind, port), ChatHandler)
    print(f"Server at http://{bind}:{port} (POST /chat)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    from localgpt.config import load_config

    config = load_config()
    run_server(config.server.bind, config.server.port)
    sys.exit(0)
