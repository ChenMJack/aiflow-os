"""C4：brief 聚合 knowledge/references/cases + read_first。

位置：tests/contract/test_brief_knowledge.py
依赖：pytest、aiflow.tools.brief、knowledge、reference、casefile。
被依赖：无。

契约：
  - 有 profile 时 brief.data.knowledge 含 files/sessions/references/cases/read_first；
  - read_first 指向工具侧真实文件（architecture/decisions/glossary/references/sessions/cases）；
  - brief 只读，项目目录零写入；
  - 无 profile 的 fallback brief 不强制 knowledge。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow.core.profile import load_profile
from aiflow.tools.brief import brief, render_brief
from aiflow.tools.knowledge import add_knowledge
from aiflow.tools.reference import add_reference


@pytest.fixture
def profile_file(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    data_root = tmp_path / "companydata"
    p = tmp_path / "profile.yaml"
    p.write_text(
        "version: 1\n"
        "project:\n"
        "  name: brief-knowledge\n"
        "  type: mcu-keil\n"
        f"  root: {root}\n"
        "company:\n"
        "  name: acme\n"
        f"  data_root: {data_root}\n",
        encoding="utf-8",
    )
    return p, root, data_root


def test_brief_aggregates_knowledge_references_cases(profile_file, tmp_path):
    p, project_root, _data_root = profile_file
    workspace = load_profile(str(p)).workspace_dir

    arch = add_knowledge(str(p), kind="architecture", title="模块图", text="uart -> parser")
    dec = add_knowledge(str(p), kind="decision", title="时钟", text="16MHz")
    sess = add_knowledge(str(p), kind="session", title="排错", text="串口无输出")

    src = tmp_path / "docs"
    src.mkdir()
    pdf = src / "hc32.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    ref = add_reference(str(p), path=str(pdf), title="HC32", ref_type="datasheet", copy=True)

    cases_dir = workspace / "cases"
    cases_dir.mkdir(parents=True, exist_ok=True)
    case = cases_dir / "case-test.md"
    case.write_text("---\nid: case-test\ntitle: x\n---\nbody\n", encoding="utf-8")

    r = brief(profile_path=str(p))
    assert r.ok, r.to_dict()
    knowledge = r.data["knowledge"]
    assert len(knowledge["files"]) == 2  # architecture + decisions（glossary 未创建）
    assert knowledge["sessions"] == 1
    assert knowledge["references"] == 1
    assert knowledge["cases"] == 1
    read_first = knowledge["read_first"]
    assert str(Path(arch.data["path"])) in read_first
    assert str(Path(dec.data["path"])) in read_first
    assert str(Path(sess.data["path"])) in read_first
    assert str(Path(ref.data["index_path"])) in read_first
    assert str(case) in read_first

    rendered = render_brief(r.data)
    assert "## Read first" in rendered
    assert "## Knowledge" in rendered
    assert "uart -> parser" not in rendered  # brief 只列路径/计数，不贴全文
    assert list(project_root.rglob("*")) == []


def test_brief_reports_memory_health(tmp_path, monkeypatch):
    from aiflow.tools.memory_store import append_memory, memory_path
    from aiflow.tools.project import attach_project

    root = tmp_path / "proj"
    root.mkdir()
    (root / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    assert attach_project(
        root, name="proj", vault_root=vault, data_root=tmp_path / "data",
    ).ok
    monkeypatch.setenv("AIFLOW_VAULT_ROOT", str(vault))
    assert append_memory(
        "proj", type="risk", summary="dup risk", review_at="2020-01-01",
        vault_root=vault,
    ).ok
    path = memory_path("proj", vault_root=vault)
    lines = path.read_text(encoding="utf-8").splitlines()
    dup = json.loads(lines[-1])
    dup["id"] = "MEM-duplicate"
    dup["hash"] = "manual-duplicate"
    path.write_text("\n".join([*lines, json.dumps(dup)]) + "\n", encoding="utf-8")

    r = brief(project_dir=str(root))
    assert r.ok, r.to_dict()
    health = r.data["memory_health"]
    assert health["duplicate_summaries"] >= 1
    assert health["due"] >= 1
    assert any("duplicate" in issue for issue in health["issues"])
    rendered = render_brief(r.data)
    assert "## Memory health" in rendered
    assert "due" in rendered


def test_brief_without_profile_has_no_forced_knowledge(tmp_path):
    root = tmp_path / "plain"
    root.mkdir()
    (root / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")

    r = brief(project_dir=str(root))
    assert r.ok
    assert "knowledge" not in r.data

def test_cmd_brief_auto_resolves_profile(tmp_path, monkeypatch):
    import aiflow.cli as cli
    from aiflow.core.result import make_success

    called = {}
    profile = tmp_path / "profile.yaml"

    def fake_brief(*, project_dir=None, profile_path=None):
        called["profile"] = profile_path
        return make_success("brief", data={"project": {"name": "x"}})

    monkeypatch.setattr("aiflow.tools.brief.brief", fake_brief)
    monkeypatch.setattr("aiflow.core.profile.resolve_profile_path", lambda cwd=None: profile)
    rc = cli._cmd_brief(None, None, True)
    assert rc == 0
    assert called["profile"] == str(profile)


def test_cmd_brief_project_resolves_profile_from_state(tmp_path, monkeypatch):
    import aiflow.cli as cli
    from aiflow.core.result import make_success

    profile = tmp_path / "profile.yaml"
    called = {}

    def fake_state(project, vault_root=None):
        return make_success(
            "state",
            data={"state": {"project": {"execution": {"profile": str(profile)}}}},
        )

    def fake_brief(*, project_dir=None, profile_path=None):
        called["profile"] = profile_path
        return make_success("brief", data={"project": {"name": "x"}})

    monkeypatch.setattr("aiflow.tools.state.load_state", fake_state)
    monkeypatch.setattr("aiflow.tools.brief.brief", fake_brief)
    rc = cli._cmd_brief(None, None, True, project="demo")
    assert rc == 0
    assert called["profile"] == str(profile)


def test_brief_merges_vault_project_memory(tmp_path, monkeypatch):
    """brief 除了 workspace knowledge，还要带 vault/projects/<p>/knowledge。"""
    vault = tmp_path / "vault"
    project_dir = vault / "projects" / "demo"
    knowledge = project_dir / "knowledge"
    sessions = knowledge / "sessions"
    sessions.mkdir(parents=True)
    arch = knowledge / "architecture.md"
    arch.write_text("# Architecture\n", encoding="utf-8")
    sess = sessions / "s1.md"
    sess.write_text("# Session\n", encoding="utf-8")
    index = knowledge / "index.json"
    index.write_text('{"version": 1, "tasks": {}}', encoding="utf-8")

    root = tmp_path / "proj"
    root.mkdir()
    (vault / "projects" / "index.yaml").write_text(
        "version: 1\n"
        "projects:\n"
        f"  - name: demo\n"
        f"    code_root: {root}\n",
        encoding="utf-8",
    )
    profile = tmp_path / "profile.yaml"
    profile.write_text(
        "version: 1\n"
        "project:\n"
        f"  name: demo\n"
        "  type: generic-make\n"
        f"  root: {root}\n",
        encoding="utf-8",
    )

    monkeypatch.setattr("aiflow.tools.brief.default_vault_root", lambda: vault)
    r = brief(profile_path=str(profile))
    assert r.ok, r.to_dict()

    vault_knowledge = r.data["knowledge"]["vault"]
    assert vault_knowledge["project_dir"] == str(project_dir)
    assert vault_knowledge["sessions"] == 1
    read_first = r.data["knowledge"]["read_first"]
    assert read_first[0] == str(index)
    assert str(arch) in read_first
    assert str(sess) in read_first

    rendered = render_brief(r.data)
    assert "## Vault memory" in rendered
    assert "project:" in rendered


def test_render_brief_shows_recent_memory():
    data = {
        "knowledge": {
            "files": [], "sessions": 0, "references": 0, "cases": 0,
            "read_first": [],
            "vault": {
                "project_dir": "/tmp/vault/proj",
                "files": [], "sessions": 0, "references": 0, "cases": 0,
                "memory_count": 1,
                "memory": [{
                    "type": "risk", "summary": "R1 length bug",
                    "task": "T-1", "stage": "risks",
                }],
                "known_code": [{
                    "anchor": "a.c:1",
                    "anchors": ["a.c:1", "uart_init"],
                    "summary": "UART init",
                }],
            },
        },
    }
    text = render_brief(data)
    assert "## Recent memory" in text
    assert "[risk] R1 length bug" in text
    assert "memory: 1 records" in text
    assert "a.c:1, uart_init: UART init" in text
