#!/usr/bin/env bash
# aiflow 平台配件包（C3）：wheels + 元数据 + SHA256 + 可选离线安装自检。
# 用法: scripts/bundle_wheels.sh [--repo-root DIR] [--out DIR] [--os linux|windows]
#       [--arch ARCH] [--python-version X.Y] [--extras core,dev] [--with-rag]
#       [--from-dir DIR] [--rag-from-dir DIR] [--format tar.gz|zip]
#       [--dry-run] [--no-verify]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
OUT_DIR=""
TARGET_OS=""
TARGET_ARCH=""
PYVER=""
EXTRAS="core,dev"
WITH_RAG=0
CPU_TORCH=0
TORCH_VERSION=""
DRY_RUN=0
DO_VERIFY=1
FROM_DIR=""
RAG_FROM_DIR=""
FORMAT=""

usage() {
  cat <<'USAGE'
Usage: scripts/bundle_wheels.sh [options]

Options:
  --repo-root DIR       source repo (default: this script's repo)
  --out DIR             output dir (default: <repo>/dist)
  --os linux|windows    target OS (default: current)
  --arch ARCH           target arch (default: x86_64)
  --python-version VER  target Python major.minor (default: current)
  --extras LIST         extras to download (default: core,dev)
  --with-rag            also bundle RAG wheels/models (large)
  --cpu-torch           use torch CPU wheels (no CUDA; recommended for aiflow)
  --torch-version VER   torch base version for --cpu-torch (default: installed torch)
  --from-dir DIR        pack existing *.whl instead of downloading
  --rag-from-dir DIR    pack existing RAG *.whl
  --format FMT          tar.gz (default) or zip
  --dry-run             print pip commands without running them
  --no-verify           skip temp-venv offline install verification
  -h, --help            show this help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo-root) REPO_ROOT="$(cd "$2" && pwd)"; shift 2 ;;
    --out) OUT_DIR="$2"; shift 2 ;;
    --os) TARGET_OS="$2"; shift 2 ;;
    --arch) TARGET_ARCH="$2"; shift 2 ;;
    --python-version) PYVER="$2"; shift 2 ;;
    --extras) EXTRAS="$2"; shift 2 ;;
    --with-rag) WITH_RAG=1; shift ;;
    --cpu-torch) CPU_TORCH=1; shift ;;
    --torch-version) TORCH_VERSION="$2"; shift 2 ;;
    --from-dir) FROM_DIR="$2"; shift 2 ;;
    --rag-from-dir) RAG_FROM_DIR="$2"; shift 2 ;;
    --format) FORMAT="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --no-verify) DO_VERIFY=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ ! -f "$REPO_ROOT/pyproject.toml" ]]; then
  echo "error: pyproject.toml not found under $REPO_ROOT" >&2
  exit 1
fi

VERSION="$(sed -n 's/^version *= *"\([^"]*\)".*/\1/p' "$REPO_ROOT/pyproject.toml" | head -1)"
[[ -n "$VERSION" ]] || { echo "error: cannot determine version" >&2; exit 1; }

# --rag-from-dir 隐含 --with-rag；RAG 包使用独立归档名，避免覆盖 core wheels 包。
if [[ -n "$RAG_FROM_DIR" ]]; then
  WITH_RAG=1
fi
if [[ "$CPU_TORCH" -eq 1 && "$WITH_RAG" -eq 0 ]]; then
  echo "error: --cpu-torch requires --with-rag" >&2
  exit 2
fi
RAG_SUFFIX=""
BUNDLE_KIND="wheels"
if [[ "$WITH_RAG" -eq 1 ]]; then
  RAG_SUFFIX="-rag"
  BUNDLE_KIND="rag"
  if [[ "$CPU_TORCH" -eq 1 ]]; then
    RAG_SUFFIX="-rag-cpu"
  fi
fi

case "$(uname -s)" in
  Linux*) CURRENT_OS=linux ;;
  Darwin*) CURRENT_OS=macos ;;
  MINGW*|MSYS*|CYGWIN*) CURRENT_OS=windows ;;
  *) CURRENT_OS=linux ;;
esac
TARGET_OS="${TARGET_OS:-$CURRENT_OS}"
case "$TARGET_OS" in
  win|win32|windows) TARGET_OS=windows ;;
  linux) TARGET_OS=linux ;;
  macos|darwin) TARGET_OS=macos ;;
  *) echo "error: unsupported --os: $TARGET_OS" >&2; exit 2 ;;
esac

if [[ -z "$TARGET_ARCH" ]]; then
  TARGET_ARCH="$(uname -m)"
fi
case "$TARGET_ARCH" in
  amd64|x86_64|x64) ARCH=x86_64 ;;
  aarch64|arm64) ARCH=aarch64 ;;
  *) ARCH="$TARGET_ARCH" ;;
esac

if [[ -z "$FORMAT" ]]; then
  [[ "$TARGET_OS" == "windows" ]] && FORMAT=zip || FORMAT=tar.gz
