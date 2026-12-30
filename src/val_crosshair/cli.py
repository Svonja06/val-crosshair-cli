"""Command-line interface for val-crosshair."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from val_crosshair import __version__
from val_crosshair.diff import diff_profiles
from val_crosshair.library import (
    LibraryError,
    export_json,
    export_txt,
    get_profile,
    import_profiles,
    list_profiles,
    remove_profile,
    resolve_code_or_profile,
    save_profile,
    select_profiles,
)
from val_crosshair.models import COLOR_NAMES, CrosshairProfile
from val_crosshair.parser import ParseError, parse_code, validate_code
from val_crosshair.presets import PRESETS, get_preset
from val_crosshair.preview import render_terminal
from val_crosshair.svg import render_svg


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="val-crosshair",
        description=(
            "Validate, inspect, diff, preview, and store Valorant crosshair profile codes."
        ),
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
    diff.add_argument("code_a", help="First crosshair code or @NAME saved profile")
    diff.add_argument("code_b", help="Second crosshair code or @NAME saved profile")
    diff.add_argument("--json", action="store_true", help="Emit differences as JSON")

    preview = sub.add_parser("preview", help="Render a terminal or SVG preview")
    _add_code_args(preview)
    preview.add_argument(
        "--profile",
        metavar="NAME",
        help="Use a saved profile instead of a raw code",
    )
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

    profiles = sub.add_parser("profiles", help="Manage a local library of named crosshair codes")
    profiles_sub = profiles.add_subparsers(dest="profiles_command", required=True)

    save = profiles_sub.add_parser("save", help="Save a named crosshair code")
    save.add_argument("name", help="Profile name")
    save.add_argument("code", help="Valorant crosshair profile code")
    save.add_argument("--note", help="Optional note stored with the profile")
    save.add_argument("--force", action="store_true", help="Overwrite an existing profile")

    list_cmd = profiles_sub.add_parser("list", help="List saved profiles")
    list_cmd.add_argument("--json", action="store_true", help="Emit saved profiles as JSON")

    show = profiles_sub.add_parser("show", help="Show a saved profile and its resolved settings")
    show.add_argument("name", help="Profile name")
    show.add_argument("--json", action="store_true", help="Emit resolved settings as JSON")

    remove = profiles_sub.add_parser("remove", help="Remove a saved profile")
    remove.add_argument("name", help="Profile name")

    export = profiles_sub.add_parser("export", help="Export saved profiles")
    export.add_argument("names", nargs="*", help="Profile names to export (default: all)")
    export.add_argument(
        "--format",
        choices=("txt", "json"),
        default="json",
        help="Export format (default: json)",
    )
    export.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="Write export to FILE instead of stdout",
    )

    import_cmd = profiles_sub.add_parser("import", help="Import profiles from a txt or json file")
    import_cmd.add_argument("file", help="Library JSON file or txt file of name<TAB>code lines")
    import_cmd.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing profile names",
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
    profile_name = getattr(args, "profile", None)
    code = getattr(args, "code", None)
    selected = [item for item in (preset, profile_name, code) if item]
    if len(selected) > 1:
        raise ParseError("provide only one of a profile code, --preset, or --profile")
    if preset:
        return get_preset(preset)
    if profile_name:
        return get_profile(profile_name).code
    if code is not None:
        return code
    raise ParseError("missing crosshair code (pass a code, --preset, or --profile)")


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
        left = parse_code(resolve_code_or_profile(args.code_a))
        right = parse_code(resolve_code_or_profile(args.code_b))
    except (ParseError, LibraryError) as exc:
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
    except (ParseError, KeyError, LibraryError) as exc:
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


def _cmd_profiles(args: argparse.Namespace) -> int:
    command = args.profiles_command
    try:
        if command == "save":
            return _cmd_profiles_save(args)
        if command == "list":
            return _cmd_profiles_list(args)
        if command == "show":
            return _cmd_profiles_show(args)
        if command == "remove":
            return _cmd_profiles_remove(args)
        if command == "export":
            return _cmd_profiles_export(args)
        if command == "import":
            return _cmd_profiles_import(args)
    except LibraryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"error: unknown profiles command {command}", file=sys.stderr)
    return 2


def _cmd_profiles_save(args: argparse.Namespace) -> int:
    saved = save_profile(args.name, args.code, note=args.note, force=args.force)
    print(f"saved {saved.name}")
    return 0


def _cmd_profiles_list(args: argparse.Namespace) -> int:
    profiles = list_profiles()
    if args.json:
        json.dump([item.to_dict() for item in profiles], sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0
    for item in profiles:
        if item.note:
            print(f"{item.name}\t{item.note}")
        else:
            print(item.name)
    return 0


def _cmd_profiles_show(args: argparse.Namespace) -> int:
    saved = get_profile(args.name)
    try:
        profile = parse_code(saved.code)
    except ParseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        json.dump(
            {
                "name": saved.name,
                "code": saved.code,
                "note": saved.note,
                "resolved": profile.to_dict(),
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
        return 0
    print(f"name: {saved.name}")
    print(f"code: {saved.code}")
    if saved.note:
        print(f"note: {saved.note}")
    print(_inspect_text(profile))
    return 0


def _cmd_profiles_remove(args: argparse.Namespace) -> int:
    removed = remove_profile(args.name)
    print(f"removed {removed.name}")
    return 0


def _cmd_profiles_export(args: argparse.Namespace) -> int:
    profiles = select_profiles(args.names)
    payload = export_txt(profiles) if args.format == "txt" else export_json(profiles)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload, encoding="utf-8")
        print(f"wrote {path}", file=sys.stderr)
        return 0
    sys.stdout.write(payload)
    return 0


def _cmd_profiles_import(args: argparse.Namespace) -> int:
    imported = import_profiles(Path(args.file), force=args.force)
    print(f"imported {len(imported)} profile(s)")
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
    if args.command == "profiles":
        return _cmd_profiles(args)
    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
