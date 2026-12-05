"""collect 工具（W5-1）：最小现场证据包。

位置：aiflow/tools/collect.py
依赖：aiflow.core.profile、aiflow.core.paths、aiflow.core.registry、aiflow.tools.telemetry。
被依赖：cli.py、mcp_server.py。

只写工具侧 data/workspaces/<name>_<hash>/collect/<timestamp>/；
不写项目目录，不复制源码，不打印密钥。
"""
from __future__ import annotations

import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aiflow.core import registry
from aiflow.core.profile import load_profile
from aiflow.core.result import make_failure, make_success
from aiflow.tools.adapters import load_adapters
from aiflow.tools.telemetry import dmesg, service_logs

_DEFAULT_INCLUDE = ("service_logs", "dmesg", "versions", "profile")
_MAX_TEXT_BYTES = 2_000_000


def _normalize_include(include: Any) -> list[str]:
    if not include:
        return list(_DEFAULT_INCLUDE)
    if isinstance(include, str):
        items = include.split(",")
    else:
        items = list(include)
    return [str(x).strip() for x in items if str(x).strip()]


def _service_of(prof: Any) -> str:
    service = str(getattr(prof.deploy, "service", "") or "").strip()
    if service:
        return service
    for item in getattr(prof, "telemetry", []) or []:
        if isinstance(item, dict) and item.get("type") == "service_logs":
            service = str(item.get("service") or "").strip()
            if service:
                return service
    return ""


def _error_message(result: Any) -> str:
    errors = (result.to_dict() or {}).get("errors") or []
    if not errors:
        return "failed"
    first = errors[0]
    if isinstance(first, dict):
        return str(first.get("message") or "failed")
    return str(first)


def _profile_summary(prof: Any) -> dict[str, Any]:
    probe = prof.probe if isinstance(prof.probe, dict) else {}
    return {
        "name": prof.name,
        "type": prof.type,
        "root": str(prof.root),
        "board": prof.board,
        "chip": prof.chip,
        "build": {
            "host": prof.build_host.adapter if prof.build_host else "",
            "target": prof.build_target.adapter if prof.build_target else "",
            "adapter": prof.build.adapter,
        },
        "deploy": {
            "adapter": prof.deploy.adapter,
            "host": prof.deploy.host,
            "service": prof.deploy.service,
        },
        "debug": prof.debug_target,
        "probe": {"adapter": probe.get("adapter", "")},
        "telemetry": prof.telemetry,
    }


def _versions() -> dict[str, Any]:
    try:
        load_adapters()
        adapters = registry.capabilities()
    except Exception as e:
        adapters = {"error": str(e)}
    return {"python": platform.python_version(), "adapters": adapters}


def _write_text(bundle: Path, name: str, text: str) -> tuple[int, str]:
    path = bundle / name
    path.write_text(text, encoding="utf-8")
    return path.stat().st_size, str(path)


def collect(
    profile_path: str,
    include: Any = None,
    lines: int = 200,
) -> Any:
    """采集证据到工具侧 bundle，返回 evidence_id / bundle / files。"""
    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            "collect",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    include_list = _normalize_include(include)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    evidence_id = f"collect_{stamp}"
    bundle = prof.workspace_dir / "collect" / stamp
    bundle.mkdir(parents=True, exist_ok=True)

    entries: list[dict[str, Any]] = []
    files: list[str] = []

    for source in include_list:
        if source == "service_logs":
            service = _service_of(prof)
            if not service:
                entries.append({
                    "source": source, "ok": False,
                    "error": "service not configured",
                    "path": None, "bytes": 0,
                })
                continue
            # 本地证据 artifact 保留原文（redact.py 的边界是“发给模型前”）；
            # collect 返回给模型的是 summary，不含日志正文。
            result = service_logs(profile_path, service, lines=lines, redact_logs=False)
            if not result.ok:
                entries.append({
                    "source": source, "ok": False,
                    "error": _error_message(result),
                    "path": None, "bytes": 0,
                })
                continue
            text = (result.raw_tail or "")[:_MAX_TEXT_BYTES]
            size, path = _write_text(bundle, "journal.log", text)
            files.append(Path(path).name)
            entries.append({
                "source": source, "ok": True, "error": None,
                "path": path, "bytes": size, "service": service,
            })
            continue

        if source == "dmesg":
            host = str(getattr(prof.deploy, "host", "") or "").strip()
            if not host:
                entries.append({
                    "source": source, "ok": False,
                    "error": "deploy.host not configured",
                    "path": None, "bytes": 0,
                })
                continue
            result = dmesg(profile_path, lines=lines, redact_logs=False)
            if not result.ok:
                entries.append({
                    "source": source, "ok": False,
                    "error": _error_message(result),
                    "path": None, "bytes": 0,
                })
                continue
            text = (result.raw_tail or "")[:_MAX_TEXT_BYTES]
            size, path = _write_text(bundle, "dmesg.log", text)
            files.append(Path(path).name)
            entries.append({
                "source": source, "ok": True, "error": None,
                "path": path, "bytes": size,
            })
            continue

        if source == "versions":
            text = json.dumps(_versions(), ensure_ascii=False, indent=2)
            size, path = _write_text(bundle, "versions.json", text)
            files.append(Path(path).name)
            entries.append({
                "source": source, "ok": True, "error": None,
                "path": path, "bytes": size,
            })
            continue

        if source == "profile":
            text = json.dumps(_profile_summary(prof), ensure_ascii=False, indent=2)
            size, path = _write_text(bundle, "profile_summary.json", text)
            files.append(Path(path).name)
            entries.append({
                "source": source, "ok": True, "error": None,
                "path": path, "bytes": size,
            })
            continue

        entries.append({
            "source": source, "ok": False,
            "error": "unknown include source",
            "path": None, "bytes": 0,
        })

    summary = {
        "evidence_id": evidence_id,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": str(profile_path),
        "project": {"name": prof.name, "type": prof.type, "root": str(prof.root)},
        "include": include_list,
        "entries": entries,
    }
    summary_path = bundle / "summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    files.append("summary.json")

    bytes_total = sum(p.stat().st_size for p in bundle.iterdir() if p.is_file())
    summary["bytes_total"] = bytes_total
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return make_success(
        "collect",
        data={
            "evidence_id": evidence_id,
            "bundle": str(bundle),
            "files": sorted(files),
            "entries": entries,
            "bytes_total": bytes_total,
        },
        raw_tail=json.dumps(summary, ensure_ascii=False, indent=2),
        duration_ms=int((time.monotonic() - t0) * 1000),
    )