"""CLI tests for the named profile library."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from val_crosshair.cli import main
from val_crosshair.presets import PRESETS

CLASSIC = PRESETS["classic"]
DOT = PRESETS["dot"]
CYAN = PRESETS["pro-cyan"]


@pytest.fixture
def library_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "fake-home"
    fake_home.mkdir()
    library_dir = tmp_path / "library"
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("VAL_CROSSHAIR_HOME", str(library_dir))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("APPDATA", raising=False)
    return library_dir


def test_save_list_show_remove(library_home: Path, capsys) -> None:
    assert main(["profiles", "save", "dot", DOT, "--note", "center dot"]) == 0
    assert "saved dot" in capsys.readouterr().out
    assert (library_home / "profiles.json").is_file()

    assert main(["profiles", "list"]) == 0
    listed = capsys.readouterr().out
    assert "dot" in listed
    assert "center dot" in listed

    assert main(["profiles", "list", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == [{"name": "dot", "code": DOT, "note": "center dot"}]

    assert main(["profiles", "show", "dot"]) == 0
    shown = capsys.readouterr().out
    assert "name: dot" in shown
    assert "center dot: on" in shown
    assert "version: 0" in shown

    assert main(["profiles", "show", "dot", "--json"]) == 0
    shown_json = json.loads(capsys.readouterr().out)
    assert shown_json["name"] == "dot"
    assert shown_json["code"] == DOT
    assert shown_json["resolved"]["primary"]["center_dot"] is True

    assert main(["profiles", "remove", "dot"]) == 0
    assert "removed dot" in capsys.readouterr().out
    assert main(["profiles", "list"]) == 0
    assert capsys.readouterr().out == ""


def test_save_rejects_invalid_code(library_home: Path, capsys) -> None:
    assert main(["profiles", "save", "default", "0;P;nope;1"]) == 1
    err = capsys.readouterr().err
    assert "unknown key" in err
    assert not (library_home / "profiles.json").exists()


def test_save_refuses_overwrite_without_force(library_home: Path, capsys) -> None:
    assert main(["profiles", "save", "default", CLASSIC]) == 0
    capsys.readouterr()
    assert main(["profiles", "save", "default", DOT]) == 1
    err = capsys.readouterr().err
    assert "already exists" in err
    assert "--force" in err

    assert main(["profiles", "show", "default", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["code"] == CLASSIC

    assert main(["profiles", "save", "default", DOT, "--force"]) == 0
    capsys.readouterr()
    assert main(["profiles", "show", "default", "--json"]) == 0
    updated = json.loads(capsys.readouterr().out)
    assert updated["code"] == DOT


def test_export_import_txt_and_json(library_home: Path, tmp_path: Path, capsys) -> None:
    assert main(["profiles", "save", "default", CLASSIC]) == 0
    assert main(["profiles", "save", "dot", DOT, "--note", "center dot"]) == 0
    capsys.readouterr()

    txt_path = tmp_path / "export.txt"
    json_path = tmp_path / "export.json"
    assert main(["profiles", "export", "--format", "txt", "-o", str(txt_path)]) == 0
    txt = txt_path.read_text(encoding="utf-8")
    assert f"default\t{CLASSIC}" in txt
    assert f"dot\t{DOT}" in txt

    assert main(["profiles", "export", "dot", "--format", "json", "-o", str(json_path)]) == 0
    exported = json.loads(json_path.read_text(encoding="utf-8"))
    assert exported["version"] == 1
    assert list(exported["profiles"]) == ["dot"]
    assert exported["profiles"]["dot"]["note"] == "center dot"

    assert main(["profiles", "remove", "default"]) == 0
    assert main(["profiles", "remove", "dot"]) == 0
    capsys.readouterr()

    assert main(["profiles", "import", str(txt_path)]) == 0
    assert "imported 2 profile(s)" in capsys.readouterr().out
    assert main(["profiles", "show", "dot", "--json"]) == 0
    imported_dot = json.loads(capsys.readouterr().out)
    assert imported_dot["code"] == DOT

    assert main(["profiles", "remove", "default"]) == 0
    assert main(["profiles", "remove", "dot"]) == 0
    capsys.readouterr()
    assert main(["profiles", "import", str(json_path)]) == 0
    capsys.readouterr()
    assert main(["profiles", "list", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed == [{"name": "dot", "code": DOT, "note": "center dot"}]


def test_import_refuses_existing_without_force(
    library_home: Path, tmp_path: Path, capsys
) -> None:
    assert main(["profiles", "save", "default", CLASSIC]) == 0
    capsys.readouterr()
    incoming = tmp_path / "incoming.txt"
    incoming.write_text(f"default\t{DOT}\n", encoding="utf-8")
    assert main(["profiles", "import", str(incoming)]) == 1
    err = capsys.readouterr().err
    assert "already exist" in err
    assert main(["profiles", "import", str(incoming), "--force"]) == 0
    capsys.readouterr()
    assert main(["profiles", "show", "default", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["code"] == DOT


def test_corrupt_library_exits_nonzero(library_home: Path, capsys) -> None:
    library_home.mkdir()
    (library_home / "profiles.json").write_text("{broken", encoding="utf-8")
    assert main(["profiles", "list"]) == 1
    err = capsys.readouterr().err
    assert "corrupt profile library" in err


def test_preview_and_diff_saved_profiles(library_home: Path, capsys) -> None:
    assert main(["profiles", "save", "default", CLASSIC]) == 0
    assert main(["profiles", "save", "dot", DOT]) == 0
    capsys.readouterr()

    assert main(["preview", "--no-color", "--profile", "dot"]) == 0
    preview = capsys.readouterr().out
    assert preview.strip()
    assert "\033[" not in preview

    assert main(["diff", "@default", "@dot"]) == 0
    diff_out = capsys.readouterr().out
    assert "differing field" in diff_out

    assert main(["diff", "@default", CLASSIC]) == 0
    assert "identical" in capsys.readouterr().out

    assert main(["preview", "--profile", "missing"]) == 1
    assert "unknown profile" in capsys.readouterr().err


def test_xdg_override_used_when_home_unset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    fake_home = tmp_path / "fake-home"
    fake_home.mkdir()
    xdg = tmp_path / "xdg-data"
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("VAL_CROSSHAIR_HOME", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg))
    monkeypatch.setattr("val_crosshair.library.sys.platform", "linux")

    assert main(["profiles", "save", "default", CLASSIC]) == 0
    capsys.readouterr()
    stored = xdg / "val-crosshair" / "profiles.json"
    assert stored.is_file()
    real_home_library = fake_home / ".local" / "share" / "val-crosshair" / "profiles.json"
    assert not real_home_library.exists()
