#!/usr/bin/env bash
# DEPRECATED (C3): use scripts/bundle_wheels.sh --with-rag.
# 兼容入口：旧 --for-windows 映射到 --os windows；输出 dist/ 归档（含 RAG wheels/模型）。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_OS="linux"
if [[ "${1:-}" == "--for-windows" ]]; then
  TARGET_OS="windows"
  shift
fi
if [[ $# -gt 0 ]]; then
  echo "error: unknown arg: $1 (use scripts/bundle_wheels.sh --with-rag)" >&2
  exit 2
fi

echo "[pack_offline] DEPRECATED: delegating to scripts/bundle_wheels.sh --with-rag" >&2
exec "$SCRIPT_DIR/bundle_wheels.sh" --os "$TARGET_OS" --with-rag --out dist