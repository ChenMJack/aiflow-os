#!/usr/bin/env bash
# aiflow 测试入口：fast = 日常；full = 合并/发布前。
# 用法: scripts/test.sh [fast|full] [pytest args...]
set -euo pipefail
cd "$(dirname "$0")/.."

MODE="${1:-fast}"
if [[ $# -gt 0 ]]; then shift; fi

PY="${AIFLOW_PYTHON:-}"
if [[ -z "$PY" ]]; then
  if [[ -x .venv/bin/python ]]; then
    PY=".venv/bin/python"
  else
    PY="python3"
  fi
fi

case "$MODE" in
  fast) exec "$PY" -m pytest -q -m "not slow" "$@" ;;
  full) exec "$PY" -m pytest -q "$@" ;;
  *)
    echo "usage: $0 [fast|full] [pytest args...]" >&2
    exit 2
    ;;
esac