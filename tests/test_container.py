from __future__ import annotations

import sys
import types
import unittest
from unittest.mock import patch

from agent_memory_demo.config import DemoConfig
from agent_memory_demo.container import (
    DEMO_DATABASE_PASSWORD,
    DEMO_DATABASE_USERNAME,
    DemoDatabaseError,
    OracleConnectionSettings,
    create_connection_pool,
    start_demo_database,
)


class FakeContainer:
    def __init__(self, image: str) -> None:
        self.image = image
        self.entered = False
        self.exited = False

    def __enter__(self) -> FakeContainer:
        self.entered = True
        return self

    def __exit__(self, *args: object) -> None:
        self.exited = True

    def get_container_host_ip(self) -> str:
        return "127.0.0.1"

    def get_exposed_port(self, port: int) -> int:
        if port != 1521:
            raise AssertionError("unexpected port")
        return 49161


class ContainerLifecycleTest(unittest.TestCase):
    def test_default_container_factory_uses_app_user(self) -> None:
        created: list[dict[str, object]] = []

        class FakeOracleContainer:
            def __init__(self, image: str, **kwargs: object) -> None:
                created.append({"image": image, **kwargs})

        fake_module = types.SimpleNamespace(OracleDbContainer=FakeOracleContainer)

        with patch.dict(sys.modules, {"testcontainers.oracle": fake_module}):
            from agent_memory_demo.container import _default_container_factory

            _default_container_factory("oracle:test")

        self.assertEqual(created[0]["image"], "oracle:test")
        self.assertEqual(created[0]["username"], DEMO_DATABASE_USERNAME)
        self.assertEqual(created[0]["password"], DEMO_DATABASE_PASSWORD)

    def test_start_demo_database_yields_settings_and_stops_container(self) -> None:
        created: list[FakeContainer] = []

        def factory(image: str) -> FakeContainer:
            container = FakeContainer(image)
            created.append(container)
            return container

        with start_demo_database(_config(), container_factory=factory) as database:
            self.assertEqual(database.container.image, "oracle:test")
            self.assertEqual(database.settings.host, "127.0.0.1")
            self.assertEqual(database.settings.port, 49161)
            self.assertEqual(database.settings.dsn, "127.0.0.1:49161/FREEPDB1")
            self.assertTrue(created[0].entered)

        self.assertTrue(created[0].exited)

    def test_start_errors_include_image_and_guidance(self) -> None:
        class BrokenContainer:
            def __enter__(self) -> BrokenContainer:
                raise RuntimeError("docker unavailable")

            def __exit__(self, *args: object) -> None:
                pass

        with self.assertRaises(DemoDatabaseError) as caught:
            with start_demo_database(_config(), container_factory=lambda image: BrokenContainer()):
                pass

        message = str(caught.exception)
        self.assertIn("oracle:test", message)
        self.assertIn("Docker is running", message)
        self.assertIn("docker unavailable", message)

    def test_body_errors_are_not_wrapped_as_startup_errors(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "demo failed"):
            with start_demo_database(
                _config(),
                container_factory=lambda image: FakeContainer(image),
            ):
                raise RuntimeError("demo failed")

    def test_create_connection_pool_uses_oracledb_create_pool(self) -> None:
        calls: list[dict[str, object]] = []
        fake_oracledb = types.SimpleNamespace(
            create_pool=lambda **kwargs: calls.append(kwargs) or "pool"
        )

        with patch.dict(sys.modules, {"oracledb": fake_oracledb}):
            pool = create_connection_pool(
                OracleConnectionSettings(
                    host="localhost",
                    port=1521,
                    service_name="FREEPDB1",
                    username="system",
                    password="oracle",
                ),
                max=2,
            )

        self.assertEqual(pool, "pool")
        self.assertEqual(calls[0]["dsn"], "localhost:1521/FREEPDB1")
        self.assertEqual(calls[0]["user"], "system")
        self.assertEqual(calls[0]["password"], "oracle")
        self.assertEqual(calls[0]["max"], 2)


def _config() -> DemoConfig:
    return DemoConfig(
        openai_api_key=None,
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
