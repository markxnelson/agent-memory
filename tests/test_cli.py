from __future__ import annotations

import unittest
from dataclasses import dataclass
from unittest.mock import patch

from typer.testing import CliRunner

from agent_memory_demo.cli import app
from agent_memory_demo.config import DemoConfig
from agent_memory_demo.container import DemoDatabase
from tests.fakes import FakeConnection


@dataclass
class FakeSettings:
    dsn: str = "localhost:1521/FREEPDB1"


class FakeDatabaseContext:
    def __enter__(self) -> DemoDatabase:
        return DemoDatabase(container=object(), settings=FakeSettings())

    def __exit__(self, *args: object) -> None:
        pass


class FakePool:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection

    def acquire(self) -> FakePool:
        return self

    def __enter__(self) -> FakeConnection:
        return self.connection

    def __exit__(self, *args: object) -> None:
        pass


class CliTest(unittest.TestCase):
    def test_run_command_invokes_scripted_demo(self) -> None:
        runner = CliRunner()
        config = _config()
        connection = FakeConnection()

        with _patch_common(config, connection), patch(
            "agent_memory_demo.cli.create_memory_client",
            return_value=object(),
        ), patch("agent_memory_demo.cli.create_openai_client", return_value=object()), patch(
            "agent_memory_demo.cli.run_scripted_demo",
            return_value=type("Transcript", (), {"render": lambda self: "demo transcript"})(),
        ) as demo:
            result = runner.invoke(app, ["run"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("Starting Oracle demo database container", result.output)
        self.assertIn("oracle:test", result.output)
        self.assertIn("Started Oracle demo database", result.output)
        demo.assert_called_once()
        self.assertIn("event_writer", demo.call_args.kwargs)

    def test_reset_db_command_warns_and_resets_schema(self) -> None:
        runner = CliRunner()
        config = _config()
        connection = FakeConnection()

        with _patch_common(config, connection), patch(
            "agent_memory_demo.cli.reset_companion_schema"
        ) as reset, patch("agent_memory_demo.cli.load_memory_factories") as factories, patch(
            "agent_memory_demo.cli.create_memory_client"
        ) as create_memory:
            factories.return_value.recreate_policy = "recreate"
            result = runner.invoke(app, ["reset-db"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("destructive", result.output)
        reset.assert_called_once_with(connection, "OAM_DEMO_APP_")
        create_memory.assert_called_once_with(
            connection,
            config,
            factories=factories.return_value,
            schema_policy="recreate",
        )

    def test_interactive_command_invokes_interactive_session(self) -> None:
        runner = CliRunner()
        config = _config()
        connection = FakeConnection()

        with (
            _patch_common(config, connection),
            patch("agent_memory_demo.cli.create_memory_client", return_value=object()),
            patch("agent_memory_demo.cli.create_openai_client", return_value=object()),
            patch("agent_memory_demo.cli.run_interactive_session") as session,
            patch("agent_memory_demo.cli.reset_companion_schema") as reset,
            patch("agent_memory_demo.cli.seed_companion_data") as seed,
            patch(
                "agent_memory_demo.cli.seed_memory_records",
                return_value=("mem-1",),
            ) as seed_memory,
        ):
            result = runner.invoke(app, ["interactive"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("Seeded companion", result.output)
        self.assertIn("Seeded 1 explicit case and policy memories", result.output)
        reset.assert_called_once_with(connection, "OAM_DEMO_APP_")
        seed.assert_called_once_with(connection, "OAM_DEMO_APP_")
        seed_memory.assert_called_once()
        session.assert_called_once()

    def test_inspect_db_command_explains_zero_managed_memory_counts(self) -> None:
        runner = CliRunner()
        config = _config()
        connection = FakeConnection()

        with _patch_common(config, connection), patch(
            "agent_memory_demo.cli.reset_companion_schema"
        ), patch("agent_memory_demo.cli.seed_companion_data"), patch(
            "agent_memory_demo.cli.build_inspection_report",
            return_value=type("Report", (), {"render": lambda self: "inspection"})(),
        ):
            result = runner.invoke(app, ["inspect-db"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("managed OAM_DEMO_* memory table counts remain zero", result.output)
        self.assertIn("verify-memory", result.output)

    def test_verify_memory_command_prints_graph_and_similarity_evidence(self) -> None:
        runner = CliRunner()
        config = _config()
        connection = FakeConnection()

        with _patch_common(config, connection), patch(
            "agent_memory_demo.cli.create_memory_client",
            return_value=object(),
        ), patch("agent_memory_demo.cli.reset_companion_schema"), patch(
            "agent_memory_demo.cli.seed_companion_data"
        ), patch("agent_memory_demo.cli.seed_memory_records", return_value=("mem-1",)), patch(
            "agent_memory_demo.cli.build_vector_storage_evidence",
            return_value=type(
                "VectorEvidence",
                (),
                {
                    "table_name": "OAM_DEMO_RECORD_CHUNKS",
                    "row_count": 6,
                    "vector_columns": ("EMBEDDING",),
                    "vector_indexes": ("OAM_DEMO_RECORD_CHUNKS_EMBEDDING_VEC_I",),
                },
            )(),
        ), patch(
            "agent_memory_demo.cli.explain_relationships",
            return_value={
                "paths": [
                    {
                        "user_id": "user_alex",
                        "account_id": "acct_river_house",
                        "device_id": "router_rx_1942",
                        "case_id": "case_wifi_dropout_001",
                        "policy_id": "policy_router_firmware_before_escalation",
                    }
                ]
            },
        ), patch(
            "agent_memory_demo.cli.find_related_case",
            return_value={
                "results": [
                    {
                        "record_type": "memory",
                        "content": "Prior case case_wifi_dropout_001 matched by vector search.",
                    }
                ]
            },
        ):
            result = runner.invoke(app, ["verify-memory"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("Agent Memory vector storage evidence", result.output)
        self.assertIn("OAM_DEMO_RECORD_CHUNKS rows: 6", result.output)
        self.assertIn("VECTOR columns: EMBEDDING", result.output)
        self.assertIn("Vector indexes: OAM_DEMO_RECORD_CHUNKS_EMBEDDING_VEC_I", result.output)
        self.assertIn("Graph relationship paths", result.output)
        self.assertIn("Vector-backed similarity search results", result.output)
        self.assertIn("Acceptance: PASS", result.output)


def _patch_common(config: DemoConfig, connection: FakeConnection):
    return patch.multiple(
        "agent_memory_demo.cli",
        load_config=lambda require_openai_key=True: config,
        start_demo_database=lambda config: FakeDatabaseContext(),
        create_connection_pool=lambda settings: FakePool(connection),
    )


def _config() -> DemoConfig:
    return DemoConfig(
        openai_api_key="sk-test",
        openai_model="gpt-5-mini",
        openai_embedding_model="text-embedding-3-small",
        openai_memory_llm_model="gpt-5-mini",
        oracle_free_image="oracle:test",
        oracle_memory_table_prefix="OAM_DEMO_",
        oracle_app_table_prefix="OAM_DEMO_APP_",
        log_level="INFO",
    )


if __name__ == "__main__":
    unittest.main()
