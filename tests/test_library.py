"""Profile library path, schema, and persistence tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from val_crosshair.library import (
    LibraryError,
    library_path,
    load_library,
    save_profile,
    write_library,
)
from val_crosshair.presets import PRESETS

DOT = PRESETS["dot"]


@pytest.fixture
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "fake-home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("VAL_CROSSHAIR_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("APPDATA", raising=False)
    return tmp_path


def test_library_path_val_crosshair_home_directory(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    override = isolated_home / "custom-home"
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(override))
    assert library_path() == override / "profiles.json"


def test_library_path_val_crosshair_home_json_file(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    override = isolated_home / "custom-profiles.json"
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(override))
    assert library_path() == override


def test_library_path_xdg_data_home(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    xdg = isolated_home / "xdg-data"
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg))
    assert library_path() == xdg / "val-crosshair" / "profiles.json"


def test_library_path_home_fallback(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = Path(isolated_home / "fake-home")
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr("val_crosshair.library.sys.platform", "linux")
    assert library_path() == fake_home / ".local" / "share" / "val-crosshair" / "profiles.json"


def test_library_path_windows_appdata(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    appdata = isolated_home / "AppData" / "Roaming"
    monkeypatch.setattr("val_crosshair.library.sys.platform", "win32")
    monkeypatch.setenv("APPDATA", str(appdata))
    assert library_path() == appdata / "val-crosshair" / "profiles.json"


def test_missing_library_loads_empty(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(isolated_home / "library"))
    assert load_library() == {}


def test_save_writes_versioned_schema(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library_dir = isolated_home / "library"
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(library_dir))
    save_profile("dot", DOT, note="center dot")
    payload = json.loads((library_dir / "profiles.json").read_text(encoding="utf-8"))
    assert payload["version"] == 1
    assert payload["profiles"]["dot"] == {"code": DOT, "note": "center dot"}


def test_corrupt_json_raises(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library_dir = isolated_home / "library"
    library_dir.mkdir()
    path = library_dir / "profiles.json"
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(library_dir))
    with pytest.raises(LibraryError, match="corrupt profile library"):
        load_library()


def test_corrupt_schema_raises(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library_dir = isolated_home / "library"
    library_dir.mkdir()
    path = library_dir / "profiles.json"
    path.write_text(json.dumps({"version": 99, "profiles": {}}), encoding="utf-8")
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(library_dir))
    with pytest.raises(LibraryError, match="unsupported version"):
        load_library()


def test_atomic_write_replaces_existing_file(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    library_dir = isolated_home / "library"
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(library_dir))
    save_profile("default", "0")
    save_profile("dot", DOT, force=True)
    leftovers = list(library_dir.glob(".profiles.json.*.tmp"))
    assert leftovers == []
    loaded = load_library()
    assert set(loaded) == {"default", "dot"}
    write_library(loaded)
    assert (library_dir / "profiles.json").is_file()
