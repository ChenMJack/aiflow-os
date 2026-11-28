"""Local audit log for sensitive operations（Phase 4 P4-9）。

位置：aiflow/core/audit.py
依赖：标准库。
被依赖：export/import/company purge、cli.py、tests。

只追加 JSONL；默认 `DATA_DIR/audit.jsonl`，可用 `AIFLOW_AUDIT_LOG` 覆盖。
不记录 passphrase/密钥/文件内容；值截断，敏感键丢弃。日志失败不影响主操作。
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

_MAX_VALUE = 500
_SENSITIVE = ("pass", "secret", "key", "token")


def audit_path() -> Path:
    env = os.environ.get("AIFLOW_AUDIT_LOG")
    if env:
        return Path(env).expanduser()
    # Resolve at call time so tests/venv isolation (AIFLOW_DATA_DIR) is honored.
    from aiflow.core.paths import DATA_DIR

    return DATA_DIR / "audit.jsonl"


def _sanitize(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        if isinstance(value, str) and len(value) > _MAX_VALUE:
            return value[:_MAX_VALUE] + "…"
        return value
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value[:20]]
    if isinstance(value, dict):
        return {str(k): _sanitize(v) for k, v in value.items()}
    return str(value)[:_MAX_VALUE]


def audit(event: str, **fields) -> None:
    """Best-effort append; never raises."""
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": event,
    }
    for key, value in fields.items():
        if any(marker in key.lower() for marker in _SENSITIVE):
            continue
        record[str(key)] = _sanitize(value)
    path = audit_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def read_audit(limit: int = 50) -> list[dict]:
    path = audit_path()
    if not path.is_file():
        return []
    rows: list[dict] = []
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if isinstance(data, dict):
                rows.append(data)
    except OSError:
        return []
    try:
        keep = max(0, int(limit))
    except (TypeError, ValueError):
        keep = 50
    return rows[-keep:]