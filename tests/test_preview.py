"""Terminal and SVG preview tests."""

from __future__ import annotations

from val_crosshair.parser import parse_code
from val_crosshair.preview import render_terminal
from val_crosshair.svg import render_svg

CYAN = "0;P;c;5;h;0;0l;4;0o;2;0a;1;0f;0;1b;0"
DOT = "0;P;h;0;d;1;z;3;0b;0;1b;0"


def test_terminal_preview_no_color_ascii() -> None:
    art = render_terminal(parse_code(CYAN), color=False)
    assert "\033[" not in art
    assert "#" in art or "+" in art or "*" in art
    assert art.strip()


def test_terminal_preview_ansi() -> None:
    art = render_terminal(parse_code(CYAN), color=True)
    assert "\033[" in art
    assert "█" in art or "▓" in art or "▒" in art


def test_terminal_preview_dot() -> None:
    art = render_terminal(parse_code(DOT), color=False)
    assert "#" in art


def test_svg_structure_and_backgrounds() -> None:
    profile = parse_code(CYAN)
    svg = render_svg(profile, background="dark")
    assert svg.startswith("<svg ")
    assert 'xmlns="http://www.w3.org/2000/svg"' in svg
    assert "<rect " in svg
    assert "#0f1923" in svg
    assert "00FFFF" in svg.upper() or "rgba(0,255,255" in svg.replace(" ", "")
    assert svg.strip().endswith("</svg>")

    light = render_svg(profile, background="light")
    assert "#ece8e1" in light

    grid = render_svg(profile, background="grid")
    assert "<line " in grid


def test_svg_dot_has_center_mark() -> None:
    svg = render_svg(parse_code(DOT), background="dark")
    assert svg.count("<rect ") >= 2
