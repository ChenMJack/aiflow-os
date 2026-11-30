#!/usr/bin/env bash
# aiflow 本体包（C3）：源码 + 文档 + 模板 + 安装/卸载脚本，不含 data/.venv/wheels 内容。
# 用法: scripts/bundle_core.sh [--repo-root DIR] [--out DIR] [--format tar.gz|zip]
#                              [--version V] [--allow-dirty]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
OUT_DIR=""
FORMAT="tar.gz"
VERSION=""
ALLOW_DIRTY=0
PY="${AIFLOW_PYTHON:-python3}"

usage() {
  cat <<'USAGE'
Usage: scripts/bundle_core.sh [options]

Options:
  --repo-root DIR    source repo (default: this script's repo)
  --out DIR          output dir (default: <repo>/dist)
  --format FMT       tar.gz (default) or zip
  --version V        override version (default: pyproject.toml)
  --allow-dirty      allow uncommitted changes (still includes untracked source)
  -h, --help         show this help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo-root) REPO_ROOT="$(cd "$2" && pwd)"; shift 2 ;;
    --out)       OUT_DIR="$2"; shift 2 ;;
    --format)    FORMAT="$2"; shift 2 ;;
    --version)   VERSION="$2"; shift 2 ;;
    --allow-dirty) ALLOW_DIRTY=1; shift ;;
    -h|--help)   usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ ! -f "$REPO_ROOT/pyproject.toml" ]]; then
  echo "error: pyproject.toml not found under $REPO_ROOT" >&2
  exit 1
fi
if [[ "$FORMAT" != "tar.gz" && "$FORMAT" != "zip" ]]; then
  echo "error: --format must be tar.gz or zip" >&2
  exit 2
fi
command -v "$PY" >/dev/null 2>&1 || { echo "error: $PY not found" >&2; exit 1; }

if [[ -z "$VERSION" ]]; then
  VERSION="$(sed -n 's/^version *= *"\([^"]*\)".*/\1/p' "$REPO_ROOT/pyproject.toml" | head -1)"
fi
[[ -n "$VERSION" ]] || { echo "error: cannot determine version" >&2; exit 1; }

OUT_DIR="${OUT_DIR:-$REPO_ROOT/dist}"
mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"

if [[ "$ALLOW_DIRTY" -eq 0 ]]; then
  if command -v git >/dev/null 2>&1 && git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
    if [[ -n "$(git -C "$REPO_ROOT" status --porcelain)" ]]; then
      echo "error: working tree is dirty; commit first or pass --allow-dirty" >&2
      exit 1
    fi
  fi
fi

TMP="$(mktemp -d "${TMPDIR:-/tmp}/aiflow-core.XXXXXX")"
trap 'rm -rf -- "$TMP"' EXIT
STAGE="$TMP/aiflow-$VERSION"
mkdir -p "$STAGE"

FILES="$TMP/files.z"
if command -v git >/dev/null 2>&1 && git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
  git -C "$REPO_ROOT" ls-files -z --cached --others --exclude-standard > "$FILES"
else
  (
    cd "$REPO_ROOT"
    find . \( -name .git -o -name .venv -o -name data -o -name dist \
      -o -name __pycache__ -o -name .pytest_cache -o -name '*.egg-info' \) -prune \
      -o -type f -print0
  ) > "$FILES"
fi

COPIED=0
while IFS= read -r -d '' rel; do
  rel="${rel#./}"
  case "$rel" in
    data/*|dist/*|rag/*|vault/*|.git/*|.venv/*|.venv*/|.pytest_cache/*) continue ;;
    __pycache__/*|*/__pycache__/*) continue ;;
    *.egg-info/*|*/*.egg-info/*) continue ;;
    .claude/*) continue ;;
    wheels/*)
      [[ "$rel" == "wheels/.gitkeep" ]] || continue
      ;;
  esac
  src="$REPO_ROOT/$rel"
  [[ -f "$src" ]] || continue
  mkdir -p "$STAGE/$(dirname "$rel")"
  cp -p "$src" "$STAGE/$rel"
  COPIED=$((COPIED + 1))
done < "$FILES"

printf '%s\n' "$VERSION" > "$STAGE/VERSION"
"$PY" "$SCRIPT_DIR/bundle_meta.py" write \
  --out "$STAGE/BUNDLE.json" \
  --kind core \
  --version "$VERSION" \
  --repo "$REPO_ROOT" >/dev/null
"$PY" "$SCRIPT_DIR/bundle_meta.py" sha256 \
  --dir "$STAGE" \
  --out "$STAGE/SHA256SUMS" >/dev/null

ARCHIVE="$OUT_DIR/aiflow-$VERSION-core.$FORMAT"
rm -f -- "$ARCHIVE" "$ARCHIVE.sha256"
if [[ "$FORMAT" == "tar.gz" ]]; then
  TAR_COMP=(-czf)
  if command -v pigz >/dev/null 2>&1; then
    TAR_COMP=(--use-compress-program=pigz -cf)
  fi
  tar --sort=name --owner=0 --group=0 --numeric-owner \
    "${TAR_COMP[@]}" "$ARCHIVE" -C "$TMP" "aiflow-$VERSION"
else
  (cd "$TMP" && zip -qr "$ARCHIVE" "aiflow-$VERSION")
fi
# Normalize Git Bash's binary-mode sidecar ("hash *file") to the portable
# "<hash>  <file>" form used by GNU coreutils text mode.
(cd "$OUT_DIR" && sha256sum "$(basename "$ARCHIVE")" \
  | awk '{ sub(/^\*/, "", $2); print $1 "  " $2 }' > "$(basename "$ARCHIVE").sha256")

echo "[bundle-core] version=$VERSION files=$COPIED"
echo "[bundle-core] archive=$ARCHIVE"
echo "[bundle-core] sidecar=$ARCHIVE.sha256"
echo "[bundle-core] verify: tar -xzf \"$ARCHIVE\" -C <dest> && sha256sum -c SHA256SUMS"