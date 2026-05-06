"""Command-line interface for the Oracle AI Agent Memory demo."""

from __future__ import annotations

import typer

from agent_memory_demo import __version__
from agent_memory_demo.agent import AgentLoopError, create_openai_client
from agent_memory_demo.config import ConfigError, load_config
from agent_memory_demo.container import (
    DemoDatabaseError,
    create_connection_pool,
    start_demo_database,
)
from agent_memory_demo.demo import USER_ID, run_interactive_session, run_scripted_demo
from agent_memory_demo.inspect import build_inspection_report, build_vector_storage_evidence
from agent_memory_demo.memory import MemorySetupError, create_memory_client, load_memory_factories
from agent_memory_demo.output import color_text
from agent_memory_demo.schema import reset_companion_schema
from agent_memory_demo.seed import seed_companion_data, seed_memory_records
from agent_memory_demo.tools import ToolContext, explain_relationships, find_related_case

app = typer.Typer(
    add_completion=False,
    help="Run the Oracle AI Agent Memory demo.",
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show the package version and exit.",
    ),
) -> None:
    """Oracle AI Agent Memory demo."""


@app.command()
def run() -> None:
    """Run the full scripted demo."""

    config = _load_config_or_exit()
    _with_database_connection_or_exit(
        config,
        lambda connection: _run_scripted_demo_command(config, connection),
    )


@app.command()
def interactive() -> None:
    """Start an interactive memory-enabled assistant session."""

    config = _load_config_or_exit()
    _with_database_connection_or_exit(
        config,
        lambda connection: _interactive_command(config, connection),
    )


@app.command("inspect-db")
def inspect_db() -> None:
    """Start a demo database, seed deterministic data, and print inspection output."""

    config = _load_config_or_exit(require_openai_key=False)
    _with_database_connection_or_exit(
        config,
        lambda connection: _inspect_db_command(config, connection),
    )


@app.command("verify-memory")
def verify_memory() -> None:
    """Verify live graph traversal and vector-backed memory similarity."""

    config = _load_config_or_exit()
    _with_database_connection_or_exit(
        config,
        lambda connection: _verify_memory_command(config, connection),
    )


@app.command("reset-db")
def reset_db() -> None:
    """Exercise the destructive companion and managed memory schema reset path."""

    config = _load_config_or_exit(require_openai_key=False)
    _with_database_connection_or_exit(
        config,
        lambda connection: _reset_db_command(config, connection),
    )


def _load_config_or_exit(*, require_openai_key: bool = True):
    try:
        return load_config(require_openai_key=require_openai_key)
    except ConfigError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=2) from exc


def _with_database_connection_or_exit(config, callback) -> None:
    try:
        _write_event(
            "progress",
            f"Starting Oracle demo database container ({config.oracle_free_image})...",
        )
        with start_demo_database(config) as database:
            _write_event("db", f"Started Oracle demo database at {database.settings.dsn}")
            pool = create_connection_pool(database.settings)
            with pool.acquire() as connection:
                callback(connection)
    except (AgentLoopError, DemoDatabaseError, MemorySetupError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=3) from exc


def _run_scripted_demo_command(config, connection) -> None:
    memory = create_memory_client(connection, config)
    client = create_openai_client()
    run_scripted_demo(
        config=config,
        connection=connection,
        memory=memory,
        openai_client=client,
        event_writer=_write_event,
    )


def _interactive_command(config, connection) -> None:
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    seed_companion_data(connection, config.oracle_app_table_prefix)
    _write_event("db", "Seeded companion relational, JSON, graph, and policy data.")
    memory = create_memory_client(connection, config)
    seeded_memory_ids = seed_memory_records(memory)
    _write_event("memory", f"Seeded {len(seeded_memory_ids)} explicit case and policy memories.")
    client = create_openai_client()
    run_interactive_session(
        config=config,
        connection=connection,
        memory=memory,
        openai_client=client,
        prompt_reader=lambda prompt: typer.prompt(color_text("user", prompt)),
        output_writer=typer.echo,
        event_writer=_write_event,
    )


