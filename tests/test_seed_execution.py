from __future__ import annotations

import json
import unittest

from agent_memory_demo.seed import demo_seed_data, seed_companion_data
from tests.fakes import FakeConnection


class SeedCompanionDataTest(unittest.TestCase):
    def test_seed_companion_data_inserts_each_record_group_and_commits(self) -> None:
        connection = FakeConnection()
        seed = demo_seed_data()

        seed_companion_data(connection, "OAM_DEMO_APP_", seed)

        self.assertEqual(len(connection.cursor_obj.many), 6)
        self.assertEqual(len(connection.cursor_obj.many[0].rows), len(seed.customers))
        self.assertEqual(len(connection.cursor_obj.many[2].rows), len(seed.cases))
        self.assertEqual(len(connection.cursor_obj.many[5].rows), len(seed.graph_edges))
        self.assertEqual(connection.commits, 1)

    def test_seed_companion_data_serializes_json_deterministically(self) -> None:
        connection = FakeConnection()

        seed_companion_data(connection, "OAM_DEMO_APP_")

        customer_metadata = connection.cursor_obj.many[0].rows[0][2]
        self.assertEqual(json.loads(customer_metadata)["primary_user_id"], "user_alex")
        self.assertEqual(
            customer_metadata,
            json.dumps(json.loads(customer_metadata), sort_keys=True, separators=(",", ":")),
        )


if __name__ == "__main__":
    unittest.main()
