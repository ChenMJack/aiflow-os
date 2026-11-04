"""result.py 契约测试：字段完整性、ok 派生、raw_tail 截断、deny/占位工厂。"""
import json

from aiflow.core.result import (
    RAW_TAIL_LIMIT,
    ErrorItem,
    PolicyDecision,
    Status,
    ToolResult,
    make_denied,
    make_failure,
    make_not_implemented,
    make_success,
)

EXPECTED_KEYS = {
    "ok", "status", "tool_name", "task_id", "exit_code", "data", "errors",
    "warnings", "raw_tail", "truncated", "artifact_ids", "policy_decision",
    "next_actions", "duration_ms",
}


def test_to_dict_has_all_contract_fields():
    r = make_success("ping")
    assert set(r.to_dict().keys()) == EXPECTED_KEYS


def test_ok_derived_from_status():
    assert make_success("ping").ok is True
    assert make_failure("ping", errors=[ErrorItem("env", "x")]).ok is False
    assert make_not_implemented("x").ok is False


def test_status_accepts_plain_string():
    r = ToolResult(status="success", tool_name="ping")  # type: ignore[arg-type]
    assert r.status is Status.SUCCESS
    assert r.ok is True


def test_raw_tail_truncated_keeps_tail():
    s = "0123456789" * 300  # 3000 chars
    r = make_success("ping", raw_tail=s)
    assert len(r.raw_tail) == RAW_TAIL_LIMIT
    assert r.raw_tail == s[-RAW_TAIL_LIMIT:]
    assert r.truncated is True
    assert r.to_dict()["truncated"] is True


def test_raw_tail_short_not_truncated():
    r = make_success("ping", raw_tail="hello")
    assert r.raw_tail == "hello"
    assert r.truncated is False


def test_make_denied_shape():
    pd = PolicyDecision(action="deny", mode="deny", reason="force push")
    r = make_denied("git_push", message="force push denied", policy_decision=pd)
    assert r.status is Status.DENIED
    assert r.ok is False
    assert r.errors[0].type == "policy_denied"
    d = r.to_dict()
    assert d["policy_decision"] == {"action": "deny", "mode": "deny", "reason": "force push"}


def test_make_denied_workspace_type():
    pd = PolicyDecision(action="deny", mode="deny", reason="outside write_paths")
    r = make_denied(
        "apply_patch",
        message="path outside write_paths",
        policy_decision=pd,
        error_type="workspace_denied",
        location="kernel/foo.c",
    )
    assert r.errors[0].type == "workspace_denied"
    assert r.errors[0].location == "kernel/foo.c"


def test_make_not_implemented_shape():
    r = make_not_implemented("start_workflow")
    assert r.status is Status.NOT_IMPLEMENTED
    assert r.ok is False
    assert r.to_dict()["status"] == "not_implemented"


def test_mutable_defaults_isolated():
    a = make_success("a")
    b = make_success("b")
    a.warnings.append("w")
    a.artifact_ids.append("id")
    assert b.warnings == []
    assert b.artifact_ids == []


def test_to_json_serializable():
    pd = PolicyDecision(action="allow", mode="allow", reason="ping")
    r = make_success("ping", policy_decision=pd, data={"pong": True})
    parsed = json.loads(r.to_json())
    assert parsed["ok"] is True
    assert parsed["data"] == {"pong": True}
    assert parsed["policy_decision"]["action"] == "allow"


def test_make_failure_with_policy_decision():
    """确保 make_failure 也能带上 policy_decision。"""
    pd = PolicyDecision(action="allow", mode="allow", reason="allowed")
    r = make_failure("ssh_run", errors=[{"type": "network", "message": "refused"}], policy_decision=pd)
    assert r.status is Status.FAILED
    assert r.policy_decision == pd
    assert r.errors[0].type == "network"
