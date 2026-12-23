"""Compare resolved settings of two crosshair profiles."""

from __future__ import annotations

from typing import Any

from val_crosshair.models import CrosshairProfile


def _flatten(prefix: str, value: Any, out: dict[str, Any]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            _flatten(next_prefix, child, out)
        return
    out[prefix] = value


def flatten_profile(profile: CrosshairProfile) -> dict[str, Any]:
    flat: dict[str, Any] = {}
    payload = profile.to_dict()
    # Compare resolved gameplay settings; skip derived labels.
    for section in ("general", "primary", "ads", "sniper"):
        _flatten(section, payload[section], flat)
    flat.pop("primary.color_name", None)
    flat.pop("primary.resolved_hex", None)
    flat.pop("ads.color_name", None)
    flat.pop("ads.resolved_hex", None)
    flat.pop("sniper.color_name", None)
    flat.pop("sniper.resolved_hex", None)
    return flat


def diff_profiles(left: CrosshairProfile, right: CrosshairProfile) -> list[dict[str, Any]]:
    left_flat = flatten_profile(left)
    right_flat = flatten_profile(right)
    keys = sorted(set(left_flat) | set(right_flat))
    differences: list[dict[str, Any]] = []
    for key in keys:
        left_value = left_flat.get(key)
        right_value = right_flat.get(key)
        if left_value != right_value:
            differences.append({"field": key, "a": left_value, "b": right_value})
    return differences
