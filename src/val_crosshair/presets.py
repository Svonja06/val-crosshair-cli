"""Built-in example crosshair profile codes."""

from __future__ import annotations

PRESETS: dict[str, str] = {
    "classic": "0",
    "dot": "0;P;h;0;d;1;z;3;a;1;0b;0;1b;0",
    "pro-cyan": "0;P;c;5;h;0;0l;4;0o;2;0a;1;0f;0;1b;0",
}


def get_preset(name: str) -> str:
    try:
        return PRESETS[name]
    except KeyError as exc:
        known = ", ".join(sorted(PRESETS))
        raise KeyError(f"unknown preset '{name}' (expected one of: {known})") from exc
