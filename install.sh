#!/usr/bin/env bash
# aiflow 安装脚本（阶段 0：core + dev）
# 幂等：可反复执行；.venv 已存在则复用。
# --offline: 走 --no-index --find-links wheels/（先 scripts/pack_wheels.sh 预下载）。
set -euo pipefail

PY="${AIFLOW_PYTHON:-python3}"
# 默认只装 core + dev；rag 依赖极重（sentence-transformers/PyTorch），需显式 --with-rag。
EXTRAS="core,dev"
WITH_RETRIEVAL=0
WITH_GRAPH=0
WITH_RAG=0
OFFLINE=0

usage() {
  cat <<'USAGE'
Usage: ./install.sh [options]

Options:
  --with-retrieval   also install retrieval extras (lancedb etc.)
  --with-graph       also install graph extras (langgraph)
  --with-rag         also install RAG extras (lancedb, sentence-transformers, pymupdf, etc.)
  --offline          install from wheels/ only (run scripts/pack_wheels.sh first)
  -h, --help         show this help

Environment:
  AIFLOW_PYTHON      python interpreter to use (default: python3)
  PIP_INDEX_URL      pip index for this install (default: huaweicloud mirror)
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-retrieval) WITH_RETRIEVAL=1; shift ;;
    --with-graph)     WITH_GRAPH=1; shift ;;
    --with-rag)       WITH_RAG=1; shift ;;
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
  if [[ ! -d wheels ]] || [[ -z "$(ls -A wheels/*.whl 2>/dev/null)" ]]; then
    echo "error: --offline requires wheels/*.whl. Run scripts/pack_wheels.sh first." >&2
    exit 1
  fi
  echo "[install] offline mode: using wheels/ only (no network)"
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
if [[ "$OFFLINE" -eq 1 ]]; then
  echo "[install] upgrading pip / setuptools / wheel (offline from wheels/)"
  python -m pip install --no-index --find-links wheels/ --upgrade pip setuptools wheel -q
else
  echo "[install] upgrading pip / setuptools / wheel"
  python -m pip install --upgrade pip setuptools wheel -q
fi

# 3) 组装 extras
if [[ "$WITH_RETRIEVAL" -eq 1 ]]; then EXTRAS="$EXTRAS,retrieval"; fi
if [[ "$WITH_GRAPH" -eq 1 ]];     then EXTRAS="$EXTRAS,graph"; fi
if [[ "$WITH_RAG" -eq 1 ]];       then EXTRAS="$EXTRAS,rag"; fi

# 4) 安装（editable）
export HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"

# 只把镜像/用户源传给本次 pip install，不 export、不改用户环境。
PIP_INDEX="${PIP_INDEX_URL:-https://repo.huaweicloud.com/repository/pypi/simple}"
if [[ -z "${PIP_INDEX_URL:-}" ]]; then
  echo "[install] PIP_INDEX_URL 未设置，本次安装使用华为云镜像加速；如需默认/私有源，请先 export PIP_INDEX_URL=<url>"
else
  echo "[install] 使用 PIP_INDEX_URL=$PIP_INDEX"
fi

if [[ "$OFFLINE" -eq 1 ]]; then
  echo "[install] pip install --no-index --find-links wheels/ -e \".[$EXTRAS]\""
  python -m pip install --no-index --find-links wheels/ -e ".[$EXTRAS]"
else
  echo "[install] pip install -i \"$PIP_INDEX\" -e \".[$EXTRAS]\""
  python -m pip install -i "$PIP_INDEX" -e ".[$EXTRAS]"
fi

# 5) 自检
echo "[install] self-check: aiflow --version"
aiflow --version

echo "[install] self-check: aiflow serve --check"
aiflow serve --check

echo "[install] done."
