"""Parse and validate Valorant crosshair profile codes."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from val_crosshair.models import (
    CrosshairProfile,
    LineSettings,
    ReticleSettings,
    SniperSettings,
    inner_defaults,
    outer_defaults,
)

HEX_RE = re.compile(r"^#?[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")
SECTION_MARKERS = {"P", "A", "S"}

GENERAL_BOOL_KEYS = {
    "s": "advanced_options",
    "c": "override_all_primary",
    "p": "use_primary_for_ads",
}

RETICLE_BOOL_KEYS = {
    "h": "outlines",
    "d": "center_dot",
    "f": "fade",
    "m": "override_firing_error_offset",
    "s": "show_spectator_crosshair",
}

RETICLE_FLOAT_KEYS: dict[str, tuple[str, float, float, bool]] = {
    # key: (attr, min, max, integer_only)
    "t": ("outline_thickness", 1, 6, True),
    "o": ("outline_opacity", 0, 1, False),
    "z": ("center_dot_thickness", 1, 6, True),
    "a": ("center_dot_opacity", 0, 1, False),
}

LINE_BOOL_KEYS = {
    "b": "show",
    "g": "independent_lengths",
    "m": "movement_error",
    "f": "firing_error",
}

INNER_FLOAT_KEYS: dict[str, tuple[str, float, float, bool]] = {
    "l": ("length", 0, 20, True),
    "v": ("vertical_length", 0, 20, True),
    "t": ("thickness", 0, 10, True),
    "o": ("offset", 0, 20, True),
    "a": ("opacity", 0, 1, False),
    "s": ("movement_error_multiplier", 0, 3, False),
    "e": ("firing_error_multiplier", 0, 3, False),
}

OUTER_FLOAT_KEYS: dict[str, tuple[str, float, float, bool]] = {
    "l": ("length", 0, 20, True),
    "v": ("vertical_length", 0, 20, True),
    "t": ("thickness", 0, 10, True),
    "o": ("offset", 0, 40, True),
    "a": ("opacity", 0, 1, False),
    "s": ("movement_error_multiplier", 0, 3, False),
    "e": ("firing_error_multiplier", 0, 3, False),
}

SNIPER_BOOL_KEYS = {"d": "center_dot"}
SNIPER_FLOAT_KEYS: dict[str, tuple[str, float, float, bool]] = {
    "o": ("opacity", 0, 1, False),
    "s": ("thickness", 0, 4, False),
}


class ParseError(ValueError):
    """Raised when a crosshair code cannot be parsed or validated."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str]
    profile: CrosshairProfile | None = None


def _normalize_hex(value: str) -> str:
    if not HEX_RE.match(value):
        raise ParseError(
            f"invalid hex color '{value}' (expected RRGGBB or RRGGBBAA)"
        )
    cleaned = value[1:] if value.startswith("#") else value
    cleaned = cleaned.upper()
    if len(cleaned) == 6:
        cleaned += "FF"
    return cleaned


def _parse_bool(key: str, value: str) -> bool:
    if value not in {"0", "1"}:
        raise ParseError(f"invalid boolean for key '{key}': '{value}' (expected 0 or 1)")
    return value == "1"


def _parse_number(
    key: str, value: str, minimum: float, maximum: float, integer_only: bool
) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise ParseError(f"invalid numeric value for key '{key}': '{value}'") from exc
    if not math.isfinite(number):
        raise ParseError(f"invalid numeric value for key '{key}': '{value}'")
    if integer_only and number != int(number):
        raise ParseError(f"key '{key}' requires an integer, got '{value}'")
    if number < minimum or number > maximum:
        raise ParseError(
            f"value {value} for key '{key}' is out of range ({_fmt(minimum)}-{_fmt(maximum)})"
        )
    return int(number) if integer_only else number


def _fmt(number: float) -> str:
    return str(int(number)) if number == int(number) else str(number)


def _tokenize(code: str) -> list[str]:
    stripped = code.strip()
    if not stripped:
        raise ParseError("empty crosshair code")
    tokens = stripped.split(";")
    while tokens and tokens[-1] == "":
        tokens.pop()
    if any(token == "" for token in tokens):
        raise ParseError("empty token in crosshair code (check for repeated semicolons)")
    return tokens


def _apply_line_key(lines: LineSettings, prefix: str, key: str, value: str) -> None:
    suffix = key[1:]
    float_keys = INNER_FLOAT_KEYS if prefix == "0" else OUTER_FLOAT_KEYS
    if suffix in LINE_BOOL_KEYS:
        setattr(lines, LINE_BOOL_KEYS[suffix], _parse_bool(key, value))
        return
    if suffix in float_keys:
        attr, minimum, maximum, integer_only = float_keys[suffix]
        setattr(lines, attr, _parse_number(key, value, minimum, maximum, integer_only))
        if suffix == "l" and not lines.independent_lengths:
            lines.vertical_length = lines.length
        return
    raise ParseError(f"unknown key '{key}'")


