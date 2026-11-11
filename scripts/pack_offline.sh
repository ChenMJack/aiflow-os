#!/usr/bin/env bash
# 打包离线辅助包（RAG 依赖 + 模型），专供无网环境使用。
# 用法: ./scripts/pack_offline.sh [--for-windows]
set -euo pipefail

TARGET_OS="linux"
if [[ "${1:-}" == "--for-windows" ]]; then
    TARGET_OS="windows"
fi

OUT_DIR="aiflow_offline_${TARGET_OS}"
mkdir -p "${OUT_DIR}/wheels"
mkdir -p "${OUT_DIR}/models"

echo "[1/3] 打包 wheels (${TARGET_OS})..."
if [[ "${TARGET_OS}" == "windows" ]]; then
    python -m pip download -d "${OUT_DIR}/wheels" --only-binary=:all: --platform win_amd64 --python-version 312 --implementation cp -e ".[rag]" || {
        echo "下载部分包失败，请确保在有网环境。"; exit 1;
    }
else
    python -m pip download -d "${OUT_DIR}/wheels" --only-binary=:all: -e ".[rag]"
fi

echo "[2/3] 打包模型 bge-m3..."
if [[ -d "data/models/bge-m3" ]]; then
    cp -rL data/models/bge-m3 "${OUT_DIR}/models/"
else
    echo "⚠️ 未找到本地 data/models/bge-m3，将跳过模型打包。"
fi

echo "[3/3] 压缩..."
tar -czf "aiflow_offline_${TARGET_OS}.tar.gz" "${OUT_DIR}"
echo "✅ 打包完成: aiflow_offline_${TARGET_OS}.tar.gz"
