"""P3-8 契约：offline / air-gapped 资产边界。

位置：tests/contract/test_offline_assets.py
契约：
  1) core bundle 含 packs/docs/scripts，且不含 vault/data/wheels/*.whl；
  2) core 运行路径不 import requests/httpx（无云依赖）；
  3) vault 由 .gitignore 排除，需单独备份/export。

注意：bundle 用**最小 fixture 仓**验证打包规则，不再对完整仓库跑
`bundle_core.sh`；后者在 Windows/满载主机上会因逐文件进程创建而超时。
"""
from __future__ import annotations

import shutil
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

pytestmark = [pytest.mark.slow, pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("git") is None,
    reason="bundle_core.sh requires bash + git",
)]


def _make_repo(root: Path) -> None:
    """最小仓：只保留打包规则断言需要的文件。"""
    root.mkdir(parents=True)
    files = {
        "pyproject.toml": '[project]\nname = "aiflow"\nversion = "0.1.0"\n',
        "aiflow/__init__.py": "",
        "packs/linux/pack.yaml": "name: linux\n",
        "packs/automotive/pack.yaml": "name: automotive\n",
        "docs/schema/state.schema.yaml": "type: object\n",
        "scripts/bundle_core.sh": "#!/usr/bin/env bash\ntrue\n",
        "install.sh": "#!/usr/bin/env bash\ntrue\n",
        "uninstall.sh": "#!/usr/bin/env bash\ntrue\n",
        "cc_skills/manifest.yaml": "skills: []\n",
        "wheels/.gitkeep": "",
        # 必须被排除的内容
        "wheels/leak.whl": "leak",
        "data/secret.txt": "secret",
        "vault/secret.md": "secret",
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)


def test_core_bundle_contains_packs_and_excludes_personal(tmp_path):
    repo = tmp_path / "repo"
    out = tmp_path / "dist"
    _make_repo(repo)
    p = subprocess.run(
        ["bash", str(BUNDLE), "--repo-root", str(repo), "--out", str(out), "--allow-dirty"],
        capture_output=True, text=True, timeout=60,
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