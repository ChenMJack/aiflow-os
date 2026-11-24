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
WHEELS_DIR="wheels"
SKIP_BUNDLE_CHECK=0
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'USAGE'
Usage: ./install.sh [options]

Options:
  --with-retrieval   also install retrieval extras (lancedb etc.)
  --with-graph       also install graph extras (langgraph)
  --with-rag         also install RAG extras (lancedb, sentence-transformers, pymupdf, etc.)
  --offline          install from wheels/ only (run scripts/bundle_wheels.sh first)
  --wheels DIR       wheels directory for --offline (default: wheels)
  --skip-bundle-check  ignore wheels/BUNDLE.json platform/python mismatch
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
    --wheels)         WHEELS_DIR="$2"; shift 2 ;;
    --skip-bundle-check) SKIP_BUNDLE_CHECK=1; shift ;;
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
  if [[ ! -d "$WHEELS_DIR" ]] || [[ -z "$(ls -A "$WHEELS_DIR"/*.whl 2>/dev/null)" ]]; then
    echo "error: --offline requires $WHEELS_DIR/*.whl. Run scripts/bundle_wheels.sh first." >&2
    exit 1
  fi
  echo "[install] offline mode: using $WHEELS_DIR only (no network)"
  if [[ -f "$WHEELS_DIR/BUNDLE.json" && "$SKIP_BUNDLE_CHECK" -eq 0 ]]; then
    echo "[install] checking bundle compatibility..."
    if ! "$PY" "$SCRIPT_DIR/scripts/bundle_meta.py" check --bundle-dir "$WHEELS_DIR"; then
      echo "error: bundle platform mismatch; use a matching bundle or --skip-bundle-check" >&2
      exit 1
    fi
  elif [[ ! -f "$WHEELS_DIR/BUNDLE.json" ]]; then
    echo "[install] warning: no $WHEELS_DIR/BUNDLE.json; skipping compatibility check (legacy wheels)"
  fi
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

# pip 缓存只放在工具目录内，不写 ~/.cache；离线安装不需要缓存
export PIP_CACHE_DIR="$PWD/.venv/.pip-cache"

FIND_LINKS=(--no-index --find-links "$WHEELS_DIR")
if [[ "$WITH_RAG" -eq 1 && -d "$WHEELS_DIR/rag/wheels" ]]; then
  FIND_LINKS+=(--find-links "$WHEELS_DIR/rag/wheels")
fi
if [[ "$OFFLINE" -eq 1 && "$WITH_RAG" -eq 1 ]]; then
  export HF_HUB_OFFLINE=1
fi

# 2) 升级基础构建工具
if [[ "$OFFLINE" -eq 1 ]]; then
  echo "[install] upgrading pip / setuptools / wheel (offline from $WHEELS_DIR)"
  python -m pip install "${FIND_LINKS[@]}" --upgrade pip setuptools wheel -q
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
if [[ "$OFFLINE" -eq 0 ]]; then
  if [[ -z "${PIP_INDEX_URL:-}" ]]; then
    echo "[install] PIP_INDEX_URL 未设置，本次安装使用华为云镜像加速；如需默认/私有源，请先 export PIP_INDEX_URL=<url>"
  else
    echo "[install] 使用 PIP_INDEX_URL=$PIP_INDEX"
  fi
fi

if [[ "$OFFLINE" -eq 1 ]]; then
  echo "[install] pip install ${FIND_LINKS[*]} -e \".[$EXTRAS]\""
  python -m pip install "${FIND_LINKS[@]}" -e ".[$EXTRAS]"
else
  echo "[install] pip install -i \"$PIP_INDEX\" -e \".[$EXTRAS]\""
  python -m pip install -i "$PIP_INDEX" -e ".[$EXTRAS]"
fi

# 4.5) 离线 RAG：把配件包里的 bge-m3 放到工具侧 data/models/
if [[ "$OFFLINE" -eq 1 && "$WITH_RAG" -eq 1 ]]; then
  MODEL_SRC="$WHEELS_DIR/rag/models/bge-m3"
  MODEL_DST="$PWD/data/models/bge-m3"
  if [[ -d "$MODEL_SRC" && ! -e "$MODEL_DST" ]]; then
    echo "[install] copying offline model to $MODEL_DST (this may take a while)"
    mkdir -p "$(dirname "$MODEL_DST")"
    cp -RL "$MODEL_SRC" "$MODEL_DST"
  elif [[ -d "$MODEL_SRC" ]]; then
    echo "[install] model already present at $MODEL_DST (kept)"
  else
    echo "[install] warning: no $MODEL_SRC; aiflow may try online model download" >&2
  fi
fi

# 5) 自检
echo "[install] self-check: aiflow --version"
aiflow --version

echo "[install] self-check: aiflow serve --check"
aiflow serve --check

echo "[install] done."
