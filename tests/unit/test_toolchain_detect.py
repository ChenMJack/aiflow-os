"""工具链自动探测测试：prefix 反推、排除变体、多候选、注入 roots。"""
from __future__ import annotations

from pathlib import Path

from aiflow.doctor.checks import _detect_cross_toolchains, _is_plain_gcc


# ---------- _is_plain_gcc ----------

def test_plain_gcc_true():
    assert _is_plain_gcc("aarch64-linux-gnu-gcc")
    assert _is_plain_gcc("arm-none-eabi-gcc")


def test_plain_gcc_rejects_bare_and_variants():
    assert not _is_plain_gcc("gcc")
    assert not _is_plain_gcc("aarch64-linux-gnu-gcc-ar")
    assert not _is_plain_gcc("aarch64-linux-gnu-gcc-nm")
    assert not _is_plain_gcc("aarch64-linux-gnu-gcc-ranlib")
    assert not _is_plain_gcc("aarch64-linux-gnu-gcc-9.3.0")
    assert not _is_plain_gcc("aarch64-linux-gnu-gcc.br_real")
    assert not _is_plain_gcc("notgcc")


# ---------- _detect_cross_toolchains ----------

def _touch(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")


def test_detect_finds_toolchain_and_infers_prefix(tmp_path):
    bin_dir = tmp_path / "vendor" / "tc-v1" / "bin"
    _touch(bin_dir / "aarch64-buildroot-linux-gnu-gcc")
    _touch(bin_dir / "aarch64-buildroot-linux-gnu-gcc-ar")  # 变体，应被排除
    _touch(bin_dir / "aarch64-buildroot-linux-gnu-gcc-9.3.0")  # 带版本，排除

    hits = _detect_cross_toolchains(roots=(tmp_path,))
    assert (str(bin_dir), "aarch64-buildroot-linux-gnu-") in hits
    # 变体不应产生额外 prefix
    prefixes = {pfx for _d, pfx in hits}
    assert prefixes == {"aarch64-buildroot-linux-gnu-"}


def test_detect_multiple_toolchains(tmp_path):
    b1 = tmp_path / "tc1" / "bin"
    b2 = tmp_path / "tc2" / "bin"
    _touch(b1 / "arm-none-eabi-gcc")
    _touch(b2 / "aarch64-linux-gnu-gcc")
    hits = _detect_cross_toolchains(roots=(tmp_path,))
    assert (str(b1), "arm-none-eabi-") in hits
    assert (str(b2), "aarch64-linux-gnu-") in hits


def test_detect_empty_when_none(tmp_path):
    (tmp_path / "empty" / "bin").mkdir(parents=True)
    assert _detect_cross_toolchains(roots=(tmp_path,)) == []


def test_detect_respects_max_depth(tmp_path):
    shallow = tmp_path / "a" / "bin"
    _touch(shallow / "arm-none-eabi-gcc")
    deep = tmp_path / "a" / "b" / "c" / "d" / "e" / "f" / "bin"
    _touch(deep / "mips-linux-gnu-gcc")

    hits = _detect_cross_toolchains(max_depth=3, roots=(tmp_path,))
    prefixes = {pfx for _d, pfx in hits}
    assert "arm-none-eabi-" in prefixes
    assert "mips-linux-gnu-" not in prefixes


def test_detect_dedupes_same_bin_prefix(tmp_path):
    # 同一 bin 目录只该出现一次同 prefix
    b = tmp_path / "tc" / "bin"
    _touch(b / "arm-none-eabi-gcc")
    hits = _detect_cross_toolchains(roots=(tmp_path,))
    assert hits.count((str(b), "arm-none-eabi-")) == 1