fi
[[ "$FORMAT" == "tar.gz" || "$FORMAT" == "zip" ]] || {
  echo "error: --format must be tar.gz or zip" >&2
  exit 2
}

PY="${AIFLOW_PYTHON:-}"
if [[ -z "$PY" ]]; then
  if [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then
    PY="$REPO_ROOT/.venv/bin/python"
  else
    PY="python3"
  fi
fi
command -v "$PY" >/dev/null 2>&1 || { echo "error: python not found: $PY" >&2; exit 1; }

if [[ "$CPU_TORCH" -eq 1 && -z "$TORCH_VERSION" ]]; then
  TORCH_VERSION="$("$PY" -c 'import torch; print(torch.__version__.split("+")[0])' 2>/dev/null || true)"
fi
if [[ "$CPU_TORCH" -eq 1 && -z "$TORCH_VERSION" ]]; then
  echo "error: --cpu-torch requires --torch-version (or an installed torch)" >&2
  exit 2
fi

if [[ -z "$PYVER" ]]; then
  PYVER="$("$PY" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
fi
PYVER="$(echo "$PYVER" | awk -F. '{print $1"."$2}')"
PYVER_NODOT="${PYVER/./}"

OUT_DIR="${OUT_DIR:-$REPO_ROOT/dist}"
mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"

TMP="$(mktemp -d "${TMPDIR:-/tmp}/aiflow-wheels.XXXXXX")"
trap 'rm -rf -- "$TMP"' EXIT
BUNDLE_ROOT="$TMP/bundle"
WHEELS="$BUNDLE_ROOT/wheels"
RAG_WHEELS="$WHEELS/rag/wheels"
mkdir -p "$WHEELS"
TORCH_CONSTRAINT=""
if [[ "$CPU_TORCH" -eq 1 ]]; then
  TORCH_CONSTRAINT="$TMP/torch-cpu-constraints.txt"
  printf 'torch==%s+cpu\n' "$TORCH_VERSION" > "$TORCH_CONSTRAINT"
fi

CROSS_ARGS=()
if [[ "$TARGET_OS" != "$CURRENT_OS" ]]; then
  if [[ "$TARGET_OS" == "windows" ]]; then
    PLATFORM="win_amd64"
    [[ "$ARCH" == "aarch64" ]] && PLATFORM="win_arm64"
    CROSS_ARGS=(--platform "$PLATFORM" --python-version "$PYVER_NODOT" --implementation cp)
  else
    echo "error: cross-building for $TARGET_OS from $CURRENT_OS is not supported" >&2
    exit 1
  fi
fi

run_cmd() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[plan] $*"
  else
    "$@"
  fi
}

