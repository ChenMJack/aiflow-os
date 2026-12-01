"""AIFLOW_VAULT_ROOT / 空 vault 提示。"""
from __future__ import annotations

from aiflow.tools.playbooks import list_playbooks


def test_empty_vault_returns_actionable_warning(tmp_path):
    r = list_playbooks(vault_root=str(tmp_path / "missing"))
    assert r.ok
    assert r.data["playbooks"] == []
    assert any("AIFLOW_VAULT_ROOT" in w or "--vault-root" in w for w in r.warnings)


def test_aiflow_vault_root_env_is_used(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    (vault / "playbooks").mkdir(parents=True)
    (vault / "playbooks" / "demo.yaml").write_text(
        "name: demo\nversion: 1\nstages: []\n", encoding="utf-8"
    )
    monkeypatch.setenv("AIFLOW_VAULT_ROOT", str(vault))

    r = list_playbooks()
    assert r.ok, r.to_dict()
    assert [p["name"] for p in r.data["playbooks"]] == ["demo"]
    assert r.warnings == []