#!/usr/bin/env bash
# aiflow 卸载（C3）：移除 MCP 注册与 aiflow 安装的 CC skills；默认 dry-run。
# 可选删除工具目录（需显式绝对路径 + 守卫）；不碰公司项目、pip.conf、用户技能。
# 用法: scripts/uninstall.sh [--yes] [--dry-run] [--force] [--aiflow PATH]
#                            [--remove-tool-dir DIR]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
APPLY=0
FORCE=0
AIFLOW_BIN=""
TOOL_DIR=""

usage() {
  cat <<'USAGE'
Usage: scripts/uninstall.sh [options]

Options:
  --yes, -y             actually apply (default: dry-run)
  --dry-run             show planned actions only (default)
  --force               remove modified aiflow skills as well
  --aiflow PATH         aiflow executable (default: PATH or <repo>/.venv/bin/aiflow)
  --remove-tool-dir DIR delete an aiflow tool dir (absolute path; guarded)
  -h, --help            show this help

Reminders (not executed):
  aiflow company show --profile <p>
  aiflow company purge --data-root <p>
  aiflow clean --purge --global-cache --yes
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --yes|-y) APPLY=1; shift ;;
    --dry-run) APPLY=0; shift ;;
    --force) FORCE=1; shift ;;
    --aiflow) AIFLOW_BIN="$2"; shift 2 ;;
    --remove-tool-dir) TOOL_DIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ -z "$AIFLOW_BIN" ]]; then
  if command -v aiflow >/dev/null 2>&1; then
    AIFLOW_BIN="$(command -v aiflow)"
  elif [[ -x "$REPO_ROOT/.venv/bin/aiflow" ]]; then
    AIFLOW_BIN="$REPO_ROOT/.venv/bin/aiflow"
  elif [[ -x "$REPO_ROOT/.venv/Scripts/aiflow.exe" ]]; then
    AIFLOW_BIN="$REPO_ROOT/.venv/Scripts/aiflow.exe"
  else
    echo "error: aiflow executable not found; pass --aiflow <path>" >&2
    exit 1
  fi
fi

validate_tool_dir() {
  [[ -z "$TOOL_DIR" ]] && return 0
  if [[ "$TOOL_DIR" != /* ]]; then
    echo "refusing: --remove-tool-dir must be an absolute path: $TOOL_DIR" >&2
    exit 2
  fi
  if [[ ! -d "$TOOL_DIR" ]]; then
    echo "error: --remove-tool-dir is not a directory: $TOOL_DIR" >&2
    exit 2
  fi
  TOOL_DIR="$(cd "$TOOL_DIR" && pwd)"
  if [[ "$TOOL_DIR" == "/" || "$TOOL_DIR" == "$HOME" ]]; then
    echo "refusing unsafe --remove-tool-dir: $TOOL_DIR" >&2
    exit 2
  fi
  if [[ ! -f "$TOOL_DIR/pyproject.toml" ]] || \
     ! grep -qE '^[[:space:]]*name[[:space:]]*=[[:space:]]*"aiflow"' "$TOOL_DIR/pyproject.toml" || \
     [[ ! -d "$TOOL_DIR/aiflow" ]]; then
    echo "refusing: not an aiflow tool directory: $TOOL_DIR" >&2
    exit 2
  fi
}

validate_tool_dir

DRY_FLAG=()
if [[ "$APPLY" -eq 0 ]]; then
  DRY_FLAG=(--dry-run)
  echo "[uninstall] mode: dry-run (use --yes to apply)"
else
  echo "[uninstall] mode: APPLY"
fi

echo "[uninstall] removing aiflow MCP entry from ~/.claude.json"
"$AIFLOW_BIN" setup --uninstall-mcp "${DRY_FLAG[@]}"

echo "[uninstall] removing aiflow-installed CC skills"
SKILL_ARGS=(--uninstall-cc-skills "${DRY_FLAG[@]}")
if [[ "$FORCE" -eq 1 ]]; then
  SKILL_ARGS+=(--force)
fi
"$AIFLOW_BIN" setup "${SKILL_ARGS[@]}"

if [[ -n "$TOOL_DIR" ]]; then
  if [[ "$APPLY" -eq 1 ]]; then
    echo "[uninstall] removing tool dir: $TOOL_DIR"
    ( cd / && rm -rf -- "$TOOL_DIR" )
  else
    echo "[uninstall] would remove tool dir: $TOOL_DIR"
  fi
fi

cat <<'EOF'
[uninstall] data cleanup is intentionally manual:
  aiflow company show --profile <p>
  aiflow company purge --data-root <p>          # dry-run unless --yes
  aiflow clean --purge --global-cache --yes     # tool-side data/ + ~/.aiflow
EOF

echo "[uninstall] done."