"""P4-6 契约：write policy + PreToolUse write guard + 安装/卸载。

位置：tests/contract/test_hooks_write_guard.py
契约：
  1) 受保护根来自 vault/projects/index.yaml 与 data/workspaces/index.json；
  2) 路径边界/软链/相对路径/.. 不能逃逸；
  3) 主 CC 放行；子 agent 只能写 allowed_roots/allowed_globs；
  4) 策略缺失时主 CC 放行、子 agent 写工具 fail-closed；
  5) Bash 写模式 best-effort 拒绝，只读命令放行；
  6) 安装默认 dry-run；合并 settings 保留用户配置；卸载只移除 aiflow 条目；
  7) 被拒绝的 hook 输出 JSON deny，且日志不含文件内容。
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow
import yaml

from aiflow.core.write_policy import (
    build_policy,
    collect_protected_roots,
    is_under,
    normalize_path,
    payload_path,
)
from aiflow.tools import hooks as hooks_tool

ROOT = Path(__file__).resolve().parents[2]
GUARD_PATH = ROOT / "cc_skills" / "conductor" / "hooks" / "write_guard.py"


@pytest.fixture(scope="module")
def guard():
    spec = importlib.util.spec_from_file_location("aiflow_write_guard_under_test", GUARD_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_roots(tmp_path: Path) -> dict[str, Path]:
    vault = tmp_path / "vault"
    data = tmp_path / "data"
    company = tmp_path / "company"
    for path in (vault, data, company):
        path.mkdir(parents=True, exist_ok=True)
    return {"vault": vault, "data": data, "company": company}


def _policy(tmp_path: Path, **overrides) -> dict:
    roots = _make_roots(tmp_path)
    policy = {
        "version": 1,
        "enabled": True,
        "mode": "strict_subagent",
        "allowed_roots": [str(roots["vault"]), str(roots["data"])],
        "allowed_globs": ["/tmp/aiflow-*"],
        "protected_roots": [str(roots["company"])],
        "bash_policy": "deny_write_patterns",
        "allow_nested_agents": False,
        "audit_main_writes_to_protected": True,
        "log_path": str(tmp_path / "logs" / "write-guard.jsonl"),
    }
    policy.update(overrides)
    return policy


def _write_policy(tmp_path: Path, policy: dict) -> Path:
    path = tmp_path / "write-policy.json"
    path.write_text(json.dumps(policy), encoding="utf-8")
    return path


def _payload(tmp_path: Path, tool: str, *, file_path=None, command=None, subagent=False, cwd=None) -> dict:
    tool_input = {}
    if file_path is not None:
        tool_input["file_path"] = str(file_path)
    if command is not None:
        tool_input["command"] = command
    payload = {"tool_name": tool, "cwd": str(cwd or tmp_path), "tool_input": tool_input}
    if subagent:
        payload["agent_id"] = "agent-123"
        payload["agent_type"] = "general-purpose"
    return payload


def _run_guard(tmp_path: Path, payload: dict, policy_path: Path | None, *extra_args: str):
    env = os.environ.copy()
    # isolate Path.home() so a real ~/.aiflow policy can never affect tests
    env["HOME"] = str(tmp_path / "guard-home")
    env["USERPROFILE"] = env["HOME"]
    if policy_path is not None:
        env["AIFLOW_WRITE_POLICY"] = str(policy_path)
    else:
        env.pop("AIFLOW_WRITE_POLICY", None)
    return subprocess.run(
        [sys.executable, "-I", str(GUARD_PATH), *extra_args],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


# ---------------------------------------------------------------------------
# policy derivation / path matching
# ---------------------------------------------------------------------------

def test_collect_protected_roots_from_vault_and_data(tmp_path):
    roots = _make_roots(tmp_path)
    company_a = tmp_path / "company-a"
    company_b = tmp_path / "company-b"
    (roots["vault"] / "projects").mkdir(parents=True)
    (roots["vault"] / "projects" / "index.yaml").write_text(
        yaml.safe_dump({"version": 1, "projects": [{"name": "a", "code_root": str(company_a)}]}),
        encoding="utf-8",
    )
    internal = roots["data"] / "workspaces" / "self-probe"
    (roots["data"] / "workspaces").mkdir(parents=True, exist_ok=True)
    (roots["data"] / "workspaces" / "index.json").write_text(
        json.dumps({"version": 1, "projects": {str(company_b): "b", str(internal): "self"}}),
        encoding="utf-8",
    )

    found = collect_protected_roots(vault_root=roots["vault"], data_root=roots["data"])

    assert normalize_path(company_a) in found
    assert normalize_path(company_b) in found
    assert normalize_path(internal) not in found


def test_collect_protected_roots_ignores_bad_index(tmp_path):
    roots = _make_roots(tmp_path)
    (roots["vault"] / "projects").mkdir(parents=True)
    (roots["vault"] / "projects" / "index.yaml").write_text("not: [valid", encoding="utf-8")
    (roots["data"] / "workspaces").mkdir(parents=True)
    (roots["data"] / "workspaces" / "index.json").write_text("{bad", encoding="utf-8")

    assert collect_protected_roots(vault_root=roots["vault"], data_root=roots["data"]) == []


def test_build_policy_defaults(tmp_path):
    roots = _make_roots(tmp_path)
    policy = build_policy(
        vault_root=roots["vault"],
        data_root=roots["data"],
        home=tmp_path / "home",
    )

    assert normalize_path(roots["vault"]) in policy["allowed_roots"]
    assert normalize_path(roots["data"]) in policy["allowed_roots"]
    assert "/tmp/aiflow-*" in policy["allowed_globs"]
    assert policy["log_path"].startswith(str(tmp_path / "home"))
    assert policy["scope_roots"] == policy["protected_roots"]


def test_is_under_respects_boundaries(tmp_path):
    assert is_under("/opt/App/x", "/opt/App")
    assert not is_under("/opt/App2/x", "/opt/App")
    assert is_under(str(tmp_path / "a"), str(tmp_path))


def test_symlink_escape_is_resolved(tmp_path):
    roots = _make_roots(tmp_path)
    link = roots["vault"] / "escape"
    link.symlink_to(roots["company"], target_is_directory=True)

    assert not is_under(link / "secret.txt", roots["vault"])
    assert is_under(link / "secret.txt", roots["company"])


def test_payload_path_relative_and_dotdot(tmp_path):
    payload = {"tool_input": {"file_path": "../company/secret.txt"}, "cwd": str(tmp_path / "vault")}
    resolved = payload_path(payload)
    assert resolved == normalize_path(tmp_path / "company" / "secret.txt")


# ---------------------------------------------------------------------------
# pure decision logic
# ---------------------------------------------------------------------------

def test_main_agent_allowed_even_in_protected_root(tmp_path, guard):
    roots = _make_roots(tmp_path)
    result = guard.decide(
        _payload(tmp_path, "Write", file_path=roots["company"] / "main.c"),
        _policy(tmp_path),
    )
    assert result["decision"] == "allow"
    assert result["protected"] is True


def test_subagent_allowed_in_vault_and_data(tmp_path, guard):
    roots = _make_roots(tmp_path)
    policy = _policy(tmp_path)
    for path in (roots["vault"] / "handoffs" / "t.md", roots["data"] / "notes.md"):
        result = guard.decide(
            _payload(tmp_path, "Write", file_path=path, subagent=True, cwd=roots["company"]),
            policy,
        )
        assert result["decision"] == "allow", path


def test_subagent_denied_in_company_and_outside(tmp_path, guard):
    roots = _make_roots(tmp_path)
    policy = _policy(tmp_path)
    for path in (roots["company"] / "main.c", tmp_path / "elsewhere" / "x.txt", "/etc/passwd"):
        result = guard.decide(
            _payload(tmp_path, "Edit", file_path=path, subagent=True, cwd=roots["company"]),
            policy,
        )
        assert result["decision"] == "deny", path
        assert "may not write" in result["reason"], path


def test_subagent_outside_aiflow_scope_is_noop(tmp_path, guard):
    policy = _policy(tmp_path)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    for payload in (
        _payload(tmp_path, "Write", file_path=unrelated / "x.txt", subagent=True),
        _payload(tmp_path, "Bash", command="echo x > out.txt", subagent=True),
        _payload(tmp_path, "Agent", subagent=True),
    ):
        assert guard.decide(payload, policy)["decision"] == "allow"


def test_protected_target_enforced_outside_scope(tmp_path, guard):
    roots = _make_roots(tmp_path)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    result = guard.decide(
        _payload(tmp_path, "Write", file_path=roots["company"] / "x.c", subagent=True, cwd=unrelated),
        _policy(tmp_path),
    )
    assert result["decision"] == "deny"


def test_bash_protected_path_enforced_outside_scope(tmp_path, guard):
    roots = _make_roots(tmp_path)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    command = f"echo x > {roots['company']}/x.c"
    result = guard.decide(
        _payload(tmp_path, "Bash", command=command, subagent=True, cwd=unrelated),
        _policy(tmp_path),
    )
    assert result["decision"] == "deny"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows drive-letter/backslash path")
def test_bash_protected_path_with_windows_backslashes(tmp_path, guard):
    roots = _make_roots(tmp_path)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    command = f"echo x > {roots['company']}\\x.c"
    result = guard.decide(
        _payload(tmp_path, "Bash", command=command, subagent=True, cwd=unrelated),
        _policy(tmp_path),
    )
    assert result["decision"] == "deny"


def test_conductor_general_purpose_may_write_build_and_spawn(tmp_path, guard):
    roots = _make_roots(tmp_path)
    policy = _policy(
        tmp_path,
        conductor_roots=[str(roots["company"])],
        conductor_agent_types=["general-purpose"],
        allow_conductor_nested_agents=True,
    )

    write = _payload(
        tmp_path, "Write", file_path=roots["company"] / "x.c",
        subagent=True, cwd=roots["company"],
    )
    assert guard.decide(write, policy)["decision"] == "allow"

    build = _payload(
        tmp_path, "Bash", command="make -j4", subagent=True, cwd=roots["company"],
    )
    assert guard.decide(build, policy)["decision"] == "allow"

    for command in (
        "make -j4 2>/dev/null",
        "qmake x.pro 2>/dev/null && make -j4 2>/dev/null",
        "grep -R x src 2>/dev/null",
        "echo x >/dev/null",
    ):
        result = guard.decide(
            _payload(tmp_path, "Bash", command=command, subagent=True, cwd=roots["company"]),
            policy,
        )
        assert result["decision"] == "allow", command

    for command in ("echo x > /etc/passwd", "echo x > ~/x"):
        result = guard.decide(
            _payload(tmp_path, "Bash", command=command, subagent=True, cwd=roots["company"]),
            policy,
        )
        assert result["decision"] == "deny", command

    nested = _payload(tmp_path, "Agent", subagent=True, cwd=roots["company"])
    assert guard.decide(nested, policy)["decision"] == "allow"

    deploy = _payload(
        tmp_path, "Bash", command="aiflow deploy --profile x",
        subagent=True, cwd=roots["company"],
    )
    assert guard.decide(deploy, policy)["decision"] == "deny"

    systemctl = _payload(
        tmp_path, "Bash", command="systemctl restart main_application",
        subagent=True, cwd=roots["company"],
    )
    assert guard.decide(systemctl, policy)["decision"] == "deny"


def test_conductor_role_agent_still_read_only(tmp_path, guard):
    roots = _make_roots(tmp_path)
    policy = _policy(
        tmp_path,
        conductor_roots=[str(roots["company"])],
        conductor_agent_types=["general-purpose"],
    )
    payload = _payload(
        tmp_path, "Write", file_path=roots["company"] / "x.c",
        subagent=True, cwd=roots["company"],
    )
    payload["agent_type"] = "Explore"
    assert guard.decide(payload, policy)["decision"] == "deny"


def test_bash_protected_prefix_sibling_is_allowed(tmp_path, guard):
    """d8007-dayB 不能被 d8007 的子串匹配误判为受保护。"""
    roots = _make_roots(tmp_path)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    sibling = str(roots["company"]) + "-dayB"
    result = guard.decide(
        _payload(
            tmp_path, "Bash",
            command=f"cd {sibling} && make -j",
            subagent=True, cwd=unrelated,
        ),
        _policy(tmp_path),
    )
    assert result["decision"] == "allow"


def test_subagent_allowed_glob(tmp_path, guard):
    roots = _make_roots(tmp_path)
    lab = tmp_path / "lab-x" / "scratch.txt"
    policy = _policy(tmp_path, allowed_globs=[str(tmp_path / "lab-*")])
    result = guard.decide(
        _payload(
            tmp_path,
            "Write",
            file_path=lab,
            subagent=True,
            cwd=roots["company"],
        ),
        policy,
    )
    assert result["decision"] == "allow"


def test_subagent_symlink_escape_denied(tmp_path, guard):
    roots = _make_roots(tmp_path)
    link = roots["vault"] / "escape"
    link.symlink_to(roots["company"], target_is_directory=True)
    result = guard.decide(
        _payload(tmp_path, "Write", file_path=link / "x.c", subagent=True),
        _policy(tmp_path),
    )
    assert result["decision"] == "deny"


def test_missing_policy_is_fail_closed_for_subagent_writes(tmp_path, guard):
    policy = _policy(tmp_path)
    assert guard.decide(_payload(tmp_path, "Write", file_path=tmp_path / "x"), None)["decision"] == "allow"
    denied = guard.decide(_payload(tmp_path, "Write", file_path=tmp_path / "x", subagent=True), None)
    assert denied["decision"] == "deny"
    read_ok = guard.decide(_payload(tmp_path, "Read", file_path=tmp_path / "x", subagent=True), None)
    assert read_ok["decision"] == "allow"
    # policy variable is intentionally unused above; keep the fixture contract explicit
    assert policy["mode"] == "strict_subagent"


def test_subagent_bash_write_patterns(tmp_path, guard):
    roots = _make_roots(tmp_path)
    policy = _policy(tmp_path)
    for command in (
        "echo x > out.txt", "cp a b", "rm -rf build", "git apply p.diff",
        "sed -i s/a/b/ f.c", "python3 -c \"open('x','w')\"", "bash -c 'touch x'",
        "python3 - <<'PY'\nopen('x','w').write('y')\nPY",
        "node - <<'JS'\nrequire('fs').writeFileSync('x','y')\nJS",
        "scp a host:/tmp/x", "make -j4", "pip install foo",
        "systemctl restart main_application", "aiflow deploy --profile p",
        "aiflow project remember --project p --type decision --title x --summary y",
        "aiflow project candidates discard --project p --file f.yaml --yes",
        "tar -xzf x.tgz", "ln -s a b", "awk -i inplace '{print}' f",
    ):
        result = guard.decide(
            _payload(tmp_path, "Bash", command=command, subagent=True, cwd=roots["company"]),
            policy,
        )
        assert result["decision"] == "deny", command
    for command in (
        "rg TODO vault/", "grep -R x data/", "git status", "git diff --stat", "ls -la",
        "aiflow brief", "aiflow doctor", "aiflow playbook list",
        "aiflow recall --project p --query x",
        "aiflow project candidates list --project p",
        "rg make src/", "echo x 2>/dev/null", "echo x >/dev/null",
    ):
        result = guard.decide(
            _payload(tmp_path, "Bash", command=command, subagent=True, cwd=roots["company"]),
            policy,
        )
        assert result["decision"] == "allow", command


def test_subagent_bash_policy_modes(tmp_path, guard):
    roots = _make_roots(tmp_path)
    payload = _payload(tmp_path, "Bash", command="echo hi", subagent=True, cwd=roots["company"])
    assert guard.decide(payload, _policy(tmp_path, bash_policy="deny"))["decision"] == "deny"
    assert guard.decide(payload, _policy(tmp_path, bash_policy="audit"))["decision"] == "allow"
    assert guard.decide(payload, _policy(tmp_path, bash_policy="typo"))["decision"] == "deny"


def test_subagent_nested_agents_denied(tmp_path, guard):
    roots = _make_roots(tmp_path)
    payload = _payload(tmp_path, "Agent", subagent=True, cwd=roots["company"])
    assert guard.decide(payload, _policy(tmp_path))["decision"] == "deny"
    assert guard.decide(payload, _policy(tmp_path, allow_nested_agents=True))["decision"] == "allow"
    assert guard.decide(payload, _policy(tmp_path, allow_nested_agents="false"))["decision"] == "deny"
    assert guard.decide(_payload(tmp_path, "Agent"), _policy(tmp_path))["decision"] == "allow"


# ---------------------------------------------------------------------------
# subprocess / hook protocol
# ---------------------------------------------------------------------------

def test_hook_deny_emits_json_and_exit_zero(tmp_path):
    roots = _make_roots(tmp_path)
    policy_path = _write_policy(tmp_path, _policy(tmp_path))
    proc = _run_guard(
        tmp_path,
        _payload(tmp_path, "Write", file_path=roots["company"] / "x.c", subagent=True),
        policy_path,
    )
    assert proc.returncode == 0
    out = json.loads(proc.stdout)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "may not write" in out["hookSpecificOutput"]["permissionDecisionReason"]


def test_hook_main_allowed_emits_nothing(tmp_path):
    policy_path = _write_policy(tmp_path, _policy(tmp_path))
    proc = _run_guard(tmp_path, _payload(tmp_path, "Write", file_path=tmp_path / "x.c"), policy_path)
    assert proc.returncode == 0
    assert proc.stdout.strip() == ""


def test_hook_accepts_policy_argument(tmp_path):
    roots = _make_roots(tmp_path)
    policy_path = _write_policy(tmp_path, _policy(tmp_path))
    proc = _run_guard(
        tmp_path,
        _payload(tmp_path, "Write", file_path=roots["company"] / "x.c", subagent=True),
        None,
        "--policy",
        str(policy_path),
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_hook_malformed_stdin_fails_open(tmp_path):
    proc = subprocess.run(
        [sys.executable, "-I", str(GUARD_PATH)],
        input="{not json",
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0
    assert proc.stdout.strip() == ""


def test_hook_missing_policy_denies_subagent_write(tmp_path):
    roots = _make_roots(tmp_path)
    proc = _run_guard(
        tmp_path,
        _payload(tmp_path, "Write", file_path=roots["company"] / "x.c", subagent=True),
        None,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_hook_does_not_log_allowed_read_bash(tmp_path):
    policy = _policy(tmp_path)
    policy_path = _write_policy(tmp_path, policy)
    proc = _run_guard(
        tmp_path,
        _payload(tmp_path, "Bash", command="ls -la vault", subagent=True),
        policy_path,
    )
    assert proc.returncode == 0
    assert proc.stdout.strip() == ""
    assert not (tmp_path / "logs" / "write-guard.jsonl").exists()


def test_hook_logs_decision_without_content(tmp_path):
    roots = _make_roots(tmp_path)
    policy = _policy(tmp_path)
    policy_path = _write_policy(tmp_path, policy)
    payload = _payload(tmp_path, "Write", file_path=roots["company"] / "x.c", subagent=True)
    payload["tool_input"]["content"] = "SECRET-CONTENT"
    proc = _run_guard(tmp_path, payload, policy_path)
    assert proc.returncode == 0

    lines = (tmp_path / "logs" / "write-guard.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["decision"] == "deny"
    assert record["tool"] == "Write"
    assert "SECRET-CONTENT" not in json.dumps(record)


# ---------------------------------------------------------------------------
# install / uninstall
# ---------------------------------------------------------------------------

def _settings_fixture(tmp_path: Path) -> tuple[Path, dict]:
    home = tmp_path / "home"
    settings_path = home / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True)
    original = {
        "env": {"KEEP": "1"},
        "hooks": {
            "PreToolUse": [
                {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo user-hook"}]}
            ]
        },
    }
    settings_path.write_text(json.dumps(original, indent=2), encoding="utf-8")
    return settings_path, original


def test_install_dry_run_writes_nothing(tmp_path):
    settings_path, original = _settings_fixture(tmp_path)
    before = settings_path.read_bytes()

    result = hooks_tool.install(
        home=tmp_path / "home",
        settings_path=settings_path,
        dry_run=True,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
    )

    assert result.ok and result.data["dry_run"] is True
    assert settings_path.read_bytes() == before
    assert not (tmp_path / "home" / ".aiflow" / "hooks" / "write_guard.py").exists()
    assert not (tmp_path / "home" / ".aiflow" / "hooks" / "write-policy.json").exists()
    assert json.loads(settings_path.read_text()) == original


def test_install_merges_settings_and_backs_up(tmp_path):
    settings_path, original = _settings_fixture(tmp_path)
    result = hooks_tool.install(
        home=tmp_path / "home",
        settings_path=settings_path,
        dry_run=False,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
    )

    assert result.ok, result.to_dict()
    installed = json.loads(settings_path.read_text())
    assert installed["env"] == {"KEEP": "1"}
    entries = installed["hooks"]["PreToolUse"]
    assert len(entries) == 2
    assert entries[0] == original["hooks"]["PreToolUse"][0]
    assert "write_guard.py" in entries[1]["hooks"][0]["command"]

    script = tmp_path / "home" / ".aiflow" / "hooks" / "write_guard.py"
    policy = tmp_path / "home" / ".aiflow" / "hooks" / "write-policy.json"
    assert script.is_file()
    assert policy.is_file()
    backups = list((tmp_path / "home" / ".aiflow" / "backups").glob("settings-*.json"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text()) == original


def test_install_is_idempotent(tmp_path):
    settings_path, _ = _settings_fixture(tmp_path)
    for _ in range(2):
        result = hooks_tool.install(
            home=tmp_path / "home",
            settings_path=settings_path,
            dry_run=False,
            vault_root=tmp_path / "vault",
            data_root=tmp_path / "data",
        )
        assert result.ok
    entries = json.loads(settings_path.read_text())["hooks"]["PreToolUse"]
    ours = [e for e in entries if "write_guard.py" in json.dumps(e)]
    assert len(ours) == 1
    assert len(entries) == 2


def test_install_refuses_malformed_settings(tmp_path):
    settings_path, _ = _settings_fixture(tmp_path)
    settings_path.write_text("{broken", encoding="utf-8")
    before = settings_path.read_bytes()

    result = hooks_tool.install(
        home=tmp_path / "home",
        settings_path=settings_path,
        dry_run=False,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
    )

    assert not result.ok
    assert settings_path.read_bytes() == before
    assert not (tmp_path / "home" / ".aiflow" / "hooks" / "write_guard.py").exists()


def test_uninstall_removes_only_ours(tmp_path):
    settings_path, original = _settings_fixture(tmp_path)
    assert hooks_tool.install(
        home=tmp_path / "home",
        settings_path=settings_path,
        dry_run=False,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
    ).ok

    result = hooks_tool.uninstall(
        home=tmp_path / "home",
        settings_path=settings_path,
        dry_run=False,
    )

    assert result.ok, result.to_dict()
    installed = json.loads(settings_path.read_text())
    assert installed["hooks"]["PreToolUse"] == original["hooks"]["PreToolUse"]
    assert installed["env"] == {"KEEP": "1"}
    assert not (tmp_path / "home" / ".aiflow" / "hooks" / "write_guard.py").exists()
    assert not (tmp_path / "home" / ".aiflow" / "hooks" / "write-policy.json").exists()


def test_install_follows_settings_symlink(tmp_path):
    real_dir = tmp_path / "dotfiles"
    real_dir.mkdir()
    real_settings = real_dir / "settings.json"
    real_settings.write_text(json.dumps({"env": {"KEEP": "1"}}), encoding="utf-8")
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    link = home / ".claude" / "settings.json"
    link.symlink_to(real_settings)

    result = hooks_tool.install(
        home=home,
        settings_path=link,
        dry_run=False,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
    )

    assert result.ok, result.to_dict()
    assert link.is_symlink()
    assert "write_guard.py" in real_settings.read_text(encoding="utf-8")


def test_status_reports_install_state(tmp_path):
    settings_path, _ = _settings_fixture(tmp_path)
    assert hooks_tool.status(home=tmp_path / "home", settings_path=settings_path).data["installed"] is False

    hooks_tool.install(
        home=tmp_path / "home",
        settings_path=settings_path,
        dry_run=False,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
    )
    state = hooks_tool.status(home=tmp_path / "home", settings_path=settings_path).data
    assert state["installed"] is True
    assert state["script_exists"] is True
    assert state["policy_exists"] is True


def test_cli_hooks_status(tmp_path, capsys):
    from aiflow.cli import main

    settings_path, _ = _settings_fixture(tmp_path)
    rc = main(["hooks", "status", "--home", str(tmp_path / "home"), "--settings", str(settings_path)])

    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert payload["data"]["installed"] is False

    rc = main([
        "hooks", "status", "--home", str(tmp_path / "home"),
        "--settings", str(settings_path), "--json",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["installed"] is False


def test_cli_hooks_install_defaults_to_dry_run(tmp_path, capsys):
    from aiflow.cli import main

    settings_path, _ = _settings_fixture(tmp_path)
    before = settings_path.read_bytes()
    rc = main([
        "hooks", "install",
        "--home", str(tmp_path / "home"),
        "--settings", str(settings_path),
        "--vault-root", str(tmp_path / "vault"),
        "--data-root", str(tmp_path / "data"),
    ])

    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert payload["data"]["dry_run"] is True
    assert settings_path.read_bytes() == before
    assert not (tmp_path / "home" / ".aiflow" / "hooks" / "write_guard.py").exists()

def test_guard_bypass_same_path_denied_and_logged(tmp_path):
    roots = _make_roots(tmp_path)
    policy = _policy(tmp_path)
    policy_path = _write_policy(tmp_path, policy)
    target = roots["company"] / "x.c"
    payload = _payload(
        tmp_path, "Write", file_path=target, subagent=True, cwd=roots["company"],
    )

    first = _run_guard(tmp_path, payload, policy_path)
    assert first.returncode == 0
    assert "permissionDecision" in first.stdout and "deny" in first.stdout

    second = _run_guard(tmp_path, payload, policy_path)
    assert second.returncode == 0
    result = json.loads(second.stdout)
    reason = result["hookSpecificOutput"]["permissionDecisionReason"]
    assert "guard_bypass" in reason

    rows = [
        json.loads(line)
        for line in (tmp_path / "logs" / "write-guard.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert any(row.get("bypass") is True and row["decision"] == "deny" for row in rows)


def test_guard_bypass_audits_allowed_write_after_denial(tmp_path):
    roots = _make_roots(tmp_path)
    policy = _policy(tmp_path)
    policy_path = _write_policy(tmp_path, policy)
    denied = _payload(
        tmp_path, "Write", file_path=roots["company"] / "x.c",
        subagent=True, cwd=roots["company"],
    )
    first = _run_guard(tmp_path, denied, policy_path)
    assert "deny" in first.stdout

    allowed = _payload(
        tmp_path, "Write", file_path=roots["vault"] / "note.md",
        subagent=True, cwd=roots["company"],
    )
    second = _run_guard(tmp_path, allowed, policy_path)
    assert second.returncode == 0
    assert second.stdout.strip() == ""

    rows = [
        json.loads(line)
        for line in (tmp_path / "logs" / "write-guard.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert any(row.get("bypass") is True and row["decision"] == "allow" for row in rows)


# ---------- hook 命令的平台入口（Windows 无 python3） ----------

def test_hook_command_posix_uses_absolute_python(tmp_path):
    exe = "/usr/bin/python3"
    cmd = hooks_tool._command(
        tmp_path / "write_guard.py", tmp_path / "write-policy.json",
        os_name="posix", python_exe=exe,
    )
    assert cmd.startswith(exe + " -I ")
    assert "--policy" in cmd


def test_hook_command_windows_uses_absolute_python(tmp_path):
    exe = r"C:\Green Runtime\python\python.exe"
    cmd = hooks_tool._command(
        tmp_path / "write_guard.py", tmp_path / "write-policy.json",
        os_name="nt", python_exe=exe,
    )
    assert cmd.startswith(f'"{exe}"')
    assert "-I" in cmd and "--policy" in cmd
    assert not cmd.startswith("python3")


def test_is_under_windows_case_insensitive(monkeypatch, tmp_path):
    """Windows 文件系统大小写不敏感：normcase 后仍判定为同一子树。"""
    import posixpath

    monkeypatch.setattr(posixpath, "normcase", lambda p: str(p).lower(), raising=False)
    assert is_under(str(tmp_path / "App" / "x"), str(tmp_path / "app"))
