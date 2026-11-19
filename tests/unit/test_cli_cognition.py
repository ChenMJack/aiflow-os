"""CLI analyze/retrieve 子命令的测试：注册、返回码、JSON 输出。"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.cli import main


def _mk_project(tmp_path, files: dict[str, str]):
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    af = tmp_path / ".aiflow"
    af.mkdir(exist_ok=True)
    prof = {
        "version": 1,
        "project": {"name": "d", "type": "linux-arm", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "modules": [{"path": "app/", "source_available": True}],
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return pp


def test_cli_analyze_success(tmp_path, capsys):
    pp = _mk_project(tmp_path, {"app/x.py": "def greet():\n    return 1\n"})
    rc = main(["analyze", str(pp)])
    out = capsys.readouterr().out
    assert rc == 0
    d = json.loads(out)
    assert d["ok"] is True
    assert d["data"]["symbols_count"] == 1


def test_cli_analyze_missing_profile_returns_1(tmp_path, capsys):
    rc = main(["analyze", str(tmp_path / "nope" / "profile.yaml")])
    out = capsys.readouterr().out
    assert rc == 1
    assert json.loads(out)["ok"] is False


def test_cli_retrieve_success(tmp_path, capsys):
    pp = _mk_project(tmp_path, {"app/x.py": "def greet():\n    return 1\n"})
    assert main(["analyze", str(pp)]) == 0
    capsys.readouterr()  # 清掉 analyze 输出

    rc = main(["retrieve", str(pp), "greet"])
    out = capsys.readouterr().out
    assert rc == 0
    d = json.loads(out)
    assert d["ok"] is True
    assert d["data"]["count"] >= 1
    assert Path(d["data"]["results"][0]["file"]) == Path("app/x.py")


def test_cli_retrieve_top_k(tmp_path, capsys):
    files = {f"app/f{i}.py": f"def hit{i}():\n    pass\n" for i in range(5)}
    pp = _mk_project(tmp_path, files)
    assert main(["analyze", str(pp)]) == 0
    capsys.readouterr()

    rc = main(["retrieve", str(pp), "hit0 hit1 hit2 hit3 hit4", "--top-k", "2"])
    out = capsys.readouterr().out
    assert rc == 0
    d = json.loads(out)
    assert d["data"]["count"] <= 2


def test_cli_retrieve_before_analyze_fails(tmp_path, capsys):
    pp = _mk_project(tmp_path, {"app/x.py": "def greet():\n    pass\n"})
    rc = main(["retrieve", str(pp), "greet"])
    out = capsys.readouterr().out
    assert rc == 1
    d = json.loads(out)
    assert d["ok"] is False
    assert "analyze_project first" in d["errors"][0]["message"]
