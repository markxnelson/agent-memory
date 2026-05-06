"""App-owned companion schema helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,127}$")


class SchemaError(ValueError):
    """Raised when app-owned schema names are invalid."""


IGNORABLE_DROP_ERROR_CODES = ("ORA-00942", "ORA-04043", "ORA-42421")


@dataclass(frozen=True)
class CompanionSchemaNames:
    """Resolved app-owned table and graph names."""

    customer: str
    device: str
    support_case: str
    policy: str
    graph_vertex: str
    graph_edge: str
    graph_edge_source_idx: str
    graph_edge_target_idx: str
    property_graph: str


def companion_schema_names(prefix: str) -> CompanionSchemaNames:
    """Return validated companion schema object names for a prefix."""

    _validate_identifier(prefix.rstrip("_"), "ORACLE_APP_TABLE_PREFIX base")
    return CompanionSchemaNames(
        customer=_resolve_name(prefix, "CUSTOMER"),
        device=_resolve_name(prefix, "DEVICE"),
        support_case=_resolve_name(prefix, "CASE"),
        policy=_resolve_name(prefix, "POLICY"),
        graph_vertex=_resolve_name(prefix, "GRAPH_VERTEX"),
        graph_edge=_resolve_name(prefix, "GRAPH_EDGE"),
        graph_edge_source_idx=_resolve_name(prefix, "GRAPH_EDGE_SRC_REL_IX"),
        graph_edge_target_idx=_resolve_name(prefix, "GRAPH_EDGE_TGT_REL_IX"),
        property_graph=_resolve_name(prefix, "PROPERTY_GRAPH"),
    )


def create_companion_schema_sql(prefix: str) -> list[str]:
    """Return DDL for the app-owned companion schema."""

    names = companion_schema_names(prefix)
    return [
        f"""
        CREATE TABLE {names.customer} (
          customer_id VARCHAR2(128) PRIMARY KEY,
          display_name VARCHAR2(256) NOT NULL,
          metadata_json JSON
        )
        """,
        f"""
        CREATE TABLE {names.device} (
          device_id VARCHAR2(128) PRIMARY KEY,
          customer_id VARCHAR2(128) NOT NULL,
          model VARCHAR2(128) NOT NULL,
          serial_number VARCHAR2(128) NOT NULL,
          metadata_json JSON,
          CONSTRAINT {names.device}_CUSTOMER_FK FOREIGN KEY (customer_id)
            REFERENCES {names.customer}(customer_id)
        )
        """,
        f"""
        CREATE TABLE {names.support_case} (
          case_id VARCHAR2(128) PRIMARY KEY,
          customer_id VARCHAR2(128) NOT NULL,
          device_id VARCHAR2(128),
          title VARCHAR2(512) NOT NULL,
          state_json JSON,
          CONSTRAINT {names.support_case}_CUSTOMER_FK FOREIGN KEY (customer_id)
            REFERENCES {names.customer}(customer_id),
          CONSTRAINT {names.support_case}_DEVICE_FK FOREIGN KEY (device_id)
            REFERENCES {names.device}(device_id)
        )
        """,
        f"""
        CREATE TABLE {names.policy} (
          policy_id VARCHAR2(128) PRIMARY KEY,
          title VARCHAR2(512) NOT NULL,
          content CLOB NOT NULL,
          metadata_json JSON
        )
        """,
        f"""
        CREATE TABLE {names.graph_vertex} (
          vertex_id VARCHAR2(128) PRIMARY KEY,
          vertex_type VARCHAR2(64) NOT NULL,
          label VARCHAR2(512) NOT NULL,
          metadata_json JSON
        )
        """,
        f"""
        CREATE TABLE {names.graph_edge} (
          edge_id VARCHAR2(128) PRIMARY KEY,
          source_vertex_id VARCHAR2(128) NOT NULL,
          target_vertex_id VARCHAR2(128) NOT NULL,
          relationship_type VARCHAR2(64) NOT NULL,
          metadata_json JSON,
          CONSTRAINT {names.graph_edge}_SOURCE_FK FOREIGN KEY (source_vertex_id)
            REFERENCES {names.graph_vertex}(vertex_id),
          CONSTRAINT {names.graph_edge}_TARGET_FK FOREIGN KEY (target_vertex_id)
            REFERENCES {names.graph_vertex}(vertex_id)
        )
        """,
        f"""
        CREATE INDEX {names.graph_edge_source_idx}
          ON {names.graph_edge} (source_vertex_id, relationship_type)
        """,
        f"""
        CREATE INDEX {names.graph_edge_target_idx}
          ON {names.graph_edge} (target_vertex_id, relationship_type)
        """,
        create_property_graph_sql(prefix),
    ]


def create_companion_schema(connection: Any, prefix: str) -> None:
    """Create the app-owned companion schema objects."""

    _execute_statements(connection, create_companion_schema_sql(prefix))
    _commit(connection)


def reset_companion_schema(connection: Any, prefix: str) -> None:
    """Drop and recreate app-owned companion schema objects."""

    _execute_statements(
        connection,
        drop_companion_schema_sql(prefix),
        ignore_error_codes=IGNORABLE_DROP_ERROR_CODES,
    )
    _execute_statements(connection, create_companion_schema_sql(prefix))
    _commit(connection)


def drop_companion_schema_sql(prefix: str) -> list[str]:
    """Return best-effort drop statements in dependency order."""

    names = companion_schema_names(prefix)
    return [
        f"DROP PROPERTY GRAPH {names.property_graph}",
        f"DROP TABLE {names.graph_edge}",
        f"DROP TABLE {names.graph_vertex}",
        f"DROP TABLE {names.support_case}",
        f"DROP TABLE {names.policy}",
        f"DROP TABLE {names.device}",
        f"DROP TABLE {names.customer}",
    ]


def create_property_graph_sql(prefix: str) -> str:
    """Return the SQL Property Graph DDL for relationship-memory traversal."""

    names = companion_schema_names(prefix)
    return f"""
    CREATE PROPERTY GRAPH {names.property_graph}
      VERTEX TABLES (
        {names.graph_vertex}
          KEY (vertex_id)
          LABEL graph_node
          PROPERTIES (vertex_id, vertex_type, label, metadata_json)
      )
      EDGE TABLES (
        {names.graph_edge}
          KEY (edge_id)
          SOURCE KEY (source_vertex_id) REFERENCES {names.graph_vertex}(vertex_id)
          DESTINATION KEY (target_vertex_id) REFERENCES {names.graph_vertex}(vertex_id)
          LABEL relationship
          PROPERTIES (edge_id, relationship_type, metadata_json)
      )
      OPTIONS (ENFORCED MODE)
    """


def relationship_traversal_sql(prefix: str) -> str:
    """Return the GRAPH_TABLE query used to explain user-account-device-case-policy paths."""

    graph_name = companion_schema_names(prefix).property_graph
    return f"""
    SELECT *
    FROM GRAPH_TABLE (
      {graph_name}
      MATCH (user_node IS graph_node)-[owns IS relationship]->(account_node IS graph_node)
            -[has_device IS relationship]->(device_node IS graph_node)
            -[has_case IS relationship]->(case_node IS graph_node)
            -[uses_policy IS relationship]->(policy_node IS graph_node)
      WHERE user_node.vertex_id = :user_id
        AND owns.relationship_type = 'OWNS_ACCOUNT'
        AND has_device.relationship_type = 'HAS_DEVICE'
        AND has_case.relationship_type = 'HAS_CASE'
        AND uses_policy.relationship_type = 'USES_POLICY'
      COLUMNS (
        user_node.vertex_id AS user_id,
        account_node.vertex_id AS account_id,
        device_node.vertex_id AS device_id,
        case_node.vertex_id AS case_id,
        policy_node.vertex_id AS policy_id
      )
    )
    """


def _resolve_name(prefix: str, base_name: str) -> str:
    name = f"{prefix}{base_name}".upper()
    _validate_identifier(name, base_name)
    return name


def _validate_identifier(value: str, context: str) -> None:
    if not _IDENTIFIER_PATTERN.fullmatch(value):
        raise SchemaError(f"{context} must be a valid Oracle identifier.")


def _execute_statements(
    connection: Any,
    statements: list[str],
    *,
    ignore_error_codes: tuple[str, ...] = (),
) -> None:
    with connection.cursor() as cursor:
        for statement in statements:
            try:
                cursor.execute(statement)
            except Exception as exc:
                if not _is_ignorable_error(exc, ignore_error_codes):
                    raise


def _is_ignorable_error(exc: Exception, error_codes: tuple[str, ...]) -> bool:
    message = str(exc)
    return any(code in message for code in error_codes)


def _commit(connection: Any) -> None:
    commit = getattr(connection, "commit", None)
    if callable(commit):
        commit()