def _inspect_db_command(config, connection) -> None:
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    seed_companion_data(connection, config.oracle_app_table_prefix)
    _write_event(
        "progress",
        "Note: inspect-db does not create Agent Memory records, so managed "
        "OAM_DEMO_* memory table counts remain zero here. Run `verify-memory` "
        "or `run` to populate memory/vector tables.",
    )
    report = build_inspection_report(
        connection,
        memory_prefix=config.oracle_memory_table_prefix,
        app_prefix=config.oracle_app_table_prefix,
    )
    for line in report.render().splitlines():
        _write_event("db", line)


def _verify_memory_command(config, connection) -> None:
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    seed_companion_data(connection, config.oracle_app_table_prefix)
    memory = create_memory_client(connection, config)
    seeded_memory_ids = seed_memory_records(memory)
    vector_evidence = build_vector_storage_evidence(
        connection,
        memory_prefix=config.oracle_memory_table_prefix,
    )

    tool_context = ToolContext(
        memory=memory,
        connection=connection,
        memory_prefix=config.oracle_memory_table_prefix,
        app_prefix=config.oracle_app_table_prefix,
    )
    relationships = explain_relationships(tool_context, user_id=USER_ID)
    similar_cases = find_related_case(
        tool_context,
        case_id_or_query="video calls freeze because Model X router drops Wi-Fi packets",
        user_id=USER_ID,
        agent_id="support_agent",
        max_results=5,
    )

    _write_event("title", "Oracle AI Agent Memory live verification")
    _write_event("progress", "")
    _write_event("memory", f"Seeded explicit memory records: {len(seeded_memory_ids)}")
    _write_event("progress", "")
    _write_event("db", "Agent Memory vector storage evidence from Oracle metadata:")
    _write_event("db", f"- {vector_evidence.table_name} rows: {vector_evidence.row_count}")
    vector_columns = ", ".join(vector_evidence.vector_columns) or "none"
    vector_indexes = ", ".join(vector_evidence.vector_indexes) or "none"
    _write_event(
        "db",
        f"- VECTOR columns: {vector_columns}",
    )
    _write_event(
        "db",
        f"- Vector indexes: {vector_indexes}",
    )
    _write_event("progress", "")
    _write_event("db", "Graph relationship paths from Oracle SQL Property Graph:")
    for path in relationships["paths"]:
        _write_event(
            "db",
            "- "
            f"{path['user_id']} -> {path['account_id']} -> {path['device_id']} -> "
            f"{path['case_id']} -> {path['policy_id']}",
        )

    _write_event("progress", "")
    _write_event("memory", "Vector-backed similarity search results from Oracle Agent Memory:")
    for result in similar_cases["results"]:
        _write_event("memory", f"- [{result['record_type']}] {result['content']}")

    result_text = "\n".join(str(result["content"]) for result in similar_cases["results"])
    if (
        "case_wifi_dropout_001" in result_text
        and vector_evidence.row_count > 0
        and vector_evidence.vector_columns
        and vector_evidence.vector_indexes
    ):
        _write_event("progress", "")
        _write_event(
            "progress",
            "Acceptance: PASS - vector chunks, vector metadata, and similar prior "
            "router case were retrieved.",
        )
        return

    raise typer.Exit(code=4)


def _reset_db_command(config, connection) -> None:
    _write_event(
        "progress",
        "Resetting app-owned companion schema and managed Agent Memory schema. "
        "This is destructive for demo objects.",
    )
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    factories = load_memory_factories()
    create_memory_client(
        connection,
        config,
        factories=factories,
        schema_policy=factories.recreate_policy,
    )
    _write_event("db", "Companion and managed Agent Memory schema reset complete.")


def _write_event(kind: str, text: str) -> None:
    if text:
        typer.echo(color_text(kind, text))
    else:
        typer.echo()
