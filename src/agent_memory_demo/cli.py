"""Command-line interface for the Oracle AI Agent Memory demo."""

from __future__ import annotations

import typer

from agent_memory_demo import __version__
from agent_memory_demo.config import ConfigError, load_config
from agent_memory_demo.container import DemoDatabaseError, create_connection_pool, start_demo_database
from agent_memory_demo.inspect import build_inspection_report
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
    typer.echo(f"Configured Oracle image: {config.oracle_free_image}")
    typer.echo("The scripted demo will be implemented in the next chunk.")


@app.command()
def interactive() -> None:
    """Start an interactive memory-enabled assistant session."""

    _load_config_or_exit()
    typer.echo("Interactive mode will be implemented after the scripted demo path.")


@app.command("inspect-db")
def inspect_db() -> None:
    """Start a demo database, seed deterministic data, and print inspection output."""

    config = _load_config_or_exit(require_openai_key=False)
    try:
        with start_demo_database(config) as database:
            typer.echo(f"Started Oracle demo database at {database.settings.dsn}")
            pool = create_connection_pool(database.settings)
            with pool.acquire() as connection:
                reset_companion_schema(connection, config.oracle_app_table_prefix)
                seed_companion_data(connection, config.oracle_app_table_prefix)
                report = build_inspection_report(
                    connection,
                    memory_prefix=config.oracle_memory_table_prefix,
                    app_prefix=config.oracle_app_table_prefix,
                )
            typer.echo(report.render())
    except DemoDatabaseError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=3) from exc


@app.command("reset-db")
def reset_db() -> None:
    """Exercise the destructive demo schema reset path."""

    config = _load_config_or_exit(require_openai_key=False)
    _with_database_or_exit(config, "Reset behavior will be implemented in the schema chunk.")


def _load_config_or_exit(*, require_openai_key: bool = True):
    try:
        return load_config(require_openai_key=require_openai_key)
    except ConfigError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=2) from exc


def _with_database_or_exit(config, message: str) -> None:
    try:
        with start_demo_database(config) as database:
            typer.echo(f"Started Oracle demo database at {database.settings.dsn}")
            typer.echo(message)
    except DemoDatabaseError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=3) from exc
