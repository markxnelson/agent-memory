"""Oracle testcontainer lifecycle helpers."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.config import DemoConfig


class DemoDatabaseError(RuntimeError):
    """Raised when the local Oracle demo database cannot be started or used."""


@dataclass(frozen=True)
class OracleConnectionSettings:
    """Connection details exposed by the Oracle Free testcontainer."""

    host: str
    port: int
    service_name: str
    username: str
    password: str

    @property
    def dsn(self) -> str:
        """Return a python-oracledb thin-mode DSN string."""

        return f"{self.host}:{self.port}/{self.service_name}"


@dataclass(frozen=True)
class DemoDatabase:
    """A running command-scoped Oracle database and its connection settings."""

    container: Any
    settings: OracleConnectionSettings


OracleContainerFactory = Callable[[str], Any]


@contextmanager
def start_demo_database(
    config: DemoConfig,
    *,
    container_factory: OracleContainerFactory | None = None,
) -> Iterator[DemoDatabase]:
    """Start a command-scoped Oracle Free container and stop it on exit."""

    factory = container_factory or _default_container_factory
    container = _build_container(factory, config.oracle_free_image)

    try:
        with container as running_container:
            yield DemoDatabase(
                container=running_container,
                settings=_connection_settings_from_container(running_container),
            )
    except DemoDatabaseError:
        raise
    except Exception as exc:
        raise _database_start_error(config.oracle_free_image, exc) from exc


def create_connection_pool(settings: OracleConnectionSettings, **kwargs: Any) -> Any:
    """Create an oracledb connection pool for the running demo database."""

    try:
        import oracledb
    except ImportError as exc:
        raise DemoDatabaseError("Missing dependency 'oracledb'. Run `uv sync` first.") from exc

    pool_kwargs = {
        "user": settings.username,
        "password": settings.password,
        "dsn": settings.dsn,
        "min": 1,
        "max": 4,
        "increment": 1,
    }
    pool_kwargs.update(kwargs)
    return oracledb.create_pool(**pool_kwargs)


def _default_container_factory(image: str) -> Any:
    try:
        from testcontainers.oracle_free import OracleDbContainer
    except ImportError as exc:
        raise DemoDatabaseError(
            "Missing dependency 'testcontainers[oracle-free]'. Run `uv sync` first."
        ) from exc

    return OracleDbContainer(image)


def _build_container(factory: OracleContainerFactory, image: str) -> Any:
    try:
        return factory(image)
    except DemoDatabaseError:
        raise
    except Exception as exc:
        raise DemoDatabaseError(f"Unable to configure Oracle container image {image!r}: {exc}") from exc


def _connection_settings_from_container(container: Any) -> OracleConnectionSettings:
    return OracleConnectionSettings(
        host=_call_first(container, ("get_container_host_ip", "get_host"), default="localhost"),
        port=int(_call_first(container, ("get_exposed_port",), args=(1521,))),
        service_name=_call_first_attr(
            container,
            ("service_name", "db_name"),
            default="FREEPDB1",
        ),
        username=_call_first_attr(
            container,
            ("username", "user"),
            default="system",
        ),
        password=_call_first_attr(
            container,
            ("password",),
            default="oracle",
        ),
    )


def _call_first(
    target: Any,
    method_names: tuple[str, ...],
    *,
    args: tuple[Any, ...] = (),
    default: Any = None,
) -> Any:
    for method_name in method_names:
        method = getattr(target, method_name, None)
        if callable(method):
            value = method(*args)
            if value is not None:
                return value
    return default


def _call_first_attr(target: Any, names: tuple[str, ...], *, default: str) -> str:
    for name in names:
        value = getattr(target, name, None)
        if callable(value):
            value = value()
        if value:
            return str(value)
    return default


def _database_start_error(image: str, exc: Exception) -> DemoDatabaseError:
    return DemoDatabaseError(
        "Unable to start the Oracle demo database. "
        f"Image: {image}. "
        "Make sure Docker is running and the image is available. "
        "If startup is slow, keep the default faststart image or set "
        "ORACLE_FREE_IMAGE to another gvenzl/oracle-free faststart tag. "
        f"Original error: {exc}"
    )
