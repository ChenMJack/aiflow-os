"""registry.py 单测：注册、查找、元数据、错误、注销。"""
import pytest

from aiflow.core import registry


@pytest.fixture(autouse=True)
def clean_registry():
    """每个测试前清空注册表，避免互相污染；测试后恢复原有注册。

    W4-3：adapter 在模块导入时自注册；如果测试后不恢复，同进程后续
    测试（build/deploy/doctor）会看不到这些 adapter。
    """
    saved = {c: dict(registry._registry[c]) for c in registry.ADAPTER_CATEGORIES}
    registry._reset_for_tests()
    yield
    registry._reset_for_tests()
    for category, items in saved.items():
        registry._registry[category].update(items)


def test_categories_unchanged():
    assert set(registry.list_categories()) == {
        "build", "deploy", "debug", "telemetry", "vcs"
    }


def test_empty_after_reset():
    for c in registry.list_categories():
        assert registry.list_adapters(c) == []


def test_register_and_get():
    @registry.register_adapter("build", "cmake", description="CMake")
    class CMake:
        pass

    assert registry.get_adapter("build", "cmake") is CMake
    assert "cmake" in registry.list_adapters("build")


def test_register_with_meta():
    @registry.register_adapter("build", "ninja", version="0.2.0", description="Ninja")
    class Ninja:
        pass

    meta = registry.get_meta("build", "ninja")
    assert meta is not None
    assert meta.name == "ninja"
    assert meta.category == "build"
    assert meta.version == "0.2.0"
    assert meta.description == "Ninja"
    assert meta.cls is Ninja


def test_duplicate_registration_raises():
    @registry.register_adapter("build", "cmake")
    class C1:
        pass

    with pytest.raises(ValueError, match="already registered"):
        @registry.register_adapter("build", "cmake")
        class C2:
            pass


def test_unknown_category_raises():
    with pytest.raises(registry.UnknownCategoryError):
        @registry.register_adapter("nonsense", "x")
        class X:
            pass


def test_get_adapter_returns_none_for_missing():
    """软查询：找不到返回 None，保持旧 API 兼容。"""
    assert registry.get_adapter("build", "nonexistent") is None


def test_resolve_adapter_raises_for_missing():
    """硬查询：找不到抛 AdapterNotFoundError 且列出可用项。"""
    @registry.register_adapter("build", "cmake")
    class CMake:
        pass

    with pytest.raises(registry.AdapterNotFoundError) as exc:
        registry.resolve_adapter("build", "nonexistent")
    assert "cmake" in str(exc.value)
    assert "nonexistent" in str(exc.value)


def test_resolve_adapter_unknown_category():
    with pytest.raises(registry.UnknownCategoryError):
        registry.resolve_adapter("nonsense", "x")


def test_resolve_adapter_success():
    @registry.register_adapter("build", "cmake")
    class CMake:
        pass

    assert registry.resolve_adapter("build", "cmake") is CMake


def test_snapshot_legacy():
    """旧 API：{cat: [name, ...]}"""
    @registry.register_adapter("build", "b1")
    class B1:
        pass
    @registry.register_adapter("build", "b2")
    class B2:
        pass

    snap = registry.snapshot()
    assert snap["build"] == ["b1", "b2"]
    assert snap["deploy"] == []


def test_get_registry_snapshot_rich():
    """新 API：{cat: [{name, version, description, cls}, ...]}"""
    @registry.register_adapter("build", "cmake", version="1.0", description="CMake build")
    class CMake:
        pass

    snap = registry.get_registry_snapshot()
    build_entries = snap["build"]
    assert len(build_entries) == 1
    e = build_entries[0]
    assert e["name"] == "cmake"
    assert e["version"] == "1.0"
    assert e["description"] == "CMake build"
    assert "CMake" in e["cls"]


def test_revoke_adapter():
    @registry.register_adapter("build", "cmake")
    class CMake:
        pass

    assert registry.revoke_adapter("build", "cmake") is True
    assert registry.get_adapter("build", "cmake") is None
    # 再次 revoke 返回 False
    assert registry.revoke_adapter("build", "cmake") is False


def test_categories_isolated():
    @registry.register_adapter("build", "x")
    class BX:
        pass
    @registry.register_adapter("deploy", "x")
    class DX:
        pass

    assert registry.get_adapter("build", "x") is BX
    assert registry.get_adapter("deploy", "x") is DX
