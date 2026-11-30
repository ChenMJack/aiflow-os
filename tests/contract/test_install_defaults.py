"""P2-7：install.sh 默认 extras 契约。

位置：tests/contract/test_install_defaults.py —— 静态检查脚本默认值与提示，
并校验 bash 语法（不执行安装）。
依赖：pytest、subprocess、pathlib。
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "install.sh"
TEXT = SCRIPT.read_text(encoding="utf-8")


def test_default_extras_is_core_dev():
    assert 'EXTRAS="core,dev"' in TEXT
    assert 'EXTRAS="core,dev,rag"' not in TEXT
    assert "--with-rag" in TEXT


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")
def test_install_script_syntax_is_valid():
    r = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr