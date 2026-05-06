from __future__ import annotations

import unittest

from agent_memory_demo.schema import create_companion_schema, reset_companion_schema
from tests.fakes import FakeConnection, FakeCursor


class CompanionSchemaExecutionTest(unittest.TestCase):
    def test_create_companion_schema_executes_all_statements_and_commits(self) -> None:
        connection = FakeConnection()

        create_companion_schema(connection, "OAM_DEMO_APP_")

        self.assertEqual(len(connection.cursor_obj.statements), 9)
        self.assertIn("CREATE TABLE OAM_DEMO_APP_CUSTOMER", connection.cursor_obj.statements[0])
        self.assertIn(
            "CREATE INDEX OAM_DEMO_APP_GRAPH_EDGE_SRC_REL_IX",
            connection.cursor_obj.statements[-3],
        )
        self.assertIn(
            "CREATE INDEX OAM_DEMO_APP_GRAPH_EDGE_TGT_REL_IX",
            connection.cursor_obj.statements[-2],
        )
        self.assertIn("CREATE PROPERTY GRAPH", connection.cursor_obj.statements[-1])
        self.assertEqual(connection.commits, 1)

    def test_reset_companion_schema_ignores_missing_objects(self) -> None:
        connection = FakeConnection(
            cursor_obj=FakeCursor(errors_by_keyword={"DROP": RuntimeError("ORA-00942 missing")})
        )

        reset_companion_schema(connection, "OAM_DEMO_APP_")

        self.assertGreater(len(connection.cursor_obj.statements), 9)
        self.assertEqual(connection.commits, 1)


if __name__ == "__main__":
    unittest.main()
