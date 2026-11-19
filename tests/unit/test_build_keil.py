"""build_keil adapter 单测（mock _invoke_uv4，不依赖 Windows / UV4）。"""
from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from aiflow.tools.build_keil import KeilAdapter, _read_targets_from_uvprojx


@pytest.fixture
def proj(tmp_path):
    p = tmp_path / "demo.uvprojx"
    p.write_text(
        '<?xml version="1.0"?>\n'
        "<Project>\n"
        "  <Targets>\n"
        "    <Target><TargetName>Gateway</TargetName></Target>\n"
        "    <Target><TargetName>Node</TargetName></Target>\n"
        "  </Targets>\n"
        "</Project>\n",
        encoding="utf-8",
    )
    return p


def _profile(tmp_path: Path, uv4_path: str, project: str, target: str | None = None):
    keil: dict = {"uv4_path": uv4_path, "project": project}
    if target is not None:
        keil["target"] = target
    return SimpleNamespace(
        root=str(tmp_path),
        raw={"build": {"adapter": "keil", "keil": keil}},
    )


# ---------- _read_targets_from_uvprojx ----------

def test_read_targets(proj):
    assert _read_targets_from_uvprojx(proj) == ["Gateway", "Node"]


def test_read_targets_empty(tmp_path):
    p = tmp_path / "empty.uvprojx"
    p.write_text("<Project/>", encoding="utf-8")
    assert _read_targets_from_uvprojx(p) == []


def test_read_targets_gbk(tmp_path):
    p = tmp_path / "gbk.uvprojx"
    p.write_bytes(
        '<?xml version="1.0"?><Project><Targets>'
        "<Target><TargetName>甲</TargetName></Target>"
        "</Targets></Project>".encode("gbk")
    )
    assert _read_targets_from_uvprojx(p) == ["甲"]


# ---------- 配置校验 ----------

def test_missing_uv4_path(tmp_path, proj):
    prof = _profile(tmp_path, uv4_path="", project=str(proj))
    r = KeilAdapter().build(prof)
    assert not r.ok
    assert "uv4_path" in r.errors[0].message


def test_missing_project(tmp_path):
    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project="")
    r = KeilAdapter().build(prof)
    assert not r.ok
    assert "project" in r.errors[0].message


def test_project_not_found(tmp_path):
    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project="nope.uvprojx")
    r = KeilAdapter().build(prof)
    assert not r.ok
    assert "not found" in r.errors[0].message


# ---------- target 自动识别 ----------

def test_auto_target_first(tmp_path, proj, monkeypatch):
    seen = []
    def fake_invoke(self, *, uv4, project, target, log_path, timeout):
        seen.append(target)
        return 0, '"Objects/demo.axf" - 0 Error(s), 0 Warning(s).', ["Objects/demo.axf"]
    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_invoke)

    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project=str(proj))
    r = KeilAdapter().build(prof)
    assert r.ok
    assert seen == ["Gateway"]
    assert r.data["target"] == "Gateway"


def test_explicit_target(tmp_path, proj, monkeypatch):
    seen = []
    def fake_invoke(self, *, uv4, project, target, log_path, timeout):
        seen.append(target)
        return 0, "0 Error(s)", ["Objects/demo.axf"]
    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_invoke)

    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project=str(proj), target="Node")
    r = KeilAdapter().build(prof)
    assert r.ok
    assert seen == ["Node"]
    assert r.data["target"] == "Node"


# ---------- 成功 / 失败判定 ----------

def test_fails_on_error_count(tmp_path, proj, monkeypatch):
    def fake_invoke(self, *, uv4, project, target, log_path, timeout):
        return 0, "1 Error(s), 0 Warning(s)", ["Objects/demo.axf"]
    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_invoke)

    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project=str(proj))
    r = KeilAdapter().build(prof)
    assert not r.ok
    assert "zero_errors=False" in r.errors[0].message


def test_ten_errors_not_mistaken_for_zero(tmp_path, proj, monkeypatch):
    """'10 Error(s)' 不应被当成 '0 Error(s)'。"""
    def fake_invoke(self, *, uv4, project, target, log_path, timeout):
        return 0, "10 Error(s), 0 Warning(s)", ["Objects/demo.axf"]
    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_invoke)

    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project=str(proj))
    r = KeilAdapter().build(prof)
    assert not r.ok


def test_fails_when_no_axf_and_nonzero_exit(tmp_path, proj, monkeypatch):
    def fake_invoke(self, *, uv4, project, target, log_path, timeout):
        return 1, "0 Error(s)", []
    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_invoke)

    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project=str(proj))
    r = KeilAdapter().build(prof)
    assert not r.ok


def test_success_with_axf_update(tmp_path, proj, monkeypatch):
    def fake_invoke(self, *, uv4, project, target, log_path, timeout):
        return 0, "0 Error(s)", ["Objects/demo.axf"]
    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_invoke)

    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project=str(proj))
    r = KeilAdapter().build(prof)
    assert r.ok
    assert r.data["adapter"] == "keil"
    assert r.data["target"] == "Gateway"
    assert r.data["axf"] == ["Objects/demo.axf"]


# ---------- 超时 ----------

def test_timeout(tmp_path, proj, monkeypatch):
    def fake_invoke(self, *, uv4, project, target, log_path, timeout):
        raise subprocess.TimeoutExpired(cmd="uv4", timeout=timeout)
    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_invoke)

    prof = _profile(tmp_path, uv4_path="E:/fake/UV4.exe", project=str(proj))
    r = KeilAdapter().build(prof)
    assert not r.ok
    assert r.errors[0].type == "timeout"


# ---------- W3：Profile v2 的 build.target 字段 ----------

def test_v2_target_fields(tmp_path, proj, monkeypatch):
    from aiflow.core.profile import load_profile
    from aiflow.tools.build import build

    uv4 = tmp_path / "UV4.exe"
    uv4.write_text("", encoding="utf-8")
    objects = tmp_path / "Objects"
    objects.mkdir()
    axf = objects / "wirelessLed.axf"
    axf.write_text("axf", encoding="utf-8")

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
    artifact: Objects/wirelessLed.axf
deploy:
  adapter: jlink
  device: Cortex-M0
""",
        encoding="utf-8",
    )

    seen = {}

    def fake_uv4(self, *, uv4, project, target, log_path, timeout):
        seen["target"] = target
        seen["project"] = project
        return 0, "0 Error(s), 1 Warning(s)", str(axf)

    monkeypatch.setattr(KeilAdapter, "_invoke_uv4", fake_uv4)
    r = build(str(p), side="target")

    assert r.ok, r.errors
    assert seen["target"] == "Gateway"
    assert seen["project"] == proj
    assert r.data["target"] == "Gateway"
    assert r.data["axf"] == str(axf)
