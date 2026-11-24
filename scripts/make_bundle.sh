#!/usr/bin/env bash
# 一键产包（Linux/macOS）：core + 当前平台 wheels + 可选 RAG CPU 包。
# 用法: scripts/make_bundle.sh [--out DIR] [--no-rag] [--rag-cuda]
#                              [--torch-version VER] [--no-verify]
# 默认：有 data/models/bge-m3 时同时产 RAG CPU 包；没有则跳过并提示。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
OUT="dist"
WITH_RAG=1
RAG_MODE="cpu"
TORCH_VERSION=""
VERIFY=1
PY="${AIFLOW_PYTHON:-}"

usage() {
  cat <<'USAGE'
Usage: scripts/make_bundle.sh [options]

Options:
  --out DIR            output dir (default: dist)
  --no-rag             skip RAG pack
  --rag-cuda           RAG pack with CUDA torch (default: CPU-only)
  --torch-version VER  torch base version for CPU pack (default: installed torch)
  --no-verify          skip core wheels temp-venv verification
  -h, --help           show this help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --out) OUT="$2"; shift 2 ;;
    --no-rag) WITH_RAG=0; shift ;;
    --rag-cuda) RAG_MODE="cuda"; shift ;;
    --torch-version) TORCH_VERSION="$2"; shift 2 ;;
    --no-verify) VERIFY=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -f "$REPO_ROOT/pyproject.toml" ]] || { echo "error: run from the aiflow repo" >&2; exit 1; }
if [[ -z "$PY" ]]; then
  if [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then PY="$REPO_ROOT/.venv/bin/python"; else PY="python3"; fi
fi
command -v "$PY" >/dev/null 2>&1 || { echo "error: python not found" >&2; exit 1; }

VERSION="$(sed -n 's/^version *= *"\([^"]*\)".*/\1/p' "$REPO_ROOT/pyproject.toml" | head -1)"
PYVER="$("$PY" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
case "$(uname -s)" in
  Linux*) OS="linux" ;;
  Darwin*) OS="macos" ;;
  MINGW*|MSYS*|CYGWIN*) OS="windows" ;;
  *) OS="linux" ;;
esac
case "$(uname -m)" in
  amd64|x86_64) ARCH="x86_64" ;;
  aarch64|arm64) ARCH="aarch64" ;;
  *) ARCH="$(uname -m)" ;;
esac
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

echo "=== aiflow make_bundle: version=$VERSION os=$OS python=$PYVER out=$OUT ==="

CORE_ARGS=(--out "$OUT")
WHEEL_ARGS=(--os "$OS" --python-version "$PYVER" --extras core,dev --out "$OUT")

"$SCRIPT_DIR/bundle_core.sh" "${CORE_ARGS[@]}"

if [[ "$VERIFY" -eq 1 ]]; then
  "$SCRIPT_DIR/bundle_wheels.sh" "${WHEEL_ARGS[@]}"
else
  "$SCRIPT_DIR/bundle_wheels.sh" "${WHEEL_ARGS[@]}" --no-verify
fi

RAG_BUILT=0
if [[ "$WITH_RAG" -eq 1 ]]; then
  if [[ -d "$REPO_ROOT/data/models/bge-m3" ]]; then
    RAG_ARGS=(--os "$OS" --python-version "$PYVER" --extras core,dev --with-rag --out "$OUT" --no-verify)
    if [[ "$RAG_MODE" == "cpu" ]]; then
      if [[ -z "$TORCH_VERSION" ]]; then
        TORCH_VERSION="$("$PY" -c 'import torch; print(torch.__version__.split("+")[0])' 2>/dev/null || true)"
      fi
      [[ -n "$TORCH_VERSION" ]] || {
        echo "error: CPU RAG pack needs torch; install it or pass --torch-version" >&2
        exit 2
      }
      RAG_ARGS+=(--cpu-torch --torch-version "$TORCH_VERSION")
    fi
    echo "[make_bundle] building RAG pack ($RAG_MODE, torch ${TORCH_VERSION:-cuda}, model bge-m3)"
    "$SCRIPT_DIR/bundle_wheels.sh" "${RAG_ARGS[@]}"
    RAG_BUILT=1
  else
    echo "[make_bundle] warning: data/models/bge-m3 not found; skipping RAG pack" >&2
  fi
fi

list_archives() {
  (cd "$OUT" && for f in *.tar.gz *.zip; do [[ -e "$f" ]] && echo "$f"; done | sort)
}

(
  cd "$OUT"
  for f in *.tar.gz *.zip; do
    [[ -e "$f" ]] || continue
    sha256sum "$f"
  done | sort -k2 > SHA256SUMS
)

cat > "$OUT/DEPLOY.txt" <<EOF
aiflow ${VERSION} offline bundles
platform: ${OS} ${ARCH}, python ${PYVER}
built_at: $(date -u +%Y-%m-%dT%H:%M:%SZ)

Files:
$(list_archives | sed 's/^/  /')

Linux install:
  mkdir -p /opt/aiflow && tar -xzf aiflow-${VERSION}-core.tar.gz -C /opt/aiflow
  tar -xzf aiflow-${VERSION}-wheels-${OS}-${ARCH}-*.tar.gz -C /opt/aiflow/aiflow-${VERSION}
$( [[ "$RAG_BUILT" -eq 1 ]] && echo "  tar -xzf aiflow-${VERSION}-wheels-${OS}-${ARCH}-*-rag-*.tar.gz -C /opt/aiflow/aiflow-${VERSION}" )
  cd /opt/aiflow/aiflow-${VERSION}
  ./install.sh --offline$( [[ "$RAG_BUILT" -eq 1 ]] && echo " --with-rag" )
  # 然后在 CC 第一个对话里执行 aiflow setup（onboarding skill 会引导）

Windows:
  Expand-Archive aiflow-${VERSION}-core.zip -DestinationPath C:\\aiflow
  Expand-Archive aiflow-${VERSION}-wheels-windows-${ARCH}-*.zip -DestinationPath C:\\aiflow\\aiflow-${VERSION}
  cd C:\\aiflow\\aiflow-${VERSION}
  .\\install.ps1 -Offline$( [[ "$RAG_BUILT" -eq 1 ]] && echo " -WithRag" )
EOF

echo "=== done ==="
echo "out: $OUT"
(cd "$OUT" && ls -lh *.tar.gz *.zip 2>/dev/null || true)
echo "manifest: $OUT/SHA256SUMS, $OUT/DEPLOY.txt"