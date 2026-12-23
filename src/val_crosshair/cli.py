"""Command-line interface for val-crosshair."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from val_crosshair import __version__
from val_crosshair.diff import diff_profiles
from val_crosshair.models import COLOR_NAMES, CrosshairProfile
from val_crosshair.parser import ParseError, parse_code, validate_code
from val_crosshair.presets import PRESETS, get_preset
from val_crosshair.preview import render_terminal
from val_crosshair.svg import render_svg


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="val-crosshair",
        description="Validate, inspect, diff, and preview Valorant crosshair profile codes.",
    )
    parser.add_argument("--version", action="version", version=f"val-crosshair {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="Validate a crosshair profile code")
    _add_code_args(validate)
    validate.add_argument("--json", action="store_true", help="Emit JSON diagnostics")

    inspect = sub.add_parser("inspect", help="Show resolved crosshair settings")
    _add_code_args(inspect)
    inspect.add_argument("--json", action="store_true", help="Emit resolved settings as JSON")

    diff = sub.add_parser("diff", help="Compare two crosshair profile codes")
    diff.add_argument("code_a", help="First crosshair code")
    diff.add_argument("code_b", help="Second crosshair code")
    diff.add_argument("--json", action="store_true", help="Emit differences as JSON")

    preview = sub.add_parser("preview", help="Render a terminal or SVG preview")
    _add_code_args(preview)
    preview.add_argument(
        "--no-color",
        action="store_true",
        help="ASCII fallback without ANSI colors",
    )
    preview.add_argument("--svg", metavar="PATH", help="Write a standalone SVG preview to PATH")
    preview.add_argument(
        "--bg",
        choices=("dark", "light", "grid"),
        default="dark",
        help="SVG background (default: dark)",
    )
    preview.add_argument(
        "--section",
        choices=("primary", "ads", "sniper"),
        default="primary",
        help="Which resolved section to preview (default: primary)",
    )
    return parser


def _add_code_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "code",
        nargs="?",
        help="Valorant crosshair profile code",
    )
    parser.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        help="Use a built-in preset instead of a raw code",
    )


def _resolve_code(args: argparse.Namespace) -> str:
    preset = getattr(args, "preset", None)
    code = getattr(args, "code", None)
    if preset and code:
        raise ParseError("provide either a profile code or --preset, not both")
    if preset:
        return get_preset(preset)
    if code is not None:
        return code
    raise ParseError("missing crosshair code (pass a code or --preset)")


def _print_errors(errors: list[str], *, as_json: bool) -> None:
    if as_json:
        json.dump({"ok": False, "errors": errors}, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return
    for error in errors:
        print(f"error: {error}", file=sys.stderr)


def _format_bool(value: bool) -> str:
    return "on" if value else "off"


def _inspect_text(profile: CrosshairProfile) -> str:
    ads = profile.resolved_ads()
    lines = [
        f"version: {profile.version}",
        "general:",
        f"  advanced options (s): {_format_bool(profile.advanced_options)}",
        f"  override all primary (c): {_format_bool(profile.override_all_primary)}",
        f"  use primary for ADS (p): {_format_bool(profile.use_primary_for_ads)}",
        "primary:",
        *_reticle_lines(profile.primary, indent=2),
        "ads:",
        *_reticle_lines(ads, indent=2),
        "sniper:",
        f"  color: {profile.sniper.color} ({COLOR_NAMES.get(profile.sniper.color, 'unknown')})",
        f"  custom color: {profile.sniper.custom_color}",
        f"  resolved hex: #{profile.sniper.resolved_hex()}",
        f"  center dot: {_format_bool(profile.sniper.center_dot)}",
        f"  opacity: {profile.sniper.opacity}",
        f"  thickness: {profile.sniper.thickness}",
    ]
    return "\n".join(lines)


def _reticle_lines(reticle, *, indent: int) -> list[str]:
    pad = " " * indent
    inner = reticle.inner
    outer = reticle.outer
    return [
        f"{pad}color: {reticle.color} ({COLOR_NAMES.get(reticle.color, 'unknown')})",
        f"{pad}custom color: {reticle.custom_color}",
        f"{pad}resolved hex: #{reticle.resolved_hex()}",
        f"{pad}outlines: {_format_bool(reticle.outlines)} "
        f"(thickness {reticle.outline_thickness}, opacity {reticle.outline_opacity})",
        f"{pad}center dot: {_format_bool(reticle.center_dot)} "
        f"(thickness {reticle.center_dot_thickness}, opacity {reticle.center_dot_opacity})",
        f"{pad}fade: {_format_bool(reticle.fade)}",
        f"{pad}override firing error offset: {_format_bool(reticle.override_firing_error_offset)}",
        f"{pad}inner lines: {_format_bool(inner.show)} "
        f"len {inner.length}/{inner.vertical_length} thick {inner.thickness} "
        f"offset {inner.offset} opacity {inner.opacity}",
        f"{pad}outer lines: {_format_bool(outer.show)} "
        f"len {outer.length}/{outer.vertical_length} thick {outer.thickness} "
        f"offset {outer.offset} opacity {outer.opacity}",
    ]


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        code = _resolve_code(args)
    except (ParseError, KeyError) as exc:
        _print_errors([str(exc)], as_json=args.json)
        return 1
    result = validate_code(code)
    if not result.ok:
        _print_errors(result.errors, as_json=args.json)
        return 1
    if args.json:
        json.dump({"ok": True, "errors": []}, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        print("valid")
    return 0


def _cmd_inspect(args: argparse.Namespace) -> int:
    try:
        code = _resolve_code(args)
        profile = parse_code(code)
    except (ParseError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        json.dump(profile.to_dict(), sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        print(_inspect_text(profile))
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    try:
        left = parse_code(args.code_a)
        right = parse_code(args.code_b)
    except ParseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    differences = diff_profiles(left, right)
    if args.json:
        json.dump(
            {"identical": not differences, "differences": differences},
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
        return 0
    if not differences:
        print("identical")
        return 0
    print(f"{len(differences)} differing field(s):")
    for item in differences:
        print(f"  {item['field']}: {item['a']!r} -> {item['b']!r}")
    return 0


def _cmd_preview(args: argparse.Namespace) -> int:
    try:
        code = _resolve_code(args)
        profile = parse_code(code)
    except (ParseError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(render_terminal(profile, color=not args.no_color, section=args.section))
    if args.svg:
        svg = render_svg(profile, background=args.bg, section=args.section)
        path = Path(args.svg)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(svg, encoding="utf-8")
        print(f"wrote {path}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _cmd_validate(args)
    if args.command == "inspect":
        return _cmd_inspect(args)
    if args.command == "diff":
        return _cmd_diff(args)
    if args.command == "preview":
        return _cmd_preview(args)
    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
