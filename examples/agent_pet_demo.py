#!/usr/bin/env python3
"""Minimal demo of the agent pet (Rust agent logic in Python)."""

import asyncio
from localgpt import Agent, AgentConfig
from localgpt.agent.providers import EchoProvider


async def main() -> None:
    config = AgentConfig(model="echo", context_window=4096, reserve_tokens=512)
    provider = EchoProvider(prefix="Echo: ")
    agent = Agent(config, provider, system_context="You are a helpful assistant.")

    reply = await agent.chat("Hello, agent pet!")
    print(reply)

    reply2 = await agent.chat("What did I say first?")
    print(reply2)

    print("\n--- Session export ---")
    print(agent.export_markdown()[:500] + "...")


if __name__ == "__main__":
    asyncio.run(main())
