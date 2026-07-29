"""YOUR AGENT — this is the file you write for HW1.

`langgraph dev` and the grader import `make_graph` from this file: keep the name
and the async signature. Everything *inside* is yours — the prompt, the logic,
custom middleware, retries, human-in-the-loop — as long as `make_graph()` returns
a runnable graph. The common code (`model.py`, `tools_loader.py`, `schedule_mcp/`)
is given and must not be changed.

Fill this in by following lectures/lekciya-02-pervyj-agent.md and
praktika_1/README.md.
"""

from __future__ import annotations

from langchain.agents import create_agent

from course_context import build_system_prompt
from model import build_model
from tools_loader import load_tools

# Step 3a — правила поведения. Обёртка build_system_prompt добавляет фиксированные
# «сейчас» и границы учебной недели (см. course_context.py) — используйте её.
BASE_PROMPT = """You are a scheduling assistant.
Read the calendar before you book. To meet someone, find a slot free for everyone.
Always call a tool to act; never say a meeting is booked without an OK from the tool.
Always reply to the user in Russian.
"""
SYSTEM_PROMPT = build_system_prompt(BASE_PROMPT)


async def make_graph():
    # Step 3b — load the given calendar tools (an MCP server over stdio).
    tools = await load_tools()

    # Step 3c — assemble the agent. This one line is enough to start; you are free
    # to go further (custom logic, middleware) as long as you return a graph.
    return create_agent(build_model(), tools, system_prompt=SYSTEM_PROMPT)
