"""W4-4 契约：brief（verified/inferred/unknown）+ 无 adapter fallback。

位置：tests/contract/test_brief_fallback.py
依赖：aiflow.tools.brief、aiflow.cli、profiles/templates/。
契约：
  1) brief 只读：不写项目目录、不建 .aiflow、不修改文件；
  2) 有 profile：输出 project / verified / inferred / unknown / commands；
  3) 无 profile 或未知类型：仍返回 ok，fallback=True，列出 unknowns 与 next commands；
  4) CLI `aiflow brief <dir> --json` 可用。
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parents[2] / "profiles" / "templates"


def _brief_mod():
    try:
        return importlib.import_module("aiflow.tools.brief")
    except ModuleNotFoundError:
        pytest.fail("aiflow.tools.brief 未实现（W4-4 待修）")


def _brief(**kwargs):
    mod = _brief_mod()
    fn = getattr(mod, "brief", None)
    if fn is None:
        pytest.fail("brief() 未实现（W4-4 待修）")
    return fn(**kwargs)


def _snapshot(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))


def test_brief_with_profile_has_three_columns():
    r = _brief(profile_path=str(TEMPLATES / "hc32l110-v2.yaml"))
    assert r.ok, r.to_dict()
    data = r.data
    assert data["project"]["type"] == "mcu-keil"
    assert isinstance(data["verified"], list) and data["verified"]
    assert isinstance(data["inferred"], list) and data["inferred"]
    assert isinstance(data["unknown"], list)
    assert "serial_port" in data["unknown"]
    assert data["fallback"] is False
    assert "build" in data["commands"] and "deploy" in data["commands"]


def test_brief_without_profile_falls_back(tmp_path):
    root = tmp_path / "pysvc"
    root.mkdir()
    (root / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "main.py").write_text("print('hi')\n", encoding="utf-8")

    r = _brief(project_dir=str(root))
    assert r.ok, r.to_dict()
    data = r.data
    assert data["project"]["type"] == "python"
    assert data["fallback"] is True
    assert any("profile" in u for u in data["unknown"])
    assert any("aiflow init" in c for c in data["commands"].values())
    assert any(e.endswith("main.py") for e in data["entry"])


def test_brief_profile_satisfies_init_gaps(tmp_path):
    """有 profile 且 deploy.host/target_dir 已填时，不应再把 init 的通用 gaps 当 unknown。"""
    p = tmp_path / "profile.yaml"
    p.write_text(
        f"""\
version: 2
project: {{name: demo, type: qt-qmake, root: {tmp_path}}}
build:
  host: {{adapter: qmake, qmake: /opt/qmake, pro_file: demo.pro}}
deploy:
  adapter: ssh
  host: 10.0.0.2
  target_dir: /opt/app
""",
        encoding="utf-8",
    )
    r = _brief(profile_path=str(p))
    assert r.ok
    unknown = r.data["unknown"]
    assert not any("deploy.host" in u for u in unknown), unknown
    assert not any("deploy.target_dir" in u for u in unknown), unknown


def test_brief_unknown_project_still_ok(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    (root / "readme.txt").write_text("hi", encoding="utf-8")

    r = _brief(project_dir=str(root))
    assert r.ok, r.to_dict()
    assert r.data["project"]["type"] == "unknown"
    assert r.data["fallback"] is True
    assert r.data["unknown"]


def test_brief_reports_profile_validation_errors(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text(
        "version: 2\nproject: {name: broken, type: qt-qmake, root: .}\n",
        encoding="utf-8",
    )
    r = _brief(profile_path=str(p))
    assert r.ok, "brief 本身必须成功；结构问题放在 validation 里"
    assert r.data["validation"]["ok"] is False
    assert r.data["validation"]["errors"]
    assert r.data["fallback"] is True


def test_brief_is_read_only(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.10)\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")

    before = _snapshot(root)
    r = _brief(project_dir=str(root))
    assert r.ok
    assert _snapshot(root) == before
    assert not (root / ".aiflow").exists()


def test_brief_cli_json(tmp_path, capsys):
    import aiflow.cli as cli_mod

    parser = cli_mod._build_parser()
    sub = next(a for a in parser._actions if a.dest == "cmd")
    if "brief" not in (sub.choices or {}):
        pytest.fail("CLI brief 子命令未实现（W4-4 待修）")

    root = tmp_path / "cliproject"
    root.mkdir()
    (root / "Makefile").write_text("all:\n\techo hi\n", encoding="utf-8")

    rc = cli_mod.main(["brief", str(root), "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    payload = json.loads(out)
    assert payload["ok"] is True
    assert payload["data"]["project"]["type"] == "generic-make"

def test_brief_entry_cites_pro_sources(tmp_path):
    root = tmp_path / "qproj"
    root.mkdir()
    (root / "demo.pro").write_text("SOURCES += \\\n    main.c\n", encoding="utf-8")
    (root / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")

    r = _brief(project_dir=str(root))
    assert r.ok, r.to_dict()
    entry = next(i for i in r.data["inferred"] if i["item"] == "entry")
    assert ".pro SOURCES" in entry["why"]
