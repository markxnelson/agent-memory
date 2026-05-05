"""Deterministic seed data for the demo scenario."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.schema import companion_schema_names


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
class DemoSeedData:
    customers: tuple[CustomerSeed, ...]
    devices: tuple[DeviceSeed, ...]
    cases: tuple[CaseSeed, ...]
    policies: tuple[PolicySeed, ...]
    graph_vertices: tuple[GraphVertexSeed, ...]
    graph_edges: tuple[GraphEdgeSeed, ...]


def demo_seed_data() -> DemoSeedData:
    """Return deterministic records for the field-service support scenario."""

    user_id = "user_alex"
    account_id = "acct_river_house"
    device_id = "router_rx_1942"
    prior_case_id = "case_wifi_dropout_001"
    followup_case_id = "case_connectivity_followup_002"
    policy_id = "policy_router_firmware_before_escalation"

    return DemoSeedData(
        customers=(
            CustomerSeed(
                customer_id=account_id,
                display_name="River House account",
                metadata={"primary_user_id": user_id, "preferred_contact_window": "before_10_am"},
            ),
        ),
        devices=(
            DeviceSeed(
                device_id=device_id,
                customer_id=account_id,
                model="Model X router",
                serial_number="RX-1942",
                metadata={"location": "home office", "firmware_required_before_escalation": True},
            ),
        ),
        cases=(
            CaseSeed(
                case_id=prior_case_id,
                customer_id=account_id,
                device_id=device_id,
                title="Wi-Fi dropouts in home office",
                state={
                    "status": "open",
                    "symptoms": ["wifi_dropout", "home_office"],
                    "next_action": "collect_router_firmware_version",
                    "escalation_ready": False,
                },
            ),
            CaseSeed(
                case_id=followup_case_id,
                customer_id=account_id,
                device_id=device_id,
                title="Intermittent connectivity during video calls",
                state={
                    "status": "triage",
                    "symptoms": ["intermittent_connectivity", "video_call_instability"],
                    "next_action": "compare_with_prior_wifi_dropout_case",
                    "escalation_ready": False,
                },
            ),
        ),
        policies=(
            PolicySeed(
                policy_id=policy_id,
                title="Router escalation prerequisite",
                content=(
                    "Before escalating Model X router connectivity issues, ask for the "
                    "firmware version, recent reboot history, and whether dropouts occur "
                    "near the affected room."
                ),
                metadata={"applies_to_model": "Model X router"},
            ),
        ),
        graph_vertices=(
            GraphVertexSeed(user_id, "user", "Alex", {"memory_scope": user_id}),
            GraphVertexSeed(account_id, "account", "River House account", {}),
            GraphVertexSeed(device_id, "device", "Model X router RX-1942", {}),
            GraphVertexSeed(prior_case_id, "case", "Prior Wi-Fi dropout case", {}),
            GraphVertexSeed(followup_case_id, "case", "Follow-up connectivity case", {}),
            GraphVertexSeed(policy_id, "policy", "Router escalation prerequisite", {}),
        ),
        graph_edges=(
            GraphEdgeSeed("edge_user_account", user_id, account_id, "OWNS_ACCOUNT", {}),
            GraphEdgeSeed("edge_account_device", account_id, device_id, "HAS_DEVICE", {}),
            GraphEdgeSeed("edge_device_prior_case", device_id, prior_case_id, "HAS_CASE", {}),
            GraphEdgeSeed("edge_device_followup_case", device_id, followup_case_id, "HAS_CASE", {}),
            GraphEdgeSeed("edge_prior_case_policy", prior_case_id, policy_id, "USES_POLICY", {}),
            GraphEdgeSeed("edge_followup_case_policy", followup_case_id, policy_id, "USES_POLICY", {}),
        ),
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


def _json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))
