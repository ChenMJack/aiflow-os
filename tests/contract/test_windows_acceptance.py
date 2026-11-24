"""C3：Windows 真机验收脚本/文档契约（静态检查，不执行 PowerShell）。

位置：tests/contract/test_windows_acceptance.py
依赖：pytest、pathlib。
被依赖：无。

契约：
  - scripts/accept_windows.ps1 存在，使用隔离 USERPROFILE/HOME，覆盖
    install.ps1 -Offline → serve --check(10 tools) → uninstall；
  - docs/WINDOWS_ACCEPTANCE.md 给出一条命令、通过标准与 Windows CC 提示词；
  - 文档与脚本互相引用，避免“文档说了但脚本没有”。
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "accept_windows.ps1"
DOC = REPO / "docs" / "WINDOWS_ACCEPTANCE.md"


def test_accept_windows_script_covers_required_steps_and_isolation():
    assert SCRIPT.is_file()
    text = SCRIPT.read_text(encoding="utf-8")

    assert "USERPROFILE" in text
    assert "HOME" in text
    assert "install.ps1" in text and "-Offline" in text
    assert "serve --check" in text
    assert "10 tool" in text
    assert "uninstall.ps1" in text
    assert "setup --install-cc-skills" in text
    assert "-WheelsDir" in text
    assert "-SkipTests" in text
    assert "-KeepTemp" in text
    assert "aiflow-accept-" in text
    assert "Get-FileHash" in text
    assert "-WithRag" in text
    assert "-TorchVersion" in text
    assert "-SkipEmbed" in text
    assert "rag-cpu" in text
    assert "embed_texts" in text
    assert "+cpu" in text


def test_accept_windows_avoids_ps51_quote_and_extras_pitfalls():
    text = SCRIPT.read_text(encoding="utf-8")

    # PS 5.1 strips embedded double quotes passed to native exes.
    assert 'print(f"{sys.version_info' not in text
    assert "sys.version.split()[0]" in text
    # -WheelsDir must carry the explicit version into bundle_wheels.ps1.
    assert "-FromDir $WheelsDir -PythonVersion $PythonVersion" in text
    # Unquoted core,dev becomes an array and later "core dev".
    assert '-Extras "core,dev"' in text


def test_bundle_wheels_ps1_handles_extras_and_empty_pip_version():
    wheels = (REPO / "scripts" / "bundle_wheels.ps1").read_text(encoding="utf-8")

    assert 'print(f"{sys.version_info' not in wheels
    assert "sys.version.split()[0]" in wheels
    assert "[string[]]$Extras" in wheels
    assert 'if ($pipVersion) { $metaArgs += @("--pip-version", $pipVersion) }' in wheels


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