"""Tool handlers exposed to the OpenAI agent loop."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.inspect import build_inspection_report
from agent_memory_demo.schema import companion_schema_names, relationship_traversal_sql


@dataclass(frozen=True)
class ToolContext:
    """Dependencies shared by tool handlers."""

    memory: Any
    connection: Any
    memory_prefix: str
    app_prefix: str


def search_memory(
    context: ToolContext,
    *,
    query: str,
    user_id: str,
    agent_id: str | None = None,
    thread_id: str | None = None,
    exact_thread_match: bool = False,
    record_types: list[str] | None = None,
    max_results: int = 5,
) -> dict[str, Any]:
    """Search Oracle AI Agent Memory and return JSON-serializable results."""

    scope = _search_scope(
        user_id=user_id,
        agent_id=agent_id,
        thread_id=thread_id,
        exact_thread_match=exact_thread_match,
    )
    search_kwargs: dict[str, Any] = {
        "query": query,
        "scope": scope,
        "max_results": max_results,
    }
    if record_types is not None:
        search_kwargs["record_types"] = record_types

    results = context.memory.search(**search_kwargs)
    return {
        "query": query,
        "results": [_serialize_search_result(result) for result in results],
    }


def save_memory(
    context: ToolContext,
    *,
    content: str,
    user_id: str,
    agent_id: str | None = None,
    thread_id: str | None = None,
    memory_id: str | None = None,
) -> dict[str, Any]:
    """Save an explicit durable memory."""

    saved_id = context.memory.add_memory(
        content,
        user_id=user_id,
        agent_id=agent_id,
        thread_id=thread_id,
        memory_id=memory_id,
    )
    return {"memory_id": saved_id, "content": content}


def get_context(context: ToolContext, *, thread_id: str) -> dict[str, Any]:
    """Return a thread context card."""

    thread = context.memory.get_thread(thread_id)
    context_card = thread.get_context_card()
    return {
        "thread_id": thread_id,
        "content": getattr(context_card, "content", str(context_card)),
    }


def update_case_state(
    context: ToolContext,
    *,
    case_id: str,
    state_patch: dict[str, Any],
) -> dict[str, Any]:
    """Merge a JSON state patch into an app-owned support case."""

    names = companion_schema_names(context.app_prefix)
    clean_state_patch = _without_null_values(state_patch)
    with context.connection.cursor() as cursor:
        cursor.execute(
            f"""
            UPDATE {names.support_case}
            SET state_json = JSON_MERGEPATCH(state_json, :state_patch)
            WHERE case_id = :case_id
            """,
            state_patch=_json(clean_state_patch),
            case_id=case_id,
        )
    _commit(context.connection)
    updated_state = _fetch_case_state(context.connection, names.support_case, case_id)
    return {"case_id": case_id, "state": updated_state}


def find_related_case(
    context: ToolContext,
    *,
    case_id_or_query: str,
    user_id: str,
    agent_id: str | None = None,
    max_results: int = 5,
) -> dict[str, Any]:
    """Find related case memories using Oracle Agent Memory similarity search.

    The companion case table remains the relational source of truth. This tool
    intentionally searches explicit case-summary memories so the demo can show
    vector-backed semantic retrieval over Oracle Agent Memory record chunks.
    """

    return search_memory(
        context,
        query=case_id_or_query,
        user_id=user_id,
        agent_id=agent_id,
        record_types=["memory", "fact", "preference"],
        max_results=max_results,
    )


def explain_relationships(context: ToolContext, *, user_id: str = "user_alex") -> dict[str, Any]:
    """Explain relationship-memory paths through Oracle SQL Property Graph."""

    with context.connection.cursor() as cursor:
        cursor.execute(relationship_traversal_sql(context.app_prefix), user_id=user_id)
        rows = cursor.fetchall()

    return {
        "paths": [
            {
                "user_id": row[0],
                "account_id": row[1],
                "device_id": row[2],
                "case_id": row[3],
                "policy_id": row[4],
            }
            for row in rows
        ]
    }


def inspect_memory_tables(context: ToolContext) -> dict[str, Any]:
    """Return table counts and graph paths for the demo database."""

    report = build_inspection_report(
        context.connection,
        memory_prefix=context.memory_prefix,
        app_prefix=context.app_prefix,
    )
    return {
        "table_counts": [
            {"table_name": count.table_name, "row_count": count.row_count}
            for count in report.table_counts
        ],
        "case_states": [
            {
                "case_id": case_state.case_id,
                "title": case_state.title,
                "status": case_state.status,
                "next_action": case_state.next_action,
                "escalation_ready": case_state.escalation_ready,
            }
            for case_state in report.case_states
        ],
        "graph_paths": [
            {
                "user_id": row[0],
                "account_id": row[1],
                "device_id": row[2],
                "case_id": row[3],
                "policy_id": row[4],
            }
            for row in report.graph_paths
        ],
    }


def _search_scope(
    *,
    user_id: str,
    agent_id: str | None,
    thread_id: str | None,
    exact_thread_match: bool,
) -> Any:
    try:
        from oracleagentmemory.apis.searchscope import SearchScope
    except ImportError:
        return {
            "user_id": user_id,
            "agent_id": agent_id,
            "thread_id": thread_id,
            "exact_thread_match": exact_thread_match,
        }

    return SearchScope(
        user_id=user_id,
        agent_id=agent_id,
        thread_id=thread_id,
        exact_thread_match=exact_thread_match,
    )


def _serialize_search_result(result: Any) -> dict[str, Any]:
    record = getattr(result, "record", None)
    return {
        "id": getattr(result, "id", getattr(record, "id", None)),
        "record_type": getattr(record, "record_type", None),
        "content": getattr(result, "content", getattr(record, "content", None)),
        "thread_id": getattr(record, "thread_id", None),
        "user_id": getattr(record, "user_id", None),
        "agent_id": getattr(record, "agent_id", None),
    }


def _fetch_case_state(connection: Any, table_name: str, case_id: str) -> dict[str, Any]:
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT JSON_SERIALIZE(state_json RETURNING CLOB)
            FROM {table_name}
            WHERE case_id = :case_id
            """,
            case_id=case_id,
        )
        row = cursor.fetchone()
    if not row or not row[0]:
        return {}
    value = row[0]
    if isinstance(value, dict):
        return value
    if hasattr(value, "read"):
        value = value.read()
    parsed = json.loads(str(value))
    return parsed if isinstance(parsed, dict) else {}


def _json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _without_null_values(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if item is not None}


def _commit(connection: Any) -> None:
    commit = getattr(connection, "commit", None)
    if callable(commit):
        commit()
