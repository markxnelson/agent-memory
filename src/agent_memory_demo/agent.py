"""OpenAI Responses API tool-calling agent loop."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.config import DemoConfig
from agent_memory_demo.tools import (
    ToolContext,
    explain_relationships,
    find_related_case,
    get_context,
    inspect_memory_tables,
    save_memory,
    search_memory,
    update_case_state,
)


class AgentLoopError(RuntimeError):
    """Raised when the OpenAI tool-calling loop cannot complete."""


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]


ToolHandler = Callable[[ToolContext], dict[str, Any]]
ToolCallObserver = Callable[[ToolCall, dict[str, Any]], None]


def create_openai_client() -> Any:
    """Create an OpenAI client lazily so tests and CLI help stay lightweight."""

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise AgentLoopError("Missing dependency 'openai'. Run `uv sync` first.") from exc

    return OpenAI()


def run_agent_turn(
    *,
    client: Any,
    config: DemoConfig,
    tool_context: ToolContext,
    user_message: str,
    instructions: str,
    max_tool_rounds: int = 10,
    tool_call_observer: ToolCallObserver | None = None,
) -> str:
    """Run one Responses API turn, executing function tools until final text."""

    response = client.responses.create(
        model=config.openai_model,
        instructions=instructions,
        input=user_message,
        tools=OPENAI_TOOL_SCHEMAS,
    )

    for _ in range(max_tool_rounds):
        tool_calls = extract_tool_calls(response)
        if not tool_calls:
            return extract_response_text(response)

        tool_outputs = []
        for tool_call in tool_calls:
            result = dispatch_tool_call(tool_context, tool_call)
            if tool_call_observer is not None:
                tool_call_observer(tool_call, result)
            tool_outputs.append(
                {
                    "type": "function_call_output",
                    "call_id": tool_call.call_id,
                    "output": json.dumps(result, sort_keys=True),
                }
            )
        response = client.responses.create(
            model=config.openai_model,
            previous_response_id=getattr(response, "id", None),
            input=tool_outputs,
            tools=OPENAI_TOOL_SCHEMAS,
        )

    raise AgentLoopError("OpenAI tool loop exceeded the maximum number of tool rounds.")


def dispatch_tool_call(context: ToolContext, tool_call: ToolCall) -> dict[str, Any]:
    """Dispatch a parsed tool call to the local tool handler."""

    handlers = {
        "search_memory": lambda: search_memory(context, **tool_call.arguments),
        "save_memory": lambda: save_memory(context, **tool_call.arguments),
        "get_context": lambda: get_context(context, **tool_call.arguments),
        "update_case_state": lambda: update_case_state(context, **tool_call.arguments),
        "find_related_case": lambda: find_related_case(context, **tool_call.arguments),
        "explain_relationships": lambda: explain_relationships(context, **tool_call.arguments),
        "inspect_memory_tables": lambda: inspect_memory_tables(context),
    }
    handler = handlers.get(tool_call.name)
    if handler is None:
        raise AgentLoopError(f"Unknown tool call: {tool_call.name}")
    try:
        return handler()
    except TypeError as exc:
        return {
            "error": "invalid_tool_arguments",
            "tool_name": tool_call.name,
            "details": str(exc),
        }


def extract_tool_calls(response: Any) -> list[ToolCall]:
    """Extract function calls from a Responses API response."""

    calls: list[ToolCall] = []
    for item in getattr(response, "output", []) or []:
        item_type = _get(item, "type")
        if item_type not in {"function_call", "tool_call"}:
            continue
        name = _get(item, "name")
        arguments_raw = _get(item, "arguments") or "{}"
        calls.append(
            ToolCall(
                call_id=_get(item, "call_id") or _get(item, "id"),
                name=name,
                arguments=(
                    json.loads(arguments_raw) if isinstance(arguments_raw, str) else arguments_raw
                ),
            )
        )
    return calls


def extract_response_text(response: Any) -> str:
    """Extract final assistant text from a Responses API response."""

    output_text = getattr(response, "output_text", None)
    if output_text:
        return str(output_text)

    chunks: list[str] = []
    for item in getattr(response, "output", []) or []:
        for content in _get(item, "content") or []:
            text = _get(content, "text")
            if text:
                chunks.append(str(text))
    return "\n".join(chunks)


def _get(value: Any, name: str) -> Any:
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


OPENAI_TOOL_SCHEMAS = [
    {
        "type": "function",
        "name": "search_memory",
        "description": "Search scoped Oracle AI Agent Memory records.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "user_id": {"type": "string"},
                "agent_id": {"type": ["string", "null"]},
                "thread_id": {"type": ["string", "null"]},
                "exact_thread_match": {"type": "boolean"},
                "record_types": {"type": ["array", "null"], "items": {"type": "string"}},
                "max_results": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": [
                "query",
                "user_id",
                "agent_id",
                "thread_id",
                "exact_thread_match",
                "record_types",
                "max_results",
            ],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "save_memory",
        "description": "Save an explicit durable memory.",
        "parameters": {
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "user_id": {"type": "string"},
                "agent_id": {"type": ["string", "null"]},
                "thread_id": {"type": ["string", "null"]},
                "memory_id": {"type": ["string", "null"]},
            },
            "required": ["content", "user_id", "agent_id", "thread_id", "memory_id"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "get_context",
        "description": "Return an Oracle AI Agent Memory context card for a thread.",
        "parameters": {
            "type": "object",
            "properties": {"thread_id": {"type": "string"}},
            "required": ["thread_id"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "update_case_state",
        "description": "Merge a JSON patch into the app-owned support case state.",
        "parameters": {
            "type": "object",
            "properties": {
                "case_id": {"type": "string"},
                "state_patch": {
                    "type": "object",
                    "properties": {
                        "status": {"type": ["string", "null"]},
                        "next_action": {"type": ["string", "null"]},
                        "escalation_ready": {"type": ["boolean", "null"]},
                        "notes": {"type": ["string", "null"]},
                    },
                    "required": ["status", "next_action", "escalation_ready", "notes"],
                    "additionalProperties": False,
                },
            },
            "required": ["case_id", "state_patch"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "find_related_case",
        "description": (
            "Find related case-summary memories using Oracle Agent Memory "
            "similarity search."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "case_id_or_query": {"type": "string"},
                "user_id": {"type": "string"},
                "agent_id": {"type": ["string", "null"]},
                "max_results": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["case_id_or_query", "user_id", "agent_id", "max_results"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "explain_relationships",
        "description": "Explain relationship-memory paths through Oracle SQL Property Graph.",
        "parameters": {
            "type": "object",
            "properties": {"user_id": {"type": "string"}},
            "required": ["user_id"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "inspect_memory_tables",
        "description": "Inspect managed and app-owned memory tables.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
        "strict": True,
    },
]
