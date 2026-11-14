"""gdb_attach 的 PID / 进程名双模式单测（阶段 15 第三批 3b）。"""
from aiflow.core.result import PolicyDecision, make_success
from aiflow.tools import debug_gdb


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="")


def test_pid_string_skips_pgrep(monkeypatch):
    captured = {}
    def fake_ssh(profile_path, cmd, timeout=30):
        captured["cmd"] = cmd
        return make_success("ssh_run", data={"stdout": "bt output"})
    monkeypatch.setattr(debug_gdb, "ssh_run", fake_ssh)
    monkeypatch.setattr(debug_gdb.policy, "check", lambda ctx: _allow())
    r = debug_gdb.gdb_attach("p.yaml", "12345", timeout=10)
    assert r.ok
    assert "pgrep" not in captured["cmd"]
    assert "12345" in captured["cmd"]


def test_process_name_uses_pgrep(monkeypatch):
    captured = {}
    def fake_ssh(profile_path, cmd, timeout=30):
        captured["cmd"] = cmd
        return make_success("ssh_run", data={"stdout": "bt output"})
    monkeypatch.setattr(debug_gdb, "ssh_run", fake_ssh)
    monkeypatch.setattr(debug_gdb.policy, "check", lambda ctx: _allow())
    r = debug_gdb.gdb_attach("p.yaml", "myapp", timeout=10)
    assert r.ok
    # P0-1 后：process_name 通过 -- 位置参数传入，脚本内用 $1
    assert 'pgrep -f "$1"' in captured["cmd"]
    assert "-- myapp" in captured["cmd"]


def test_policy_deny_blocks_both_modes(monkeypatch):
    denied = PolicyDecision(action="deny", mode="deny", reason="test deny")
    monkeypatch.setattr(debug_gdb.policy, "check", lambda ctx: denied)
    r1 = debug_gdb.gdb_attach("p.yaml", "12345")
    r2 = debug_gdb.gdb_attach("p.yaml", "myapp")
    assert r1.status.value == "denied"
    assert r2.status.value == "denied"
