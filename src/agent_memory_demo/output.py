"""Terminal output helpers for visible demo execution."""

from __future__ import annotations

from dataclasses import dataclass


RESET = "\033[0m"
COLORS = {
    "title": "\033[1;37m",
    "progress": "\033[36m",
    "user": "\033[32m",
    "assistant": "\033[35m",
    "tool": "\033[33m",
    "db": "\033[34m",
    "memory": "\033[36m",
    "error": "\033[31m",
}


@dataclass(frozen=True)
class DemoLine:
    """A transcript line with a display category."""

    kind: str
    text: str


def render_line(line: DemoLine, *, color: bool = False) -> str:
    """Render a transcript line, optionally with ANSI color."""

    if not color:
        return line.text
    return color_text(line.kind, line.text)


def color_text(kind: str, text: str) -> str:
    """Return colorized text for a known display category."""

    color = COLORS.get(kind)
    if not color:
        return text
    return f"{color}{text}{RESET}"
