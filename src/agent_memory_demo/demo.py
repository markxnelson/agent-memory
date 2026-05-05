"""Scripted demo orchestration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.agent import run_agent_turn
from agent_memory_demo.config import DemoConfig
from agent_memory_demo.inspect import build_inspection_report
from agent_memory_demo.schema import reset_companion_schema
from agent_memory_demo.seed import seed_companion_data, seed_memory_records
from agent_memory_demo.tools import (
    ToolContext,
    explain_relationships,
    find_related_case,
    search_memory,
)


USER_ID = "user_alex"
AGENT_ID = "support_agent"
THREAD_1_ID = "thread_initial_support"
THREAD_2_ID = "thread_followup_support"
INTERACTIVE_THREAD_ID = "thread_interactive_support"

DEMO_INSTRUCTIONS = (
    "You are a support assistant. Use the available tools to retrieve and save "
    "Oracle-backed memory before answering. For the scripted demo, favor "
    "search_memory, find_related_case, get_context, explain_relationships, "
    "update_case_state, and inspect_memory_tables when they are relevant. Keep "
    "the final answer to three concise bullets."
)


@dataclass(frozen=True)
class DemoTranscript:
    """Human-readable scripted-demo transcript."""

    lines: tuple[str, ...]
    final_answer: str

    def render(self) -> str:
        return "\n".join(self.lines)


AgentTurnRunner = Callable[..., str]
PromptReader = Callable[[str], str]
OutputWriter = Callable[[str], None]


def run_scripted_demo(
    *,
    config: DemoConfig,
    connection: Any,
    memory: Any,
    openai_client: Any,
    agent_turn_runner: AgentTurnRunner = run_agent_turn,
) -> DemoTranscript:
    """Run the deterministic demo flow against configured dependencies."""

    lines: list[str] = ["Oracle AI Agent Memory scripted demo", ""]
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    seed_companion_data(connection, config.oracle_app_table_prefix)
    lines.append("Seeded companion relational, JSON, graph, and policy data.")

    thread_1 = memory.create_thread(
        thread_id=THREAD_1_ID,
        user_id=USER_ID,
        agent_id=AGENT_ID,
        metadata={"demo_step": "initial_support"},
    )
    initial_messages = [
        {
            "role": "user",
            "content": (
                "My Model X router RX-1942 keeps dropping Wi-Fi in the home office, "
                "and I prefer concise updates before 10 AM."
            ),
        },
        {
            "role": "assistant",
            "content": (
                "I will check the router history and collect firmware details before escalation."
            ),
        },
    ]
    thread_1.add_messages(initial_messages)
    lines.append("Added Thread 1 messages with durable facts for automatic extraction.")
    lines.append("Checking for auto-extracted memories...")

    tool_context = ToolContext(
        memory=memory,
        connection=connection,
        memory_prefix=config.oracle_memory_table_prefix,
        app_prefix=config.oracle_app_table_prefix,
    )
    extracted = search_memory(
        tool_context,
        query="router RX-1942 concise updates before 10 AM",
        user_id=USER_ID,
        agent_id=AGENT_ID,
        thread_id=THREAD_1_ID,
        max_results=5,
    )
    lines.extend(_memory_lines("Auto-extracted or searchable memories", extracted))

    explicit_memory_id = thread_1.add_memory(
        "Alex owns a Model X router with serial RX-1942 and prefers concise morning updates.",
        memory_id="mem_alex_router_preference",
    )
    lines.append(f"Saved explicit durable memory: {explicit_memory_id}")

    memory.add_agent(
        AGENT_ID,
        "Support assistant: ask for router firmware before escalating Model X connectivity cases.",
    )
    lines.append("Saved support-agent profile guidance.")
    seeded_memory_ids = seed_memory_records(memory)
    lines.append(
        f"Seeded {len(seeded_memory_ids)} explicit case and policy memories "
        "for similarity search."
    )

    thread_2 = memory.create_thread(
        thread_id=THREAD_2_ID,
        user_id=USER_ID,
        agent_id=AGENT_ID,
        metadata={"demo_step": "followup_support"},
    )
    thread_2.add_messages(
        [
            {
                "role": "user",
                "content": (
                    "Video calls are unstable again. Is this related to my earlier router issue?"
                ),
            }
        ]
    )
    lines.append("Added Thread 2 follow-up message.")

    similar_cases = find_related_case(
        tool_context,
        case_id_or_query="unstable video calls with packet loss on Model X router",
        user_id=USER_ID,
        agent_id=AGENT_ID,
        max_results=3,
    )
    lines.extend(_memory_lines("Similarity search results for the follow-up case", similar_cases))

    relationship_paths = explain_relationships(tool_context, user_id=USER_ID)
    lines.extend(_relationship_lines("Graph relationship paths for user_alex", relationship_paths))

    final_answer = agent_turn_runner(
        client=openai_client,
        config=config,
        tool_context=tool_context,
        user_message=(
            "Video calls are unstable again. Known scope: user_id=user_alex, "
            "agent_id=support_agent, current thread_id=thread_followup_support, "
            "current case_id=case_connectivity_followup_002. Use memory and "
            "similarity, relationship, and case-state tools to connect this to "
            "router RX-1942, Alex's preferences, prior similar cases, and the "
            "required support policy. Update the current case state with the "
            "next action, then answer with the next support step."
        ),
        instructions=DEMO_INSTRUCTIONS,
    )
    lines.append("Final assistant answer:")
    lines.append(final_answer)

    report = build_inspection_report(
        connection,
        memory_prefix=config.oracle_memory_table_prefix,
        app_prefix=config.oracle_app_table_prefix,
    )
    lines.extend(["", report.render()])

    return DemoTranscript(lines=tuple(lines), final_answer=final_answer)


def run_interactive_session(
    *,
    config: DemoConfig,
    connection: Any,
    memory: Any,
    openai_client: Any,
    prompt_reader: PromptReader,
    output_writer: OutputWriter,
    agent_turn_runner: AgentTurnRunner = run_agent_turn,
) -> None:
    """Run a simple interactive assistant loop."""

    tool_context = ToolContext(
        memory=memory,
        connection=connection,
        memory_prefix=config.oracle_memory_table_prefix,
        app_prefix=config.oracle_app_table_prefix,
    )
    memory.add_agent(
        AGENT_ID,
        "Support assistant: use Oracle-backed memory and relationships before answering.",
    )
    thread = memory.create_thread(
        thread_id=INTERACTIVE_THREAD_ID,
        user_id=USER_ID,
        agent_id=AGENT_ID,
        metadata={"demo_step": "interactive_support"},
    )
    output_writer("Interactive Oracle AI Agent Memory demo. Type 'quit' to exit.")

    while True:
        user_message = prompt_reader("you> ").strip()
        if not user_message or user_message.lower() in {"q", "quit", "exit"}:
            output_writer("Goodbye.")
            return

        thread.add_messages([{"role": "user", "content": user_message}])
        final_answer = agent_turn_runner(
            client=openai_client,
            config=config,
            tool_context=tool_context,
            user_message=_scoped_interactive_message(user_message),
            instructions=DEMO_INSTRUCTIONS,
        )
        thread.add_messages([{"role": "assistant", "content": final_answer}])
        output_writer(f"assistant> {final_answer}")


def _memory_lines(title: str, payload: dict[str, Any]) -> list[str]:
    lines = [f"{title}:"]
    results = payload.get("results") or []
    if not results:
        lines.append("- none found yet; continuing with explicit durable memories")
        return lines
    for result in results:
        lines.append(f"- [{result.get('record_type')}] {result.get('content')}")
    return lines


def _relationship_lines(title: str, payload: dict[str, Any]) -> list[str]:
    lines = [f"{title}:"]
    paths = payload.get("paths") or []
    if not paths:
        lines.append("- none found")
        return lines
    for path in paths:
        lines.append(
            "- "
            f"{path.get('user_id')} -> {path.get('account_id')} -> "
            f"{path.get('device_id')} -> {path.get('case_id')} -> {path.get('policy_id')}"
        )
    return lines


def _scoped_interactive_message(user_message: str) -> str:
    return (
        f"{user_message}\n\n"
        "Known demo scope: user_id=user_alex, agent_id=support_agent, "
        "current thread_id=thread_interactive_support, "
        "current case_id=case_connectivity_followup_002. "
        "Use the Oracle memory and relationship tools when helpful."
    )
