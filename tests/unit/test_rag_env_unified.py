"""brief/doctor 的 RAG 提示统一（ADR-056：RAG 可选）。

- 同一事实：rag_environment() 一条 message，两处共用；
- 缺失模型/依赖 → doctor 记 info（不影响 ok / 退出码），brief 显示同一句；
- 就绪时 doctor 仍报 rag_model ok。
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

from aiflow.core import rag_env
from aiflow.doctor import checks
from aiflow.tools.brief import brief, render_brief


def _fake_rag_deps(monkeypatch) -> None:
    for name in ("lancedb", "sentence_transformers"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))


def _no_runtime(monkeypatch) -> None:
    monkeypatch.setattr(
        "aiflow.tools.rag_addon.detect_runtime_root", lambda *a, **kw: None
    )


def _empty_models(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("aiflow.core.paths.MODELS_DIR", tmp_path / "empty-models")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")


def test_missing_model_is_info_and_same_message_in_brief(tmp_path, monkeypatch):
    _fake_rag_deps(monkeypatch)
    _no_runtime(monkeypatch)
    _empty_models(monkeypatch, tmp_path)

    env = rag_env.rag_environment()
    assert env["status"] == "no_model"
    assert "build/deploy" in env["message"]

    report = checks.DoctorReport()
    checks.check_local(report)
    item = next(i for i in report.items if i.name == "rag_model")
    assert item.status == "info"
    assert item.message == env["message"]

    project = tmp_path / "proj"
    project.mkdir()
    r = brief(project_dir=str(project))
    assert r.ok, r.to_dict()
    assert r.data["rag"]["message"] == env["message"]
    rendered = render_brief(r.data)
    assert "## RAG (optional)" in rendered
    assert env["message"] in rendered


def test_ready_model_still_reported_ok(tmp_path, monkeypatch):
    _fake_rag_deps(monkeypatch)
    _no_runtime(monkeypatch)
    tool_models = tmp_path / "data" / "models"
    (tool_models / "bge-m3").mkdir(parents=True)
    monkeypatch.setattr("aiflow.core.paths.MODELS_DIR", tool_models)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")

    env = rag_env.rag_environment()
    assert env["status"] == "ready"

    report = checks.DoctorReport()
    checks.check_local(report)
    item = next(i for i in report.items if i.name == "rag_model")
    assert item.status == "ok"
    assert "bge-m3" in item.message


def test_missing_deps_keeps_runtime_install_hint(tmp_path, monkeypatch):
    for name in ("lancedb", "sentence_transformers"):
        monkeypatch.setitem(sys.modules, name, None)
    monkeypatch.setattr(
        "aiflow.tools.rag_addon.detect_runtime_root", lambda *a, **kw: tmp_path
    )

    env = rag_env.rag_environment()
    assert env["status"] == "no_deps"
    assert "runtime add-rag" in env["message"]
    assert "可选" in env["message"]