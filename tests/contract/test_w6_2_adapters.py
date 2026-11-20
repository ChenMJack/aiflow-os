"""W6-2 契约：OpenOCD / ST-Link / PlatformIO 薄适配器。

位置：tests/contract/test_w6_2_adapters.py。
依赖：aiflow.core.registry、aiflow.tools.adapters、aiflow.tools.init、
      profiles/templates/。
契约：
  1) 四个 adapter 注册且 capability 契约通过（actions 有对应方法）；
  2) deploy adapter 都继承 DeployAdapter（dispatcher 才接受）；
  3) init 把 mcu-platformio 映射到 platformio，生成的 build 块不再是 TODO；
  4) 三份新模板存在且 validate_profile 无 error；
  5) 新 deploy adapter 名能被 dispatcher 解析。
"""
from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from aiflow.core import registry
from aiflow.core.profile import load_profile, validate_profile

TEMPLATES = Path(__file__).resolve().parents[2] / "profiles" / "templates"

BUILD_ADAPTERS = {"platformio"}
DEPLOY_ADAPTERS = {"platformio", "openocd", "stlink"}
NEW_TEMPLATES = {
    "platformio-stm32-v2.yaml",
    "openocd-stm32-v2.yaml",
    "stlink-stm32-v2.yaml",
}


def _load():
    mod = importlib.import_module("aiflow.tools.adapters")
    return mod.load_adapters()


def _require_module(name: str):
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError:
        pytest.fail(f"{name} 未实现（W6-2 待实现）")


def test_w6_2_adapters_registered():
    _load()
    assert BUILD_ADAPTERS <= set(registry.list_adapters("build"))
    assert DEPLOY_ADAPTERS <= set(registry.list_adapters("deploy"))


def test_w6_2_capability_contracts_pass():
    _load()
    for name in BUILD_ADAPTERS:
        assert registry.contract_errors("build", name) == [], name
        cap = registry.get_capability("build", name)
        assert cap is not None and cap.actions and cap.required_fields
    for name in DEPLOY_ADAPTERS:
        assert registry.contract_errors("deploy", name) == [], name
        cap = registry.get_capability("deploy", name)
        assert cap is not None and cap.actions and cap.required_fields


def test_new_deploy_adapters_subclass_contract():
    _load()
    from aiflow.tools.deploy import DeployAdapter

    for name in DEPLOY_ADAPTERS:
        cls = registry.resolve_adapter("deploy", name)
        assert issubclass(cls, DeployAdapter), name


def test_platformio_build_adapters_are_new_modules():
    for mod_name in (
        "aiflow.tools.build_platformio",
        "aiflow.tools.deploy_platformio",
        "aiflow.tools.deploy_openocd",
        "aiflow.tools.deploy_stlink",
    ):
        _require_module(mod_name)


def test_init_maps_platformio_to_adapter(tmp_path):
    init_mod = importlib.import_module("aiflow.tools.init")
    assert init_mod.build_adapter_for_type("mcu-platformio") == "platformio"

    root = tmp_path / "pio"
    root.mkdir()
    (root / "platformio.ini").write_text("[env:stm32]\n", encoding="utf-8")
    scan = init_mod.scan_project(root)
    block = init_mod._build_block(scan)
    assert "adapter: platformio" in block
    assert "not implemented" not in block


def test_new_templates_exist_and_validate():
    _load()
    for name in NEW_TEMPLATES:
        path = TEMPLATES / name
        assert path.exists(), f"缺少模板: {path}"
        report = validate_profile(load_profile(path))
        errors = [i.field for i in report.errors]
        assert errors == [], f"{name} 校验失败: {errors}"