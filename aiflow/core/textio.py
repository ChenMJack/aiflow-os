"""文本文件读取：UTF-8 优先，失败回退 GBK / Latin-1。
位置：aiflow/core/textio.py —— 解决跨平台源码编码差异（Keil 工程常见 GBK 中文注释）。
依赖：pathlib。被依赖：cognition/retrieve.py、cognition/analyze.py 等读源码/日志处。
"""
from __future__ import annotations

from pathlib import Path

_ENCODINGS = ("utf-8", "gbk", "latin-1")


def read_text_fallback(path: Path | str) -> str:
    """按 UTF-8 → GBK → Latin-1 顺序严格解码，返回第一个成功的文本。

    与 open(..., errors="replace") 的关键区别：严格解码不吞掉坏字节，
    UTF-8 失败才会走 GBK，避免"UTF-8 部分成功但中文全是替换符"的假成功。
    Latin-1 是单字节映射，永不失败，作为最终兜底（结果可能是乱码，但不抛异常）。
    """
    data = Path(path).read_bytes()
    for enc in _ENCODINGS:
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")
