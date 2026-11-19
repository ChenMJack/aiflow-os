"""deploy_keil adapter 单测（mock _invoke_uv4_flash 和 build）。"""
from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from aiflow.core.result import PolicyDecision, Status, make_failure, make_success
from aiflow.tools import deploy_keil as dk


@pytest.fixture(autouse=True)
def _allow_policy(monkeypatch):
    """W0 前既有用例默认 allow；policy 阻断由专门用例覆盖。"""
    monkeypatch.setattr(
        "aiflow.core.policy.check",
        lambda ctx: PolicyDecision(action="allow", mode="allow", reason="test-allow"),
    )


@pytest.fixture
def proj(tmp_path):
    p = tmp_path / "demo.uvprojx"
    p.write_text(
        '<?xml version="1.0"?><Project><Targets>'
        "<Target><TargetName>Gateway</TargetName></Target>"
        "<Target><TargetName>Node</TargetName></Target>"
        "</Targets></Project>",
        encoding="utf-8",
    )
    (tmp_path / "Objects").mkdir()
    return p


def _profile(tmp_path, uv4="E:/fake/UV4.exe", project="demo.uvprojx", target=None):
    keil: dict = {"uv4_path": uv4, "project": project}
    if target is not None:
        keil["target"] = target
    return SimpleNamespace(
        root=str(tmp_path),
        raw={"build": {"adapter": "keil", "keil": keil}},
    )


# ---------- 配置校验 ----------

def test_missing_uv4_path(tmp_path):
    r = dk.KeilDeployAdapter().deploy(
        _profile(tmp_path, uv4=""), rebuild=False,
    )
    assert not r.ok
    assert "uv4_path" in r.errors[0].message


def test_missing_project(tmp_path):
    r = dk.KeilDeployAdapter().deploy(
        _profile(tmp_path, project=""), rebuild=False,
    )
    assert not r.ok
    assert "project" in r.errors[0].message


def test_project_not_found(tmp_path):
    r = dk.KeilDeployAdapter().deploy(
        _profile(tmp_path, project="nope.uvprojx"), rebuild=False,
    )
    assert not r.ok
    assert "not found" in r.errors[0].message


# ---------- W0：policy 必须阻断 ----------

@pytest.mark.parametrize("action", ["ask", "deny"])
def test_policy_blocks_before_flash(tmp_path, proj, monkeypatch, action):
    called: list[str] = []

    def fake_flash(self, **kwargs):
        called.append("flash")
        return 0, "Verify OK"

    def fake_check(ctx):
        assert ctx.action == "deploy"
        return PolicyDecision(action=action, mode=action, reason=f"test-{action}")

    monkeypatch.setattr("aiflow.core.policy.check", fake_check)
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=False)

    assert r.status is Status.DENIED
    assert r.errors[0].type == "policy_denied"
    assert called == []


# ---------- flash 成功 / 失败 ----------

def test_flash_success(tmp_path, proj, monkeypatch):
    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        return 0, "Erase Done.Programming Done.Verify OK.\nFlash Load finished at 10:38:02"
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=False)
    assert r.ok
    assert r.data["target"] == "Gateway"
    assert r.data["verify_ok"] is True


def test_flash_verify_ok_but_no_finished_is_fail(tmp_path, proj, monkeypatch):
    """Verify OK 单独出现不算成功，必须 Flash Load finished。"""
    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        return 0, "Erase Done.Verify OK."
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=False)
    assert not r.ok
    assert r.errors[0].type == "deploy"
    assert "flash_ok=False" in r.errors[0].message


def test_flash_no_log_is_fail(tmp_path, proj, monkeypatch):
    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        return 0, ""
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=False)
    assert not r.ok


def test_flash_timeout(tmp_path, proj, monkeypatch):
    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        raise subprocess.TimeoutExpired(cmd="uv4", timeout=timeout)
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=False)
    assert not r.ok
    assert r.errors[0].type == "timeout"


# ---------- rebuild 行为 ----------

