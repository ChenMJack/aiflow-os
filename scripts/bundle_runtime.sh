#!/usr/bin/env bash
# aiflow 绿色运行时包（P4-4）：下载 python-build-standalone + app + core 依赖。
# 用法: scripts/bundle_runtime.sh [--out dist] [--python-version 3.11]
#        [--dry-run] [--from-runtime DIR] [--keep-work]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${AIFLOW_PYTHON:-python3}"
command -v "$PY" >/dev/null 2>&1 || { echo "error: $PY not found" >&2; exit 1; }
exec "$PY" "$SCRIPT_DIR/bundle_runtime.py" --repo-root "$(cd "$SCRIPT_DIR/.." && pwd)" "$@"