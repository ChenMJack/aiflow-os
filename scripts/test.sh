#!/usr/bin/env bash
# aiflow 测试入口：fast = 日常；full = 合并/发布前。
# 默认使用仓库根 ./runtime（绿色纯净版开发运行时，含 pytest）。
# 用法: scripts/test.sh [fast|full] [pytest args...]
set -euo pipefail
cd "$(dirname "$0")/.."

MODE="${1:-fast}"
if [[ $# -gt 0 ]]; then shift; fi

PY="${AIFLOW_PYTHON:-}"
if [[ -z "$PY" ]]; then
  DEV_RUNTIME="$PWD/runtime"
  if [[ ! -x "$DEV_RUNTIME/python/bin/python3" ]]; then
    echo "error: 未找到绿色纯净版开发运行时: $DEV_RUNTIME/python/bin/python3" >&2
    echo "先构建（或解压发布包到 ./runtime），例如：" >&2
    echo "  scripts/bundle_runtime.py --dev --from-runtime <已解压 runtime> --unpack-to runtime" >&2
    exit 2
  fi
  export AIFLOW_DEV_REPO="$PWD"
  export PYTHONPATH="$DEV_RUNTIME/pylib"
  # 让测试里的 console script（shutil.which("aiflow")）也走 runtime。
  export PATH="$DEV_RUNTIME:$PATH"
  PY="$DEV_RUNTIME/python/bin/python3"
fi

case "$MODE" in
  fast) exec "$PY" -m pytest -q -m "not slow" "$@" ;;
  full) exec "$PY" -m pytest -q "$@" ;;
  *)
    echo "usage: $0 [fast|full] [pytest args...]" >&2
    exit 2
    ;;
esac