"""P2-7 契约：记忆候选/写入（aiflow project remember）。

位置：tests/contract/test_memory_write.py
契约：
  1) 默认 dry-run 不落盘；
  2) --yes 写入 knowledge/decisions.md / requirements/REQ-*.md / sessions；
  3) 条目含 id/type/title/summary/anchors/source/confidence/created_at；
  4) decision/code-map 追加，不覆盖；
  5) 非法 type/空 summary/缺失项目拒绝；
  6) CLI remember/memory list 走通。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from aiflow.tools.memory import list_memory, remember
from aiflow.tools.project import attach_project


def _setup(tmp_path: Path, name: str = "proj"):
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    assert attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data").ok
    return vault, vault / "projects" / name


def _remember(project_dir: Path, vault: Path, **kwargs):
    base = dict(
        project="proj", type="decision", title="Use qmake", summary="sysroot via kit",
        details="details", source="file:1", anchors=["build", "qmake"],
        confidence="verified", task="T-1", vault_root=vault, yes=True,
    )
    base.update(kwargs)
    return remember(**base)


def test_dry_run_writes_nothing(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = _remember(project_dir, vault, yes=False)
    assert r.ok and r.data["dry_run"] is True
    assert not (project_dir / "knowledge" / "decisions.md").exists()
    assert "content_preview" in r.data


def test_decision_written_with_frontmatter_fields(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = _remember(project_dir, vault)
    assert r.ok, r.to_dict()
    path = project_dir / "knowledge" / "decisions.md"
    text = path.read_text(encoding="utf-8")
    for needle in ("## DEC-", "Use qmake", "sysroot via kit", "[build, qmake]",
                   "file:1", "verified"):
        assert needle in text, needle


def test_decision_appends_not_overwrites(tmp_path):
    vault, project_dir = _setup(tmp_path)
    assert _remember(project_dir, vault, title="First").ok
    assert _remember(project_dir, vault, title="Second").ok
    text = (project_dir / "knowledge" / "decisions.md").read_text(encoding="utf-8")
    assert "First" in text and "Second" in text
    assert text.count("## DEC-") == 2


def test_requirement_file_has_frontmatter(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = _remember(project_dir, vault, type="requirement", title="JSON output",
                  summary="add --json", confidence="inferred")
    assert r.ok
    path = Path(r.data["path"])
    assert path.parent.name == "requirements"
    assert path.name.startswith("REQ-")
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    fm = yaml.safe_load(text[4:text.find("\n---\n", 4)])
    assert fm["type"] == "requirement"
    assert fm["title"] == "JSON output"
    assert fm["anchors"] == ["build", "qmake"]


def test_session_file_under_sessions(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = _remember(project_dir, vault, type="session", title="Session",
                  summary="did work", task="T-9")
    assert r.ok
    path = Path(r.data["path"])
    assert path.parent.name == "sessions"
    assert path.name.endswith("-t-9.md")


def test_session_names_can_be_unique_per_candidate(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r1 = _remember(project_dir, vault, type="session", title="A",
                   summary="a", task="T-9", session_name="cand-a")
    r2 = _remember(project_dir, vault, type="session", title="B",
                   summary="b", task="T-9", session_name="cand-b")
    assert r1.ok and r2.ok
    assert r1.data["path"] != r2.data["path"]
    assert Path(r1.data["path"]).name.endswith("-cand-a.md")
    assert Path(r2.data["path"]).name.endswith("-cand-b.md")


def test_code_map_appends(tmp_path):
    vault, project_dir = _setup(tmp_path)
    assert _remember(project_dir, vault, type="code-map", title="Map A").ok
    assert _remember(project_dir, vault, type="code-map", title="Map B").ok
    text = (project_dir / "knowledge" / "code-map.md").read_text(encoding="utf-8")
    assert "Map A" in text and "Map B" in text


def test_invalid_type_and_empty_summary(tmp_path):
    vault, project_dir = _setup(tmp_path)
    assert not _remember(project_dir, vault, type="bogus").ok
    assert not _remember(project_dir, vault, summary="  ").ok


def test_missing_project_rejected(tmp_path):
    r = remember("ghost", type="decision", title="x", summary="y",
                 vault_root=tmp_path / "vault")
    assert not r.ok
    assert "project not found" in r.errors[0].message


def test_list_memory(tmp_path):
    vault, project_dir = _setup(tmp_path)
    assert _remember(project_dir, vault, title="D1").ok
    assert _remember(project_dir, vault, type="requirement", title="R1", summary="s").ok
    r = list_memory("proj", vault_root=vault)
    assert r.ok
    paths = {item["path"] for item in r.data["items"]}
    assert any("decisions.md" in p for p in paths)
    assert any(p.startswith("requirements/") for p in paths)


def test_cli_remember_and_list(tmp_path, capsys):
    from aiflow.cli import main
    vault, project_dir = _setup(tmp_path)

    rc = main([
        "project", "remember", "--project", "proj", "--type", "decision",
        "--title", "CLI", "--summary", "cli write", "--anchor", "x",
        "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is True
    assert not (project_dir / "knowledge" / "decisions.md").exists()

    rc = main([
        "project", "remember", "--project", "proj", "--type", "decision",
        "--title", "CLI", "--summary", "cli write", "--vault-root", str(vault), "--yes",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["written"] is True

    rc = main(["project", "memory", "list", "--project", "proj", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["items"]


def test_decision_ids_unique_when_same_second(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    vault, project_dir = _setup(tmp_path)
    fixed = datetime(2026, 12, 3, 15, 27, 56, tzinfo=timezone.utc)
    monkeypatch.setattr("aiflow.tools.memory._now", lambda: fixed)

    assert _remember(project_dir, vault, title="First").ok
    assert _remember(project_dir, vault, title="Second").ok
    assert _remember(project_dir, vault, title="Third").ok

    text = (project_dir / "knowledge" / "decisions.md").read_text(encoding="utf-8")
    ids = re.findall(r"^## (DEC-[^\s]+)", text, re.M)
    assert ids == [
        "DEC-20261203-152756",
        "DEC-20261203-152756-2",
        "DEC-20261203-152756-3",
    ]
