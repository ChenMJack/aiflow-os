"""P0-1：gdb_attach 的 process_name 命令注入防护。

改前：process_name 裸拼进 pgrep 和 echo，再被 bash -c '...' 和 ssh 远程 shell 解析，
      含 ; / ' / $() 会逃逸。
改后：process_name 经 shlex.quote 后通过 bash -c <script> -- <quoted> 位置参数传入，
      脚本内用 "$1" 引用，不再裸拼。
"""
import shlex

from aiflow.core.result import PolicyDecision, make_success
from aiflow.tools import debug_gdb


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="")


def _capture_cmd(process_name, monkeypatch):
    captured = {}

    def fake_ssh(profile_path, cmd, timeout=30):
        captured["cmd"] = cmd
        return make_success("ssh_run", data={"stdout": "bt output"})

    monkeypatch.setattr(debug_gdb, "ssh_run", fake_ssh)
    monkeypatch.setattr(debug_gdb.policy, "check", lambda ctx: _allow())
    debug_gdb.gdb_attach("p.yaml", process_name, timeout=10)
    return captured["cmd"]


def test_semicolon_not_bare_in_ssh_command(monkeypatch):
    name = "myapp; touch /tmp/pwned"
    cmd = _capture_cmd(name, monkeypatch)
    assert f"pgrep -f {name}" not in cmd, f"process_name 被裸拼进 pgrep:\n{cmd}"
    assert f"Process {name} not found" not in cmd, f"process_name 被裸拼进 echo:\n{cmd}"


def test_process_name_is_shlex_quoted(monkeypatch):
    name = "myapp; touch /tmp/pwned"
    cmd = _capture_cmd(name, monkeypatch)
    assert shlex.quote(name) in cmd, f"process_name 未 shlex.quote。期望包含 {shlex.quote(name)!r}，实际:\n{cmd}"


def test_script_uses_positional_param(monkeypatch):
    cmd = _capture_cmd("myapp", monkeypatch)
    assert '"$1"' in cmd or "$1" in cmd, f"脚本未使用位置参数 $1:\n{cmd}"


def test_single_quote_does_not_escape_bash_c(monkeypatch):
    name = "it's-a-proc"
    cmd = _capture_cmd(name, monkeypatch)
    assert shlex.quote(name) in cmd, f"单引号未正确转义:\n{cmd}"


def test_dollar_paren_not_bare(monkeypatch):
    name = "$(touch /tmp/pwned)"
    cmd = _capture_cmd(name, monkeypatch)
    assert f"pgrep -f {name}" not in cmd
    assert shlex.quote(name) in cmd


def test_pid_mode_still_works(monkeypatch):
    cmd = _capture_cmd("12345", monkeypatch)
    assert "12345" in cmd
    assert "pgrep" not in cmd
