"""T-5.29（W6-4a）：case save 契约。

- 写入 `<workspace_dir>/cases/<id>.md`（工具侧），项目目录零写入
- YAML frontmatter 可机读，正文来自外置模板
- 自由文本经 redact 后落盘
- 原子写；title/symptom 必填；模板缺失/占位未填时显式失败
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from aiflow import cli
from aiflow.tools.casefile import save_case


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
    return p, root, data_root


def _frontmatter(text: str) -> dict:
    assert text.startswith("---\n")
    end = text.index("\n---\n", 4)
    return yaml.safe_load(text[4:end])


def test_save_writes_tool_side_markdown_with_frontmatter(profile_file):
    p, project_root, data_root = profile_file
    r = save_case(
        str(p),
        title="UART 无输出",
        symptom="板子上电后串口没有任何输出",
        board="HC32L110",
        evidence=["collect_20261120T101010Z", "service_logs.txt"],
        hypothesis="时钟未初始化",
        experiment="读 PC/LR",
        conclusion="启动时钟漏配",
        fix="补 SystemInit 调用",
        verification="串口出现 GATEWAY 启动行",
        regression="复位三次均正常",
        unknown="低功耗模式下未复测",
        tags=["uart", "hc32"],
    )

    assert r.ok, r.to_dict()
    path = Path(r.data["path"])
    assert path.exists()
    assert path.parent.name == "cases"
    assert str(data_root) in str(path)
    assert project_root not in path.parents
    assert list(project_root.rglob("*")) == []

    text = path.read_text(encoding="utf-8")
    fm = _frontmatter(text)
    assert fm["id"] == r.data["case_id"] == path.stem
    assert fm["title"] == "UART 无输出"
    assert fm["project"] == "case-test"
    assert fm["board"] == "HC32L110"
    assert fm["symptom"] == "板子上电后串口没有任何输出"
    assert fm["evidence"] == ["collect_20261120T101010Z", "service_logs.txt"]
    assert fm["tags"] == ["uart", "hc32"]
    assert "结论：启动时钟漏配" in text
    assert "验证：串口出现 GATEWAY 启动行" in text


def test_save_redacts_secrets_and_private_ips(profile_file):
    p, _project_root, _data_root = profile_file
    r = save_case(
        str(p),
        title="网络异常",
        symptom="连接 192.168.1.10 失败，token sk-abcdefghijklmnopqrstuvwxyz",
        board="192.168.1.20",
    )
    assert r.ok, r.to_dict()
    text = Path(r.data["path"]).read_text(encoding="utf-8")
    assert "192.168.1.10" not in text
    assert "192.168.1.20" not in text
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in text
    assert "<INTERNAL_IP>" in text
    assert r.data["redacted_hits"] > 0


def test_save_requires_title_and_symptom(profile_file):
    p, _project_root, _data_root = profile_file
    assert not save_case(str(p), title="", symptom="x").ok
    assert not save_case(str(p), title="x", symptom="   ").ok


def test_save_fails_when_template_is_missing(profile_file, monkeypatch, tmp_path):
    p, _project_root, _data_root = profile_file
    import aiflow.tools.casefile as mod

    monkeypatch.setattr(mod, "TEMPLATE_PATH", tmp_path / "missing-template.md")
    r = save_case(str(p), title="t", symptom="s")
    assert not r.ok
    assert any("template" in str(e).lower() for e in r.to_dict()["errors"])


def test_save_leaves_no_temp_file(profile_file):
    p, _project_root, _data_root = profile_file
    r = save_case(str(p), title="t", symptom="s")
    assert r.ok
    cases_dir = Path(r.data["path"]).parent
    assert list(cases_dir.glob("*.tmp")) == []


def test_cli_case_save(profile_file, capsys):
    p, _project_root, _data_root = profile_file
    rc = cli.main([
        "case", "save",
        "--profile", str(p),
        "--title", "CLI case",
        "--symptom", "串口无输出",
        "--evidence", "ev-1",
        "--tag", "uart",
    ])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert Path(out["data"]["path"]).exists()
    assert out["data"]["case_id"].startswith("case-")