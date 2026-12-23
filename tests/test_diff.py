"""Diff comparison tests."""

from __future__ import annotations

from val_crosshair.diff import diff_profiles
from val_crosshair.parser import parse_code


def test_identical_despite_key_order() -> None:
    left = parse_code("0;P;c;5;h;0;0l;4;0o;2;1b;0")
    right = parse_code("0;P;1b;0;0o;2;h;0;0l;4;c;5")
    assert diff_profiles(left, right) == []


def test_identical_defaults_and_explicit_defaults() -> None:
    left = parse_code("0")
    right = parse_code("0;P;c;0;h;1;0l;6;0o;3;1b;1;1l;2;1o;10")
    assert diff_profiles(left, right) == []


def test_reports_only_differing_fields() -> None:
    left = parse_code("0;P;c;5;h;0;0l;4;1b;0")
    right = parse_code("0;P;c;1;h;0;0l;4;1b;0")
    differences = diff_profiles(left, right)
    fields = {item["field"] for item in differences}
    assert "primary.color" in fields
    assert "ads.color" in fields  # ADS resolves to primary by default
    assert "primary.inner.length" not in fields
    color = next(item for item in differences if item["field"] == "primary.color")
    assert color["a"] == 5
    assert color["b"] == 1
