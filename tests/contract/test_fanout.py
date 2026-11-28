"""P4-5 契约：只读 fan-out 规划器。

位置：tests/contract/test_fanout.py
契约：
  1) 只规划、不启动 agent、不写项目；
  2) 输入必须在 code_root 下；越界跳过；
  3) 分组受 max_agents/max_files 限制，超限截断并警告；
  4) 默认跳过 .git/build 等；glob/目录输入可用；
  5) CLI plan 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

from aiflow.tools.fanout import plan_fanout
from aiflow.tools.project import attach_project


def _setup(tmp_path: Path) -> tuple[Path, Path]:
    code = tmp_path / "code"
    (code / "src").mkdir(parents=True)
    for name in ("a.c", "b.c", "c.c", "d.c"):
        (code / "src" / name).write_text("x\n", encoding="utf-8")
    (code / "docs").mkdir()
    (code / "docs" / "readme.md").write_text("x\n", encoding="utf-8")
    (code / "src" / "obj.o").write_text("binary\n", encoding="utf-8")
    (code / "src" / "bin_no_suffix").write_bytes(b"\x7fELF\x00binary")
    (code / "build").mkdir()
    (code / "build" / "ignored.c").write_text("x\n", encoding="utf-8")
    (code / ".git").mkdir()
    (code / ".git" / "secret").write_text("x\n", encoding="utf-8")
    vault = tmp_path / "vault"
    assert attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data").ok
    return vault, code


def test_plan_groups_and_caps(tmp_path):
    vault, _code = _setup(tmp_path)
    result = plan_fanout(
        "proj", ["src"], vault_root=vault, max_agents=2, max_files_per_agent=2,
    )
    assert result.ok, result.to_dict()
    data = result.data
    assert data["read_only"] is True
    assert data["budget"]["total_files"] == 4
    assert len(data["agents"]) == 2
    assert all(agent["read_only"] for agent in data["agents"])
    assert all(agent["file_count"] <= 2 for agent in data["agents"])
    assert all(not Path(path).is_absolute() for agent in data["agents"] for path in agent["inputs"])


def test_truncates_and_warns(tmp_path):
    vault, code = _setup(tmp_path)
    (code / "src" / "e.c").write_text("x\n", encoding="utf-8")
    result = plan_fanout(
        "proj", ["src"], vault_root=vault, max_agents=2, max_files_per_agent=2,
    )
    assert result.ok
    assert result.data["budget"]["total_files"] == 4
    assert any("truncated" in warning for warning in result.data["warnings"])


def test_excludes_build_and_git(tmp_path):
    vault, _code = _setup(tmp_path)
    result = plan_fanout(
        "proj", ["."], vault_root=vault, max_agents=4, max_files_per_agent=10,
    )
    assert result.ok
    inputs = [path for agent in result.data["agents"] for path in agent["inputs"]]
    assert any(path.startswith("src/") for path in inputs)
    assert any(path.startswith("docs/") for path in inputs)
    assert not any(path.startswith("build/") for path in inputs)
    assert not any(path.startswith(".git/") for path in inputs)
    assert "src/obj.o" not in inputs
    assert "src/bin_no_suffix" not in inputs


def test_glob_input(tmp_path):
    vault, _code = _setup(tmp_path)
    result = plan_fanout(
        "proj", ["src/*.c"], vault_root=vault, max_agents=2, max_files_per_agent=10,
    )
    assert result.ok
    inputs = [path for agent in result.data["agents"] for path in agent["inputs"]]
    assert len(inputs) == 4
    assert all(path.startswith("src/") for path in inputs)


def test_outside_input_skipped_or_rejected(tmp_path):
    vault, _code = _setup(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("x\n", encoding="utf-8")

    mixed = plan_fanout(
        "proj", ["src", "../outside.txt"], vault_root=vault,
        max_agents=2, max_files_per_agent=10,
    )
    assert mixed.ok
    assert any("outside code_root" in warning for warning in mixed.data["warnings"])
    inputs = [path for agent in mixed.data["agents"] for path in agent["inputs"]]
    assert all(not path.startswith("..") for path in inputs)

    only_outside = plan_fanout(
        "proj", ["../outside.txt"], vault_root=vault,
        max_agents=2, max_files_per_agent=10,
    )
    assert not only_outside.ok
    assert "no readable files" in only_outside.errors[0].message


def test_invalid_project_role_and_caps(tmp_path):
    vault, _code = _setup(tmp_path)
    assert not plan_fanout("ghost", ["src"], vault_root=vault).ok
    assert not plan_fanout("proj", ["src"], vault_root=vault, role="ghost").ok
    assert not plan_fanout("proj", ["src"], vault_root=vault, max_agents=0).ok
    assert not plan_fanout("proj", [], vault_root=vault).ok


def test_plan_is_read_only(tmp_path):
    vault, code = _setup(tmp_path)
    before = {
        path.relative_to(code).as_posix(): path.read_bytes()
        for path in code.rglob("*") if path.is_file()
    }
    plan_fanout("proj", ["."], vault_root=vault, max_agents=4, max_files_per_agent=10)
    after = {
        path.relative_to(code).as_posix(): path.read_bytes()
        for path in code.rglob("*") if path.is_file()
    }
    assert before == after


def test_cli_fanout_plan(tmp_path, capsys):
    from aiflow.cli import main

    vault, _code = _setup(tmp_path)
    rc = main([
        "fanout", "plan", "--project", "proj", "--vault-root", str(vault),
        "--input", "src", "--max-agents", "2", "--max-files", "2",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert payload["data"]["read_only"] is True
    assert len(payload["data"]["agents"]) == 2