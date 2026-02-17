"""CLI: localgpt chat (REPL)."""

from __future__ import annotations

import argparse
import asyncio
import sys


def main() -> None:
    parser = argparse.ArgumentParser(prog="localgpt", description="LocalGPT-style AI assistant")
    sub = parser.add_subparsers(dest="command", help="Command")
    chat_parser = sub.add_parser("chat", help="Chat REPL with the agent")
    serve_parser = sub.add_parser("serve", help="Run HTTP server (POST /chat)")
    serve_parser.add_argument("--config", type=str, default=None, help="Path to config TOML")
    serve_parser.add_argument("--port", type=int, default=None, help="Port (default from config)")
    serve_parser.add_argument("--bind", type=str, default=None, help="Bind address (default from config)")
    chat_parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to config TOML (default: LOCALGPT_CONFIG or ~/.localgpt/config.toml)",
    )
    chat_parser.add_argument(
        "--no-tools",
        action="store_true",
        help="Disable tools (read_file, bash, etc.)",
    )
    args = parser.parse_args()
    if args.command == "chat":
        asyncio.run(_run_chat(args))
    elif args.command == "serve":
        _run_serve(args)
    else:
        parser.print_help()
        sys.exit(0)


def _run_serve(args: argparse.Namespace) -> None:
    from pathlib import Path
    from localgpt.config import load_config
    from localgpt.server import run_server

    config_path = Path(args.config) if getattr(args, "config", None) else None
    config = load_config(config_path)
    bind = getattr(args, "bind", None) or config.server.bind
    port = getattr(args, "port", None) or config.server.port
    run_server(bind=bind, port=port)


async def _run_chat(args: argparse.Namespace) -> None:
    from pathlib import Path

    from localgpt.agent.agent import Agent
    from localgpt.agent.providers import create_provider
    from localgpt.agent.skills import build_skills_prompt, get_skills_dir, load_skills_from_dir
    from localgpt.agent.tools import create_default_tools
    from localgpt.config import load_config

    config_path = Path(args.config) if args.config else None
    config = load_config(config_path)
    workspace = config.workspace_path()
    workspace.mkdir(parents=True, exist_ok=True)

    provider = create_provider(config, config.agent.default_model)
    from localgpt.agent.agent import AgentConfig

    agent_config = AgentConfig(
        model=config.agent.default_model,
        context_window=config.agent.context_window,
        reserve_tokens=config.agent.reserve_tokens,
    )

    tools = [] if getattr(args, "no_tools", False) else create_default_tools(workspace, config.tools)
    system_parts = ["You are a helpful coding assistant. You have access to tools and the workspace."]
    skills_dir = get_skills_dir(config)
    if skills_dir:
        skills = load_skills_from_dir(skills_dir)
        if skills:
            system_parts.append(build_skills_prompt(skills))
    system_context = "\n\n".join(system_parts)

    agent = Agent(
        agent_config,
        provider,
        system_context=system_context,
        tools=tools,
    )
    print(f"Model: {config.agent.default_model} | Workspace: {workspace}")
    print("Type a message and press Enter. Empty line or Ctrl+D to exit.")
    print()
    while True:
        try:
            line = input("You: ").strip()
        except EOFError:
            break
        if not line:
            continue
        try:
            reply = await agent.chat(line)
            print(f"Assistant: {reply}")
        except KeyboardInterrupt:
            print("\nInterrupted.")
            continue
        except Exception as e:
            print(f"Error: {e}")
        print()
    print("Bye.")
