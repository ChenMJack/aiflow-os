"""doctor.py 阶段 8 扩展单测：项目识别、就绪检查、渲染分段。"""
from __future__ import annotations

from pathlib import Path

import pytest

from aiflow.doctor.checks import DoctorReport, run_doctor
from aiflow.doctor.report import render


def _mk_keil_project(tmp_path, uv4_path=""):
    proj = tmp_path / "mcuproj"
    proj.mkdir()
    (proj / "demo.uvprojx").write_text(
        '<Project><Targets>'
        '<Target><TargetName>Gateway</TargetName></Target>'
        '<Target><TargetName>Node</TargetName></Target>'
        '</Targets></Project>',
        encoding="utf-8",
    )
    d = proj / ".aiflow"
    d.mkdir()
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: mcu-demo
  type: mcu-keil
  root: '{proj}'
build:
  adapter: keil
  command: null
  keil:
    uv4_path: '{uv4_path}'
    project: "demo.uvprojx"
    target: null
deploy:
  adapter: keil
""")
    return str(p)


def test_doctor_reports_pdf_datasheets(tmp_path):
    profile = _mk_keil_project(tmp_path)
    proj = Path(profile).resolve().parent.parent
    (proj / "docs").mkdir(parents=True)
    (proj / "docs" / "hc32l110.pdf").write_bytes(b"%PDF-1.4\n")

    report = run_doctor(profile)
    items = {item.name: item for item in report.items}
    assert "rag_datasheet" in items
    assert items["rag_datasheet"].status == "info"
    assert "PDF datasheet" in items["rag_datasheet"].message


def _mk_linux_arm_project(tmp_path, toolchain="", deploy_host=""):
    proj = tmp_path / "armproj"
    proj.mkdir()
    (proj / "CMakeLists.txt").write_text("x")
    d = proj / ".aiflow"
    d.mkdir()
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: arm-demo
  type: linux-arm
  root: '{proj}'
build:
  adapter: cmake
  toolchain:
    path: '{toolchain}'
    prefix: aarch64-linux-gnu-
deploy:
  adapter: ssh
  host: '{deploy_host}'
  user: root
  target_dir: ""
""")
    return str(p)


# ---------- 项目识别 ----------

def test_recognition_mcu_keil(tmp_path):
    p = _mk_keil_project(tmp_path)
    r = run_doctor(p)
    assert r.project_recognition is not None
    assert r.project_recognition["type"] == "mcu-keil"
    assert "Gateway" in r.project_recognition["targets"]
    assert "Node" in r.project_recognition["targets"]
    assert "demo.uvprojx" in r.project_recognition["detected_files"]


def test_recognition_linux_arm(tmp_path):
    p = _mk_linux_arm_project(tmp_path)
    r = run_doctor(p)
    assert r.project_recognition is not None
    assert r.project_recognition["type"] == "linux-arm"


def test_recognition_none_without_profile():
    r = run_doctor()
    assert r.project_recognition is None
    assert r.ready is None


# ---------- 就绪检查 ----------

def test_ready_mcu_keil_missing_uv4(tmp_path):
    p = _mk_keil_project(tmp_path, uv4_path="")
    r = run_doctor(p)
    assert r.ready is not None
    assert any("uv4_path" in m for m in r.ready["missing"])
    assert r.ready["fully_ready"] is False


def test_ready_mcu_keil_fully_configured(tmp_path):
    p = _mk_keil_project(tmp_path, uv4_path="E:/Keil_v5/UV4/UV4.exe")
    r = run_doctor(p)
    assert r.ready is not None
    assert r.ready["missing"] == []
    assert r.ready["fully_ready"] is True
    kinds = [c["kind"] for c in r.ready["can_run"]]
    assert "build" in kinds
    assert "deploy" in kinds
    assert "measurement" in kinds


def test_ready_linux_arm_missing_toolchain_and_host(tmp_path):
    p = _mk_linux_arm_project(tmp_path, toolchain="", deploy_host="")
    r = run_doctor(p)
    assert r.ready is not None
    missing = r.ready["missing"]
    assert any("toolchain.path" in m for m in missing)
    assert any("deploy.host" in m for m in missing)
    assert any("deploy.target_dir" in m for m in missing)


def test_ready_linux_arm_fully_configured(tmp_path):
    p = _mk_linux_arm_project(
        tmp_path,
        toolchain=str(tmp_path),  # 存在的路径
        deploy_host="192.168.1.50",
    )
    # 手动改 profile 加 target_dir
    prof_p = Path(p)
    text = prof_p.read_text(encoding="utf-8").replace('target_dir: ""', 'target_dir: /opt/app')
    prof_p.write_text(text, encoding="utf-8")
    r = run_doctor(p)
    assert r.ready["fully_ready"] is True


# ---------- to_dict ----------

def test_to_dict_includes_recognition_and_ready(tmp_path):
    p = _mk_keil_project(tmp_path)
    r = run_doctor(p)
    d = r.to_dict()
    assert "project_recognition" in d
    assert "ready" in d
    assert d["project_recognition"]["type"] == "mcu-keil"


