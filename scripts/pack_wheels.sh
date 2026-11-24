#!/usr/bin/env bash
# DEPRECATED (C3): use scripts/bundle_wheels.sh.
# 兼容入口：把旧的 --with-retrieval/--with-graph 映射到新 bundle 脚本。
# 注意：新脚本输出 dist/ 归档；离线安装前解压到 wheels/（或用 install.sh --wheels）。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXTRAS="core,dev"
OUT="${AIFLOW_DIST_DIR:-dist}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-retrieval) EXTRAS="$EXTRAS,retrieval"; shift ;;
    --with-graph)     EXTRAS="$EXTRAS,graph"; shift ;;
    -h|--help)
      echo "DEPRECATED: use scripts/bundle_wheels.sh [--extras core,dev,...] [--with-rag]"
      exit 0 ;;
    *) echo "error: unknown arg: $1 (use scripts/bundle_wheels.sh)" >&2; exit 2 ;;
  esac
done

echo "[pack_wheels] DEPRECATED: delegating to scripts/bundle_wheels.sh" >&2
"$SCRIPT_DIR/bundle_wheels.sh" --extras "$EXTRAS" --out "$OUT"
echo "[pack_wheels] archive is under $OUT; extract into wheels/ before install.sh --offline" >&2