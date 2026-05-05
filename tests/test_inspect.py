from __future__ import annotations

import json
import unittest

from agent_memory_demo.inspect import build_inspection_report
from tests.fakes import FakeConnection, FakeCursor


class InspectionReportTest(unittest.TestCase):
    def test_build_inspection_report_counts_tables_and_graph_paths(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                results_by_keyword={
                    "COUNT(*)": [(3,)],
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

        report = build_inspection_report(
            connection,
            memory_prefix="OAM_DEMO_",
            app_prefix="OAM_DEMO_APP_",
        )

        self.assertEqual(report.table_counts[0].table_name, "OAM_DEMO_THREAD")
        self.assertEqual(report.table_counts[0].row_count, 3)
        self.assertEqual(report.case_states[0].status, "open")
        self.assertEqual(report.graph_paths[0][0], "user_alex")
        self.assertIn(
            "case_wifi_dropout_001 (Wi-Fi dropouts in home office): open; "
            "next_action=collect_router_firmware_version; escalation_ready=false",
            report.render(),
        )
        self.assertIn(
            "user_alex -> acct_river_house -> router_rx_1942",
            report.render(),
        )

    def test_build_inspection_report_treats_missing_tables_as_zero(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                errors_by_keyword={"OAM_DEMO_THREAD": RuntimeError("ORA-00942 missing")},
                results_by_keyword={
                    "COUNT(*)": [(3,)],
                    "GRAPH_TABLE": [],
                },
            )
        )

        report = build_inspection_report(
            connection,
            memory_prefix="OAM_DEMO_",
            app_prefix="OAM_DEMO_APP_",
        )

        self.assertEqual(report.table_counts[0].table_name, "OAM_DEMO_THREAD")
        self.assertEqual(report.table_counts[0].row_count, 0)


if __name__ == "__main__":
    unittest.main()
