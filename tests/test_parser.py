"""Parser, defaults, and validation tests."""

from __future__ import annotations

import pytest

from val_crosshair.parser import ParseError, parse_code, validate_code

CLASSIC_CYAN = "0;P;c;5;h;0;0l;4;0o;2;0a;1;0f;0;1b;0"
DOT = "0;P;c;1;h;0;d;1;z;3;0b;0;1b;0"


def test_default_code_resolves_implicit_values() -> None:
    profile = parse_code("0")
    assert profile.version == 0
    assert profile.advanced_options is False
    assert profile.use_primary_for_ads is True
    assert profile.primary.color == 0
    assert profile.primary.outlines is True
    assert profile.primary.outline_thickness == 1
    assert profile.primary.outline_opacity == 0.5
    assert profile.primary.center_dot is False
    assert profile.primary.inner.show is True
    assert profile.primary.inner.length == 6
    assert profile.primary.inner.thickness == 2
    assert profile.primary.inner.offset == 3
    assert profile.primary.inner.opacity == 0.8
    assert profile.primary.outer.show is True
    assert profile.primary.outer.length == 2
    assert profile.primary.outer.offset == 10
    assert profile.primary.outer.opacity == 0.35
    assert profile.sniper.color == 7
    assert profile.sniper.center_dot is True
    assert profile.resolved_ads().color == 0


def test_parse_primary_keys_and_custom_hex() -> None:
    profile = parse_code(CLASSIC_CYAN)
    assert profile.primary.color == 5
    assert profile.primary.resolved_hex() == "00FFFF"
    assert profile.primary.outlines is False
    assert profile.primary.inner.length == 4
    assert profile.primary.inner.offset == 2
    assert profile.primary.inner.opacity == 1
    assert profile.primary.inner.firing_error is False
    assert profile.primary.outer.show is False

    custom = parse_code("0;P;c;8;u;11223344;0b;0;1b;0;d;1")
    assert custom.primary.color == 8
    assert custom.primary.custom_color == "11223344"
    assert custom.primary.resolved_hex() == "112233"
    rgb = custom.primary.resolved_rgba()
    assert rgb == (0x11, 0x22, 0x33, 0x44)

    six = parse_code("0;P;c;8;u;AABBCC")
    assert six.primary.custom_color == "AABBCCFF"


def test_parse_ads_sniper_and_general_flags() -> None:
    code = "0;s;1;c;1;p;0;P;c;5;A;c;1;d;1;S;c;8;t;00FF00;d;1;o;0.5;s;2"
    profile = parse_code(code)
    assert profile.advanced_options is True
    assert profile.override_all_primary is True
    assert profile.use_primary_for_ads is False
    assert profile.primary.color == 5
    assert profile.ads.color == 1
    assert profile.ads.center_dot is True
    assert profile.resolved_ads().color == 1
    assert profile.sniper.color == 8
    assert profile.sniper.custom_color == "00FF00FF"
    assert profile.sniper.opacity == 0.5
    assert profile.sniper.thickness == 2


def test_independent_vertical_lengths() -> None:
    profile = parse_code("0;P;0g;1;0l;4;0v;8;1g;1;1l;2;1v;5")
    assert profile.primary.inner.independent_lengths is True
    assert profile.primary.inner.length == 4
    assert profile.primary.inner.vertical_length == 8
    assert profile.primary.outer.vertical_length == 5


@pytest.mark.parametrize(
    ("code", "needle"),
    [
        ("", "empty"),
        ("   ", "empty"),
        ("1;P;c;5", "unsupported version"),
        ("0;P;c", "odd token count"),
        ("0;P;zz;1", "unknown key"),
        ("0;P;c;9", "out of range"),
        ("0;P;0l;21", "out of range"),
        ("0;P;o;1.5", "out of range"),
        ("0;P;c;8;u;GGHHII", "invalid hex"),
        ("0;P;c;8;u;12345", "invalid hex"),
        ("0;P;h;2", "invalid boolean"),
    ],
)
def test_validation_errors(code: str, needle: str) -> None:
    result = validate_code(code)
    assert result.ok is False
    assert result.profile is None
    assert any(needle in error for error in result.errors)
    with pytest.raises(ParseError):
        parse_code(code)


def test_validate_ok() -> None:
    result = validate_code(DOT)
    assert result.ok is True
    assert result.errors == []
    assert result.profile is not None
    assert result.profile.primary.center_dot is True
