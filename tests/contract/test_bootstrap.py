"""ADR-102 Phase 3: implicit, bounded, phase-neutral project bootstrap."""
from __future__ import annotations

from pathlib import Path

import yaml

from aiflow.tools.bootstrap import bootstrap_project
from aiflow.tools.start import start_project


def _code_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    (root / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    return root


def _state(vault: Path, project: str = "proj") -> dict:
    return yaml.safe_load(
        (vault / "projects" / project / "state.yaml").read_text(encoding="utf-8")
    )


def test_bootstrap_writes_model_and_is_phase_neutral(tmp_path):
    root = _code_project(tmp_path)
    vault = tmp_path / "vault"
    data = tmp_path / "data"
    onboard = start_project(root, vault_root=vault, data_root=data)
    assert onboard.ok, onboard.to_dict()
    assert onboard.data["bootstrap"] == "pending"
    profile = Path(onboard.data["profile"])
    project_dir = vault / "projects" / "proj"
    before = _state(vault)
    before_phase = before["project"]["phase"]

    result = bootstrap_project(
        "proj",
        project_dir=project_dir,
        profile_path=profile,
        state=before,
        vault=vault,
    )
    assert result.ok, result.to_dict()
    assert result.data["status"] == "done"
    assert result.data["mode"] == "code"
    assert result.data["role_execution"] == "agent"  # project-analyst never hats
    assert result.data["role"] == "project-analyst"
    model = project_dir / "knowledge" / "project-model.md"
    assert model.is_file()
    assert "Project model" in model.read_text(encoding="utf-8")

    after = _state(vault)
    assert after["project"]["phase"] == before_phase
    assert after["project"]["bootstrap"]["status"] == "done"
    assert after["project"]["bootstrap"]["mode"] == "code"
    assert after["project"]["bootstrap"]["artifacts"] == ["knowledge/project-model.md"]


def test_bootstrap_is_idempotent(tmp_path):
    root = _code_project(tmp_path)
    vault = tmp_path / "vault"
    data = tmp_path / "data"
    onboard = start_project(root, vault_root=vault, data_root=data)
    assert onboard.ok
    profile = Path(onboard.data["profile"])
    project_dir = vault / "projects" / "proj"
    state = _state(vault)

    first = bootstrap_project(
        "proj", project_dir=project_dir, profile_path=profile,
        state=state, vault=vault,
    )
    assert first.ok and first.data["skipped"] is False
    model = project_dir / "knowledge" / "project-model.md"
    text_before = model.read_text(encoding="utf-8")

    second = bootstrap_project(
        "proj", project_dir=project_dir, profile_path=profile,
        state=_state(vault), vault=vault,
    )
    assert second.ok
    assert second.data["skipped"] is True
    assert model.read_text(encoding="utf-8") == text_before


def test_bootstrap_docs_only_recommends_agent(tmp_path):
    root = tmp_path / "docsproj"
    root.mkdir()
    (root / "README.md").write_text(
        "# Product\n\nA product manual with no code.\n", encoding="utf-8",
    )
    docs = root / "docs"
    docs.mkdir()
    (docs / "architecture.md").write_text(
        "# Architecture\n\n- modules: ui, storage\n", encoding="utf-8",
    )
    vault = tmp_path / "vault"
    data = tmp_path / "data"
    onboard = start_project(root, name="docsproj", vault_root=vault, data_root=data)
    assert onboard.ok, onboard.to_dict()
    profile = Path(onboard.data["profile"])
    project_dir = vault / "projects" / "docsproj"
    result = bootstrap_project(
        "docsproj",
        project_dir=project_dir,
        profile_path=profile,
        state=_state(vault, "docsproj"),
        vault=vault,
    )
    assert result.ok, result.to_dict()
    assert result.data["mode"] == "docs"
    assert result.data["role_execution"] == "agent"
    assert (project_dir / "knowledge" / "project-model.md").is_file()