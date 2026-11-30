"""C3：一键产包入口（make_bundle.sh / .ps1）静态契约。

位置：tests/contract/test_make_bundle.py
依赖：pytest、subprocess、shutil、pathlib。
被依赖：无。

契约：
  - 一条命令产 core + 当前平台 wheels + 可选 RAG；
  - RAG 默认 CPU-only，且只在 data/models/bge-m3 存在时产；
  - 输出 dist/SHA256SUMS + dist/DEPLOY.txt；
  - 文档/脚本引用一致，避免“说有一套、实际没有”。
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[2]
SH = REPO / "scripts" / "make_bundle.sh"
PS1 = REPO / "scripts" / "make_bundle.ps1"


def test_make_bundle_sh_orchestrates_all_parts():
    assert SH.is_file()
    text = SH.read_text(encoding="utf-8")
    assert "bundle_core.sh" in text
    assert "bundle_wheels.sh" in text
    assert "--with-rag" in text
    assert "--cpu-torch" in text
    assert "data/models/bge-m3" in text
    assert "SHA256SUMS" in text
    assert "DEPLOY.txt" in text
    assert "install.sh --offline" in text
    assert "Windows: run scripts/make_bundle.ps1" in text
    assert "--no-rag" in text


def test_make_bundle_ps1_orchestrates_all_parts():
    assert PS1.is_file()
    text = PS1.read_text(encoding="utf-8")
    assert "bundle_core.ps1" in text
    assert "bundle_wheels.ps1" in text
    assert "-WithRag" in text
    assert '$ragArgs["WithRag"] = $true' in text
    assert '$ragArgs["CpuTorch"] = $true' in text
    assert "data\\models\\bge-m3" in text
    assert "SHA256SUMS" in text
    assert "DEPLOY.txt" in text
    assert "install.ps1 -Offline" in text
    assert "-NoRag" in text
    # PS 5.1 strips embedded double quotes from native args.
    assert 'print(f"{sys.version_info' not in text
    assert "str(sys.version_info.major)+chr(46)" in text
    # PS 5.1 array splatting does not bind named parameters; use hashtables.
    assert "$wheelArgs = @{" in text
    assert "$ragArgs = $wheelArgs.Clone()" in text
    assert "$wheelArgs = @(" not in text


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")
def test_make_bundle_sh_help_is_valid():
    r = subprocess.run(["bash", str(SH), "--help"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "make_bundle.sh" in r.stdout
    assert "--no-rag" in r.stdout
    assert "--rag-cuda" in r.stdout