def _apply_reticle_key(reticle: ReticleSettings, key: str, value: str) -> None:
    if key == "c":
        color = _parse_number(key, value, 0, 8, True)
        reticle.color = int(color)
        return
    if key == "u":
        reticle.custom_color = _normalize_hex(value)
        return
    if key == "b":
        # Community codes use `b` as a custom-color enable flag; accept 0/1.
        _parse_bool(key, value)
        return
    if key in RETICLE_BOOL_KEYS:
        setattr(reticle, RETICLE_BOOL_KEYS[key], _parse_bool(key, value))
        return
    if key in RETICLE_FLOAT_KEYS:
        attr, minimum, maximum, integer_only = RETICLE_FLOAT_KEYS[key]
        setattr(reticle, attr, _parse_number(key, value, minimum, maximum, integer_only))
        return
    if len(key) == 2 and key[0] in {"0", "1"}:
        target = reticle.inner if key[0] == "0" else reticle.outer
        _apply_line_key(target, key[0], key, value)
        return
    raise ParseError(f"unknown key '{key}'")


def _apply_sniper_key(sniper: SniperSettings, key: str, value: str) -> None:
    if key == "c":
        sniper.color = int(_parse_number(key, value, 0, 8, True))
        return
    if key in {"u", "t"}:
        # In the sniper section, `t` stores the custom hex color.
        if key == "t" and HEX_RE.match(value) is None and _looks_numeric(value):
            # Some tools reuse `t` as outline thickness; accept numeric thickness too.
            _parse_number(key, value, 1, 6, True)
            return
        sniper.custom_color = _normalize_hex(value)
        return
    if key in SNIPER_BOOL_KEYS:
        setattr(sniper, SNIPER_BOOL_KEYS[key], _parse_bool(key, value))
        return
    if key in SNIPER_FLOAT_KEYS:
        attr, minimum, maximum, integer_only = SNIPER_FLOAT_KEYS[key]
        setattr(sniper, attr, _parse_number(key, value, minimum, maximum, integer_only))
        return
    if key in {"h", "a", "z"}:
        # Optional sniper outline/dot keys seen in some exports.
        if key == "h":
            _parse_bool(key, value)
        elif key == "a":
            sniper.opacity = _parse_number(key, value, 0, 1, False)
        else:
            sniper.thickness = _parse_number(key, value, 0, 4, False)
        return
    raise ParseError(f"unknown sniper key '{key}'")


def _looks_numeric(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True


def parse_code(code: str) -> CrosshairProfile:
    """Parse a profile code and fill omitted keys with Valorant defaults."""
    tokens = _tokenize(code)
    version_token = tokens[0]
    if version_token != "0":
        raise ParseError(f"unsupported version '{version_token}' (expected 0)")

    profile = CrosshairProfile(
        version=0,
        primary=ReticleSettings(inner=inner_defaults(), outer=outer_defaults()),
        ads=ReticleSettings(inner=inner_defaults(), outer=outer_defaults()),
        sniper=SniperSettings(),
        raw_code=code.strip(),
    )

    section = "G"
    index = 1
    while index < len(tokens):
        token = tokens[index]
        if token in SECTION_MARKERS:
            section = token
            index += 1
            continue
        if index + 1 >= len(tokens) or tokens[index + 1] in SECTION_MARKERS:
            raise ParseError(f"odd token count: missing value for key '{token}'")
        value = tokens[index + 1]
        index += 2

        if section == "G":
            if token in GENERAL_BOOL_KEYS:
                setattr(profile, GENERAL_BOOL_KEYS[token], _parse_bool(token, value))
            else:
                # Keys before `P` still apply to the primary reticle.
                _apply_reticle_key(profile.primary, token, value)
        elif section == "P":
            if token == "p":
                profile.use_primary_for_ads = _parse_bool(token, value)
            else:
                _apply_reticle_key(profile.primary, token, value)
        elif section == "A":
            _apply_reticle_key(profile.ads, token, value)
        elif section == "S":
            _apply_sniper_key(profile.sniper, token, value)
        else:
            raise ParseError(f"unknown section '{section}'")

    if not profile.primary.inner.independent_lengths:
        profile.primary.inner.vertical_length = profile.primary.inner.length
    if not profile.primary.outer.independent_lengths:
        profile.primary.outer.vertical_length = profile.primary.outer.length
    if not profile.ads.inner.independent_lengths:
        profile.ads.inner.vertical_length = profile.ads.inner.length
    if not profile.ads.outer.independent_lengths:
        profile.ads.outer.vertical_length = profile.ads.outer.length

    return profile


def validate_code(code: str) -> ValidationResult:
    try:
        profile = parse_code(code)
    except ParseError as exc:
        return ValidationResult(ok=False, errors=[exc.message], profile=None)
    return ValidationResult(ok=True, errors=[], profile=profile)
