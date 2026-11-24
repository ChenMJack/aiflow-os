"""C3：bundle 元数据 / 平台兼容 / 校验和助手。

位置：tests/contract/test_bundle_meta.py —— 直接加载 scripts/bundle_meta.py，
不执行下载或打包，只验证元数据字段与兼容性判断。
依赖：pytest、importlib.util、json、hashlib、pathlib。
被依赖：无。

契约：
  - BUNDLE.json 含 schema/kind/version/os/arch/python_version/built_at/git_commit；
  - check_compat 对 os/arch/python 三项逐一给出不匹配原因；
  - SHA256SUMS 不把自身写进清单，摘要与实际内容一致。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
META = REPO / "scripts" / "bundle_meta.py"


def _mod():
    if not META.is_file():
        pytest.fail("scripts/bundle_meta.py 未实现（C3 待做）")
    spec = importlib.util.spec_from_file_location("bundle_meta", META)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_write_core_meta_fields(tmp_path):
    mod = _mod()
    out = tmp_path / "BUNDLE.json"

    mod.write_meta(
        out,
        kind="core",
        version="0.1.0",
        repo=REPO,
        os_name="linux",
        arch="x86_64",
        python_version="3.10.12",
    )

    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["schema"] == "aiflow-bundle/v1"
    assert data["kind"] == "core"
    assert data["version"] == "0.1.0"
    assert data["os"] == "linux"
    assert data["arch"] == "x86_64"
    assert data["python_version"] == "3.10"
    assert data["built_at"]
    assert "git_commit" in data


def test_write_wheels_meta_fields(tmp_path):
    mod = _mod()
    out = tmp_path / "BUNDLE.json"

    mod.write_meta(
        out,
        kind="wheels",
        version="0.1.0",
        repo=REPO,
        os_name="windows",
        arch="amd64",
        python_version="3.10",
        extras="core,dev",
        with_rag=True,
        cpu_torch=True,
        wheel_count=3,
        total_bytes=123,
        pip_version="26.3",
    )

    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["kind"] == "wheels"
    assert data["extras"] == "core,dev"
    assert data["with_rag"] is True
    assert data["cpu_torch"] is True
    assert data["wheel_count"] == 3
    assert data["total_bytes"] == 123
    assert data["pip_version"] == "26.3"


def test_check_compat_ok_and_mismatch():
    mod = _mod()
    meta = {"os": "linux", "arch": "x86_64", "python_version": "3.10"}

    assert mod.check_compat(meta, os_name="linux", arch="x86_64", python_version="3.10") == []

    errs = mod.check_compat(meta, os_name="windows", arch="aarch64", python_version="3.11")
    assert len(errs) == 3
    joined = " ".join(errs).lower()
    assert "os" in joined and "arch" in joined and "python" in joined


def test_check_compat_normalizes_patch_version():
    mod = _mod()
    meta = {"os": "linux", "arch": "x86_64", "python_version": "3.10"}
    assert mod.check_compat(meta, os_name="linux", arch="x86_64", python_version="3.10.12") == []


def test_sha256sums_excludes_itself(tmp_path):
    mod = _mod()
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / "b.txt").write_text("b", encoding="utf-8")
    out = tmp_path / "SHA256SUMS"

    mod.write_sha256sums(tmp_path, out)

    text = out.read_text(encoding="utf-8")
    assert "a.txt" in text
    assert "b.txt" in text
    assert "SHA256SUMS" not in text
    assert hashlib.sha256(b"a").hexdigest() in text