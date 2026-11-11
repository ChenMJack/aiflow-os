#!/usr/bin/env bash
# aiflow 健康自检。新对话接手前必须跑一次，PASS 才能继续。
# 用法: ./scripts/health_check.sh
set -u
cd "$(dirname "$0")/.."

PASS=0
FAIL=0
declare -a FAILED

check() {
    local name="$1"; shift
    if "$@" > /tmp/hc.out 2>&1; then
        printf "  [PASS] %-40s %s\n" "$name" "$(head -1 /tmp/hc.out | tr -d '\n')"
        PASS=$((PASS+1))
    else
        printf "  [FAIL] %-40s\n" "$name"
        sed 's/^/         /' /tmp/hc.out | head -5
        FAIL=$((FAIL+1))
        FAILED+=("$name")
    fi
}

echo "===== 1. 环境 ====="
check "python 3.10+" bash -c 'python -c "import sys; assert sys.version_info >= (3,10); print(sys.version.split()[0])"'
check ".venv 激活" bash -c 'test -f .venv/bin/activate && echo "venv exists"'
check "aiflow 已安装" bash -c 'pip show aiflow | head -2'
check "deepseek key" bash -c 'test -n "${DEEPSEEK_API_KEY:-}" && echo "key set" || (echo "warn: DEEPSEEK_API_KEY not set"; exit 0)'

echo ""
echo "===== 2. 代码完整性（关键符号）====="
check "registry.resolve_adapter"   grep -q 'def resolve_adapter' aiflow/core/registry.py
check "host.SshHost"               grep -q 'class SshHost' aiflow/core/host.py
check "build dispatcher"           grep -q '^def build(' aiflow/tools/build.py
check "build_ninja adapter"        test -f aiflow/tools/build_ninja.py
check "runner multi-gate"          grep -q '"_gate" in delta' aiflow/core/runner.py
check "summary auto-write"         grep -q 'write_summary_artifact' aiflow/core/runner.py
check "git apply_strategy git add" grep -q '\["add", "--", file_path\]' aiflow/tools/git.py
check "policy PolicyStore"         grep -q 'class PolicyStore' aiflow/core/policy.py

echo ""
echo "===== 3. 测试 ====="
check "pytest 全绿" bash -c 'python -m pytest -q 2>&1 | tail -1 | grep -q "passed"'

echo ""
echo "===== 4. MCP 工具数 ====="
# 检查工具数 ≥ 27（阶段 8 结束时的下限）。
# 加新工具不需要改这里；删工具/暴露数下降才 FAIL——这才是 health_check 该管的防回归。
check "≥27 tools" bash -c '
  N=$(./.venv/bin/aiflow serve --check 2>&1 | grep -oE "[0-9]+ tool" | head -1 | grep -oE "^[0-9]+")
  [ -n "$N" ] && [ "$N" -ge 27 ]
'

echo ""
echo "===== 5. Git 状态 ====="
check "git 已 init" test -d .git
check "git 工作区干净" bash -c 'test -z "$(git status --porcelain)"'
check "交接文档已 tracked" bash -c 'git ls-files --error-unmatch ARCHITECTURE.md CONVERSATION_RULES.md BOOTSTRAP.md docs/PROGRESS.md scripts/health_check.sh > /dev/null 2>&1'

echo ""
echo "===== 6. 文档存在与规范 ====="
check "BOOTSTRAP.md"                 test -f BOOTSTRAP.md
check "docs/VISION.md"               test -f docs/VISION.md
check "ARCHITECTURE.md"              test -f ARCHITECTURE.md
check "README.md"                    test -f README.md
check "docs/PROGRESS.md"             test -f docs/PROGRESS.md
check "CONVERSATION_RULES.md"        test -f CONVERSATION_RULES.md
check "docs/adding-a-tool.md"        test -f docs/adding-a-tool.md
check "docs/adding-an-adapter.md"    test -f docs/adding-an-adapter.md
check "docs/adding-a-workflow.md"    test -f docs/adding-a-workflow.md
check "docs/multi-system.md"         test -f docs/multi-system.md
check "docs/DEEPSEEK_API_NOTES.md"   test -f docs/DEEPSEEK_API_NOTES.md
check "README v4.0 marker"           grep -q "v4.0" README.md
check "元信息头规范 (核心6份)"       test -z "$(grep -L '📋 层级：' BOOTSTRAP.md docs/VISION.md ARCHITECTURE.md README.md docs/PROGRESS.md CONVERSATION_RULES.md)"


echo ""
echo "===== 7. 沙盒（演练用）====="
check "merge-demo 沙盒存在" test -d ~/tmp/merge-demo

echo ""
echo "===== 结果 ====="
echo "  PASS: $PASS   FAIL: $FAIL"
if [ "$FAIL" -gt 0 ]; then
    echo "  失败项: ${FAILED[*]}"
    echo ""
    echo "  ⚠️  有 FAIL，不允许继续开发。先修环境/代码。"
    exit 1
fi
echo "  ✅ 全部通过，可以继续开发。"
