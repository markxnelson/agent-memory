from __future__ import annotations

import unittest

from agent_memory_demo.seed import demo_seed_data, demo_seed_data_from_mapping, seed_memory_records


class DemoSeedDataTest(unittest.TestCase):
    def test_seed_data_contains_required_scenario_records(self) -> None:
        seed = demo_seed_data()

        self.assertEqual(seed.customers[0].customer_id, "acct_river_house")
        self.assertEqual(seed.devices[0].serial_number, "RX-1942")
        self.assertGreaterEqual(len(seed.customers), 3)
        self.assertGreaterEqual(len(seed.cases), 8)
        self.assertGreaterEqual(len(seed.memory_records), 6)
        self.assertEqual(seed.policies[0].policy_id, "policy_router_firmware_before_escalation")

    def test_graph_edges_cover_user_to_policy_path(self) -> None:
        seed = demo_seed_data()
        relationships = {edge.relationship_type for edge in seed.graph_edges}

        self.assertIn("OWNS_ACCOUNT", relationships)
        self.assertIn("HAS_DEVICE", relationships)
        self.assertIn("HAS_CASE", relationships)
        self.assertIn("USES_POLICY", relationships)

    def test_seed_data_from_mapping_loads_external_fixture_shape(self) -> None:
        seed = demo_seed_data_from_mapping(
            {
                "customers": [{"customer_id": "acct", "display_name": "Account", "metadata": {}}],
                "devices": [
                    {
                        "device_id": "device",
                        "customer_id": "acct",
                        "model": "Model",
                        "serial_number": "SER",
                        "metadata": {},
                    }
                ],
                "cases": [
                    {
                        "case_id": "case",
                        "customer_id": "acct",
                        "device_id": "device",
                        "title": "Case",
                        "state": {"status": "open"},
                    }
                ],
                "policies": [
                    {
                        "policy_id": "policy",
                        "title": "Policy",
                        "content": "Content",
                        "metadata": {},
                    }
                ],
                "graph_vertices": [
                    {
                        "vertex_id": "acct",
                        "vertex_type": "account",
                        "label": "Account",
                        "metadata": {},
                    }
                ],
                "graph_edges": [
                    {
                        "edge_id": "edge",
                        "source_vertex_id": "acct",
                        "target_vertex_id": "acct",
                        "relationship_type": "RELATED",
                        "metadata": {},
                    }
                ],
                "memory_records": [
                    {
                        "memory_id": "mem",
                        "content": "Similar case summary",
                        "user_id": "user",
                        "agent_id": "agent",
                        "thread_id": None,
                    }
                ],
            }
        )

        self.assertEqual(seed.memory_records[0].memory_id, "mem")

    def test_seed_memory_records_writes_explicit_memories(self) -> None:
        class FakeMemory:
            def __init__(self) -> None:
                self.calls = []

            def add_memory(self, content: str, **kwargs):
                self.calls.append({"content": content, **kwargs})
                return kwargs["memory_id"]

        memory = FakeMemory()
        memory_ids = seed_memory_records(memory)

        self.assertIn("mem_case_wifi_dropout_001_summary", memory_ids)
        self.assertEqual(memory.calls[0]["user_id"], "user_alex")


if __name__ == "__main__":
    unittest.main()
