"""W4-3 契约：adapter capability descriptor 与统一 detect/validate。

位置：tests/contract/test_adapter_contract.py
依赖：aiflow.core.registry、aiflow.tools.adapters、profiles/templates/。
契约：
  1) 每个内置 adapter 声明 actions（detect/validate/build/run/deploy/debug/collect 的子集）；
  2) 声明的 action 必须有对应可调用方法；descriptor 可序列化；
  3) adapter 的 validate() 是 Profile 校验的实际来源（core 不再维护字段表）；
  4) doctor 输出 adapter capabilities（descriptor 被消费，不是装饰）。
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

import aiflow.core.profile as profile_mod
from aiflow.core import registry
from aiflow.core.profile import load_profile, validate_profile


def _actions_vocab():
    vocab = getattr(registry, "ADAPTER_ACTIONS", None)
    if vocab is None:
        pytest.fail("registry.ADAPTER_ACTIONS 未实现（W4-3 待修）")
    return tuple(vocab)


def _load_adapters():
    try:
        mod = importlib.import_module("aiflow.tools.adapters")
    except ModuleNotFoundError:
        pytest.fail("aiflow.tools.adapters 未实现（W4-3 待修）")
    fn = getattr(mod, "load_adapters", None)
    if fn is None:
        pytest.fail("aiflow.tools.adapters.load_adapters 未实现（W4-3 待修）")
    return fn()


def _capabilities():
    fn = getattr(registry, "capabilities", None)
    if fn is None:
        pytest.fail("registry.capabilities 未实现（W4-3 待修）")
    return fn()


def test_action_vocabulary_is_explicit():
    assert set(_actions_vocab()) == {
        "detect", "validate", "build", "run", "deploy", "debug", "collect",
    }


def test_every_builtin_adapter_declares_actions():
    _load_adapters()
    caps = _capabilities()
    for category in ("build", "deploy"):
        items = caps.get(category) or []
        assert items, f"{category} adapter 未加载"
        for cap in items:
            assert cap.get("actions"), f"{category}/{cap.get('name')} 未声明 actions"
            assert set(cap["actions"]) <= set(_actions_vocab()), cap


def test_declared_actions_have_methods():
    _load_adapters()
    fn = getattr(registry, "contract_errors", None)
    if fn is None:
        pytest.fail("registry.contract_errors 未实现（W4-3 待修）")
    caps = _capabilities()
    for category in ("build", "deploy"):
        for cap in caps.get(category) or []:
            assert fn(category, cap["name"]) == [], (category, cap["name"])


def test_capability_descriptor_is_serializable():
    _load_adapters()
    caps = _capabilities()
    for category in ("build", "deploy"):
        for cap in caps.get(category) or []:
            assert isinstance(cap.get("required_fields"), dict), cap
            json.dumps(cap)  # 必须可 JSON 序列化


def test_registry_rejects_unknown_action():
    with pytest.raises(ValueError, match="unknown adapter action"):
        @registry.register_adapter("build", "bad-action-adapter")
        class Bad:
            actions = ("teleport",)


def test_adapter_validate_drives_profile_validation(tmp_path):
    """core 不再维护 adapter 字段表；缺失字段由 QMakeAdapter.validate 报出。"""
    _load_adapters()
    p = tmp_path / "profile.yaml"
    p.write_text(
        "version: 2\n"
        "project: {name: demo, type: qt-qmake, root: .}\n"
        "build:\n"
        "  host: {adapter: qmake}\n"
        "deploy: {adapter: ssh, host: 10.0.0.2, target_dir: /opt/app}\n",
        encoding="utf-8",
    )
    report = validate_profile(load_profile(p))
    fields = {i.field for i in report.errors}
    assert "build.host.qmake" in fields
    assert "build.host.pro_file" in fields

    assert not hasattr(profile_mod, "_BUILD_ADAPTER_REQUIRED")
    assert not hasattr(profile_mod, "_DEPLOY_ADAPTER_REQUIRED")


def test_detect_is_callable_and_returns_bool():
    import aiflow.tools.build_qmake as qmake_mod

    detect = getattr(qmake_mod.QMakeAdapter, "detect", None)
    if detect is None:
        pytest.fail("BuildAdapter.detect 未实现（W4-3 待修）")

    templates = Path(__file__).resolve().parents[2] / "profiles" / "templates"
    prof = load_profile(templates / "d8013-qmake.yaml")
    result = detect(prof)
    assert isinstance(result, bool)


@pytest.mark.slow
def test_doctor_exposes_adapter_capabilities():
    from aiflow.doctor.checks import run_doctor

    report = run_doctor()
    data = report.to_dict()
    assert "adapters" in data
    assert any(c["name"] == "qmake" for c in data["adapters"].get("build", []))
    assert any(c["name"] == "jlink" for c in data["adapters"].get("deploy", []))