from __future__ import annotations

import json
import unittest
from dataclasses import dataclass
from typing import Any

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
from tests.fakes import FakeConnection, FakeCursor


@dataclass
class FakeRecord:
    id: str
    record_type: str
    content: str
    thread_id: str | None = None
    user_id: str | None = None
    agent_id: str | None = None


@dataclass
class FakeSearchResult:
    record: FakeRecord

    @property
    def id(self) -> str:
        return self.record.id

    @property
    def content(self) -> str:
        return self.record.content


class FakeContextCard:
    content = "summary and relevant memories"


class FakeThread:
    def get_context_card(self) -> FakeContextCard:
        return FakeContextCard()


class FakeMemory:
    def __init__(self) -> None:
        self.search_calls: list[dict[str, Any]] = []
        self.add_memory_calls: list[dict[str, Any]] = []

    def search(self, **kwargs: Any) -> list[FakeSearchResult]:
        self.search_calls.append(kwargs)
        return [
            FakeSearchResult(
                FakeRecord(
                    id="mem-1",
                    record_type="memory",
                    content="Alex prefers concise updates.",
                    user_id="user_alex",
                )
            )
        ]

    def add_memory(self, content: str, **kwargs: Any) -> str:
        self.add_memory_calls.append({"content": content, **kwargs})
        return kwargs.get("memory_id") or "generated-memory-id"

    def get_thread(self, thread_id: str) -> FakeThread:
        if thread_id != "thread-1":
            raise KeyError(thread_id)
        return FakeThread()


class ToolHandlersTest(unittest.TestCase):
    def test_search_memory_serializes_results(self) -> None:
        context = _context()

        response = search_memory(context, query="concise", user_id="user_alex")

        self.assertEqual(response["results"][0]["id"], "mem-1")
        self.assertEqual(response["results"][0]["record_type"], "memory")
        self.assertEqual(context.memory.search_calls[0]["query"], "concise")
        self.assertNotIn("record_types", context.memory.search_calls[0])

    def test_save_memory_returns_saved_id(self) -> None:
        context = _context()

        response = save_memory(
            context,
            content="Alex prefers morning calls.",
            user_id="user_alex",
            memory_id="mem-explicit",
        )

        self.assertEqual(response["memory_id"], "mem-explicit")
        self.assertEqual(context.memory.add_memory_calls[0]["user_id"], "user_alex")

    def test_find_related_case_preserves_agent_scope(self) -> None:
        context = _context()

        find_related_case(
            context,
            case_id_or_query="video calls freeze",
            user_id="user_alex",
            agent_id="support_agent",
        )

        search_call = context.memory.search_calls[0]
        self.assertEqual(search_call["record_types"], ["memory", "fact", "preference"])
        scope = search_call["scope"]
        agent_id = scope["agent_id"] if isinstance(scope, dict) else scope.agent_id
        self.assertEqual(agent_id, "support_agent")

    def test_get_context_returns_context_card_content(self) -> None:
        response = get_context(_context(), thread_id="thread-1")

        self.assertEqual(response["content"], "summary and relevant memories")

    def test_update_case_state_merges_json_state(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                results_by_keyword={
                    "JSON_SERIALIZE": [
                        (
                            json.dumps(
                                {
                                    "status": "open",
                                    "next_action": "collect_router_firmware_version",
                                }
                            ),
                        )
                    ]
                }
            )
        )
        context = _context(connection=connection)

        response = update_case_state(
            context,
            case_id="case_wifi_dropout_001",
            state_patch={"next_action": "collect_router_firmware_version"},
        )

        self.assertEqual(response["state"]["status"], "open")
        self.assertEqual(response["state"]["next_action"], "collect_router_firmware_version")
        self.assertIn("JSON_MERGEPATCH", connection.cursor_obj.statements[0])
        self.assertEqual(
            json.loads(connection.cursor_obj.execute_kwargs[0]["state_patch"]),
            {"next_action": "collect_router_firmware_version"},
        )
        self.assertEqual(connection.commits, 1)

    def test_update_case_state_ignores_null_patch_fields(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                results_by_keyword={
                    "JSON_SERIALIZE": [
                        (
                            json.dumps(
                                {
                                    "status": "triage",
                                    "next_action": "collect_router_firmware_version",
                                }
                            ),
                        )
                    ]
                }
            )
        )
        context = _context(connection=connection)

        update_case_state(
            context,
            case_id="case_wifi_dropout_001",
            state_patch={
                "status": None,
                "next_action": "collect_router_firmware_version",
                "escalation_ready": None,
                "notes": None,
            },
        )

        self.assertEqual(
            json.loads(connection.cursor_obj.execute_kwargs[0]["state_patch"]),
            {"next_action": "collect_router_firmware_version"},
        )

    def test_explain_relationships_returns_graph_paths(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                results_by_keyword={
                    "GRAPH_TABLE": [
                        (
                            "user_alex",
                            "acct_river_house",
                            "router_rx_1942",
                            "case_wifi_dropout_001",
                            "policy_router_firmware_before_escalation",
                        )
                    ]
                }
            )
        )

        response = explain_relationships(_context(connection=connection))

        self.assertEqual(response["paths"][0]["device_id"], "router_rx_1942")

    def test_inspect_memory_tables_returns_counts(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                results_by_keyword={
                    "COUNT(*)": [(2,)],
                    "FROM OAM_DEMO_APP_CASE": [
                        (
                            "case_wifi_dropout_001",
                            "Wi-Fi dropouts in home office",
                            json.dumps(
                                {
                                    "status": "open",
                                    "next_action": "collect_router_firmware_version",
                                    "escalation_ready": False,
                                }
                            ),
                        )
                    ],
                    "GRAPH_TABLE": [
                        (
                            "user_alex",
                            "acct_river_house",
                            "router_rx_1942",
                            "case_wifi_dropout_001",
                            "policy_router_firmware_before_escalation",
                        )
                    ],
                }
            )
        )

        response = inspect_memory_tables(_context(connection=connection))

        self.assertEqual(response["table_counts"][0]["row_count"], 2)
        self.assertEqual(response["case_states"][0]["status"], "open")
        self.assertEqual(response["graph_paths"][0]["case_id"], "case_wifi_dropout_001")


def _context(connection: FakeConnection | None = None) -> ToolContext:
    return ToolContext(
        memory=FakeMemory(),
        connection=connection or FakeConnection(),
        memory_prefix="OAM_DEMO_",
        app_prefix="OAM_DEMO_APP_",
    )


if __name__ == "__main__":
    unittest.main()
