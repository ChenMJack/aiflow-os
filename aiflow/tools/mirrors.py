"""安装器在线下载的镜像测速与备用源选择。

原则（docs/HISTORY/PORTABLE_DISTRIBUTION_2026-12-09.md §8/§12）：
- 只做小范围探测（默认 Range 1KB，短超时），绝不偷偷下载大包；
- 探测结果返回给调用方展示；失败再按延迟顺序切换；
- 只处理 http/https；不读项目目录、不写全局配置。
"""
from __future__ import annotations

import time
import urllib.parse
import urllib.request
from typing import Any, Iterable

DEFAULT_TIMEOUT = 3.0
PROBE_BYTES = 1024


def normalize_urls(values: Any) -> list[str]:
    """展平并去重 URL 列表；支持逗号/空白分隔的字符串或列表。"""
    items: list[str] = []
    if isinstance(values, str):
        items = values.replace(",", " ").split()
    elif isinstance(values, (list, tuple)):
        for value in values:
            if isinstance(value, str):
                items.extend(value.replace(",", " ").split())
    out: list[str] = []
    for item in items:
        url = item.strip()
        if url and url not in out:
            out.append(url)
    return out


def probe_url(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = PROBE_BYTES,
) -> dict:
    """小范围探测单个 URL：Range GET 前 max_bytes 字节，返回延迟与错误。"""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        return {
            "url": url,
            "ok": False,
            "latency_ms": None,
            "error": f"unsupported scheme: {parts.scheme or '(none)'}",
        }
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "aiflow-installer",
            "Range": f"bytes=0-{max(0, max_bytes - 1)}",
        },
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read(max_bytes)
            status = getattr(response, "status", None) or response.getcode()
    except Exception as exc:  # noqa: BLE001
        return {"url": url, "ok": False, "latency_ms": None, "error": str(exc)}
    latency_ms = int((time.monotonic() - started) * 1000)
    if status not in (200, 206):
        return {"url": url, "ok": False, "latency_ms": latency_ms, "error": f"HTTP {status}"}
    return {"url": url, "ok": True, "latency_ms": latency_ms, "error": ""}


def rank_urls(
    urls: Iterable[str],
    *,
    timeout: float = DEFAULT_TIMEOUT,
) -> tuple[list[str], list[dict]]:
    """探测全部候选，返回 (按延迟排序的可达 URL, 每个候选的探测结果)。"""
    candidates = normalize_urls(list(urls))
    probes = [probe_url(url, timeout=timeout) for url in candidates]
    ranked = sorted((p for p in probes if p["ok"]), key=lambda p: p["latency_ms"])
    return [p["url"] for p in ranked], probes