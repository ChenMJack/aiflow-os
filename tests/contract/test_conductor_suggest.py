"""Phase B: `conductor suggest` 只读路线/角色建议。"""
from __future__ import annotations

from pathlib import Path

from aiflow.core.paths import workspace_dir_for
from aiflow.core.vault_seed import seed_vault
from aiflow.tools.conductor import conductor_suggest
from aiflow.tools.project import attach_project
from aiflow.tools.state import set_state


def _profile(tmp_path: Path, *, code: bool = True):
    root = tmp_path / "proj"
    root.mkdir()
    if code:
        (root / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
        src = root / "src"
        src.mkdir()
        (src / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
    else:
        docs = root / "docs"
        docs.mkdir()
        (docs / "README.md").write_text("# docs\n", encoding="utf-8")

    data = tmp_path / "data"
    ws = workspace_dir_for(root, data_root=data)
    ws.mkdir(parents=True)
    profile = ws / "profile.yaml"
    profile.write_text(
        "version: 1\n"
        "project:\n"
        "  name: proj\n"
        f"  type: {'c-qmake' if code else 'unknown'}\n"
        f"  root: {root}\n"
        "build:\n"
        "  adapter: qmake\n"
        "deploy:\n"
        "  adapter: ssh\n",
        encoding="utf-8",
    )
    return root, data, profile


def test_suggest_code_project_recommends_onboarding(tmp_path):
    _root, data, profile = _profile(tmp_path)
    vault = tmp_path / "vault"
    seed_vault(vault)

    r = conductor_suggest(profile=str(profile), vault_root=str(vault), data_root=str(data))

    assert r.ok, r.to_dict()
    rec = r.data["recommended"]
    assert rec["action"] == "start"
    assert rec["playbook"] == "existing_code_onboarding"
    assert rec["role"] == "project-analyst"
    assert rec["description"]
    assert all(alt["description"] for alt in r.data["alternatives"])
    assert r.data["needs_user_confirmation"] is True
    # 只读：不应创建 state
    assert not (vault / "projects" / "proj" / "state.yaml").exists()


def test_suggest_docs_project_recommends_docs_onboarding(tmp_path):
    _root, data, profile = _profile(tmp_path, code=False)
    vault = tmp_path / "vault"
    seed_vault(vault)

    r = conductor_suggest(profile=str(profile), vault_root=str(vault), data_root=str(data))

    assert r.ok, r.to_dict()
    rec = r.data["recommended"]
    assert rec["playbook"] == "project_onboarding_docs"
    assert rec["role"] == "project-analyst"
    assert "--playbook project_onboarding_docs" in rec["command"]


def test_suggest_resumes_active_stage(tmp_path):
    root, data, profile = _profile(tmp_path)
    vault = tmp_path / "vault"
    seed_vault(vault)
    attached = attach_project(
        root, name="proj", vault_root=vault, data_root=data,
        profile_path=profile,
    )
    assert attached.ok, attached.to_dict()
    assert set_state(
        "proj",
        playbook="architecture_review",
        active_task="T-SUGGEST-1",
        active_stage="scope",
        role="architect",
        vault_root=vault,
    ).ok

    r = conductor_suggest(profile=str(profile), vault_root=str(vault), data_root=str(data))

    assert r.ok, r.to_dict()
    rec = r.data["recommended"]
    assert rec["action"] == "resume"
    assert rec["playbook"] == "architecture_review"
    assert rec["role"] == "architect"
    assert "--intent" not in rec["command"]
    assert r.data["detected"]["active_stage"] == "scope"


def test_suggest_project_resolves_profile_from_state(tmp_path, monkeypatch):
    """`--project` 已 attach 时，无需再传 --profile。"""
    root, data, profile = _profile(tmp_path)
    vault = tmp_path / "vault"
    seed_vault(vault)
    attached = attach_project(
        root, name="proj", vault_root=vault, data_root=data,
        profile_path=profile,
    )
    assert attached.ok, attached.to_dict()

    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    r = conductor_suggest(
        project="proj",
        vault_root=str(vault),
        data_root=str(tmp_path / "empty_data"),
    )
    assert r.ok, r.to_dict()
    assert r.data["recommended"]["action"] == "start"
    assert r.data["recommended"]["playbook"] == "existing_code_onboarding"