def test_to_dict_omits_when_no_profile():
    r = run_doctor()
    d = r.to_dict()
    assert "project_recognition" not in d
    assert "ready" not in d


# ---------- render ----------

def test_render_includes_recognition_and_ready(tmp_path):
    p = _mk_keil_project(tmp_path, uv4_path="E:/Keil/UV4.exe")
    r = run_doctor(p)
    text = render(r)
    assert "=== Project Recognition ===" in text
    assert "Type: mcu-keil" in text
    assert "Targets: Gateway, Node" in text
    assert "=== Ready ===" in text
    assert "Can run:" in text
    assert "aiflow build --profile" in text


def test_render_legacy_output_still_works():
    """无 profile 时输出与原版一致（无新段）。"""
    r = run_doctor()
    text = render(r)
    assert "=== Project Recognition ===" not in text
    assert "=== Ready ===" not in text
    assert "[✓] python" in text
    assert "aiflow doctor:" in text


def test_render_shows_missing_when_incomplete(tmp_path):
    p = _mk_keil_project(tmp_path, uv4_path="")
    r = run_doctor(p)
    text = render(r)
    assert "Missing:" in text
    assert "uv4_path" in text


def test_ready_qt_qmake_missing_deploy_not_offered(tmp_path):
    p = _mk_linux_arm_project(tmp_path, toolchain="", deploy_host="")
    r = run_doctor(p)
    kinds = [c["kind"] for c in r.ready["can_run"]]
    assert "deploy" not in kinds
    assert "build" not in kinds


# ---------- ready_ok / 退出码语义 ----------

def test_ready_ok_requires_items_and_fully_ready():
    r = DoctorReport()
    r.add("python", "ok", "Python 3.11")
    assert r.ready_ok is True  # 无 profile：只看 items

    r.ready = {"missing": ["build.host"], "fully_ready": False}
    assert r.ok is True and r.ready_ok is False

    r.ready = {"missing": [], "fully_ready": True}
    assert r.ready_ok is True


def test_ready_ok_false_when_item_warns():
    r = DoctorReport()
    r.add("target_dir", "warn", "missing")
    r.ready = {"missing": [], "fully_ready": True}
    assert r.ready_ok is False


def test_blocking_items_explains_fully_ready_but_not_ready():
    r = DoctorReport()
    r.add("python", "ok", "")
    r.add("toolchain", "warn", "no toolchain configured")
    r.add("profile", "fail", "profile not found")
    assert r.blocking_items == ["toolchain", "profile"]


def test_render_ready_shows_blocked_by():
    from aiflow.doctor.report import render

    r = DoctorReport()
    r.add("toolchain", "warn", "no toolchain configured")
    r.ready = {
        "missing": [], "optional": [], "unknown": [], "fully_ready": True,
        "blocked_by": ["toolchain"],
    }
    text = render(r)
    assert "Blocked by (warn/fail):" in text
    assert "toolchain" in text


def test_render_summary_uses_ready_not_items():
    r = DoctorReport()
    r.add("python", "ok", "Python 3.11")
    r.ready = {"missing": ["build.pro_file"], "optional": [], "unknown": [], "fully_ready": False}
    text = render(r)
    assert "aiflow doctor: NEEDS ATTENTION" in text
    assert "build.pro_file" in text


def test_generic_optional_deploy_host_does_not_block_ready(tmp_path):
    proj = tmp_path / "pyscript"
    proj.mkdir()
    p = proj / "profile.yaml"
    p.write_text(
        f"""
version: 1
project: {{name: pyscript, type: python, root: '{proj}'}}
deploy: {{adapter: ssh}}
""",
        encoding="utf-8",
    )
    r = run_doctor(str(p))
    assert r.ready is not None
    assert r.ready["missing"] == []
    assert any("deploy.host" in o for o in r.ready["optional"])
    assert r.ready["fully_ready"] is True
    # 缺 host 时不应同时宣称可 deploy
    assert "deploy" not in [c["kind"] for c in r.ready["can_run"]]


def test_cmd_doctor_exit_code_follows_ready(tmp_path, monkeypatch, capsys):
    import json

    import aiflow.cli as cli
    import aiflow.doctor.checks as checks

    monkeypatch.setattr(cli, "_record_cli", lambda *a, **k: None)
    r = checks.DoctorReport()
    r.add("python", "ok", "Python 3.11")
    r.ready = {"missing": ["build.pro_file"], "optional": [], "unknown": [], "fully_ready": False}
    monkeypatch.setattr(checks, "run_doctor", lambda *a, **k: r)

    assert cli._cmd_doctor(None, False, False) == 1
    capsys.readouterr()

    rc = cli._cmd_doctor(None, False, True)
    env = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert env["ok"] is False
    assert any("build.pro_file" in e["message"] for e in env["errors"])

    r.ready = {"missing": [], "optional": [], "unknown": [], "fully_ready": True}
    assert cli._cmd_doctor(None, False, False) == 0
