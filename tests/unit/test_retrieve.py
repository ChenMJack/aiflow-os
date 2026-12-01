"""retrieve_context 的单元测试：tokenize、符号命中、行命中、snippet、缺失索引。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from aiflow.cognition.analyze import analyze_project
from aiflow.cognition.retrieve import _token_matches, _tokenize, retrieve_context


def _mk_indexed_project(tmp_path, files: dict[str, str]) -> Path:
    """建项目 → 写 profile → 跑 analyze 生成索引，返回 profile 路径。"""
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    af = tmp_path / ".aiflow"
    af.mkdir(exist_ok=True)
    prof = {
        "version": 1,
        "project": {"name": "demo", "type": "linux-arm", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "modules": [{"path": "app/", "source_available": True}],
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    r = analyze_project(str(pp))
    assert r.ok, r.to_dict()
    return pp


# ---------- tokenize ----------

def test_tokenize_drops_stopwords():
    assert _tokenize("PageStack if return pop") == ["PageStack", "pop"]


def test_tokenize_dedupes_preserving_order():
    assert _tokenize("foo bar foo bar baz") == ["foo", "bar", "baz"]


def test_tokenize_short_tokens_excluded():
    # 单字母 a 仍排除；连续数字保留（800/480 等嵌入式标识有用）
    assert _tokenize("a 123 _x Foo") == ["123", "_x", "Foo"]


def test_token_matches_identifier_boundaries():
    assert _token_matches("tty_serial_write", "serial")
    assert _token_matches("serialPort", "serial")
    assert _token_matches("winMain", "main")
    assert not _token_matches("GUI_BMP_Serialize", "serial")
    assert not _token_matches("serialize", "serial")
    assert not _token_matches("remain", "main")


def test_lowercase_token_does_not_match_uppercase_acronym():
    assert not _token_matches("PROGBAR", "pro")
    assert _token_matches("SERIAL_PORT", "serial")
    assert _token_matches("Pro", "pro")


def test_tokenize_numeric_and_chinese():
    tokens = _tokenize("winMain 800x480 布局")
    assert tokens[0] == "winMain"
    assert {"800", "480"} <= set(tokens)
    assert "布局" in tokens
    assert "主窗" in _tokenize("主窗口") and "窗口" in _tokenize("主窗口")


# ---------- 符号命中 ----------

def test_retrieve_symbol_hit(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/ui.py": "class PageStack:\n    def pop(self):\n        return None\n",
    })
    r = retrieve_context(str(pp), "PageStack pop")
    assert r.ok
    assert r.data["count"] >= 1
    files = [h["file"] for h in r.data["results"]]
    assert "app/ui.py" in files
    # 至少一条是符号命中（kind 为 class/function）
    assert any(h["kind"] in ("class", "function") for h in r.data["results"])


def test_retrieve_symbol_hit_has_snippet_with_header(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/ui.py": "class PageStack:\n    def pop(self):\n        return None\n",
    })
    r = retrieve_context(str(pp), "PageStack")
    assert r.ok
    top = r.data["results"][0]
    assert top["snippet"].startswith("# app/ui.py:")


# ---------- 行命中兜底 ----------

def test_retrieve_line_hit_fallback(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/ui.py": "def keep():\n    pass\n\n# MAGIC_TOKEN 出现在注释里\nx = 1\n",
    })
    r = retrieve_context(str(pp), "MAGIC_TOKEN")
    assert r.ok
    hits = r.data["results"]
    assert hits
    assert any(h["kind"] == "line" for h in hits)
    assert hits[0]["snippet"].startswith("# app/ui.py:")


def test_retrieve_snippet_contains_context_lines(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/ui.py": "\n".join(f"line{i}" for i in range(1, 21)) + "\nTARGET_LINE here\n" + "\n".join(f"tail{i}" for i in range(1, 6)) + "\n",
    })
    r = retrieve_context(str(pp), "TARGET_LINE")
    assert r.ok
    snippet = r.data["results"][0]["snippet"]
    # 应包含目标行本身
    assert "TARGET_LINE" in snippet
    # ±5 行上下文：line16~line20 中至少有一条应在
    assert any(f"line{i}" in snippet for i in range(16, 21))


# ---------- 去重与排序 ----------

def test_retrieve_dedupes_symbol_vs_line(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/ui.py": "def handleTick():\n    return 1\n",
    })
    r = retrieve_context(str(pp), "handleTick")
    assert r.ok
    positions = [(h["file"], h["line"]) for h in r.data["results"]]
    assert len(positions) == len(set(positions))


def test_retrieve_sorted_by_score_desc(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/a.py": "def alpha_one():\n    pass\n",
        "app/b.py": "# alpha_one alpha_one alpha_one\n# alpha_one alpha_one alpha_one\n",
    })
    r = retrieve_context(str(pp), "alpha_one")
    assert r.ok
    scores = [h["score"] for h in r.data["results"]]
    assert scores == sorted(scores, reverse=True)


# ---------- 错误路径 ----------

def test_retrieve_all_stopwords_fails(tmp_path):
    af = tmp_path / ".aiflow"
    af.mkdir()
    prof = {"version": 1, "project": {"name": "d", "type": "x", "root": ".."},
            "workspace": {"write_paths": ["."], "readonly_paths": []}}
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    r = retrieve_context(str(pp), "if return int")
    assert not r.ok
    assert r.to_dict()["errors"][0]["type"] == "env"


def test_retrieve_missing_project_yaml_fails(tmp_path):
    af = tmp_path / ".aiflow"
    af.mkdir()
    prof = {"version": 1, "project": {"name": "d", "type": "x", "root": ".."},
            "workspace": {"write_paths": ["."], "readonly_paths": []}}
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    r = retrieve_context(str(pp), "anything")
    assert not r.ok
    assert "run analyze_project first" in r.to_dict()["errors"][0]["message"]


def test_retrieve_missing_profile_fails(tmp_path):
    r = retrieve_context(str(tmp_path / "nope" / "profile.yaml"), "x")
    assert not r.ok
    assert r.to_dict()["errors"][0]["type"] == "env"


def test_retrieve_chinese_and_numeric_line_hit(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/ui.c": "// 布局 800x480 的窗口初始化\nvoid init(void) {}\n",
    })
    r = retrieve_context(str(pp), "布局 800x480")
    assert r.ok, r.to_dict()
    assert r.data["count"] >= 1
    assert any("800x480" in (h.get("snippet") or "") for h in r.data["results"])


def test_ascii_token_does_not_match_serialize(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/gui.c": "void GUI_BMP_Serialize(void) {}\n",
        "app/tty.c": "int tty_serial_write(void) { return 0; }\n",
    })
    r = retrieve_context(str(pp), "serial")
    assert r.ok
    files = [h["file"] for h in r.data["results"]]
    assert "app/tty.c" in files
    assert "app/gui.c" not in files


def test_vendor_noise_filtered(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/real.c": "// main window PLC\nvoid real(void) {}\n",
        "third_party/jpeg/jmemmgr.c": "// main window PLC\nvoid j(void) {}\n",
    })
    r = retrieve_context(str(pp), "main window PLC")
    assert r.ok, r.to_dict()
    assert not any(
        "third_party" in h["file"] or "jpeg" in h["file"]
        for h in r.data["results"]
    )


def test_result_file_diversity(tmp_path):
    body = "\n".join(f"void fn{i}(void) {{ /* alpha */ }}" for i in range(8))
    pp = _mk_indexed_project(tmp_path, {"app/a.c": body + "\n"})
    r = retrieve_context(str(pp), "alpha")
    assert r.ok
    counts: dict[str, int] = {}
    for h in r.data["results"]:
        counts[h["file"]] = counts.get(h["file"], 0) + 1
    assert max(counts.values()) <= 2


def test_symbol_snippet_reads_function_body(tmp_path):
    filler = "\n".join(f"    pad{i} = {i}" for i in range(8))
    src = (
        "def outer():\n"
        "    pass\n"
        "\n\n"
        "def target_fn():\n"
        f"{filler}\n"
        "    BODY_MARKER = 1\n"
    )
    pp = _mk_indexed_project(tmp_path, {"app/a.py": src})
    r = retrieve_context(str(pp), "target_fn")
    assert r.ok, r.to_dict()
    symbol_hits = [h for h in r.data["results"] if h.get("symbol") == "target_fn"]
    assert symbol_hits, "target_fn should be a symbol hit"
    assert "BODY_MARKER" in symbol_hits[0]["snippet"], (
        "symbol snippet should include the function body, not just preceding lines"
    )


def test_retrieve_800x480_finds_dimension_defines(tmp_path):
    pp = _mk_indexed_project(tmp_path, {
        "app/lcd.h": "#define LCD_XSIZE (800)\n#define LCD_YSIZE (480)\n",
        "app/noise.c": "int E8000L_UnitSelect(void) { return 0; }\n",
    })
    r = retrieve_context(str(pp), "800x480")
    assert r.ok, r.to_dict()
    assert any("LCD_XSIZE" in (h.get("snippet") or "") for h in r.data["results"])
