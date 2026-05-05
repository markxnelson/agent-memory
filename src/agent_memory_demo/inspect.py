"""Database inspection report helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agent_memory_demo.schema import companion_schema_names, relationship_traversal_sql
from agent_memory_demo.schema import IGNORABLE_DROP_ERROR_CODES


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
class InspectionReport:
    table_counts: tuple[TableCount, ...]
    graph_paths: tuple[tuple[str, str, str, str, str], ...]

    def render(self) -> str:
        lines = ["Oracle AI Agent Memory Demo Inspection", "", "Table row counts:"]
        for table_count in self.table_counts:
            lines.append(f"- {table_count.table_name}: {table_count.row_count}")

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
        graph_paths=tuple(_graph_paths(connection, app_prefix, user_id)),
    )


def _inspection_table_names(memory_prefix: str, app_prefix: str) -> tuple[str, ...]:
    names = companion_schema_names(app_prefix)
    managed_names = tuple(f"{memory_prefix}{base_name}".upper() for base_name in MANAGED_TABLE_BASE_NAMES)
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


def _graph_paths(
    connection: Any,
    app_prefix: str,
    user_id: str,
) -> list[tuple[str, str, str, str, str]]:
    with connection.cursor() as cursor:
        cursor.execute(relationship_traversal_sql(app_prefix), user_id=user_id)
        return [tuple(str(value) for value in row) for row in cursor.fetchall()]
