"""Windows 真机验收脚本/文档契约（静态检查，不执行 PowerShell）。

契约：
  - scripts/accept_windows.ps1 使用隔离 USERPROFILE/HOME，覆盖
    green-pure runtime → serve --check(10 tools) → 可选 RAG → setup/uninstall；
  - 不再依赖 install.ps1 / bundle_wheels；
  - docs/WINDOWS.md 给出一条命令、通过标准与 Windows CC 提示词。
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "accept_windows.ps1"
DOC = REPO / "docs" / "WINDOWS.md"


def test_accept_windows_script_covers_green_pure_steps_and_isolation():
    assert SCRIPT.is_file()
    text = SCRIPT.read_text(encoding="utf-8")

    assert "USERPROFILE" in text
    assert "HOME" in text
    assert "RuntimeZip" in text
    assert "aiflow.cmd" in text
    assert "serve --check" in text
    assert "10 tool" in text
    assert "uninstall.ps1" in text
    assert "setup --install-cc-skills" in text
    assert "-SkipTests" in text
    assert "-KeepTemp" in text
    assert "aiflow-accept-" in text
    assert "Get-FileHash" in text
    assert "-WithRag" in text
    assert "-RagAddon" in text
    assert "embed_texts" in text
    assert "+cpu" in text


def test_accept_windows_script_drops_venv_install_path():
    text = SCRIPT.read_text(encoding="utf-8")

    assert "install.ps1 -Offline" not in text
    assert "bundle_wheels" not in text
    assert ".venv" not in text
    assert "add-rag" in text


def test_rebuild_windows_release_script_covers_pipeline():
    script = REPO / "scripts" / "rebuild_windows_release.ps1"
    assert script.is_file()
    text = script.read_text(encoding="utf-8")

    assert "bundle_runtime.py --os windows --dev --unpack-to runtime" in text
    assert "scripts\\test.ps1" in text and " full" in text
    assert "bundle_runtime.py --os windows --out dist" in text
    assert "accept_windows.ps1" in text and "-RuntimeZip" in text
    assert "RESULT: PASS" in text
    assert "install.ps1" not in text
    assert "gh release upload" in text


def test_windows_acceptance_doc_has_prompt_and_pass_criteria():
    assert DOC.is_file()
    text = DOC.read_text(encoding="utf-8")

    assert "accept_windows.ps1" in text
    assert "git pull --ff-only" in text
    assert "USERPROFILE" in text
    assert "RESULT: PASS" in text
    assert "给 Windows CC 的直接提示词" in text
    assert "不要改脚本" in text
    assert "RAG" in text