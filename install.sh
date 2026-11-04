#!/usr/bin/env bash
# aiflow 安装脚本（阶段 0：core + dev）
# 幂等：可反复执行；.venv 已存在则复用。
# 阶段 0 不做 --offline（阶段 6 实现，wheels/ 目录已占位）。
set -euo pipefail

PY="${AIFLOW_PYTHON:-python3}"
EXTRAS="core,dev"
WITH_RETRIEVAL=0
WITH_GRAPH=0
OFFLINE=0

usage() {
  cat <<'USAGE'
Usage: ./install.sh [options]

Options:
  --with-retrieval   also install retrieval extras (lancedb etc.)
  --with-graph       also install graph extras (langgraph)
  --offline          reserved for stage 6; not implemented in stage 0
  -h, --help         show this help

Environment:
  AIFLOW_PYTHON      python interpreter to use (default: python3)
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-retrieval) WITH_RETRIEVAL=1; shift ;;
    --with-graph)     WITH_GRAPH=1; shift ;;
    --offline)        OFFLINE=1; shift ;;
    -h|--help)        usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ ! -f pyproject.toml ]]; then
  echo "error: run ./install.sh from the aiflow repo root (pyproject.toml not found)" >&2
  exit 1
fi

if ! command -v "$PY" >/dev/null 2>&1; then
  echo "error: $PY not found in PATH" >&2
  exit 1
fi

if [[ "$OFFLINE" -eq 1 ]]; then
  echo "error: --offline is reserved for stage 6 (not implemented in stage 0)" >&2
  exit 1
fi

# 1) 创建或复用 venv
if [[ ! -d .venv ]]; then
  echo "[install] creating .venv with $PY"
  "$PY" -m venv .venv
else
  echo "[install] reusing existing .venv"
fi

# shellcheck disable=SC1091
source .venv/bin/activate

# 2) 升级基础构建工具
echo "[install] upgrading pip / setuptools / wheel"
python -m pip install --upgrade pip setuptools wheel -q

# 3) 组装 extras
if [[ "$WITH_RETRIEVAL" -eq 1 ]]; then EXTRAS="$EXTRAS,retrieval"; fi
if [[ "$WITH_GRAPH" -eq 1 ]];     then EXTRAS="$EXTRAS,graph"; fi

# 4) 安装（editable）
echo "[install] pip install -e \".[$EXTRAS]\""
python -m pip install -e ".[$EXTRAS]"

# 5) 自检
echo "[install] self-check: aiflow --version"
aiflow --version

echo "[install] self-check: aiflow serve --check"
aiflow serve --check

echo "[install] done."
