"""P1-6：RAG 代码分块升级为函数边界启发式。

位置：tests/unit/test_rag_indexer_chunking.py。
依赖：aiflow.cognition.rag.indexer._chunk_code_file。
契约：
  1) C/C++ 函数按大括号边界成块，跨 50 行不被切断；
  2) 多行函数签名与其函数体保持在同一块；
  3) 注释/字符串里的 `{` `}` 不干扰边界；
  4) 预处理 `#define ... {` 不算函数块；
  5) namespace / extern "C" 包装层不把整文件并成一块；
  6) Python 按顶层 def/class 边界；装饰器跟随下一个 def；
  7) 超大函数按窗口切分，首块保留签名；
  8) 无边界可用的文件回退到固定窗口（保持旧行为）。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.cognition.rag.indexer import _chunk_code_file


def _write(tmp_path: Path, name: str, text: str) -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_c_function_not_split_across_50_lines(tmp_path):
    body = "".join(f"    x += {i};\n" for i in range(60))
    text = "int big(void) {\n" + body + "    return x;\n}\n"
    chunks = _chunk_code_file(_write(tmp_path, "big.c", text))

    assert len(chunks) == 1
    assert chunks[0].startswith("int big(void) {")
    assert chunks[0].rstrip().endswith("}")


def test_two_c_functions_are_separate_chunks(tmp_path):
    text = (
        "int a(void) { return 1; }\n"
        "int b(void) { return 2; }\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "two.c", text))

    assert len(chunks) == 2
    assert "int a(void)" in chunks[0]
    assert "int b(void)" in chunks[1]


def test_multiline_signature_kept_with_body(tmp_path):
    text = (
        "int compute(\n"
        "    int a,\n"
        "    int b\n"
        ") {\n"
        "    return a + b;\n"
        "}\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "sig.c", text))

    assert len(chunks) == 1
    assert "int compute(" in chunks[0]
    assert "return a + b;" in chunks[0]


def test_braces_in_comments_and_strings_do_not_break(tmp_path):
    text = (
        "int f(void) {\n"
        "    // closing brace in comment }\n"
        '    char *s = "}";\n'
        "}\n"
        "int g(void) { return 2; }\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "braces.c", text))

    assert len(chunks) == 2
    assert "closing brace in comment" in chunks[0]
    assert "int g(void)" in chunks[1]


def test_preprocessor_brace_is_not_a_block(tmp_path):
    text = (
        "#define OPEN {\n"
        "int f(void) { return 1; }\n"
        "int g(void) { return 2; }\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "macro.c", text))

    assert len(chunks) == 2
    assert "#define OPEN {" in chunks[0] and "int f(void)" in chunks[0]
    assert "int g(void)" in chunks[1]


def test_namespace_wrapper_keeps_function_boundaries(tmp_path):
    text = (
        "namespace ns {\n"
        "int a(void) { return 1; }\n"
        "int b(void) { return 2; }\n"
        "}\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "ns.cpp", text))

    assert any("int a(void)" in c for c in chunks)
    assert any("int b(void)" in c for c in chunks)
    assert all(c.strip() not in ("}", "};") for c in chunks)


def test_extern_c_wrapper_keeps_function_boundaries(tmp_path):
    text = (
        'extern "C" {\n'
        "int a(void) { return 1; }\n"
        "int b(void) { return 2; }\n"
        "}\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "extern.cpp", text))

    assert any("int a(void)" in c for c in chunks)
    assert any("int b(void)" in c for c in chunks)
    assert all(c.strip() not in ("}", "};") for c in chunks)


def test_huge_function_is_windowed_and_first_keeps_signature(tmp_path):
    body = "".join(f"    x += {i};\n" for i in range(250))
    text = "int huge(void) {\n" + body + "    return x;\n}\n"
    chunks = _chunk_code_file(_write(tmp_path, "huge.c", text))

    assert 1 < len(chunks) <= 3
    assert "int huge(void)" in chunks[0]
    assert "return x;" in chunks[-1]


def test_python_top_level_defs_are_separate_chunks(tmp_path):
    text = (
        "import os\n"
        "\n"
        "def a():\n"
        "    return 1\n"
        "\n"
        "def b():\n"
        "    return 2\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "mod.py", text))

    assert len(chunks) == 2
    assert "import os" in chunks[0] and "def a" in chunks[0]
    assert "def b" in chunks[1]


def test_python_decorator_stays_with_next_def(tmp_path):
    text = (
        "def a():\n"
        "    return 1\n"
        "\n"
        "@decorator\n"
        "def b():\n"
        "    return 2\n"
    )
    chunks = _chunk_code_file(_write(tmp_path, "deco.py", text))

    decorated = [c for c in chunks if "def b" in c]
    assert decorated
    assert "@decorator" in decorated[0]


def test_plain_text_falls_back_to_windows(tmp_path):
    text = "".join(f"line {i}\n" for i in range(120))
    chunks = _chunk_code_file(_write(tmp_path, "notes.txt", text))

    assert len(chunks) == 3
    assert chunks[0].startswith("line 0")
    assert chunks[-1].strip().endswith("line 119")


def test_empty_file_returns_no_chunks(tmp_path):
    assert _chunk_code_file(_write(tmp_path, "empty.c", "")) == []