"""Scripted demo orchestration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import json
from typing import Any

from agent_memory_demo.agent import ToolCall, run_agent_turn
from agent_memory_demo.config import DemoConfig
from agent_memory_demo.inspect import build_inspection_report
from agent_memory_demo.output import DemoLine, render_line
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

    lines: tuple[DemoLine, ...]
    final_answer: str

    def render(self, *, color: bool = False) -> str:
        return "\n".join(render_line(line, color=color) for line in self.lines)


AgentTurnRunner = Callable[..., str]
PromptReader = Callable[[str], str]
OutputWriter = Callable[[str], None]
EventWriter = Callable[[str, str], None]


def run_scripted_demo(
    *,
    config: DemoConfig,
    connection: Any,
    memory: Any,
    openai_client: Any,
    agent_turn_runner: AgentTurnRunner = run_agent_turn,
    event_writer: EventWriter | None = None,
) -> DemoTranscript:
    """Run the deterministic demo flow against configured dependencies."""

    lines: list[DemoLine] = []

    def add(kind: str, text: str = "") -> None:
        lines.append(DemoLine(kind=kind, text=text))
        if event_writer is not None:
            event_writer(kind, text)

    add("title", "Oracle AI Agent Memory scripted demo")
    add("progress")
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    seed_companion_data(connection, config.oracle_app_table_prefix)
    add("db", "Seeded companion relational, JSON, graph, and policy data.")

    add("tool", f"Calling: memory.add_user({USER_ID!r}, ...)")
    user_profile_id = memory.add_user(
        USER_ID,
        "Alex - River House account, prefers concise updates before 10 AM.",
    )
    add("memory", f"Result: user actor profile = {user_profile_id}")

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
    add("user", f"user> {initial_messages[0]['content']}")
    add("assistant", f"assistant> {initial_messages[1]['content']}")
    thread_1.add_messages(initial_messages)
    add("progress", "Added Thread 1 messages with durable facts for automatic extraction.")
    add("memory", "Checking for auto-extracted memories...")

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
    for line in _memory_lines("Auto-extracted or searchable memories", extracted):
        add("memory", line)

    explicit_memory_id = thread_1.add_memory(
        "Alex owns a Model X router with serial RX-1942 and prefers concise morning updates.",
        memory_id="mem_alex_router_preference",
    )
    add("memory", f"Saved explicit durable memory: {explicit_memory_id}")

    add("tool", f"Calling: memory.add_agent({AGENT_ID!r}, ...)")
    memory.add_agent(
        AGENT_ID,
        "Support assistant: ask for router firmware before escalating Model X connectivity cases.",
    )
    add("memory", "Saved support-agent profile guidance.")
    seeded_memory_ids = seed_memory_records(memory)
    add(
        "memory",
        f"Seeded {len(seeded_memory_ids)} explicit case and policy memories "
        "for similarity search.",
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
    add("user", "user> Video calls are unstable again. Is this related to my earlier router issue?")
    add("progress", "Added Thread 2 follow-up message.")

    add("tool", f"Calling: memory.get_thread({THREAD_1_ID!r})")
    reopened_thread_1 = memory.get_thread(THREAD_1_ID)
    add("memory", f"Result: reopened thread id = {THREAD_1_ID}")

    add("tool", "Calling: thread_2.search(..., exact_thread_match=False)")
    broad_thread_results = thread_2.search(
        "router RX-1942 morning updates",
        exact_thread_match=False,
        max_results=3,
    )
    for line in _memory_lines(
        "Thread 2 broad thread.search results",
        _search_results_payload("router RX-1942 morning updates", broad_thread_results),
    ):
        add("memory", line)

    add("tool", "Calling: thread_2.search(..., exact_thread_match=True)")
    exact_thread_results = thread_2.search(
        "router RX-1942 morning updates",
        exact_thread_match=True,
        max_results=3,
    )
    for line in _memory_lines(
        "Thread 2 exact thread.search results",
        _search_results_payload("router RX-1942 morning updates", exact_thread_results),
    ):
        add("memory", line)

    add("tool", "Calling: memory.search(..., SearchScope(user_id='user_blair'))")
    blair_results = search_memory(
        tool_context,
        query="router RX-1942 concise updates before 10 AM",
        user_id="user_blair",
        agent_id=AGENT_ID,
        max_results=3,
    )
    for line in _memory_lines("Scope isolation search for user_blair", blair_results):
        add("memory", line)

    add("tool", "Calling: reopened_thread_1.get_context_card()")
    context_card = reopened_thread_1.get_context_card(
        max_relevant_results=3,
        max_recent_messages=3,
    )
    add("memory", f"Thread 1 context card: {_short_text(_object_content(context_card), 500)}")

    add("tool", "Calling: reopened_thread_1.get_summary()")
    summary = reopened_thread_1.get_summary()
    add("memory", f"Thread 1 summary: {_short_text(_object_content(summary), 500)}")

    similar_cases = find_related_case(
        tool_context,
        case_id_or_query="unstable video calls with packet loss on Model X router",
        user_id=USER_ID,
        agent_id=AGENT_ID,
        max_results=3,
    )
    for line in _memory_lines("Similarity search results for the follow-up case", similar_cases):
        add("memory", line)

    relationship_paths = explain_relationships(tool_context, user_id=USER_ID)
    for line in _relationship_lines("Graph relationship paths for user_alex", relationship_paths):
        add("db", line)

    def observe_tool_call(tool_call: ToolCall, result: dict[str, Any]) -> None:
        add("tool", f"tool> {tool_call.name}({_compact_json(tool_call.arguments)})")
        add("db", f"result> {_summarize_tool_result(result)}")

    final_answer = agent_turn_runner(
        client=openai_client,
        config=config,
        tool_context=tool_context,
        user_message="Video calls are unstable again. Is this related to my earlier router issue?",
        instructions=(
            f"{DEMO_INSTRUCTIONS}\n\n"
            f"Active scope: user_id={USER_ID}, agent_id={AGENT_ID}, "
            f"thread_id={THREAD_2_ID}, case_id=case_connectivity_followup_002. "
            "Use memory, similarity, relationship, and case-state tools to connect the "
            "user's follow-up to router RX-1942, prior similar cases, and the required "
            "support policy. Update the current case state with the next action."
        ),
        tool_call_observer=observe_tool_call,
    )
    add("assistant", "Final assistant answer:")
    add("assistant", final_answer)

    report = build_inspection_report(
        connection,
        memory_prefix=config.oracle_memory_table_prefix,
        app_prefix=config.oracle_app_table_prefix,
    )
    add("progress")
    for report_line in report.render().splitlines():
        add("db", report_line)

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
    event_writer: EventWriter | None = None,
) -> None:
    """Run a simple interactive assistant loop."""

    def add(kind: str, text: str) -> None:
        if event_writer is not None:
            event_writer(kind, text)
        else:
            output_writer(text)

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
    add("memory", "Saved support-agent profile guidance.")
    thread = memory.create_thread(
        thread_id=INTERACTIVE_THREAD_ID,
        user_id=USER_ID,
        agent_id=AGENT_ID,
        metadata={"demo_step": "interactive_support"},
    )
    add("progress", "Interactive Oracle AI Agent Memory demo. Type 'quit' to exit.")

    def observe_tool_call(tool_call: ToolCall, result: dict[str, Any]) -> None:
        add("tool", f"tool> {tool_call.name}({_compact_json(tool_call.arguments)})")
        add("db", f"result> {_summarize_tool_result(result)}")

    while True:
        user_message = prompt_reader("you> ").strip()
        if not user_message or user_message.lower() in {"q", "quit", "exit"}:
            add("progress", "Goodbye.")
            return

        add("user", f"user> {user_message}")
        thread.add_messages([{"role": "user", "content": user_message}])
        final_answer = agent_turn_runner(
            client=openai_client,
            config=config,
            tool_context=tool_context,
            user_message=user_message,
            instructions=_scoped_interactive_instructions(),
            tool_call_observer=observe_tool_call,
        )
        thread.add_messages([{"role": "assistant", "content": final_answer}])
        add("assistant", f"assistant> {final_answer}")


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


def _search_results_payload(query: str, results: list[Any]) -> dict[str, Any]:
    return {
        "query": query,
        "results": [_search_result_dict(result) for result in results],
    }


def _search_result_dict(result: Any) -> dict[str, Any]:
    record = getattr(result, "record", None)
    return {
        "id": getattr(result, "id", getattr(record, "id", None)),
        "record_type": getattr(record, "record_type", None),
        "content": getattr(result, "content", getattr(record, "content", None)),
    }


def _object_content(value: Any) -> str:
    return str(getattr(value, "content", value))


def _short_text(value: str, limit: int) -> str:
    value = " ".join(value.split())
    return value[:limit] + ("..." if len(value) > limit else "")


def _compact_json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _summarize_tool_result(result: dict[str, Any]) -> str:
    if "error" in result:
        return f"error={result['error']}: {result.get('details', '')}"
    if "results" in result:
        return f"{len(result.get('results') or [])} memory result(s)"
    if "paths" in result:
        return f"{len(result.get('paths') or [])} graph path(s)"
    if "table_counts" in result:
        counts = result.get("table_counts") or []
        return f"{len(counts)} table count(s)"
    if "state" in result:
        state = result.get("state") or {}
        return f"case state updated: status={state.get('status', 'unknown')}"
    if "content" in result:
        content = str(result["content"])
        return content[:160] + ("..." if len(content) > 160 else "")
    if "memory_id" in result:
        return f"saved memory_id={result['memory_id']}"
    return _compact_json(result)


def _scoped_interactive_instructions() -> str:
    return (
        f"{DEMO_INSTRUCTIONS}\n\n"
        "Active scope: user_id=user_alex, agent_id=support_agent, "
        "current thread_id=thread_interactive_support, "
        "current case_id=case_connectivity_followup_002. "
        "Use the Oracle memory and relationship tools when helpful, but keep "
        "the user's message separate from these infrastructure identifiers."
    )
