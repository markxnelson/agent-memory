from __future__ import annotations

import unittest

from agent_memory_demo.schema import (
    SchemaError,
    companion_schema_names,
    create_companion_schema_sql,
    relationship_traversal_sql,
)


class CompanionSchemaTest(unittest.TestCase):
    def test_resolves_expected_object_names(self) -> None:
        names = companion_schema_names("OAM_DEMO_APP_")

        self.assertEqual(names.customer, "OAM_DEMO_APP_CUSTOMER")
        self.assertEqual(names.graph_vertex, "OAM_DEMO_APP_GRAPH_VERTEX")
        self.assertEqual(names.property_graph, "OAM_DEMO_APP_PROPERTY_GRAPH")

    def test_rejects_invalid_prefix(self) -> None:
        with self.assertRaises(SchemaError):
            companion_schema_names("1BAD_")

    def test_schema_sql_includes_property_graph(self) -> None:
        statements = create_companion_schema_sql("OAM_DEMO_APP_")
        combined = "\n".join(statements)

        self.assertIn("CREATE TABLE OAM_DEMO_APP_CUSTOMER", combined)
        self.assertIn("metadata_json JSON", combined)
        self.assertIn("state_json JSON", combined)
        self.assertIn("CREATE TABLE OAM_DEMO_APP_GRAPH_VERTEX", combined)
        self.assertIn("CREATE TABLE OAM_DEMO_APP_GRAPH_EDGE", combined)
        self.assertIn("CREATE INDEX OAM_DEMO_APP_GRAPH_EDGE_SRC_REL_IX", combined)
        self.assertIn("CREATE INDEX OAM_DEMO_APP_GRAPH_EDGE_TGT_REL_IX", combined)
        self.assertIn("CREATE PROPERTY GRAPH OAM_DEMO_APP_PROPERTY_GRAPH", combined)
        self.assertIn("OPTIONS (ENFORCED MODE)", combined)

    def test_relationship_traversal_uses_graph_table(self) -> None:
        sql = relationship_traversal_sql("OAM_DEMO_APP_")

        self.assertIn("GRAPH_TABLE", sql)
        self.assertIn("OAM_DEMO_APP_PROPERTY_GRAPH", sql)
        self.assertIn("OWNS_ACCOUNT", sql)
        self.assertIn("USES_POLICY", sql)


if __name__ == "__main__":
    unittest.main()
