"""Configuration loading for the Oracle AI Agent Memory demo."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_OPENAI_MODEL = "gpt-5-mini"
DEFAULT_OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
DEFAULT_ORACLE_FREE_IMAGE = "gvenzl/oracle-free:23.26.1-slim-faststart"
DEFAULT_ORACLE_MEMORY_TABLE_PREFIX = "OAM_DEMO_"
DEFAULT_ORACLE_APP_TABLE_PREFIX = "OAM_DEMO_APP_"
DEFAULT_LOG_LEVEL = "INFO"


class ConfigError(ValueError):
    """Raised when required demo configuration is missing or invalid."""


@dataclass(frozen=True)
class DemoConfig:
    """Runtime configuration for the demo commands."""

    openai_api_key: str | None
    openai_model: str
    openai_embedding_model: str
    openai_memory_llm_model: str
    oracle_free_image: str
    oracle_memory_table_prefix: str
    oracle_app_table_prefix: str
    log_level: str


def load_dotenv_if_available(path: Path | None = None) -> None:
    """Load a .env file when python-dotenv is installed."""

    try:
        from dotenv import load_dotenv
    except ImportError:
        return

    if path is None:
        load_dotenv()
        return

    load_dotenv(path)


def load_config(*, require_openai_key: bool = True, dotenv_path: Path | None = None) -> DemoConfig:
    """Load demo configuration from the process environment."""

    load_dotenv_if_available(dotenv_path)

    openai_api_key = _clean_env("OPENAI_API_KEY")
    openai_model = _env_or_default("OPENAI_MODEL", DEFAULT_OPENAI_MODEL)
    openai_memory_llm_model = _env_or_default("OPENAI_MEMORY_LLM_MODEL", openai_model)

    config = DemoConfig(
        openai_api_key=openai_api_key,
        openai_model=openai_model,
        openai_embedding_model=_env_or_default(
            "OPENAI_EMBEDDING_MODEL",
            DEFAULT_OPENAI_EMBEDDING_MODEL,
        ),
        openai_memory_llm_model=openai_memory_llm_model,
        oracle_free_image=_env_or_default("ORACLE_FREE_IMAGE", DEFAULT_ORACLE_FREE_IMAGE),
        oracle_memory_table_prefix=_env_or_default(
            "ORACLE_MEMORY_TABLE_PREFIX",
            DEFAULT_ORACLE_MEMORY_TABLE_PREFIX,
        ),
        oracle_app_table_prefix=_env_or_default(
            "ORACLE_APP_TABLE_PREFIX",
            DEFAULT_ORACLE_APP_TABLE_PREFIX,
        ),
        log_level=_env_or_default("AGENT_MEMORY_LOG_LEVEL", DEFAULT_LOG_LEVEL).upper(),
    )

    _validate_prefix(config.oracle_memory_table_prefix, "ORACLE_MEMORY_TABLE_PREFIX")
    _validate_prefix(config.oracle_app_table_prefix, "ORACLE_APP_TABLE_PREFIX")

    if require_openai_key and not config.openai_api_key:
        raise ConfigError("OPENAI_API_KEY is required. Copy .env.example to .env and set it.")

    return config


def _clean_env(name: str) -> str | None:
    value = os.getenv(name)
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _env_or_default(name: str, default: str) -> str:
    return _clean_env(name) or default


def _validate_prefix(prefix: str, name: str) -> None:
    if not prefix:
        raise ConfigError(f"{name} must not be empty.")

    first = prefix[0]
    if not first.isalpha():
        raise ConfigError(f"{name} must start with a letter.")

    if not all(char.isalnum() or char == "_" for char in prefix):
        raise ConfigError(f"{name} may contain only letters, numbers, and underscores.")
