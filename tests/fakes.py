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

    def __enter__(self) -> "FakeCursor":
        return self

    def __exit__(self, *args: object) -> None:
        pass

    def execute(self, sql: str) -> None:
        self.statements.append(sql)
        for keyword, error in self.errors_by_keyword.items():
            if keyword in sql:
                raise error

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> None:
        self.many.append(ExecutedMany(sql=sql, rows=rows))


@dataclass
class FakeConnection:
    cursor_obj: FakeCursor = field(default_factory=FakeCursor)
    commits: int = 0

    def cursor(self) -> FakeCursor:
        return self.cursor_obj

    def commit(self) -> None:
        self.commits += 1
