"""T-1.2：doctor 后 ~/.config/pip/pip.conf 的 mtime 未变。

设计：
  - fake HOME + 预置 pip.conf，记录 mtime
  - 强制走 check_local 的 except ImportError 分支（RAG 依赖“未安装”）
  - 模拟交互：isatty=True + 用户输入 'y'
  - mock subprocess.run：pip config set 真执行（会改 pip.conf），pip install 返回假（不下载 PyTorch）
  - 断言 pip.conf mtime 未变
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_doctor_does_not_modify_pip_conf(tmp_path, monkeypatch):
    fake_home = tmp_path / "home"
    pip_conf_dir = fake_home / ".config" / "pip"
    pip_conf_dir.mkdir(parents=True)
    pip_conf = pip_conf_dir / "pip.conf"
    pip_conf.write_text("[global]\nindex-url = https://pypi.org/simple\n", encoding="utf-8")
    before_mtime = pip_conf.stat().st_mtime_ns

    monkeypatch.setenv("HOME", str(fake_home))
    # Windows: pathlib.Path.home() 用 USERPROFILE，不是 HOME
    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)

    # 强制走 except ImportError 分支
    monkeypatch.setitem(sys.modules, "lancedb", None)
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)

    # 模拟交互：isatty True + 用户选 y
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *a, **k: "y")

    # mock subprocess.run：pip config set 真执行，pip install 返回假
    real_run = subprocess.run
    calls: list[str] = []

    def fake_run(cmd, *args, **kwargs):
        cmd_str = cmd if isinstance(cmd, str) else " ".join(cmd)
        calls.append(cmd_str)
        if "pip config set" in cmd_str:
            return real_run(cmd, *args, **kwargs)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    from aiflow.doctor import checks

    report = checks.DoctorReport()
    checks.check_local(report)

    after_mtime = pip_conf.stat().st_mtime_ns
    assert after_mtime == before_mtime, (
        f"doctor 修改了 pip.conf；执行过的命令: {calls}"
    )
