"""一键接手：profile + attach + seed（不建 task、不改源码）。"""
from __future__ import annotations

from pathlib import Path

from aiflow.tools.start import start_project


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    (root / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    return root


def test_onboard_prepares_project_and_is_idempotent(tmp_path):
    root = _project(tmp_path)
    vault = tmp_path / "vault"
    data = tmp_path / "data"
    before = sorted(p.relative_to(root) for p in root.rglob("*"))

    first = start_project(root, vault_root=vault, data_root=data)
    assert first.ok, first.to_dict()
    assert first.data["ready"] is True
    assert first.data["profile_created"] is True
    assert Path(first.data["profile"]).is_file()
    assert (vault / "projects" / "proj" / "state.yaml").is_file()
    assert (vault / "roles").is_dir() and (vault / "playbooks").is_dir()
    assert any("conductor start" in action for action in first.data["next_actions"])

    second = start_project(root, vault_root=vault, data_root=data)
    assert second.ok, second.to_dict()
    assert second.data["profile_created"] is False
    assert sorted(p.relative_to(root) for p in root.rglob("*")) == before


def test_onboard_hints_missing_build_target_for_qmake(tmp_path):
    root = tmp_path / "qproj"
    root.mkdir()
    (root / "demo.pro").write_text("TEMPLATE = app\nTARGET = demo\n", encoding="utf-8")
    (root / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")

    result = start_project(
        root, vault_root=tmp_path / "vault", data_root=tmp_path / "data",
    )
    assert result.ok, result.to_dict()
    assert any(
        "build.target" in action for action in result.data["next_actions"]
    ), result.data["next_actions"]


def test_onboard_rejects_missing_project(tmp_path):
    result = start_project(
        tmp_path / "missing", vault_root=tmp_path / "vault", data_root=tmp_path / "data",
    )
    assert not result.ok

def test_onboard_name_is_used_for_profile(tmp_path):
    from aiflow.core.profile import load_profile

    root = _project(tmp_path)
    result = start_project(
        root, name="custom-project",
        vault_root=tmp_path / "vault", data_root=tmp_path / "data",
    )
    assert result.ok, result.to_dict()
    assert load_profile(result.data["profile"]).name == "custom-project"