if [[ -n "$FROM_DIR" ]]; then
  FROM_DIR="$(cd "$FROM_DIR" 2>/dev/null && pwd)" || {
    echo "error: --from-dir not found" >&2
    exit 1
  }
  mapfile -t WHLS < <(find "$FROM_DIR" -maxdepth 1 -type f -name '*.whl' -print)
  if [[ ${#WHLS[@]} -eq 0 ]]; then
    echo "error: no *.whl found in --from-dir: $FROM_DIR" >&2
    exit 1
  fi
  for whl in "${WHLS[@]}"; do
    cp -p "$whl" "$WHEELS/"
  done
  echo "[bundle-wheels] packed ${#WHLS[@]} wheel(s) from $FROM_DIR"

  if [[ -n "$RAG_FROM_DIR" ]]; then
    RAG_FROM_DIR="$(cd "$RAG_FROM_DIR" 2>/dev/null && pwd)" || {
      echo "error: --rag-from-dir not found" >&2
      exit 1
    }
    mkdir -p "$RAG_WHEELS"
    mapfile -t RAG_WHLS < <(find "$RAG_FROM_DIR" -maxdepth 1 -type f -name '*.whl' -print)
    for whl in "${RAG_WHLS[@]}"; do
      cp -p "$whl" "$RAG_WHEELS/"
    done
    echo "[bundle-wheels] packed ${#RAG_WHLS[@]} RAG wheel(s)"
  fi
else
  PIP_BASE=("$PY" -m pip download --dest "$WHEELS" --only-binary=:all: "${CROSS_ARGS[@]}")
  run_cmd "${PIP_BASE[@]}" ".[$EXTRAS]"
  run_cmd "${PIP_BASE[@]}" pip setuptools wheel

  if [[ "$WITH_RAG" -eq 1 ]]; then
    mkdir -p "$RAG_WHEELS"
    RAG_BASE=("$PY" -m pip download --dest "$RAG_WHEELS" --only-binary=:all: "${CROSS_ARGS[@]}")
    if [[ "$CPU_TORCH" -eq 1 ]]; then
      RAG_BASE+=(--extra-index-url https://download.pytorch.org/whl/cpu --constraint "$TORCH_CONSTRAINT")
    fi
    run_cmd "${RAG_BASE[@]}" ".[rag]"
  fi
fi

if [[ "$WITH_RAG" -eq 1 && -d "$REPO_ROOT/data/models/bge-m3" && "$DRY_RUN" -eq 0 ]]; then
  mkdir -p "$WHEELS/rag/models"
  cp -RL "$REPO_ROOT/data/models/bge-m3" "$WHEELS/rag/models/"
  echo "[bundle-wheels] included model: data/models/bge-m3"
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
  ARCHIVE="$OUT_DIR/aiflow-$VERSION-wheels-$TARGET_OS-$ARCH-cp$PYVER_NODOT$RAG_SUFFIX.$FORMAT"
  echo "[plan] write $WHEELS/BUNDLE.json (kind=$BUNDLE_KIND os=$TARGET_OS arch=$ARCH python=$PYVER extras=$EXTRAS rag=$WITH_RAG)"
  echo "[plan] archive=$ARCHIVE"
  exit 0
fi

PIP_VERSION=""
if [[ -z "$FROM_DIR" ]]; then
  PIP_VERSION="$("$PY" -m pip --version 2>/dev/null | awk '{print $2}' || true)"
fi

META_ARGS=(
  "$PY" "$SCRIPT_DIR/bundle_meta.py" write
  --out "$WHEELS/BUNDLE.json"
  --kind "$BUNDLE_KIND"
  --version "$VERSION"
  --repo "$REPO_ROOT"
  --os "$TARGET_OS"
  --arch "$ARCH"
  --python-version "$PYVER"
  --extras "$EXTRAS"
  --wheels-dir "$WHEELS"
  --pip-version "$PIP_VERSION"
)
if [[ "$WITH_RAG" -eq 1 ]]; then
  META_ARGS+=(--with-rag)
fi
if [[ "$CPU_TORCH" -eq 1 ]]; then
  META_ARGS+=(--cpu-torch)
fi
"${META_ARGS[@]}" >/dev/null

(
  cd "$WHEELS"
  find . -type f -name '*.whl' -printf '%P\n' | sort > MANIFEST.txt
)
"$PY" "$SCRIPT_DIR/bundle_meta.py" sha256 --dir "$WHEELS" --out "$WHEELS/SHA256SUMS" >/dev/null

ARCHIVE="$OUT_DIR/aiflow-$VERSION-wheels-$TARGET_OS-$ARCH-cp$PYVER_NODOT$RAG_SUFFIX.$FORMAT"
rm -f -- "$ARCHIVE" "$ARCHIVE.sha256"
if [[ "$FORMAT" == "tar.gz" ]]; then
  TAR_COMP=(-czf)
  if command -v pigz >/dev/null 2>&1; then
    TAR_COMP=(--use-compress-program=pigz -cf)
  fi
  tar --sort=name --owner=0 --group=0 --numeric-owner \
    "${TAR_COMP[@]}" "$ARCHIVE" -C "$BUNDLE_ROOT" wheels
else
  (cd "$BUNDLE_ROOT" && zip -qr "$ARCHIVE" wheels)
fi
# Normalize Git Bash's binary-mode sidecar ("hash *file") to the portable
# "<hash>  <file>" form used by GNU coreutils text mode.
(cd "$OUT_DIR" && sha256sum "$(basename "$ARCHIVE")" \
  | awk '{ sub(/^\*/, "", $2); print $1 "  " $2 }' > "$(basename "$ARCHIVE").sha256")

if [[ "$DO_VERIFY" -eq 1 && -z "$FROM_DIR" && "$WITH_RAG" -eq 0 ]]; then
  if [[ "$TARGET_OS" != "$CURRENT_OS" ]]; then
    echo "[verify] skip: cross-platform bundle ($TARGET_OS) cannot be verified on $CURRENT_OS"
  else
    VENV="$TMP/verify-venv"
    echo "[verify] creating temp venv: $VENV"
    "$PY" -m venv "$VENV"
    if [[ "$TARGET_OS" == "windows" ]]; then
      VENV_BIN="$VENV/Scripts"
    else
      VENV_BIN="$VENV/bin"
    fi
    echo "[verify] pip install --no-index --find-links $WHEELS -e .[$EXTRAS]"
    PIP_CACHE_DIR="$TMP/pip-cache" \
      "$VENV_BIN/python" -m pip install --quiet --no-index --find-links "$WHEELS" -e ".[$EXTRAS]"
    "$VENV_BIN/aiflow" --version
    CHECK="$("$VENV_BIN/aiflow" serve --check)"
    echo "$CHECK"
    if ! echo "$CHECK" | grep -q "10 tool"; then
      echo "error: verification failed: expected 10 MCP tools" >&2
      exit 1
    fi
    echo "[verify] OK: offline install exposes 10 tools"
  fi
elif [[ "$WITH_RAG" -eq 1 ]]; then
  echo "[verify] skip: RAG bundle verification is opt-in (install on target to verify)"
fi

echo "[bundle-wheels] archive=$ARCHIVE"
echo "[bundle-wheels] sidecar=$ARCHIVE.sha256"
echo "[bundle-wheels] extract into aiflow/ : tar -xzf \"$ARCHIVE\" -C <aiflow-root>/"