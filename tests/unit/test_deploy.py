"""deploy dispatcher 单测（真实 profile + 真实 keil adapter，mock flash）。"""
from __future__ import annotations

from pathlib import Path

import pytest

from aiflow.tools.deploy import deploy, list_deploy_adapters


@pytest.fixture
def proj(tmp_path):
    p = tmp_path / "demo.uvprojx"
    p.write_text(
        '<?xml version="1.0"?><Project><Targets>'
        "<Target><TargetName>Gateway</TargetName></Target>"
        "</Targets></Project>",
        encoding="utf-8",
    )
    (tmp_path / "Objects").mkdir()
    return p


def _write_profile(tmp_path, adapter="keil", uv4="E:/fake/UV4.exe", project="demo.uvprojx"):
    p = tmp_path / ".aiflow" / "profile.yaml"
    p.parent.mkdir()
    p.write_text(f"""
version: 1
project:
  name: deploy-dispatch-test
  root: ..
build:
  adapter: keil
  keil:
    uv4_path: "{uv4}"
    project: "{project}"
    target: null
deploy:
  adapter: {adapter}
  host: ""
""", encoding="utf-8")
    return p


def test_deploy_profile_load_fail(tmp_path):
    r = deploy(str(tmp_path / "nonexistent.yaml"))
    assert not r.ok
    assert r.tool_name == "deploy"


def test_deploy_adapter_not_found(tmp_path):
    prof = _write_profile(tmp_path, adapter="fake_nonexistent")
    r = deploy(str(prof), rebuild=False)
    assert not r.ok
    assert "fake_nonexistent" in r.errors[0].message


def test_deploy_keil_no_rebuild_ok(tmp_path, proj, monkeypatch):
    from aiflow.core.result import PolicyDecision
    from aiflow.tools import deploy_keil as dk

    def fake_flash(self, *, uv4, project, target, log_path, timeout):
        return 0, "Erase Done.Programming Done.Verify OK.\nFlash Load finished at 10:38:02"

    # W0：deploy_keil 现在必须过 policy；本用例只验证 flash 成功路径。
    monkeypatch.setattr(
        "aiflow.core.policy.check",
        lambda ctx: PolicyDecision(action="allow", mode="allow", reason="test-allow"),
    )
    monkeypatch.setattr(dk.KeilDeployAdapter, "_invoke_uv4_flash", fake_flash)

    prof = _write_profile(tmp_path)
    r = deploy(str(prof), rebuild=False)
    assert r.ok
    assert r.tool_name == "deploy"
    assert r.data["adapter"] == "keil"
    assert r.data["target"] == "Gateway"
    assert r.data["verify_ok"] is True


def test_list_deploy_adapters_includes_keil():
    from aiflow.tools import deploy_keil  # noqa: F401
    assert "keil" in list_deploy_adapters()
