"""Command-line interface for the Oracle AI Agent Memory demo."""

from __future__ import annotations

import typer

from agent_memory_demo import __version__
from agent_memory_demo.agent import AgentLoopError, create_openai_client
from agent_memory_demo.config import ConfigError, load_config
from agent_memory_demo.container import DemoDatabaseError, create_connection_pool, start_demo_database
from agent_memory_demo.demo import run_interactive_session, run_scripted_demo
from agent_memory_demo.inspect import build_inspection_report
from agent_memory_demo.memory import MemorySetupError, create_memory_client
from agent_memory_demo.schema import reset_companion_schema
from agent_memory_demo.seed import seed_companion_data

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
    _with_database_connection_or_exit(config, lambda connection: _inspect_db_command(config, connection))


@app.command("reset-db")
def reset_db() -> None:
    """Exercise the destructive demo schema reset path."""

    config = _load_config_or_exit(require_openai_key=False)
    _with_database_connection_or_exit(config, lambda connection: _reset_db_command(config, connection))


def _load_config_or_exit(*, require_openai_key: bool = True):
    try:
        return load_config(require_openai_key=require_openai_key)
    except ConfigError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=2) from exc


def _with_database_connection_or_exit(config, callback) -> None:
    try:
        with start_demo_database(config) as database:
            typer.echo(f"Started Oracle demo database at {database.settings.dsn}")
            pool = create_connection_pool(database.settings)
            with pool.acquire() as connection:
                callback(connection)
    except (AgentLoopError, DemoDatabaseError, MemorySetupError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=3) from exc


def _run_scripted_demo_command(config, connection) -> None:
    memory = create_memory_client(connection, config)
    client = create_openai_client()
    transcript = run_scripted_demo(
        config=config,
        connection=connection,
        memory=memory,
        openai_client=client,
    )
    typer.echo(transcript.render())


def _interactive_command(config, connection) -> None:
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    seed_companion_data(connection, config.oracle_app_table_prefix)
    typer.echo("Seeded companion relational, JSON, graph, and policy data.")
    memory = create_memory_client(connection, config)
    client = create_openai_client()
    run_interactive_session(
        config=config,
        connection=connection,
        memory=memory,
        openai_client=client,
        prompt_reader=typer.prompt,
        output_writer=typer.echo,
    )


def _inspect_db_command(config, connection) -> None:
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    seed_companion_data(connection, config.oracle_app_table_prefix)
    report = build_inspection_report(
        connection,
        memory_prefix=config.oracle_memory_table_prefix,
        app_prefix=config.oracle_app_table_prefix,
    )
    typer.echo(report.render())


def _reset_db_command(config, connection) -> None:
    typer.echo("Resetting app-owned companion schema. This is destructive for demo objects.")
    reset_companion_schema(connection, config.oracle_app_table_prefix)
    typer.echo("Companion schema reset complete.")
