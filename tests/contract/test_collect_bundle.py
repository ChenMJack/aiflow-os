"""W5-1 契约：collect 最小证据包（工具侧 bundle + evidence_id）。

位置：tests/contract/test_collect_bundle.py
契约：
  1) collect 只写工具侧 data/workspaces/<name>_<hash>/collect/，不写项目目录；
  2) bundle 含 summary.json / journal.log / dmesg.log / versions.json / profile_summary.json；
  3) 无 host/service 时对应条目 skipped，不整体失败；
  4) 返回 evidence_id 与 bytes_total。
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

from aiflow.core import paths
from aiflow.core.result import make_success


def _collect_fn():
    try:
        mod = importlib.import_module("aiflow.tools.collect")
    except ModuleNotFoundError:
        pytest.fail("aiflow.tools.collect 未实现（W5-1 待修）")
    fn = getattr(mod, "collect", None)
    if fn is None:
        pytest.fail("collect() 未实现（W5-1 待修）")
    return fn


def _write_profile(tmp_path: Path, *, host: str = "10.0.0.2", service: str = "demo.service") -> Path:
    p = tmp_path / "profile.yaml"
    p.write_text(
        f"""\
version: 2
project: {{name: demo, type: qt-qmake, root: {tmp_path}}}
build:
  host: {{adapter: qmake, qmake: /opt/qmake, pro_file: demo.pro}}
deploy:
  adapter: ssh
  host: {host}
  target_dir: /opt/app
  service: {service}
telemetry:
  - {{type: service_logs, service: {service}}}
  - {{type: dmesg}}
""",
        encoding="utf-8",
    )
    return p


def test_collect_writes_tool_side_bundle(tmp_path, monkeypatch):
    collect = _collect_fn()
    profile = _write_profile(tmp_path)

    import aiflow.tools.collect as collect_mod

    monkeypatch.setattr(
        collect_mod, "service_logs",
        lambda *a, **k: make_success("service_logs", data={}, raw_tail="journal line\n"),
    )
    monkeypatch.setattr(
        collect_mod, "dmesg",
        lambda *a, **k: make_success("dmesg", data={}, raw_tail="dmesg line\n"),
    )

    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    r = collect(str(profile))
    assert r.ok, r.to_dict()

    bundle = Path(r.data["bundle"])
    assert str(paths.WORKSPACES_DIR) in str(bundle)
    assert bundle.is_dir()
    names = {p.name for p in bundle.iterdir()}
    assert {"summary.json", "journal.log", "dmesg.log", "versions.json", "profile_summary.json"} <= names

    summary = json.loads((bundle / "summary.json").read_text(encoding="utf-8"))
    assert summary["evidence_id"] == r.data["evidence_id"]
    assert (bundle / "journal.log").read_text(encoding="utf-8") == "journal line\n"
    assert (bundle / "dmesg.log").read_text(encoding="utf-8") == "dmesg line\n"
    assert r.data["bytes_total"] > 0

    after = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    assert after == before, "collect 不得写项目目录"


def test_collect_requests_raw_logs_for_local_bundle(tmp_path, monkeypatch):
    """本地证据 artifact 保留原文；脱敏边界在模型可见路径（telemetry）。"""
    collect = _collect_fn()
    profile = _write_profile(tmp_path)

    import aiflow.tools.collect as collect_mod

    seen: dict[str, object] = {}

    def fake_service(*a, **k):
        seen["service"] = k.get("redact_logs")
        return make_success("service_logs", data={}, raw_tail="journal line\n")

    def fake_dmesg(*a, **k):
        seen["dmesg"] = k.get("redact_logs")
        return make_success("dmesg", data={}, raw_tail="dmesg line\n")

    monkeypatch.setattr(collect_mod, "service_logs", fake_service)
    monkeypatch.setattr(collect_mod, "dmesg", fake_dmesg)

    r = collect(str(profile))
    assert r.ok, r.to_dict()
    assert seen == {"service": False, "dmesg": False}


def test_collect_skips_without_host_or_service(tmp_path):
    collect = _collect_fn()
    p = tmp_path / "profile.yaml"
    p.write_text(
        f"""\
version: 2
project: {{name: local, type: linux-generic-cmake, root: {tmp_path}}}
build: {{adapter: cmake, command: make}}
deploy: {{adapter: ssh}}
""",
        encoding="utf-8",
    )
    r = collect(str(p))
    assert r.ok, r.to_dict()
    assert r.data["bundle"]
    summary = json.loads((Path(r.data["bundle"]) / "summary.json").read_text(encoding="utf-8"))
    sources = {e["source"]: e for e in summary["entries"]}
    assert sources["service_logs"]["ok"] is False
    assert sources["dmesg"]["ok"] is False
    assert sources["versions"]["ok"] is True