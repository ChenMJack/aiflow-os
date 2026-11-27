"""P3-8 契约：offline / air-gapped 资产边界。

位置：tests/contract/test_offline_assets.py
契约：
  1) core bundle 含 packs/docs/scripts，且不含 vault/data/wheels/*.whl；
  2) core 运行路径不 import requests/httpx（无云依赖）；
  3) vault 由 .gitignore 排除，需单独备份/export。
"""
from __future__ import annotations

import subprocess
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "scripts" / "bundle_core.sh"
TOOLS = (
    "project.py", "state.py", "handoff.py", "roles.py", "playbooks.py",
    "packs.py", "memory.py", "export.py", "dashboard.py", "career.py",
    "scaffold.py", "importer.py",
)


def test_core_bundle_contains_packs_and_excludes_personal(tmp_path):
    out = tmp_path / "dist"
    p = subprocess.run(
        ["bash", str(BUNDLE), "--out", str(out), "--allow-dirty"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert p.returncode == 0, p.stderr
    archives = list(out.glob("aiflow-*-core.tar.gz"))
    assert archives, "core bundle not produced"
    with tarfile.open(archives[0], "r:gz") as tar:
        names = tar.getnames()
    assert any(n.endswith("packs/linux/pack.yaml") for n in names)
    assert any(n.endswith("packs/automotive/pack.yaml") for n in names)
    assert any(n.endswith("docs/schema/state.schema.yaml") for n in names)
    assert any(n.endswith("scripts/bundle_core.sh") for n in names)
    assert not any("/vault/" in n for n in names)
    assert not any("/data/" in n for n in names)
    assert not any(n.endswith(".whl") and "/wheels/" in n for n in names)


def test_core_runtime_has_no_cloud_imports():
    files = sorted((ROOT / "aiflow" / "core").glob("*.py"))
    files += [ROOT / "aiflow" / "tools" / name for name in TOOLS]
    hits = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        for needle in ("import requests", "from requests", "import httpx", "from httpx"):
            if needle in text:
                hits.append(f"{path.name}: {needle}")
    assert hits == [], f"core runtime should not depend on cloud clients: {hits}"


def test_vault_is_gitignored_and_separate():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "vault/" in [line.strip() for line in gitignore]
    # Personal assets are exported separately via `aiflow export`, not bundled.
    assert (ROOT / "aiflow" / "tools" / "export.py").is_file()