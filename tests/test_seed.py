from __future__ import annotations

import unittest

from agent_memory_demo.seed import demo_seed_data


class DemoSeedDataTest(unittest.TestCase):
    def test_seed_data_contains_required_scenario_records(self) -> None:
        seed = demo_seed_data()

        self.assertEqual(seed.customers[0].customer_id, "acct_river_house")
        self.assertEqual(seed.devices[0].serial_number, "RX-1942")
        self.assertEqual(len(seed.cases), 2)
        self.assertEqual(seed.policies[0].policy_id, "policy_router_firmware_before_escalation")

    def test_graph_edges_cover_user_to_policy_path(self) -> None:
        seed = demo_seed_data()
        relationships = {edge.relationship_type for edge in seed.graph_edges}

        self.assertIn("OWNS_ACCOUNT", relationships)
        self.assertIn("HAS_DEVICE", relationships)
        self.assertIn("HAS_CASE", relationships)
        self.assertIn("USES_POLICY", relationships)


if __name__ == "__main__":
    unittest.main()
