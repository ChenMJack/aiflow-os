#!/usr/bin/env bash
# 可选 RAG 外挂包（P4-10）：CPU-only，独立于 core runtime，默认不产。
# 用法: scripts/bundle_rag_addon.sh [--out dist] [--python-version 3.11]
#        [--from-dir DIR] [--model-from DIR] [--no-model]
#        [--torch-version X.Y.Z] [--dry-run]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${AIFLOW_PYTHON:-python3}"
command -v "$PY" >/dev/null 2>&1 || { echo "error: $PY not found" >&2; exit 1; }
exec "$PY" "$SCRIPT_DIR/bundle_rag_addon.py" --repo-root "$(cd "$SCRIPT_DIR/.." && pwd)" "$@"