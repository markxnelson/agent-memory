"""Oracle AI Agent Memory client setup."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.config import DemoConfig


class MemorySetupError(RuntimeError):
    """Raised when Oracle AI Agent Memory cannot be configured."""


@dataclass(frozen=True)
class MemoryFactories:
    """Injectable factory classes used to construct Oracle Agent Memory objects."""

    memory_cls: Callable[..., Any]
    embedder_cls: Callable[..., Any]
    llm_cls: Callable[..., Any]
    create_if_necessary_policy: Any
    recreate_policy: Any


def create_memory_client(
    connection: Any,
    config: DemoConfig,
    *,
    factories: MemoryFactories | None = None,
    schema_policy: Any | None = None,
) -> Any:
    """Create an Oracle AI Agent Memory client for the demo."""

    resolved_factories = factories or load_memory_factories()
    resolved_schema_policy = schema_policy or resolved_factories.create_if_necessary_policy
    return resolved_factories.memory_cls(
        connection=connection,
        embedder=resolved_factories.embedder_cls(model=config.openai_embedding_model),
        llm=resolved_factories.llm_cls(model=config.openai_memory_llm_model),
        schema_policy=resolved_schema_policy,
        table_name_prefix=config.oracle_memory_table_prefix,
    )


def load_memory_factories() -> MemoryFactories:
    """Load Oracle Agent Memory classes lazily so CLI help/tests stay lightweight."""

    try:
        from oracleagentmemory.core import OracleAgentMemory
        from oracleagentmemory.core.dbschemapolicy import SchemaPolicy
        from oracleagentmemory.core.embedders.embedder import Embedder
        from oracleagentmemory.core.llms.llm import Llm
    except ImportError as exc:
        raise MemorySetupError(
            "Missing dependency 'oracleagentmemory'. Run `uv sync` first."
        ) from exc

    return MemoryFactories(
        memory_cls=OracleAgentMemory,
        embedder_cls=Embedder,
        llm_cls=Llm,
        create_if_necessary_policy=SchemaPolicy.CREATE_IF_NECESSARY,
        recreate_policy=SchemaPolicy.RECREATE,
    )