def test_rebuild_true_calls_build_first(tmp_path, proj, monkeypatch):
    called = {"build": 0, "flash": 0}

    def fake_build(self, profile, timeout=600):
        called["build"] += 1
        return make_success("build_keil", data={
            "adapter": "keil", "target": "Gateway",
            "axf": ["Objects/demo.axf"], "log_path": "x", "exit_code": 0,
        })
    monkeypatch.setattr(dk._KeilBuildAdapter, "build", fake_build)

    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        called["flash"] += 1
        return 0, "Flash Load finished at x"
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=True)
    assert r.ok
    assert called["build"] == 1
    assert called["flash"] == 1
    assert r.data["build"]["target"] == "Gateway"
    assert r.data["build"]["incremental"] is False


def test_rebuild_incremental_marked(tmp_path, proj, monkeypatch):
    def fake_build(self, profile, timeout=600):
        # axf 空 = 增量跳过
        return make_success("build_keil", data={
            "adapter": "keil", "target": "Gateway",
            "axf": [], "log_path": "x", "exit_code": 0,
        })
    monkeypatch.setattr(dk._KeilBuildAdapter, "build", fake_build)

    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        return 0, "Flash Load finished at x"
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=True)
    assert r.ok
    assert r.data["build"]["incremental"] is True


def test_rebuild_false_skips_build(tmp_path, proj, monkeypatch):
    called = {"build": 0}
    def fake_build(self, profile, timeout=600):
        called["build"] += 1
        return make_success("build_keil")
    monkeypatch.setattr(dk._KeilBuildAdapter, "build", fake_build)

    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        return 0, "Flash Load finished at x"
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=False)
    assert r.ok
    assert called["build"] == 0
    assert "build" not in r.data


def test_rebuild_fail_does_not_flash(tmp_path, proj, monkeypatch):
    called = {"flash": 0}
    def fake_build(self, profile, timeout=600):
        return make_failure("build_keil", errors=[{"type": "build", "message": "compile error"}])
    monkeypatch.setattr(dk._KeilBuildAdapter, "build", fake_build)

    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        called["flash"] += 1
        return 0, "Flash Load finished"
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=True)
    assert not r.ok
    assert called["flash"] == 0
    assert "rebuild failed" in r.errors[0].message


# ---------- target 自动识别 ----------

def test_explicit_target(tmp_path, proj, monkeypatch):
    seen = []
    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        seen.append(target)
        return 0, "Flash Load finished"
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path, target="Node"), rebuild=False)
    assert r.ok
    assert seen == ["Node"]


# ---------- W3：烧写前必须删除旧 flash log ----------

def test_old_flash_log_removed_before_flash(tmp_path, proj, monkeypatch):
    old_log = tmp_path / "Objects" / "flash_Gateway.log"
    old_log.write_text("Flash Load finished (old)\nVerify OK\n", encoding="utf-8")
    seen = {}

    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        seen["exists"] = Path(log_path).exists()
        return 0, "Erase Done.Programming Done.Verify OK.\nFlash Load finished"

    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)
    r = dk.KeilDeployAdapter().deploy(_profile(tmp_path), rebuild=False)

    assert r.ok, r.errors
    assert seen["exists"] is False, "旧 flash log 必须在烧写前删除"


# ---------- W3：Profile v2 的 build.target 字段 ----------

def test_v2_target_fields(tmp_path, proj, monkeypatch):
    from aiflow.core.profile import load_profile

    uv4 = tmp_path / "UV4.exe"
    uv4.write_text("", encoding="utf-8")
    p = tmp_path / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: hc32, type: mcu-keil, root: {tmp_path}}}
build:
  target:
    adapter: keil
    exe: {uv4}
    project: {proj.name}
    target_name: Gateway
deploy:
  adapter: keil
""",
        encoding="utf-8",
    )

    seen = {}

    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        seen["target"] = target
        seen["project"] = project
        return 0, "Erase Done.Programming Done.Verify OK.\nFlash Load finished"

    monkeypatch.setattr(
        dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash,
    )
    r = dk.KeilDeployAdapter().deploy(load_profile(str(p)), rebuild=False)

    assert r.ok, r.errors
    assert seen["target"] == "Gateway"
    assert seen["project"] == proj
