"""Local JSON library of named Valorant crosshair profile codes."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from val_crosshair.parser import validate_code

LIBRARY_VERSION = 1
LIBRARY_FILENAME = "profiles.json"


class LibraryError(ValueError):
    """Raised when the profile library cannot be read, written, or updated."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class SavedProfile:
    """One named crosshair code stored in the local library."""

    name: str
    code: str
    note: str = ""

    def to_record(self) -> dict[str, str]:
        return {"code": self.code, "note": self.note}

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "code": self.code, "note": self.note}


def library_path() -> Path:
    """Return the profiles.json path from env vars and platform defaults."""
    override = os.environ.get("VAL_CROSSHAIR_HOME", "").strip()
    if override:
        path = Path(override).expanduser()
        if path.suffix.lower() == ".json":
            return path
        return path / LIBRARY_FILENAME
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "").strip()
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "val-crosshair" / LIBRARY_FILENAME
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    if xdg:
        return Path(xdg).expanduser() / "val-crosshair" / LIBRARY_FILENAME
    return Path.home() / ".local" / "share" / "val-crosshair" / LIBRARY_FILENAME


def normalize_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise LibraryError("profile name must not be empty")
    if any(char in cleaned for char in "\t\n\r"):
        raise LibraryError("profile name must not contain tabs or newlines")
    if cleaned.startswith("@"):
        raise LibraryError("profile name must not start with '@'")
    return cleaned


def load_library(path: Path | None = None) -> dict[str, SavedProfile]:
    target = path if path is not None else library_path()
    if not target.exists():
        return {}
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise LibraryError(f"could not read profile library at {target}: {exc}") from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LibraryError(
            f"corrupt profile library at {target}: invalid JSON ({exc.msg})"
        ) from exc
    return parse_library_payload(payload, source=str(target))


def parse_library_payload(payload: Any, *, source: str) -> dict[str, SavedProfile]:
    if not isinstance(payload, dict):
        raise LibraryError(f"corrupt profile library at {source}: expected a JSON object")
    version = payload.get("version")
    if version != LIBRARY_VERSION:
        raise LibraryError(
            f"corrupt profile library at {source}: unsupported version {version!r} "
            f"(expected {LIBRARY_VERSION})"
        )
    profiles = payload.get("profiles")
    if not isinstance(profiles, dict):
        raise LibraryError(f"corrupt profile library at {source}: 'profiles' must be an object")

    loaded: dict[str, SavedProfile] = {}
    for raw_name, record in profiles.items():
        if not isinstance(raw_name, str):
            raise LibraryError(
                f"corrupt profile library at {source}: profile names must be strings"
            )
        try:
            name = normalize_name(raw_name)
        except LibraryError as exc:
            raise LibraryError(f"corrupt profile library at {source}: {exc.message}") from exc
        code, note = _parse_record(record, name=name, source=source)
        loaded[name] = SavedProfile(name=name, code=code, note=note)
    return loaded


def _parse_record(record: Any, *, name: str, source: str) -> tuple[str, str]:
    if isinstance(record, str):
        code = record
        note = ""
    elif isinstance(record, dict):
        code = record.get("code")
        note = record.get("note", "")
        if not isinstance(code, str):
            raise LibraryError(
                f"corrupt profile library at {source}: profile '{name}' is missing a string code"
            )
        if note is None:
            note = ""
        if not isinstance(note, str):
            raise LibraryError(
                f"corrupt profile library at {source}: profile '{name}' has a non-string note"
            )
    else:
        raise LibraryError(
            f"corrupt profile library at {source}: "
            f"profile '{name}' must be an object or code string"
        )
    result = validate_code(code)
    if not result.ok:
        detail = result.errors[0] if result.errors else "invalid code"
        raise LibraryError(
            f"corrupt profile library at {source}: profile '{name}' has an invalid code ({detail})"
        )
    return code.strip(), note


def write_library(profiles: dict[str, SavedProfile], path: Path | None = None) -> Path:
    target = path if path is not None else library_path()
    payload = {
        "version": LIBRARY_VERSION,
        "profiles": {name: profiles[name].to_record() for name in sorted(profiles)},
    }
    _atomic_write(target, json.dumps(payload, indent=2) + "\n")
    return target


def _atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def get_profile(name: str, profiles: dict[str, SavedProfile] | None = None) -> SavedProfile:
    cleaned = normalize_name(name)
    library = profiles if profiles is not None else load_library()
    try:
        return library[cleaned]
    except KeyError as exc:
        raise LibraryError(f"unknown profile '{cleaned}'") from exc


