"""文本文件读取：UTF-8 优先，失败回退 GBK / Latin-1。
位置：aiflow/core/textio.py —— 解决跨平台源码编码差异（Keil 工程常见 GBK 中文注释）。
依赖：pathlib。被依赖：cognition/retrieve.py、cognition/analyze.py 等读源码/日志处。
"""
from __future__ import annotations

from pathlib import Path

_ENCODINGS = ("utf-8", "gbk", "latin-1")


def normalize_newlines(text: str) -> str:
    """把 CRLF/CR 统一成 LF。

    frontmatter 解析按 ``\\n`` 定位分隔线；Windows 上 ``write_text`` 默认
    把 ``\\n`` 写成 ``\\r\\n``，若解析前不归一化，aiflow 自己写的
    task.md/handoff 在 Windows 上会读不出 frontmatter。解析入口统一调用。
    """
    if "\r" not in text:
        return text
    return text.replace("\r\n", "\n").replace("\r", "\n")


def write_text_lf(path: Path | str, text: str, *, encoding: str = "utf-8") -> None:
    """写文本时强制 LF，避免同一份 handoff 在两平台产生不同换行。"""
    Path(path).write_text(text, encoding=encoding, newline="\n")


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
