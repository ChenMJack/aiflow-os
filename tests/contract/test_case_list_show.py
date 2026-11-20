"""T-5.30（W6-4b）：case list / show 契约。

- list 只读扫描 `<workspace>/cases/*.md`，按 created_at 倒序；坏文件进 warnings
- show 返回原文 + frontmatter；拒绝路径穿越；缺失给 next_actions
- 两者都不写项目目录
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow import cli
from aiflow.tools.casefile import list_cases, save_case, show_case


@pytest.fixture
def profile_file(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    data_root = tmp_path / "companydata"
    p = tmp_path / "profile.yaml"
    p.write_text(
        "version: 1\n"
        "project:\n"
        "  name: case-test\n"
        "  type: mcu-keil\n"
        f"  root: {root}\n"
        "company:\n"
        "  name: acme\n"
        f"  data_root: {data_root}\n",
        encoding="utf-8",
    )
    return p, root


def _save(profile, title: str, symptom: str = "s") -> dict:
    r = save_case(str(profile), title=title, symptom=symptom, board="HC32L110")
    assert r.ok, r.to_dict()
    return r.data


def test_list_returns_cases_newest_first(profile_file):
    p, _root = profile_file
    first = _save(p, "first")
    second = _save(p, "second")

    r = list_cases(str(p))
    assert r.ok, r.to_dict()
    ids = [c["id"] for c in r.data["cases"]]
    assert ids == [second["case_id"], first["case_id"]]
    assert r.data["count"] == 2
    assert r.data["total"] == 2
    assert r.data["cases"][0]["title"] == "second"
    assert r.data["cases"][0]["board"] == "HC32L110"


def test_list_empty_and_limit(profile_file):
    p, _root = profile_file
    empty = list_cases(str(p))
    assert empty.ok
    assert empty.data["count"] == 0
    assert empty.data["cases"] == []

    for i in range(3):
        _save(p, f"c{i}")
    r = list_cases(str(p), limit=2)
    assert r.ok
    assert r.data["count"] == 2
    assert r.data["total"] == 3


def test_list_skips_malformed_with_warning(profile_file):
    p, _root = profile_file
    good = _save(p, "good")
    cases_dir = Path(good["path"]).parent
    (cases_dir / "broken.md").write_text("no frontmatter here", encoding="utf-8")

    r = list_cases(str(p))
    assert r.ok, r.to_dict()
    assert [c["id"] for c in r.data["cases"]] == [good["case_id"]]
    assert any("broken.md" in w for w in r.data["warnings"])


def test_show_returns_content_and_metadata(profile_file):
    p, _root = profile_file
    data = _save(p, "show me")
    r = show_case(str(p), data["case_id"])
    assert r.ok, r.to_dict()
    assert r.data["case_id"] == data["case_id"]
    assert r.data["metadata"]["title"] == "show me"
    assert r.data["content"] == Path(data["path"]).read_text(encoding="utf-8")


def test_show_rejects_path_traversal(profile_file):
    p, _root = profile_file
    for bad in ("../profile", "../../etc/passwd", "..", ".", "a/b"):
        r = show_case(str(p), bad)
        assert not r.ok, bad
        assert any("invalid case id" in str(e).lower() for e in r.to_dict()["errors"])


def test_show_missing_has_next_actions(profile_file):
    p, _root = profile_file
    _save(p, "only")
    r = show_case(str(p), "case-does-not-exist")
    assert not r.ok
    assert any("case list" in a for a in r.to_dict()["next_actions"])


def test_cli_list_and_show(profile_file, capsys):
    p, _root = profile_file
    data = _save(p, "cli case")

    rc = cli.main(["case", "list", "--profile", str(p), "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["data"]["count"] == 1

    rc = cli.main(["case", "show", "--profile", str(p), data["case_id"]])
    assert rc == 0
    text = capsys.readouterr().out
    assert "cli case" in text
    assert "症状（用户原话）" in text