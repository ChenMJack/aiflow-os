"""P4-2 UI 契约：本地编辑服务。

位置：tests/contract/test_edit_server.py
契约：
  1) 只绑 loopback；GET 只读；
  2) POST preview/apply/rollback 必须 token；
  3) preview 不写；apply 写 + history；rollback 恢复；
  4) 非法 YAML 不写；请求体上限；非 loopback 拒绝。
"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow
import yaml

from aiflow.tools.edit_server import create_edit_server
from aiflow.tools.project import attach_project

TOKEN = "test-token"


def _role(name: str = "test-role", purpose: str = "test role") -> dict:
    return {
        "name": name, "version": 1, "purpose": purpose, "stages": ["dev"],
        "inputs": ["requirement.md"], "outputs": ["summary.md"],
        "read_first": ["role.yaml"], "do_not_read": [],
        "recommended_tools": ["Read"], "forbidden_actions": ["write_project"],
        "question_protocol": {"batch": True, "max_rounds": 3, "max_questions_per_round": 8},
        "stop_rules": {"max_tool_calls": 10},
        "handoff": {"to": ["reviewer"], "files": ["summary.md"]},
    }


def _playbook(name: str = "test_playbook") -> dict:
    return {
        "name": name,
        "version": 1,
        "description": "test playbook",
        "stages": [
            {"id": "req", "role": "test-role", "entry": "start", "outputs": ["requirement.md"]},
            {"id": "dev", "role": "test-role", "entry": "requirement approved", "outputs": ["patch"]},
        ],
        "budgets": {"max_review_loops": 3, "max_questions_per_role": 8},
    }


def _setup(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    role_path = vault / "roles" / "test-role" / "role.yaml"
    role_path.parent.mkdir(parents=True)
    role_path.write_text(yaml.safe_dump(_role()), encoding="utf-8")
    playbook_path = vault / "playbooks" / "test_playbook.yaml"
    playbook_path.parent.mkdir(parents=True)
    playbook_path.write_text(yaml.safe_dump(_playbook()), encoding="utf-8")
    code = tmp_path / "code"
    code.mkdir()
    assert attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data").ok
    return vault


@pytest.fixture
def live_server(tmp_path):
    vault = _setup(tmp_path)
    server, token, err = create_edit_server(vault_root=vault, port=0, token=TOKEN)
    assert err is None and server is not None
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.05), daemon=True)
    thread.start()
    try:
        yield server.server_address[1], vault
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _get(port: int, path: str):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def _post(port: int, path: str, data: dict):
    body = urllib.parse.urlencode(data).encode()
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=body, method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def _role_form_data(role: dict | None = None) -> dict:
    role = role or _role()
    return {
        "token": TOKEN,
        "version": str(role.get("version", 1)),
        "model": role.get("model", "default"),
        "purpose": role.get("purpose", ""),
        "stages": "\n".join(role.get("stages", [])),
        "inputs": "\n".join(role.get("inputs", [])),
        "outputs": "\n".join(role.get("outputs", [])),
        "read_first": "\n".join(role.get("read_first", [])),
        "do_not_read": "\n".join(role.get("do_not_read", [])),
        "tools": "\n".join(role.get("tools", [])),
        "recommended_tools": "\n".join(role.get("recommended_tools", [])),
        "forbidden_actions": "\n".join(role.get("forbidden_actions", [])),
        "batch": "on",
        "max_rounds": "3",
        "max_questions_per_round": "8",
        "max_tool_calls": "10",
        "max_wall_minutes": "",
        "conditions": "",
        "handoff_to": "\n".join((role.get("handoff") or {}).get("to", [])),
        "handoff_files": "\n".join((role.get("handoff") or {}).get("files", [])),
    }


def test_index_and_edit_page(live_server):
    port, _vault = live_server
    status, body = _get(port, "/")
    assert status == 200
    assert "test-role" in body
    assert "编排工作台" in body

    status, body = _get(port, "/roles")
    assert status == 200
    assert "test-role" in body

    status, body = _get(port, "/roles/test-role")
    assert status == 200
    assert "职责 purpose" in body
    assert "预览修改（不写入）" in body
    assert TOKEN in body

    status, body = _get(port, "/edit/role/test-role")
    assert status == 200
    assert "<textarea" in body
    assert TOKEN in body


def test_role_form_preview_and_apply(live_server):
    port, vault = live_server
    path = vault / "roles" / "test-role" / "role.yaml"
    before = path.read_bytes()

    data = _role_form_data(_role(purpose="表单预览"))
    status, body = _post(port, "/roles/test-role/preview", data)
    assert status == 200
    assert "预览通过（未写入）" in body
    assert path.read_bytes() == before

    status, body = _post(port, "/roles/test-role/apply", data)
    assert status == 200
    assert "已保存并生效" in body
    assert "表单预览" in path.read_text(encoding="utf-8")


def test_role_form_validation_error(live_server):
    port, vault = live_server
    path = vault / "roles" / "test-role" / "role.yaml"
    before = path.read_bytes()
    data = _role_form_data(_role(purpose=""))

    status, body = _post(port, "/roles/test-role/apply", data)
    assert status == 200
    assert "校验失败" in body
    assert path.read_bytes() == before


def _playbook_form_data(stages: list[dict] | None = None) -> dict:
    return {
        "token": TOKEN,
        "version": "1",
        "description": "test playbook",
        "max_review_loops": "3",
        "max_questions_per_role": "8",
        "max_question_rounds": "3",
        "stages_json": json.dumps(stages if stages is not None else _playbook()["stages"]),
    }


def test_playbook_visual_page(live_server):
    port, _vault = live_server
    status, body = _get(port, "/playbooks/test_playbook")
    assert status == 200
    assert "流程" in body
    assert "阶段细节" in body
    assert "拖动" in body
    assert "test-role" in body
    assert TOKEN in body
    assert "/roles/test-role" in body
    assert "flow-orientation" in body
    assert "全屏流程" in body
    assert "zoom-label" in body
    assert "蛇形换行" in body


def test_playbook_reorder_preview_and_apply(live_server):
    port, vault = live_server
    path = vault / "playbooks" / "test_playbook.yaml"
    before = path.read_bytes()
    reordered = list(reversed(_playbook()["stages"]))

    status, body = _post(port, "/playbooks/test_playbook/preview", _playbook_form_data(reordered))
    assert status == 200
    assert "预览通过（未写入）" in body
    assert path.read_bytes() == before

    status, body = _post(port, "/playbooks/test_playbook/apply", _playbook_form_data(reordered))
    assert status == 200
    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert [s["id"] for s in saved["stages"]] == ["dev", "req"]


def test_playbook_unknown_role_rejected(live_server):
    port, vault = live_server
    path = vault / "playbooks" / "test_playbook.yaml"
    before = path.read_bytes()
    stages = _playbook()["stages"]
    stages[0]["role"] = "ghost"

    status, body = _post(port, "/playbooks/test_playbook/apply", _playbook_form_data(stages))
    assert status == 200
    assert "校验失败" in body
    assert path.read_bytes() == before


def test_playbook_delete_stage(live_server):
    port, vault = live_server
    path = vault / "playbooks" / "test_playbook.yaml"
    one = [_playbook()["stages"][0]]

    status, body = _post(port, "/playbooks/test_playbook/apply", _playbook_form_data(one))
    assert status == 200
    assert "已保存并生效" in body
    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert len(saved["stages"]) == 1


def _state_form_data(**overrides) -> dict:
    data = {
        "token": TOKEN,
        "phase": "requirement",
        "role": "developer",
        "mode": "standard",
        "industry": "linux",
        "playbook": "test_playbook",
        "active_task": "T-20261128-001",
        "goals": "goal one\ngoal two",
        "stack": "cpp17\nqt5",
        "constraints": "no-trace",
    }
    data.update(overrides)
    return data


def test_guide_page(live_server):
    port, _vault = live_server
    status, body = _get(port, "/guide")
    assert status == 200
    assert "使用指南" in body
    assert "角色怎么改" in body
    assert "剧本怎么排" in body
    assert "改完怎么生效" in body
    assert "公司代码" in body

    status, home = _get(port, "/")
    assert status == 200
    assert 'href="/guide"' in home


def test_projects_page(live_server):
    port, _vault = live_server
    status, body = _get(port, "/projects")
    assert status == 200
    assert "code_init" in body
    assert "project-analyst" in body
    assert "打开项目状态" in body
    assert "phase-bar" in body


def test_session_page_shows_live_state(live_server):
    port, _vault = live_server
    status, body = _get(port, "/session/proj")
    assert status == 200
    assert "会话：proj" in body
    assert "Role timeline" in body
    assert "Recent events" in body
    assert "Active handoff" in body
    assert 'href="/projects/proj"' in body
    assert 'iframe src="/projects/proj"' in body
    assert 'iframe src="/roles"' in body
    assert 'iframe src="/playbooks"' in body
    assert "没有运行中的 stage" in body


def test_session_page_shows_stage_lock(live_server):
    port, vault = live_server
    from aiflow.core import session_lock

    lock, _conflict, err = session_lock.acquire(
        vault, "proj", stage="requirement", task="T-1",
    )
    assert err is None and lock is not None
    status, body = _get(port, "/session/proj")
    assert status == 200
    assert "运行中" in body
    assert "pending" in body


def test_project_state_form_page(live_server):
    port, _vault = live_server
    status, body = _get(port, "/projects/proj")
    assert status == 200
    assert "项目状态" in body
    assert "可转阶段" in body
    assert "code_init" in body
    assert "phase-bar" in body
    assert TOKEN in body


def test_project_state_preview_and_apply(live_server):
    port, vault = live_server
    path = vault / "projects" / "proj" / "state.yaml"
    before = path.read_bytes()

    status, body = _post(port, "/projects/proj/preview", _state_form_data())
    assert status == 200
    assert "预览通过（未写入）" in body
    assert path.read_bytes() == before

    status, body = _post(port, "/projects/proj/apply", _state_form_data())
    assert status == 200
    assert "已保存并生效" in body
    state = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert state["project"]["phase"] == "requirement"
    assert state["role"] == "developer"
    assert state["project"]["active_task"] == "T-20261128-001"


def test_project_state_invalid_transition_rejected(live_server):
    port, vault = live_server
    path = vault / "projects" / "proj" / "state.yaml"
    before = path.read_bytes()

    status, body = _post(port, "/projects/proj/apply", _state_form_data(phase="done"))
    assert status == 200
    assert "校验失败" in body
    assert path.read_bytes() == before


def test_preview_requires_token_and_does_not_write(live_server):
    port, vault = live_server
    path = vault / "roles" / "test-role" / "role.yaml"
    before = path.read_bytes()
    text = yaml.safe_dump(_role(purpose="changed purpose"))

    status, _body = _post(port, "/preview", {
        "kind": "role", "name": "test-role", "text": text,
    })
    assert status == 403
    assert path.read_bytes() == before

    status, body = _post(port, "/preview", {
        "token": TOKEN, "kind": "role", "name": "test-role", "text": text,
    })
    assert status == 200
    assert "changed purpose" in body
    assert path.read_bytes() == before


def test_apply_and_rollback(live_server):
    port, vault = live_server
    path = vault / "roles" / "test-role" / "role.yaml"
    original = path.read_text(encoding="utf-8")
    text = yaml.safe_dump(_role(purpose="applied purpose"))

    status, body = _post(port, "/apply", {
        "token": TOKEN, "kind": "role", "name": "test-role", "text": text,
    })
    assert status == 200
    assert "applied purpose" in path.read_text(encoding="utf-8")

    status, body = _get(port, "/history/role/test-role")
    assert status == 200
    assert "rollback" in body

    # rollback latest version (the pre-apply content)
    status, body = _post(port, "/rollback", {
        "token": TOKEN, "kind": "role", "name": "test-role",
    })
    assert status == 200
    assert path.read_text(encoding="utf-8") == original


def test_invalid_yaml_does_not_write(live_server):
    port, vault = live_server
    path = vault / "roles" / "test-role" / "role.yaml"
    before = path.read_bytes()

    status, body = _post(port, "/apply", {
        "token": TOKEN, "kind": "role", "name": "test-role",
        "text": "name: [broken",
    })
    assert status == 200
    assert "校验失败" in body
    assert path.read_bytes() == before


def test_body_limit(live_server, monkeypatch):
    port, _vault = live_server
    from aiflow.tools import edit_server
    monkeypatch.setattr(edit_server, "_MAX_BODY", 10)

    status, _body = _post(port, "/preview", {"token": TOKEN, "text": "x" * 50})
    assert status == 413


def test_rejects_non_loopback(tmp_path):
    vault = _setup(tmp_path)
    server, token, err = create_edit_server(vault_root=vault, host="0.0.0.0")
    assert server is None and token == ""
    assert "non-loopback" in err


def test_cli_serve_rejects_remote_host(tmp_path, capsys):
    from aiflow.cli import main

    vault = _setup(tmp_path)
    rc = main(["edit", "serve", "--host", "0.0.0.0", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 1
    assert not payload["ok"]
    assert "non-loopback" in payload["errors"][0]["message"]

def test_apply_blocked_by_stage_lock_saves_pending(live_server):
    port, vault = live_server
    from aiflow.core import session_lock
    from aiflow.tools.pending import apply_pending

    session_lock.acquire(vault, "proj", stage="scope", task="T-1")
    path = vault / "roles" / "test-role" / "role.yaml"
    before = path.read_bytes()

    data = _role_form_data(_role(purpose="blocked change"))
    status, body = _post(port, "/roles/test-role/apply", data)
    assert status == 409
    assert "pending draft" in body
    assert path.read_bytes() == before

    pending = list((vault / ".history" / "pending" / "role" / "test-role").glob("*.yaml"))
    assert pending

    session_lock.release(vault, "proj")
    r = apply_pending("role", "test-role", vault_root=vault, yes=True)
    assert r.ok, r.to_dict()
    assert "blocked change" in path.read_text(encoding="utf-8")


def test_new_role_page_create_and_delete(live_server):
    port, vault = live_server
    status, body = _get(port, "/new/role")
    assert status == 200 and "新建角色" in body and TOKEN in body

    status, _body = _post(port, "/new/role/apply", {"token": TOKEN, "name": "ui-role"})
    assert status == 200
    role_path = vault / "roles" / "ui-role" / "role.yaml"
    assert role_path.is_file()

    status, _body = _post(port, "/roles/ui-role/delete", {"token": TOKEN})
    assert status == 200
    assert not (vault / "roles" / "ui-role").exists()


def test_new_playbook_page_create_and_delete(live_server):
    port, vault = live_server
    status, body = _get(port, "/new/playbook")
    assert status == 200 and "新建剧本" in body

    status, _body = _post(port, "/new/playbook/apply", {"token": TOKEN, "name": "ui_playbook"})
    assert status == 200
    assert (vault / "playbooks" / "ui_playbook.yaml").is_file()

    status, _body = _post(port, "/playbooks/ui_playbook/delete", {"token": TOKEN})
    assert status == 200
    assert not (vault / "playbooks" / "ui_playbook.yaml").exists()


def test_start_page_generates_request(live_server):
    port, vault = live_server
    status, body = _get(port, "/start")
    assert status == 200 and "开始会话" in body and "生成启动提示词" in body

    status, body = _post(port, "/start/apply", {
        "token": TOKEN, "project": "proj", "intent": "architecture", "playbook": "",
    })
    assert status == 200
    assert "启动提示词" in body
    assert "conductor start" in body
    assert list((vault / ".ui" / "requests").glob("*.json"))


def test_session_page_has_auto_refresh(live_server):
    port, _vault = live_server
    status, body = _get(port, "/session/proj")
    assert status == 200
    assert 'http-equiv="refresh"' in body
    assert "Stage elapsed" in body
