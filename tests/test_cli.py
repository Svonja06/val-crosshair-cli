"""CLI exit codes and subcommand output."""

from __future__ import annotations

import json
from pathlib import Path

from val_crosshair.cli import main

CYAN = "0;P;c;5;h;0;0l;4;0o;2;0a;1;0f;0;1b;0"
DOT = "0;P;c;1;h;0;d;1;z;3;0b;0;1b;0"


def test_validate_success_and_json(capsys) -> None:
    assert main(["validate", CYAN]) == 0
    assert "valid" in capsys.readouterr().out
    assert main(["validate", "--json", CYAN]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == {"ok": True, "errors": []}


def test_validate_errors_exit_nonzero(capsys) -> None:
    assert main(["validate", ""]) == 1
    err = capsys.readouterr().err
    assert "empty" in err

    assert main(["validate", "2;P;c;1"]) == 1
    assert "version" in capsys.readouterr().err

    assert main(["validate", "--json", "0;P;c"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["errors"]


def test_inspect_json(capsys) -> None:
    assert main(["inspect", "--json", "0"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["primary"]["inner"]["length"] == 6
    assert payload["primary"]["outer"]["offset"] == 10
    assert payload["sniper"]["color"] == 7


def test_diff_identical_and_json(capsys) -> None:
    left = "0;P;c;5;h;0;0l;4"
    right = "0;P;0l;4;h;0;c;5"
    assert main(["diff", left, right]) == 0
    assert "identical" in capsys.readouterr().out

    assert main(["diff", "--json", left, CYAN]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["identical"] is False
    assert payload["differences"]


def test_preview_no_color_and_svg(tmp_path: Path, capsys) -> None:
    svg_path = tmp_path / "crosshair.svg"
    assert main(["preview", "--no-color", "--svg", str(svg_path), "--bg", "grid", CYAN]) == 0
    out = capsys.readouterr().out
    assert "\033[" not in out
    svg = svg_path.read_text(encoding="utf-8")
    assert "<svg " in svg
    assert "<line " in svg


def test_preview_preset_and_ansi(capsys) -> None:
    assert main(["preview", "--preset", "dot"]) == 0
    out = capsys.readouterr().out
    assert "\033[" in out


def test_preview_invalid_code(capsys) -> None:
    assert main(["preview", "0;P;nope;1"]) == 1
    assert "unknown key" in capsys.readouterr().err
