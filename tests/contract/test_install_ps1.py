"""T-5.33（小缺陷 S2）：install.ps1 与 install.sh 对齐。

- 不全局覆盖 $env:PIP_INDEX_URL / $env:PIP_TRUSTED_HOST
- 默认 extras core,dev；-WithRag 显式启用 rag
- 镜像/用户源经 pip install -i/--trusted-host 传参并打印提示
本机无 pwsh，只做静态契约检查。
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "install.ps1"
TEXT = SCRIPT.read_text(encoding="utf-8")


def test_does_not_override_pip_env_globally():
    assert not re.search(r"(?m)^\s*\$env:PIP_INDEX_URL\s*=", TEXT)
    assert not re.search(r"(?m)^\s*\$env:PIP_TRUSTED_HOST\s*=", TEXT)


def test_default_extras_core_dev_with_explicit_rag_switch():
    assert "[switch]$WithRag" in TEXT
    assert '$extras = "core,dev"' in TEXT
    assert "if ($WithRag)" in TEXT
    assert "[core,dev,rag]" not in TEXT


def test_pip_index_passed_via_dash_i_with_notice():
    assert "-i" in TEXT
    assert "--trusted-host" in TEXT
    assert "PIP_INDEX_URL" in TEXT
    assert "华为云" in TEXT