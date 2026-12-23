"""Parse and validate Valorant crosshair profile codes."""

from __future__ import annotations

from val_crosshair.models import CrosshairProfile


class ParseError(ValueError):
    """Raised when a crosshair code cannot be parsed."""


def parse_code(code: str) -> CrosshairProfile:
    raise NotImplementedError("parser implementation in progress")


def validate_code(code: str) -> list[str]:
    try:
        parse_code(code)
    except ParseError as exc:
        return [str(exc)]
    return []
