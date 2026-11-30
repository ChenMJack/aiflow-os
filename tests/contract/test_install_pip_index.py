"""T-5.28（P2-16）：install.sh 不再覆盖用户的 PIP_INDEX_URL。

结论 R9-7：脚本在 PIP_INDEX_URL 未设置时 export 华为云镜像，改变用户默认源
且无提示。修复为：镜像/用户源只通过 `pip install -i` 作用于本次安装，并打印
提示；不 export、不改用户环境。

测试用假 python3 / aiflow 执行真实脚本，断言实际传给 pip 的参数。
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "install.sh"
DEFAULT_MIRROR = "https://repo.huaweicloud.com/repository/pypi/simple"

pytestmark = [pytest.mark.slow, pytest.mark.skipif(
    shutil.which("bash") is None, reason="bash not available"
)]


def _write_exec(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _sandbox(tmp_path: Path) -> tuple[Path, Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "install.sh").write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
    (repo / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")

    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    calls = tmp_path / "calls.log"

    fake_python = (
        "#!/bin/sh\n"
        f'echo "$@" >> "{calls}"\n'
        'if [ "$1" = "-m" ] && [ "$2" = "venv" ]; then\n'
        "  mkdir -p .venv/bin\n"
        "  printf '#!/bin/sh\\n' > .venv/bin/activate\n"
        "fi\n"
        "exit 0\n"
    )
    _write_exec(fakebin / "python3", fake_python)
    _write_exec(fakebin / "python", fake_python)
    _write_exec(fakebin / "aiflow", "#!/bin/sh\nexit 0\n")
    return repo, fakebin, calls


def _run(repo: Path, fakebin: Path, pip_index: str | None) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PATH"] = f"{fakebin}:{env['PATH']}"
    if pip_index is None:
        env.pop("PIP_INDEX_URL", None)
    else:
        env["PIP_INDEX_URL"] = pip_index
    r = subprocess.run(
        ["bash", "install.sh"], cwd=repo, env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return r.returncode, r.stdout, r.stderr


def test_default_mirror_is_passed_with_dash_i_not_exported(tmp_path):
    repo, fakebin, calls = _sandbox(tmp_path)
    rc, out, err = _run(repo, fakebin, pip_index=None)
    assert rc == 0, err

    text = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"(?m)^\s*export\s+PIP_INDEX_URL", text)

    log = calls.read_text(encoding="utf-8")
    assert f"-i {DEFAULT_MIRROR}" in log
    assert "华为云" in out and "PIP_INDEX_URL" in out


def test_user_pip_index_is_honored_with_dash_i(tmp_path):
    repo, fakebin, calls = _sandbox(tmp_path)
    user_index = "https://pypi.example.com/simple"
    rc, out, err = _run(repo, fakebin, pip_index=user_index)
    assert rc == 0, err

    log = calls.read_text(encoding="utf-8")
    assert f"-i {user_index}" in log
    assert "huaweicloud" not in log