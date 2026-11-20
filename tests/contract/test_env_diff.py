"""W6-1 契约：collect bundle 环境 diff。

位置：tests/contract/test_env_diff.py
契约：
  1) diff 检测 versions / profile / evidence 差异；
  2) 相同 bundle → identical=True, differences=[]；
  3) CLI `aiflow diff <dev> <field> --json` 可用；
  4) 缺 bundle → failure + next_actions；diff 只读，不修改 bundle。
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest


def _diff_fn():
    try:
        mod = importlib.import_module("aiflow.tools.envdiff")
    except ModuleNotFoundError:
        pytest.fail("aiflow.tools.envdiff 未实现（W6-1 待修）")
    fn = getattr(mod, "diff_bundles", None)
    if fn is None:
        pytest.fail("diff_bundles() 未实现（W6-1 待修）")
    return fn


def _bundle(
    root: Path,
    *,
    python: str = "3.10.12",
    build_adapters=("keil", "qmake"),
    deploy_adapters=("ssh",),
    ptype: str = "qt-qmake",
    chip: str = "RK3568",
    evidence_ok: bool = True,
) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    summary = {
        "evidence_id": f"collect_{root.name}",
        "created_at": "2026-11-20T00:00:00+00:00",
        "profile": "profile.yaml",
        "project": {"name": "demo", "type": ptype, "root": "/opt/app"},
        "entries": [
            {
                "source": "service_logs", "ok": evidence_ok,
                "error": None if evidence_ok else "ssh failed",
                "bytes": 100 if evidence_ok else 0,
            },
            {"source": "dmesg", "ok": True, "error": None, "bytes": 200},
        ],
    }
    versions = {
        "python": python,
        "adapters": {
            "build": [{"name": n, "actions": ["detect", "validate", "build"]} for n in build_adapters],
            "deploy": [{"name": n, "actions": ["detect", "validate", "deploy"]} for n in deploy_adapters],
        },
    }
    profile = {
        "name": "demo", "type": ptype, "root": "/opt/app",
        "board": "TQ3568", "chip": chip,
        "build": {"host": "qmake", "target": "qmake", "adapter": "qmake"},
        "deploy": {"adapter": "ssh", "host": "192.168.31.172", "service": "main_application"},
        "probe": {"adapter": ""},
        "telemetry": [{"type": "service_logs", "service": "main_application"}],
    }
    (root / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    (root / "versions.json").write_text(json.dumps(versions), encoding="utf-8")
    (root / "profile_summary.json").write_text(json.dumps(profile), encoding="utf-8")
    return root


def _snapshot(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))


def test_diff_detects_versions_and_adapter_changes(tmp_path):
    diff_bundles = _diff_fn()
    dev = _bundle(tmp_path / "dev")
    field = _bundle(
        tmp_path / "field",
        python="3.11.2",
        build_adapters=("qmake",),
        evidence_ok=False,
    )

    r = diff_bundles(str(dev), str(field))
    assert r.ok, r.to_dict()
    data = r.data
    assert data["identical"] is False
    paths = {d["path"] for d in data["differences"]}
    assert "versions.python" in paths
    assert any(p.startswith("versions.adapters.build") for p in paths)
    assert any(d["area"] == "evidence" for d in data["differences"])
    assert data["next_actions"], "差异必须给出可恢复建议"
    assert data["summary"]["total"] >= 3


def test_diff_identical_bundles(tmp_path):
    diff_bundles = _diff_fn()
    a = _bundle(tmp_path / "a")
    b = _bundle(tmp_path / "b")

    r = diff_bundles(str(a), str(b))
    assert r.ok, r.to_dict()
    assert r.data["identical"] is True
    assert r.data["differences"] == []
    assert r.data["summary"]["total"] == 0


def test_diff_missing_bundle_fails_with_next_actions(tmp_path):
    diff_bundles = _diff_fn()
    good = _bundle(tmp_path / "good")
    r = diff_bundles(str(good), str(tmp_path / "missing"))
    assert r.ok is False
    assert r.next_actions


def test_diff_is_read_only(tmp_path):
    diff_bundles = _diff_fn()
    dev = _bundle(tmp_path / "dev")
    field = _bundle(tmp_path / "field", python="3.11.2")
    before_dev = _snapshot(dev)
    before_field = _snapshot(field)

    r = diff_bundles(str(dev), str(field))
    assert r.ok

    assert _snapshot(dev) == before_dev
    assert _snapshot(field) == before_field


def test_cli_diff_json(tmp_path, capsys):
    import aiflow.cli as cli_mod

    parser = cli_mod._build_parser()
    sub = next(a for a in parser._actions if a.dest == "cmd")
    if "diff" not in (sub.choices or {}):
        pytest.fail("CLI diff 子命令未实现（W6-1 待修）")

    dev = _bundle(tmp_path / "dev")
    field = _bundle(tmp_path / "field", python="3.11.2")

    rc = cli_mod.main(["diff", str(dev), str(field), "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    payload = json.loads(out)
    assert payload["ok"] is True
    assert payload["data"]["identical"] is False