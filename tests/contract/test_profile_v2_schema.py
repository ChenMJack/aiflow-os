"""W4-1 契约：Profile v2 同一 schema 表达三项目。

位置：tests/contract/test_profile_v2_schema.py
依赖：aiflow.core.profile、profiles/templates/。
契约：
  1) D8013(Qt/qmake) / D500(IAR) / HC32(Keil) 三份 v2 模板用同一 schema 表达；
  2) validate_profile 对结构错误返回 error，对未知 project.type 返回 unknown（允许 fallback）；
  3) Profile 暴露 v2 一等字段 helper（unknowns / run_side / debug_target）；
  4) 校验只读：不修改模板文件。
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

import aiflow.core.profile as profile_mod
from aiflow.core.profile import load_profile

TEMPLATES = Path(__file__).resolve().parents[2] / "profiles" / "templates"

REAL_TEMPLATES = {
    "D8013": TEMPLATES / "d8013-qmake.yaml",
    "D500": TEMPLATES / "d500-iar-v2.yaml",
    "HC32": TEMPLATES / "hc32l110-v2.yaml",
}

VALID_V2 = """\
version: 2
project:
  name: demo
  type: qt-qmake
  root: .
build:
  host:
    adapter: qmake
    qmake: /opt/qmake
    pro_file: demo.pro
deploy:
  adapter: ssh
  host: 10.0.0.2
  target_dir: /opt/app
run:
  host: {command: ./demo, args: [a]}
  target: {service: demo.service}
debug:
  target: {adapter: gdbserver, port: 10000}
telemetry:
  - {type: dmesg}
capabilities:
  can: [build, deploy]
  unknown: [serial_port]
"""


@pytest.fixture(autouse=True)
def _load_adapters_for_contract():
    """adapter 字段校验来自 adapter capability（W4-3），测试前先加载内置 adapter。"""
    from aiflow.tools.adapters import load_adapters

    load_adapters()


def _validate(prof):
    fn = getattr(profile_mod, "validate_profile", None)
    if fn is None:
        pytest.fail("validate_profile 未实现（W4-1 待修）")
    return fn(prof)


def _write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "profile.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def test_real_templates_exist():
    for name, path in REAL_TEMPLATES.items():
        assert path.exists(), f"{name} 的 v2 模板不存在: {path}"


def test_three_real_profiles_validate_ok():
    for name, path in REAL_TEMPLATES.items():
        assert path.exists(), f"{name} 的 v2 模板不存在: {path}"
        prof = load_profile(path)
        report = _validate(prof)
        assert report.ok, (
            f"{name} profile 结构校验失败: "
            f"{[(i.field, i.message) for i in report.errors]}"
        )
        assert report.errors == [], f"{name} 不应有 error: {report.errors}"


def test_three_profiles_express_same_v2_schema():
    for name, path in REAL_TEMPLATES.items():
        assert path.exists(), f"{name} 的 v2 模板不存在: {path}"
        prof = load_profile(path)
        assert prof.version == 2, name
        assert prof.name, name
        assert prof.type, name
        assert prof.root, name

        side = prof.build_target or prof.build_host
        assert side is not None, f"{name} 必须声明 build.host 或 build.target"
        assert side.adapter, f"{name} build side 必须有 adapter"
        assert prof.deploy.adapter, f"{name} 必须有 deploy.adapter"
        assert isinstance(prof.telemetry, list), name
        assert isinstance(prof.capabilities, dict), name


def test_d500_template_is_iar_jlink():
    path = REAL_TEMPLATES["D500"]
    assert path.exists(), f"D500 的 v2 模板不存在: {path}"
    prof = load_profile(path)
    assert prof.type == "mcu-iar"
    assert prof.build_target is not None
    assert prof.build_target.adapter == "iar"
    assert prof.build_target.exe, "D500 模板必须显式指定 IarBuild.exe（7.3）"
    assert prof.build_target.project.endswith(".ewp")
    assert prof.build_target.config == "Flash"
    assert prof.deploy.adapter == "jlink"
    assert prof.deploy.device == "LPC1765"
    assert prof.probe.get("adapter") == "jlink"


def test_empty_v2_build_is_error(tmp_path):
    p = _write(tmp_path, """\
version: 2
project: {name: demo, type: qt-qmake, root: .}
deploy: {adapter: ssh, host: 10.0.0.2, target_dir: /opt/app}
""")
    prof = load_profile(p)
    report = _validate(prof)
    assert not report.ok
    assert any(i.field.startswith("build") for i in report.errors), report


def test_ssh_deploy_requires_host_and_target_dir(tmp_path):
    p = _write(tmp_path, """\
version: 2
project: {name: demo, type: qt-qmake, root: .}
build:
  host: {adapter: qmake, qmake: /opt/qmake, pro_file: demo.pro}
deploy: {adapter: ssh}
""")
    prof = load_profile(p)
    report = _validate(prof)
    assert not report.ok
    fields = {i.field for i in report.errors}
    assert "deploy.host" in fields
    assert "deploy.target_dir" in fields


def test_debug_target_requires_adapter(tmp_path):
    p = _write(tmp_path, VALID_V2.replace(
        "debug:\n  target: {adapter: gdbserver, port: 10000}",
        "debug:\n  target: {port: 10000}",
    ))
    prof = load_profile(p)
    report = _validate(prof)
    assert not report.ok
    assert any(i.field == "debug.target.adapter" for i in report.errors), report


def test_capabilities_wrong_type_is_error(tmp_path):
    p = _write(tmp_path, VALID_V2.replace(
        "  can: [build, deploy]",
        "  can: build",
    ))
    prof = load_profile(p)
    report = _validate(prof)
    assert not report.ok
    assert any(i.field.startswith("capabilities") for i in report.errors), report


def test_unknown_project_type_is_unknown_not_error(tmp_path):
    """未知 project.type 不得判 error；类型映射契约由 W4-2 负责。

    W4-1 不在 core 里维护"已知项目类型"列表（架构红线 4：知识外置），
    因此这里只断言 fallback 语义：结构合法、类型原值保留、缺 deploy 仅为 warning。
    """
    p = _write(tmp_path, """\
version: 2
project: {name: demo, type: acme-weird, root: .}
build: {adapter: cmake, command: make}
""")
    prof = load_profile(p)
    report = _validate(prof)
    assert report.ok, f"未知类型必须允许 fallback，不应是 error: {report.errors}"
    assert report.errors == []
    assert prof.type == "acme-weird"
    assert any(i.field == "deploy.adapter" for i in report.warnings)


def test_profile_helpers_for_v2(tmp_path):
    prof = load_profile(_write(tmp_path, VALID_V2))
    for attr in ("unknowns", "run_side", "debug_target"):
        if not hasattr(prof, attr):
            pytest.fail(f"Profile.{attr} 未实现（W4-1 待修）")
    assert prof.unknowns == ["serial_port"]
    assert prof.run_side("host")["command"] == "./demo"
    assert prof.run_side("target")["service"] == "demo.service"
    assert prof.debug_target["adapter"] == "gdbserver"
    with pytest.raises(ValueError, match="host|target"):
        prof.run_side("nope")


def test_validation_is_read_only():
    path = REAL_TEMPLATES["HC32"]
    assert path.exists(), f"HC32 的 v2 模板不存在: {path}"
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    prof = load_profile(path)
    _validate(prof)
    after = hashlib.sha256(path.read_bytes()).hexdigest()
    assert before == after, "validate_profile 不得修改 profile 文件"