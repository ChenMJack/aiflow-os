"""T-5.31（W6-4c）：case search 关键词检索契约。

- 大小写不敏感；匹配标题/症状/正文/标签
- 返回 id/title/score/snippet，按 score 倒序；limit 生效
- 空 query 显式失败；无命中返回空列表；坏文件进 warnings
- 只读，不写项目目录
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow import cli
from aiflow.tools.casefile import save_case, search_cases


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


def _save(profile, title, symptom, **kwargs):
    r = save_case(str(profile), title=title, symptom=symptom, **kwargs)
    assert r.ok, r.to_dict()
    return r.data


def test_search_matches_title_and_body_case_insensitive(profile_file):
    p, _root = profile_file
    uart = _save(p, "UART 无输出", "上电后串口无数据", conclusion="启动时钟漏配")
    _save(p, "I2C 时序异常", "读传感器 NAK", conclusion="上拉电阻缺失")

    r = search_cases(str(p), "uart")
    assert r.ok, r.to_dict()
    assert r.data["count"] == 1
    assert r.data["matches"][0]["id"] == uart["case_id"]
    assert "UART" in r.data["matches"][0]["snippet"]

    r2 = search_cases(str(p), "启动时钟漏配")
    assert r2.data["count"] == 1
    assert r2.data["matches"][0]["id"] == uart["case_id"]
    assert "启动时钟漏配" in r2.data["matches"][0]["snippet"]


def test_search_limit_and_score_order(profile_file):
    p, _root = profile_file
    low = _save(p, "uart one", "uart")
    high = _save(p, "uart uart uart", "uart uart")

    r = search_cases(str(p), "uart", limit=1)
    assert r.ok
    assert r.data["count"] == 1
    assert r.data["total_matched"] == 2
    assert r.data["matches"][0]["id"] == high["case_id"]

    r_all = search_cases(str(p), "uart")
    assert [m["id"] for m in r_all.data["matches"]] == [high["case_id"], low["case_id"]]


def test_search_empty_query_fails(profile_file):
    p, _root = profile_file
    _save(p, "x", "y")
    r = search_cases(str(p), "   ")
    assert not r.ok
    assert any("query" in str(e).lower() for e in r.to_dict()["errors"])


def test_search_no_match_and_malformed_warning(profile_file):
    p, _root = profile_file
    data = _save(p, "x", "y")
    cases_dir = Path(data["path"]).parent
    (cases_dir / "broken.md").write_text("not a case", encoding="utf-8")

    r = search_cases(str(p), "does-not-exist")
    assert r.ok
    assert r.data["matches"] == []
    assert any("broken.md" in w for w in r.data["warnings"])


def test_search_does_not_write_project(profile_file):
    p, root = profile_file
    _save(p, "x", "y")
    before = sorted(root.rglob("*"))
    assert search_cases(str(p), "x").ok
    assert sorted(root.rglob("*")) == before


def test_cli_case_search(profile_file, capsys):
    p, _root = profile_file
    data = _save(p, "CLI search", "串口无输出")
    rc = cli.main(["case", "search", "--profile", str(p), "串口", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["data"]["matches"][0]["id"] == data["case_id"]

    rc = cli.main(["case", "search", "--profile", str(p), "串口"])
    assert rc == 0
    text = capsys.readouterr().out
    assert data["case_id"] in text
    assert "CLI search" in text