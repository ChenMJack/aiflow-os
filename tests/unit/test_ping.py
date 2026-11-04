"""ping 工具单测：返回结构、policy_decision 存在、deny 路径。"""
from aiflow.core.result import Status
from aiflow.tools import ping as ping_module
from aiflow.tools.ping import TOOL_NAME, ping


def test_ping_returns_success():
    r = ping()
    assert r.status is Status.SUCCESS
    assert r.ok is True
    assert r.tool_name == TOOL_NAME == "ping"


def test_ping_has_policy_decision():
    """验收 2 核心：返回必须含 policy_decision。"""
    r = ping()
    d = r.to_dict()
    assert d["policy_decision"] is not None
    assert d["policy_decision"]["action"] == "allow"
    assert d["policy_decision"]["mode"] == "allow"
    assert "ping" in d["policy_decision"]["reason"]


def test_ping_data_shape():
    r = ping()
    assert r.data == {"pong": True, "message": "pong"}


def test_ping_custom_message():
    r = ping("hello")
    assert r.data["message"] == "hello"
    assert r.data["pong"] is True


def test_ping_return_has_all_contract_keys():
    r = ping()
    d = r.to_dict()
    expected = {
        "ok", "status", "tool_name", "task_id", "exit_code", "data", "errors",
        "warnings", "raw_tail", "truncated", "artifact_ids", "policy_decision",
        "next_actions", "duration_ms",
    }
    assert set(d.keys()) == expected


def test_ping_denied_when_policy_denies(monkeypatch):
    """如果 policy 对 ping 返回 deny，工具应透传 denied，不静默吞掉。"""
    from aiflow.core.result import PolicyDecision

    fake = PolicyDecision(action="deny", mode="deny", reason="test deny")
    monkeypatch.setattr(ping_module.policy, "check", lambda ctx: fake)

    r = ping()
    assert r.status is Status.DENIED
    assert r.ok is False
    assert r.errors[0].type == "policy_denied"
    assert r.to_dict()["policy_decision"]["action"] == "deny"


def test_ping_calls_policy_with_correct_action(monkeypatch):
    """确认 ping 走的是 action='ping'，不是别的东西。"""
    captured = {}
    real_check = ping_module.policy.check

    def spy(ctx):
        captured["action"] = ctx.action
        return real_check(ctx)

    monkeypatch.setattr(ping_module.policy, "check", spy)
    ping()
    assert captured["action"] == "ping"


def test_ping_duration_ms_is_int():
    r = ping()
    assert isinstance(r.duration_ms, int)
    assert r.duration_ms >= 0
