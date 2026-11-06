"""deploy 节点测试：mock dispatcher，验证成功/失败抛异常/无 profile skipped/rebuild=False。"""
from __future__ import annotations

from unittest.mock import patch

import pytest

from aiflow.core.result import make_failure, make_success
from aiflow.nodes import qt_debug_nodes as qn


def test_deploy_no_profile_skipped():
    out = qn.node_deploy({"params": {}})
    assert out["deploy"]["skipped"] is True


def test_deploy_success():
    fake = make_success("deploy", exit_code=0)
    with patch.object(qn, "_deploy_tool", return_value=fake) as m:
        out = qn.node_deploy({"params": {"profile": "/tmp/p.yaml"}})
    assert out["deploy"]["ok"] is True
    # 工作流前面已 build_cross，deploy 必须 rebuild=False
    assert m.call_args.kwargs["rebuild"] is False


def test_deploy_passes_artifact_from_build_cross():
    fake = make_success("deploy", exit_code=0,
                        data={"remote_path": "/opt/app/app", "completed_at": "2026-11-06 13:00:00"})
    st = {
        "params": {"profile": "/tmp/p.yaml"},
        "build_cross": {"ok": True, "artifact": "/tmp/build/app"},
    }
    with patch.object(qn, "_deploy_tool", return_value=fake) as m:
        out = qn.node_deploy(st)
    assert m.call_args.kwargs["artifact"] == "/tmp/build/app"
    assert out["deploy"]["remote_path"] == "/opt/app/app"
    assert out["deploy"]["completed_at"] == "2026-11-06 13:00:00"


def test_deploy_failure_raises():
    fake = make_failure("deploy", errors=[{"type": "deploy", "message": "scp failed"}])
    with patch.object(qn, "_deploy_tool", return_value=fake):
        with pytest.raises(RuntimeError, match="deploy failed"):
            qn.node_deploy({"params": {"profile": "/tmp/p.yaml"}})


def test_deploy_timeout_passed():
    fake = make_success("deploy", exit_code=0)
    with patch.object(qn, "_deploy_tool", return_value=fake) as m:
        qn.node_deploy({"params": {"profile": "/tmp/p.yaml", "deploy_timeout": 120}})
    assert m.call_args.kwargs["timeout"] == 120