def save_profile(
    name: str,
    code: str,
    *,
    note: str | None = None,
    force: bool = False,
) -> SavedProfile:
    cleaned = normalize_name(name)
    result = validate_code(code)
    if not result.ok:
        detail = result.errors[0] if result.errors else "invalid crosshair code"
        raise LibraryError(detail)
    profiles = load_library()
    if cleaned in profiles and not force:
        raise LibraryError(f"profile '{cleaned}' already exists (use --force to overwrite)")
    existing_note = profiles[cleaned].note if cleaned in profiles else ""
    saved = SavedProfile(
        name=cleaned,
        code=code.strip(),
        note=existing_note if note is None else note,
    )
    profiles[cleaned] = saved
    write_library(profiles)
    return saved


def remove_profile(name: str) -> SavedProfile:
    cleaned = normalize_name(name)
    profiles = load_library()
    try:
        removed = profiles.pop(cleaned)
    except KeyError as exc:
        raise LibraryError(f"unknown profile '{cleaned}'") from exc
    write_library(profiles)
    return removed


def list_profiles() -> list[SavedProfile]:
    profiles = load_library()
    return [profiles[name] for name in sorted(profiles)]


def select_profiles(names: list[str] | None = None) -> list[SavedProfile]:
    library = load_library()
    if not names:
        return [library[name] for name in sorted(library)]
    selected: list[SavedProfile] = []
    seen: set[str] = set()
    for raw_name in names:
        profile = get_profile(raw_name, library)
        if profile.name in seen:
            continue
        seen.add(profile.name)
        selected.append(profile)
    return selected


def export_txt(profiles: list[SavedProfile]) -> str:
    if not profiles:
        return ""
    return "".join(f"{item.name}\t{item.code}\n" for item in profiles)


def export_json(profiles: list[SavedProfile]) -> str:
    payload = {
        "version": LIBRARY_VERSION,
        "profiles": {item.name: item.to_record() for item in profiles},
    }
    return json.dumps(payload, indent=2) + "\n"


def parse_txt_library(text: str, *, source: str) -> dict[str, SavedProfile]:
    loaded: dict[str, SavedProfile] = {}
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "\t" not in raw_line:
            raise LibraryError(
                f"invalid txt library at {source}:{line_number}: expected name<TAB>code"
            )
        raw_name, raw_code = raw_line.split("\t", 1)
        try:
            name = normalize_name(raw_name)
        except LibraryError as exc:
            raise LibraryError(
                f"invalid txt library at {source}:{line_number}: {exc.message}"
            ) from exc
        code = raw_code.strip()
        result = validate_code(code)
        if not result.ok:
            detail = result.errors[0] if result.errors else "invalid code"
            raise LibraryError(
                f"invalid txt library at {source}:{line_number}: profile '{name}' ({detail})"
            )
        if name in loaded:
            raise LibraryError(
                f"invalid txt library at {source}:{line_number}: duplicate profile '{name}'"
            )
        loaded[name] = SavedProfile(name=name, code=code, note="")
    return loaded


def load_import_file(path: Path) -> dict[str, SavedProfile]:
    if not path.is_file():
        raise LibraryError(f"import file not found: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise LibraryError(f"could not read import file {path}: {exc}") from exc
    stripped = text.lstrip()
    if path.suffix.lower() == ".json" or stripped.startswith("{"):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LibraryError(f"corrupt import file at {path}: invalid JSON ({exc.msg})") from exc
        return parse_library_payload(payload, source=str(path))
    return parse_txt_library(text, source=str(path))


def import_profiles(path: Path, *, force: bool = False) -> list[SavedProfile]:
    incoming = load_import_file(path)
    library = load_library()
    conflicts = sorted(name for name in incoming if name in library)
    if conflicts and not force:
        listed = ", ".join(conflicts)
        raise LibraryError(
            f"profile name(s) already exist: {listed} (use --force to overwrite)"
        )
    for name, profile in incoming.items():
        if name in library and force and not profile.note:
            profile = SavedProfile(name=name, code=profile.code, note=library[name].note)
        library[name] = profile
    write_library(library)
    return [incoming[name] for name in sorted(incoming)]


def resolve_code_or_profile(value: str) -> str:
    """Return a raw code, or the stored code when value is @NAME."""
    if value.startswith("@"):
        name = value[1:]
        if not name:
            raise LibraryError("missing profile name after '@'")
        return get_profile(name).code
    return value
