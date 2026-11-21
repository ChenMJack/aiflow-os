"""T-5.42（G7）：显式 `build.adapter: ""` 表示"无构建闭环"，不得被默认成 cmake。

契约（W4-2）：`init` 对 python/node/rust/make 等无闭环类型写出 `adapter: ""`；
loader 必须保留该语义，doctor 不得声称可 build。
兼容：未写 `adapter` 键（或写 `null`）的旧 v1 profile 仍默认 cmake。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core.profile import load_profile, validate_profile
from aiflow.doctor.checks import DoctorReport, compute_ready


def _write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "profile.yaml"
    p.write_text(body, encoding="utf-8")
    return p


def test_v1_explicit_empty_build_adapter_is_preserved(tmp_path):
    p = _write(tmp_path, f"""
version: 1
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  adapter: ""
""")
    prof = load_profile(p)
    assert prof.build.adapter == ""


def test_v1_missing_build_adapter_keeps_cmake_default(tmp_path):
    p = _write(tmp_path, f"""
version: 1
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  command: "echo hi"
""")
    prof = load_profile(p)
    assert prof.build.adapter == "cmake"


def test_v1_null_build_adapter_keeps_cmake_default(tmp_path):
    p = _write(tmp_path, f"""
version: 1
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  adapter: null
""")
    prof = load_profile(p)
    assert prof.build.adapter == "cmake"


def test_v2_flat_explicit_empty_build_adapter_is_preserved(tmp_path):
    p = _write(tmp_path, f"""
version: 2
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  adapter: ""
""")
    prof = load_profile(p)
    assert prof.build.adapter == ""


def test_explicit_empty_adapter_is_not_validation_error(tmp_path):
    p = _write(tmp_path, f"""
version: 1
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  adapter: ""
""")
    result = validate_profile(load_profile(p))
    assert result.ok, result.errors


def test_build_fails_with_adapter_message_without_adapter(tmp_path):
    from aiflow.tools.build import build

    p = _write(tmp_path, f"""
version: 1
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  adapter: ""
""")
    result = build(str(p))
    assert not result.ok
    message = result.errors[0].message
    assert "adapter" in message, message


def test_doctor_ready_does_not_offer_build_without_adapter(tmp_path):
    p = _write(tmp_path, f"""
version: 1
project: {{name: x, type: python, root: {tmp_path.as_posix()}}}
build:
  adapter: ""
""")
    report = DoctorReport()
    compute_ready(report, p)
    kinds = {item.get("kind") for item in (report.ready.get("can_run") or [])}
    assert "build" not in kinds