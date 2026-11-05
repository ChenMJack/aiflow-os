#!/usr/bin/env bash
# 阶段 6 offline: 在有网环境把全部依赖（含 build tools）下载到 wheels/。
# 用法：scripts/pack_wheels.sh [--with-retrieval] [--with-graph]
# 前置：./install.sh 已跑过（.venv 存在）
set -euo pipefail

if [[ ! -f pyproject.toml ]]; then
  echo "error: run from aiflow repo root (pyproject.toml not found)" >&2
  exit 1
fi
if [[ ! -d .venv ]]; then
  echo "error: .venv not found; run ./install.sh first" >&2
  exit 1
fi

EXTRAS="core,dev"
WITH_RETRIEVAL=0
WITH_GRAPH=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-retrieval) WITH_RETRIEVAL=1; shift ;;
    --with-graph)     WITH_GRAPH=1; shift ;;
    -h|--help)        sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "error: unknown arg: $1" >&2; exit 2 ;;
  esac
done
if [[ "$WITH_RETRIEVAL" -eq 1 ]]; then EXTRAS="$EXTRAS,retrieval"; fi
if [[ "$WITH_GRAPH" -eq 1 ]];     then EXTRAS="$EXTRAS,graph"; fi

# shellcheck disable=SC1091
source .venv/bin/activate
mkdir -p wheels

echo "[pack] ensuring project + extras installed (online) ..."
python -m pip install -e ".[$EXTRAS]" -q

echo "[pack] freezing current deps (excluding editable aiflow itself) ..."
python -m pip freeze --exclude-editable > /tmp/aiflow_offline_reqs.txt

echo "[pack] downloading build tools (pip + setuptools + wheel) ..."
python -m pip download --dest wheels pip setuptools wheel

echo "[pack] downloading project dependencies ..."
python -m pip download --dest wheels -r /tmp/aiflow_offline_reqs.txt

N=$(ls -1 wheels/*.whl 2>/dev/null | wc -l)
S=$(ls -1 wheels/*.tar.gz 2>/dev/null | wc -l)
echo "[pack] done. wheels/: $N wheel(s), $S sdist(s)."
echo "[pack] verify: ./install.sh --offline"
