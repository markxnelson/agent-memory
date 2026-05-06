"""Database inspection report helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.schema import (
    IGNORABLE_DROP_ERROR_CODES,
    companion_schema_names,
    relationship_traversal_sql,
)

MANAGED_TABLE_BASE_NAMES = (
    "THREAD",
    "ACTOR_PROFILE",
    "MESSAGE",
    "MEMORY",
    "RECORD_CHUNKS",
)


@dataclass(frozen=True)
class TableCount:
    table_name: str
    row_count: int


@dataclass(frozen=True)
class VectorStorageEvidence:
    table_name: str
    row_count: int
    vector_columns: tuple[str, ...]
    vector_indexes: tuple[str, ...]


@dataclass(frozen=True)
class CaseState:
    case_id: str
    title: str
    status: str
    next_action: str
    escalation_ready: bool | None


@dataclass(frozen=True)
class InspectionReport:
    table_counts: tuple[TableCount, ...]
    case_states: tuple[CaseState, ...]
    graph_paths: tuple[tuple[str, str, str, str, str], ...]

    def render(self) -> str:
        lines = ["Oracle AI Agent Memory Demo Inspection", "", "Table row counts:"]
        for table_count in self.table_counts:
            lines.append(f"- {table_count.table_name}: {table_count.row_count}")

        lines.extend(["", "Support case JSON state:"])
        if not self.case_states:
            lines.append("- none")
        for case_state in self.case_states:
            escalation = (
                "unknown"
                if case_state.escalation_ready is None
                else str(case_state.escalation_ready).lower()
            )
            lines.append(
                "- "
                f"{case_state.case_id} ({case_state.title}): {case_state.status}; "
                f"next_action={case_state.next_action}; "
                f"escalation_ready={escalation}"
            )

        lines.extend(["", "Relationship paths:"])
        if not self.graph_paths:
            lines.append("- none")
        for user_id, account_id, device_id, case_id, policy_id in self.graph_paths:
            lines.append(f"- {user_id} -> {account_id} -> {device_id} -> {case_id} -> {policy_id}")

        return "\n".join(lines)


def build_inspection_report(
    connection: Any,
    *,
    memory_prefix: str,
    app_prefix: str,
    user_id: str = "user_alex",
) -> InspectionReport:
    """Build an inspection report from managed and app-owned demo tables."""

    table_names = _inspection_table_names(memory_prefix, app_prefix)
    return InspectionReport(
        table_counts=tuple(_table_count(connection, table_name) for table_name in table_names),
        case_states=tuple(_case_states(connection, app_prefix)),
        graph_paths=tuple(_graph_paths(connection, app_prefix, user_id)),
    )


def build_vector_storage_evidence(connection: Any, *, memory_prefix: str) -> VectorStorageEvidence:
    """Return Oracle metadata evidence for Agent Memory vector-backed chunks."""

    table_name = f"{memory_prefix}RECORD_CHUNKS".upper()
    return VectorStorageEvidence(
        table_name=table_name,
        row_count=_table_count(connection, table_name).row_count,
        vector_columns=tuple(_vector_columns(connection, table_name)),
        vector_indexes=tuple(_vector_indexes(connection, table_name)),
    )


def _inspection_table_names(memory_prefix: str, app_prefix: str) -> tuple[str, ...]:
    names = companion_schema_names(app_prefix)
    managed_names = tuple(
        f"{memory_prefix}{base_name}".upper() for base_name in MANAGED_TABLE_BASE_NAMES
    )
    return (
        *managed_names,
        names.customer,
        names.device,
        names.support_case,
        names.policy,
        names.graph_vertex,
        names.graph_edge,
    )


def _table_count(connection: Any, table_name: str) -> TableCount:
    with connection.cursor() as cursor:
        try:
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            row = cursor.fetchone()
        except Exception as exc:
            if any(code in str(exc) for code in IGNORABLE_DROP_ERROR_CODES):
                return TableCount(table_name=table_name, row_count=0)
            raise

    return TableCount(table_name=table_name, row_count=int(row[0]) if row else 0)


def _vector_columns(connection: Any, table_name: str) -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT column_name
            FROM user_tab_columns
            WHERE table_name = :table_name
              AND data_type = 'VECTOR'
            ORDER BY column_id
            """,
            table_name=table_name,
        )
        return [str(row[0]) for row in cursor.fetchall()]


def _vector_indexes(connection: Any, table_name: str) -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT index_name
            FROM user_indexes
            WHERE table_name = :table_name
              AND (index_type LIKE 'VECTOR%' OR index_name LIKE '%VEC%')
            ORDER BY index_name
            """,
            table_name=table_name,
        )
        return [str(row[0]) for row in cursor.fetchall()]


def _graph_paths(
    connection: Any,
    app_prefix: str,
    user_id: str,
) -> list[tuple[str, str, str, str, str]]:
    with connection.cursor() as cursor:
        cursor.execute(relationship_traversal_sql(app_prefix), user_id=user_id)
        return [tuple(str(value) for value in row) for row in cursor.fetchall()]


def _case_states(connection: Any, app_prefix: str) -> list[CaseState]:
    names = companion_schema_names(app_prefix)
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT case_id, title, JSON_SERIALIZE(state_json RETURNING CLOB)
            FROM {names.support_case}
            ORDER BY case_id
            """
        )
        rows = cursor.fetchall()

    case_states: list[CaseState] = []
    for case_id, title, state_json in rows:
        state = _json_object(state_json)
        case_states.append(
            CaseState(
                case_id=str(case_id),
                title=str(title),
                status=str(state.get("status", "unknown")),
                next_action=str(state.get("next_action", "unknown")),
                escalation_ready=_optional_bool(state.get("escalation_ready")),
            )
        )
    return case_states


def _json_object(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "read"):
        value = value.read()
    if not value:
        return {}
    parsed = json.loads(str(value))
    return parsed if isinstance(parsed, dict) else {}


def _optional_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    if isinstance(value, str):
        lowered = value.lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
    return bool(value)
