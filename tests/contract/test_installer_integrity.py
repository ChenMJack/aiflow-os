"""安装器完整性检查。"""
from __future__ import annotations

from pathlib import Path

from aiflow.tools.installer_integrity import check_integrity, tool_root


def _pkg(tmp_path: Path) -> Path:
    root = tmp_path / "pkg"
    (root / "aiflow").mkdir(parents=True)
    (root / "cc_skills").mkdir()
    (root / "cc_skills" / "manifest.yaml").write_text("version: 1\nskills: []\n", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        '[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8",
    )
    return root


def test_integrity_ok_for_minimal_package(tmp_path):
    root = _pkg(tmp_path)
    r = check_integrity(root)
    assert r["ok"] is True
    assert r["version"] == "0.1.0"
    assert r["kind"] in {"directory", "git-repo"}
    assert all(c["ok"] for c in r["checks"])


def test_integrity_reports_missing_skills(tmp_path):
    root = _pkg(tmp_path)
    (root / "cc_skills" / "manifest.yaml").unlink()
    r = check_integrity(root)
    assert r["ok"] is False
    assert any(c["name"] == "cc-skills-manifest" and not c["ok"] for c in r["checks"])
    assert r["missing"]


def test_tool_root_finds_package_marker(tmp_path):
    root = _pkg(tmp_path)
    assert tool_root(root / "aiflow" / "x.py") == root
