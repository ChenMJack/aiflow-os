"""registry.py 单测：五类目录存在、注册/查找可用、当前均为空。"""
import pytest

from aiflow.core import registry


def test_categories():
    assert set(registry.list_categories()) == {
        "build", "deploy", "debug", "telemetry", "vcs"
    }


@pytest.mark.parametrize("cat", ["build", "deploy", "debug", "telemetry", "vcs"])
def test_all_categories_empty_initially(cat):
    # 阶段 0 不注册任何 adapter
    assert registry.list_adapters(cat) == []
    assert registry.get_adapter(cat, "anything") is None


def test_register_adapter_works():
    @registry.register_adapter("build", "fake-build")
    class FakeBuild:
        pass

    assert registry.get_adapter("build", "fake-build") is FakeBuild
    assert "fake-build" in registry.list_adapters("build")

    # 清理，避免污染其它测试
    registry._registry["build"].pop("fake-build", None)


def test_register_adapter_unknown_category():
    with pytest.raises(ValueError):
        @registry.register_adapter("nonsense", "x")
        class X:
            pass


def test_snapshot_shape():
    snap = registry.snapshot()
    assert set(snap.keys()) == {"build", "deploy", "debug", "telemetry", "vcs"}
    for v in snap.values():
        assert isinstance(v, list)
