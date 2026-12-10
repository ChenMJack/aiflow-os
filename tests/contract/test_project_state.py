"""ADR-102 file-level project state + delta."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import yaml

from aiflow.tools.project_state import (
    brief_delta,
    render_delta,
    state_update,
)


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _setup(tmp_path: Path):
    root = tmp_path / "code"
    root.mkdir()
    _git(root, "init")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "test")
    (root / "a.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    (root / "b.py").write_text("def b():\n    return 2\n", encoding="utf-8")
    vault = tmp_path / "vault"
    project_dir = vault / "projects" / "proj"
    project_dir.mkdir(parents=True)
    (project_dir / "state.yaml").write_text(
        yaml.safe_dump({
            "version": 1,
            "project": {"name": "proj", "root": str(root)},
            "workspace": {"code_root": str(root)},
        }, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return root, vault, project_dir


def _load(project_dir: Path) -> dict:
    return json.loads(
        (project_dir / "project.state.json").read_text(encoding="utf-8")
    )


def test_state_update_tracks_changed_files_and_read_flags(tmp_path):
    root, vault, project_dir = _setup(tmp_path)
    first = state_update("proj", vault_root=vault)
    assert first.ok, first.to_dict()
    assert set(first.data["added"]) == {"a.py", "b.py"}
    assert (project_dir / "project.state.json").is_file()
    state = _load(project_dir)
    assert state["files"]["a.py"]["understood"] is False

    _git(root, "add", ".")
    _git(root, "commit", "-m", "init")
    (root / "a.py").write_text("def a():\n    return 3\n", encoding="utf-8")
    second = state_update(
        "proj", vault_root=vault, read=["a.py"], understood=["a.py"],
        summary="changed a", task="T-1", stage="work",
    )
    assert second.ok, second.to_dict()
    assert second.data["updated"] == ["a.py"]
    state = _load(project_dir)
    assert state["files"]["a.py"]["understood"] is True
    assert state["files"]["a.py"]["last_read"]
    assert state["sessions"][-1]["summary"] == "changed a"


def test_state_update_records_recipes_and_delta_renders_them(tmp_path):
    _root, vault, project_dir = _setup(tmp_path)
    host = (
        "qmake -o build-host/Makefile FIRMWARE/D8007/D8007.pro "
        "'DEFINES+=X86' && make -C build-host -j4"
    )
    target = (
        "/opt/qt/bin/qmake -o build-target/Makefile FIRMWARE/D8007/D8007.pro "
        "'DEFINES+=OLD_ARM' && make -C build-target -j4"
    )
    first = state_update("proj", vault_root=vault, recipes={"host": host})
    assert first.ok, first.to_dict()
    assert _load(project_dir)["recipes"] == {"host": host}

    second = state_update("proj", vault_root=vault, recipes={"target": target})
    assert second.ok, second.to_dict()
    state = _load(project_dir)
    assert state["recipes"] == {"host": host, "target": target}

    delta = brief_delta("proj", vault_root=vault)
    assert delta.ok, delta.to_dict()
    assert delta.data["recipes"]["target"] == target
    text = render_delta(delta.data)
    assert "recipes:" in text
    assert f"- host: {host}" in text
    assert f"- target: {target}" in text


def test_state_update_warns_on_cwd_dependent_recipes(tmp_path):
    _root, vault, _project_dir = _setup(tmp_path)
    bad = state_update(
        "proj", vault_root=vault,
        recipes={"host": "make -j8", "target": "qmake ../FIRMWARE/x.pro"},
    )
    assert bad.ok, bad.to_dict()
    assert sum("cwd-dependent" in w for w in bad.warnings) == 2

    good = state_update(
        "proj", vault_root=vault,
        recipes={
            "host": "make -C build-host -j8",
            "target": "./scripts/build-target.sh",
        },
    )
    assert good.ok, good.to_dict()
    assert not any("cwd-dependent" in w for w in good.warnings)


def test_brief_delta_suggests_changed_and_unknown_files(tmp_path):
    root, vault, _project_dir = _setup(tmp_path)
    assert state_update("proj", vault_root=vault).ok
    # No state: ask for update.
    missing = brief_delta("missing", vault_root=vault)
    assert not missing.ok

    _git(root, "add", ".")
    _git(root, "commit", "-m", "init")
    (root / "b.py").write_text("def b():\n    return 4\n", encoding="utf-8")
    delta = brief_delta("proj", vault_root=vault, max_files=1)
    assert delta.ok, delta.to_dict()
    assert delta.data["needs_update"] is False
    assert [item["path"] for item in delta.data["changed"]] == ["b.py"]
    assert [item["path"] for item in delta.data["suggested"]] == ["b.py"]
    text = render_delta(delta.data)
    assert "Delta: proj" in text
    assert "behavior check" in text
    assert "ID<->text" in text
    assert "floor, not a ceiling" in text


def test_state_update_dry_run_writes_nothing(tmp_path):
    _root, vault, project_dir = _setup(tmp_path)
    result = state_update("proj", vault_root=vault, dry_run=True)
    assert result.ok
    assert result.data["dry_run"] is True
    assert not (project_dir / "project.state.json").exists()


def test_brief_delta_unknown_is_not_a_rescan(tmp_path):
    _root, vault, project_dir = _setup(tmp_path)
    result = brief_delta("proj", vault_root=vault)
    assert result.ok
    assert result.data["needs_update"] is True
    assert result.data["suggested"] == []
    assert "state update" in result.data["next_actions"][0]
    assert not (project_dir / "project.state.json").exists()


def test_state_update_normalizes_invalid_mode(tmp_path):
    _root, vault, project_dir = _setup(tmp_path)
    state_path = project_dir / "state.yaml"
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    state["mode"] = "code"
    state_path.write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8",
    )
    result = state_update("proj", vault_root=vault)
    assert result.ok
    assert any("normalized" in w for w in result.warnings)
    updated = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    assert updated["mode"] == "standard"