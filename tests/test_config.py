from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_memory_demo.config import (
    DEFAULT_OPENAI_EMBEDDING_MODEL,
    DEFAULT_OPENAI_MODEL,
    DEFAULT_ORACLE_APP_TABLE_PREFIX,
    DEFAULT_ORACLE_FREE_IMAGE,
    DEFAULT_ORACLE_MEMORY_TABLE_PREFIX,
    ConfigError,
    load_config,
)

EMPTY_DOTENV = Path(os.devnull)


class LoadConfigTest(unittest.TestCase):
    def test_uses_defaults_when_optional_values_are_missing(self) -> None:
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            config = load_config(dotenv_path=EMPTY_DOTENV)

        self.assertEqual(config.openai_api_key, "sk-test")
        self.assertEqual(config.openai_model, DEFAULT_OPENAI_MODEL)
        self.assertEqual(config.openai_embedding_model, DEFAULT_OPENAI_EMBEDDING_MODEL)
        self.assertEqual(config.openai_memory_llm_model, DEFAULT_OPENAI_MODEL)
        self.assertEqual(config.oracle_free_image, DEFAULT_ORACLE_FREE_IMAGE)
        self.assertEqual(config.oracle_memory_table_prefix, DEFAULT_ORACLE_MEMORY_TABLE_PREFIX)
        self.assertEqual(config.oracle_app_table_prefix, DEFAULT_ORACLE_APP_TABLE_PREFIX)

    def test_memory_llm_defaults_to_openai_model_override(self) -> None:
        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "sk-test",
                "OPENAI_MODEL": "gpt-custom",
            },
            clear=True,
        ):
            config = load_config(dotenv_path=EMPTY_DOTENV)

        self.assertEqual(config.openai_model, "gpt-custom")
        self.assertEqual(config.openai_memory_llm_model, "gpt-custom")

    def test_requires_openai_key_by_default(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ConfigError, "OPENAI_API_KEY is required"):
                load_config(dotenv_path=EMPTY_DOTENV)

    def test_openai_key_can_be_optional_for_database_only_commands(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            config = load_config(require_openai_key=False, dotenv_path=EMPTY_DOTENV)

        self.assertIsNone(config.openai_api_key)

    def test_rejects_invalid_table_prefixes(self) -> None:
        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "sk-test",
                "ORACLE_MEMORY_TABLE_PREFIX": "1BAD_",
            },
            clear=True,
        ):
            with self.assertRaisesRegex(ConfigError, "ORACLE_MEMORY_TABLE_PREFIX"):
                load_config(dotenv_path=EMPTY_DOTENV)


if __name__ == "__main__":
    unittest.main()
