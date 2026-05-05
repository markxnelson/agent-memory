from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ExecutedMany:
    sql: str
    rows: list[tuple[Any, ...]]


@dataclass
class FakeCursor:
    statements: list[str] = field(default_factory=list)
    many: list[ExecutedMany] = field(default_factory=list)
    errors_by_keyword: dict[str, Exception] = field(default_factory=dict)
    results_by_keyword: dict[str, list[tuple[Any, ...]]] = field(default_factory=dict)
    current_result: list[tuple[Any, ...]] = field(default_factory=list)
    execute_kwargs: list[dict[str, Any]] = field(default_factory=list)

    def __enter__(self) -> "FakeCursor":
        return self

    def __exit__(self, *args: object) -> None:
        pass

    def execute(self, sql: str, **kwargs: Any) -> None:
        self.statements.append(sql)
        self.execute_kwargs.append(kwargs)
        for keyword, error in self.errors_by_keyword.items():
            if keyword in sql:
                raise error
        self.current_result = []
        for keyword, result in self.results_by_keyword.items():
            if keyword in sql:
                self.current_result = result
                break

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> None:
        self.many.append(ExecutedMany(sql=sql, rows=rows))

    def fetchone(self) -> tuple[Any, ...] | None:
        if not self.current_result:
            return None
        return self.current_result[0]

    def fetchall(self) -> list[tuple[Any, ...]]:
        return list(self.current_result)


@dataclass
class FakeConnection:
    cursor_obj: FakeCursor = field(default_factory=FakeCursor)
    commits: int = 0

    def cursor(self) -> FakeCursor:
        return self.cursor_obj

    def commit(self) -> None:
        self.commits += 1
