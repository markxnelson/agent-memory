"""Deterministic seed data for the demo scenario."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files
from typing import Any

from agent_memory_demo.schema import companion_schema_names

DEFAULT_SEED_RESOURCE = "demo_seed.json"


@dataclass(frozen=True)
class CustomerSeed:
    customer_id: str
    display_name: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class DeviceSeed:
    device_id: str
    customer_id: str
    model: str
    serial_number: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class CaseSeed:
    case_id: str
    customer_id: str
    device_id: str
    title: str
    state: dict[str, Any]


@dataclass(frozen=True)
class PolicySeed:
    policy_id: str
    title: str
    content: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class GraphVertexSeed:
    vertex_id: str
    vertex_type: str
    label: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class GraphEdgeSeed:
    edge_id: str
    source_vertex_id: str
    target_vertex_id: str
    relationship_type: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class MemoryRecordSeed:
    memory_id: str
    content: str
    user_id: str
    agent_id: str | None
    thread_id: str | None


@dataclass(frozen=True)
class DemoSeedData:
    customers: tuple[CustomerSeed, ...]
    devices: tuple[DeviceSeed, ...]
    cases: tuple[CaseSeed, ...]
    policies: tuple[PolicySeed, ...]
    graph_vertices: tuple[GraphVertexSeed, ...]
    graph_edges: tuple[GraphEdgeSeed, ...]
    memory_records: tuple[MemoryRecordSeed, ...]


def demo_seed_data() -> DemoSeedData:
    """Return deterministic records loaded from the packaged JSON fixture."""

    seed_file = files("agent_memory_demo.data").joinpath(DEFAULT_SEED_RESOURCE)
    return demo_seed_data_from_mapping(json.loads(seed_file.read_text(encoding="utf-8")))


def demo_seed_data_from_mapping(payload: dict[str, Any]) -> DemoSeedData:
    """Build seed dataclasses from an external JSON-compatible mapping."""

    return DemoSeedData(
        customers=tuple(CustomerSeed(**customer) for customer in payload["customers"]),
        devices=tuple(DeviceSeed(**device) for device in payload["devices"]),
        cases=tuple(CaseSeed(**support_case) for support_case in payload["cases"]),
        policies=tuple(PolicySeed(**policy) for policy in payload["policies"]),
        graph_vertices=tuple(GraphVertexSeed(**vertex) for vertex in payload["graph_vertices"]),
        graph_edges=tuple(GraphEdgeSeed(**edge) for edge in payload["graph_edges"]),
        memory_records=tuple(MemoryRecordSeed(**record) for record in payload["memory_records"]),
    )


def seed_companion_data(connection: Any, prefix: str, seed: DemoSeedData | None = None) -> None:
    """Insert deterministic companion data into the app-owned schema."""

    data = seed or demo_seed_data()
    names = companion_schema_names(prefix)

    with connection.cursor() as cursor:
        cursor.executemany(
            f"""
            INSERT INTO {names.customer} (customer_id, display_name, metadata_json)
            VALUES (:1, :2, :3)
            """,
            [
                (customer.customer_id, customer.display_name, _json(customer.metadata))
                for customer in data.customers
            ],
        )
        cursor.executemany(
            f"""
            INSERT INTO {names.device}
              (device_id, customer_id, model, serial_number, metadata_json)
            VALUES (:1, :2, :3, :4, :5)
            """,
            [
                (
                    device.device_id,
                    device.customer_id,
                    device.model,
                    device.serial_number,
                    _json(device.metadata),
                )
                for device in data.devices
            ],
        )
        cursor.executemany(
            f"""
            INSERT INTO {names.support_case}
              (case_id, customer_id, device_id, title, state_json)
            VALUES (:1, :2, :3, :4, :5)
            """,
            [
                (
                    support_case.case_id,
                    support_case.customer_id,
                    support_case.device_id,
                    support_case.title,
                    _json(support_case.state),
                )
                for support_case in data.cases
            ],
        )
        cursor.executemany(
            f"""
            INSERT INTO {names.policy} (policy_id, title, content, metadata_json)
            VALUES (:1, :2, :3, :4)
            """,
            [
                (policy.policy_id, policy.title, policy.content, _json(policy.metadata))
                for policy in data.policies
            ],
        )
        cursor.executemany(
            f"""
            INSERT INTO {names.graph_vertex} (vertex_id, vertex_type, label, metadata_json)
            VALUES (:1, :2, :3, :4)
            """,
            [
                (vertex.vertex_id, vertex.vertex_type, vertex.label, _json(vertex.metadata))
                for vertex in data.graph_vertices
            ],
        )
        cursor.executemany(
            f"""
            INSERT INTO {names.graph_edge}
              (edge_id, source_vertex_id, target_vertex_id, relationship_type, metadata_json)
            VALUES (:1, :2, :3, :4, :5)
            """,
            [
                (
                    edge.edge_id,
                    edge.source_vertex_id,
                    edge.target_vertex_id,
                    edge.relationship_type,
                    _json(edge.metadata),
                )
                for edge in data.graph_edges
            ],
        )

    commit = getattr(connection, "commit", None)
    if callable(commit):
        commit()


def seed_memory_records(memory: Any, seed: DemoSeedData | None = None) -> tuple[str, ...]:
    """Insert deterministic explicit memories used by similarity demos."""

    data = seed or demo_seed_data()
    memory_ids: list[str] = []
    for record in data.memory_records:
        memory_ids.append(
            memory.add_memory(
                record.content,
                user_id=record.user_id,
                agent_id=record.agent_id,
                thread_id=record.thread_id,
                memory_id=record.memory_id,
            )
        )
    return tuple(memory_ids)


def _json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))
