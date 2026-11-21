"""T-5.43（G8）：没有 `deploy` 段表示"无部署闭环"，不得默认成 ssh。

契约：
  - profile 完全没有 deploy 段（或 `deploy: {}`）→ `prof.deploy.adapter == ""`；
  - `doctor.ready` 不提供 deploy；
  - `aiflow deploy` 明确报 "no deploy adapter configured"，不派发 ssh；
  - 兼容：写了 deploy 段但省略 adapter 键的旧 profile 仍默认 ssh。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core.profile import load_profile
from aiflow.doctor.checks import DoctorReport, compute_ready
from aiflow.tools.deploy import deploy


def _write(tmp_path: Path, extra: str = "") -> Path:
    p = tmp_path / "profile.yaml"
    p.write_text(f"""
version: 1
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  adapter: ""
{extra}
""", encoding="utf-8")
    return p


def test_missing_deploy_section_has_no_adapter(tmp_path):
    prof = load_profile(_write(tmp_path))
    assert prof.deploy.adapter == ""


def test_empty_deploy_section_has_no_adapter(tmp_path):
    prof = load_profile(_write(tmp_path, "deploy: {}\n"))
    assert prof.deploy.adapter == ""


def test_deploy_without_adapter_key_keeps_ssh_default(tmp_path):
    prof = load_profile(_write(tmp_path, "deploy: {host: 10.0.0.2, target_dir: /opt/app}\n"))
    assert prof.deploy.adapter == "ssh"


def test_doctor_ready_does_not_offer_deploy_without_section(tmp_path):
    report = DoctorReport()
    compute_ready(report, _write(tmp_path))
    kinds = {item.get("kind") for item in (report.ready.get("can_run") or [])}
    assert "deploy" not in kinds


def test_deploy_fails_clearly_without_adapter(tmp_path):
    result = deploy(str(_write(tmp_path)), rebuild=False)
    assert not result.ok
    message = result.errors[0].message
    assert "deploy adapter" in message, message
    assert "host missing" not in message, message