"""P3-10 契约：role guard（V-6/V-10）。

位置：tests/contract/test_role_guard.py
契约：
  1) forbidden_actions 拒绝（reviewer/developer/requirement）；
  2) role.tools 白名单拒绝未列工具（reviewer bash），允许 read；
  3) 未知角色拒绝；
  4) hooks 模板存在且未自动安装；
  5) CLI guard 走通。

vault/ 是 gitignored 本地资产；本测试用临时 vault 夹具，避免依赖机器上的 vault。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from aiflow.tools.roles import guard_role

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / "cc_skills" / "conductor" / "hooks"


def _write_role(
    vault: Path,
    name: str,
    *,
    forbidden: tuple[str, ...] = (),
    tools: tuple[str, ...] | None = None,
) -> None:
    directory = vault / "roles" / name
    directory.mkdir(parents=True)
    data = {"name": name, "version": 1, "forbidden_actions": list(forbidden)}
    if tools is not None:
        data["tools"] = list(tools)
    (directory / "role.yaml").write_text(
        yaml.safe_dump(data, sort_keys=False), encoding="utf-8"
    )


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    root = tmp_path / "vault"
    _write_role(
        root,
        "reviewer",
        forbidden=("write_project", "modify_code", "apply_patch", "deploy", "commit"),
        tools=("read", "grep"),
    )
    _write_role(root, "developer", forbidden=("write_project_directly",), tools=("read",))
    _write_role(root, "requirement", forbidden=("write_project",), tools=("read",))
    return root


def test_reviewer_forbidden_actions_denied(vault):
    for action in ("write_project", "modify_code", "apply_patch", "deploy", "commit"):
        r = guard_role("reviewer", action, vault_root=vault)
        assert not r.ok, action
        assert r.data["allowed"] is False


def test_reviewer_tools_whitelist(vault):
    assert not guard_role("reviewer", "tool:bash", vault_root=vault).ok
    assert not guard_role("reviewer", "tool:write", vault_root=vault).ok
    assert guard_role("reviewer", "tool:read", vault_root=vault).ok
    assert guard_role("reviewer", "tool:grep", vault_root=vault).ok


def test_developer_and_requirement_forbidden(vault):
    assert not guard_role("developer", "write_project_directly", vault_root=vault).ok
    assert not guard_role("requirement", "write_project", vault_root=vault).ok


def test_unknown_role_denied(vault):
    r = guard_role("ghost", "write_project", vault_root=vault)
    assert not r.ok
    assert "role not found" in r.errors[0].message


def test_hooks_template_exists_not_installed():
    assert (HOOKS / "README.md").is_file()
    example = HOOKS / "settings.example.json"
    assert example.is_file()
    data = json.loads(example.read_text(encoding="utf-8"))
    assert "hooks" in data


def test_cli_role_guard(tmp_path, capsys, vault):
    from aiflow.cli import main
    rc = main(["role", "guard", "--role", "reviewer", "--action", "write_project",
               "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 1 and payload["data"]["allowed"] is False

    rc = main(["role", "guard", "--role", "reviewer", "--action", "tool:read",
               "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["allowed"] is True