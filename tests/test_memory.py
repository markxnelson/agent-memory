from __future__ import annotations

import unittest
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.config import DemoConfig
from agent_memory_demo.memory import MemoryFactories, create_memory_client


@dataclass
class FakeEmbedder:
    model: str


@dataclass
class FakeLlm:
    model: str


class FakeMemory:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs


class CreateMemoryClientTest(unittest.TestCase):
    def test_create_memory_client_wires_models_schema_policy_and_prefix(self) -> None:
        config = DemoConfig(
            openai_api_key="sk-test",
            openai_model="gpt-5-mini",
            openai_embedding_model="text-embedding-3-small",
            openai_memory_llm_model="gpt-5-mini",
            oracle_free_image="oracle:test",
            oracle_memory_table_prefix="OAM_DEMO_",
            oracle_app_table_prefix="OAM_DEMO_APP_",
            log_level="INFO",
        )

        memory = create_memory_client(
            connection="pool",
            config=config,
            factories=MemoryFactories(
                memory_cls=FakeMemory,
                embedder_cls=FakeEmbedder,
                llm_cls=FakeLlm,
                create_if_necessary_policy="create_if_necessary",
                recreate_policy="recreate",
            ),
        )

        self.assertEqual(memory.kwargs["connection"], "pool")
        self.assertEqual(memory.kwargs["embedder"].model, "text-embedding-3-small")
        self.assertEqual(memory.kwargs["llm"].model, "gpt-5-mini")
        self.assertEqual(memory.kwargs["schema_policy"], "create_if_necessary")
        self.assertEqual(memory.kwargs["table_name_prefix"], "OAM_DEMO_")

    def test_create_memory_client_accepts_schema_policy_override(self) -> None:
        config = DemoConfig(
            openai_api_key="sk-test",
            openai_model="gpt-5-mini",
            openai_embedding_model="text-embedding-3-small",
            openai_memory_llm_model="gpt-5-mini",
            oracle_free_image="oracle:test",
            oracle_memory_table_prefix="OAM_DEMO_",
            oracle_app_table_prefix="OAM_DEMO_APP_",
            log_level="INFO",
        )

        memory = create_memory_client(
            connection="pool",
            config=config,
            factories=MemoryFactories(
                memory_cls=FakeMemory,
                embedder_cls=FakeEmbedder,
                llm_cls=FakeLlm,
                create_if_necessary_policy="create_if_necessary",
                recreate_policy="recreate",
            ),
            schema_policy="recreate",
        )

        self.assertEqual(memory.kwargs["schema_policy"], "recreate")


if __name__ == "__main__":
    unittest.main()
