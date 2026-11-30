"""doctor RAG 模型路径契约：工具侧 data/models/bge-m3 必须被识别。
位置：tests/unit/test_doctor_rag_model.py —— 覆盖 check_local 的 rag_model 检查。
依赖：aiflow.doctor.checks、aiflow.core.paths、假 lancedb/sentence_transformers 模块。
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

from aiflow.doctor import checks


def _install_fake_rag_deps(monkeypatch) -> None:
    """让 check_local 的 RAG 依赖 import 成功，不依赖真实安装。"""
    for name in ("lancedb", "sentence_transformers"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))


def _set_fake_home(monkeypatch, home: Path) -> None:
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Path, "home", lambda: home)


def _rag_model_item(report):
    return next(i for i in report.items if i.name == "rag_model")


def test_rag_model_found_in_tool_models_dir(tmp_path, monkeypatch):
    """模型只在工具侧 data/models/bge-m3 时，doctor 也必须报 ok。"""
    tool_models = tmp_path / "data" / "models"
    (tool_models / "bge-m3").mkdir(parents=True)
    monkeypatch.setattr("aiflow.core.paths.MODELS_DIR", tool_models)
    _set_fake_home(monkeypatch, tmp_path / "home")  # 旧路径故意不存在
    _install_fake_rag_deps(monkeypatch)

    report = checks.DoctorReport()
    checks.check_local(report)

    item = _rag_model_item(report)
    assert item.status == "ok"
    assert "bge-m3" in item.message


def test_rag_model_falls_back_to_legacy_home_path(tmp_path, monkeypatch):
    """工具侧没有模型时，保留 ~/.aiflow/models/bge-m3 的兼容回退。"""
    monkeypatch.setattr("aiflow.core.paths.MODELS_DIR", tmp_path / "empty-models")
    fake_home = tmp_path / "home"
    legacy = fake_home / ".aiflow" / "models" / "bge-m3"
    legacy.mkdir(parents=True)
    _set_fake_home(monkeypatch, fake_home)
    _install_fake_rag_deps(monkeypatch)

    report = checks.DoctorReport()
    checks.check_local(report)

    item = _rag_model_item(report)
    assert item.status == "ok"
    assert str(legacy) in item.message

def test_rag_deps_hint_mentions_runtime_addon(tmp_path, monkeypatch):
    """P4-10：绿色运行时缺少 RAG 依赖时，提示 runtime add-rag 而不是 pip -e。"""
    for name in ("lancedb", "sentence_transformers"):
        monkeypatch.setitem(sys.modules, name, None)
    monkeypatch.setattr("aiflow.tools.rag_addon.detect_runtime_root", lambda: tmp_path)

    report = checks.DoctorReport()
    checks.check_local(report)

    item = next(i for i in report.items if i.name == "rag_deps")
    assert "runtime add-rag" in item.message
