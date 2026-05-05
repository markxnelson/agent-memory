from __future__ import annotations

import unittest

from agent_memory_demo.inspect import build_inspection_report
from tests.fakes import FakeConnection, FakeCursor


class InspectionReportTest(unittest.TestCase):
    def test_build_inspection_report_counts_tables_and_graph_paths(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                results_by_keyword={
                    "COUNT(*)": [(3,)],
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
        self.assertEqual(report.graph_paths[0][0], "user_alex")
        self.assertIn(
            "user_alex -> acct_river_house -> router_rx_1942",
            report.render(),
        )


if __name__ == "__main__":
    unittest.main()
