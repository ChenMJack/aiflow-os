# Phase 4 P4-3 报告：测试自动化 runner

> 层级：L2 报告｜状态：✅ 实现/测试完成｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-3、`docs/DECISIONS.md` ADR-073、`docs/STATUS.md` §1/§5/§7
> 边界：只在工具侧 sandbox 执行；只允许 vault/data//tmp/aiflow-* 脚本；不写公司项目。

---

## 1. 结论

- 新增 `aiflow test run --script <path>`：复制脚本到 `data/test-runs/run-*/`，cwd=`work/`，`TMPDIR` 隔离，`RLIMIT_CORE=0`，超时杀进程组。
- 解析 sandbox `work/test-run.json` 或 stdout 最后一条 `cases/summary` JSON；状态 `passed/failed/skipped → pass/fail/skip`，summary 按 cases 重算。
- `--out` 只写 vault/data//tmp/aiflow-*；无 cases/summary 时不伪造 pass。
- 新增 13 条契约测试；全量 **1650 passed + 1 skipped**（2026-11-28 修复 Windows 脚本类型后）。

## 2. 使用

```bash
aiflow test run \
  --script vault/projects/<p>/handoffs/<task>/test-script.py \
  --timeout 120 \
  --out vault/projects/<p>/handoffs/<task>/test-run.json
```

- `--task-id` 默认从 `handoffs/T-.../` 父目录推导。
- `--plan` 默认 `test-plan.md`（schema 要求非空字符串）。
- 输出 JSON：`exit_code/timed_out/duration_ms/stdout_tail/stderr_tail/test_run/test_run_path/sandbox`。
- sandbox 与日志保留在 `data/test-runs/run-*/`，供证据追溯。

## 3. 安全与边界

- 脚本路径必须在 `vault/`、`data/` 或 `/tmp/aiflow-*`；公司项目路径拒绝。
- `--out` 同样限制；不写公司项目。
- POSIX：`RLIMIT_CORE=0`、CPU 上限、超时杀进程组（exit 124）。
- **不是强沙箱**：脚本仍可访问绝对路径、仍以用户权限运行；不是容器/namespace。

## 4. 验证

`tests/contract/test_test_runner.py`（13 条）：

- 状态归一化 + summary 重算；RLIMIT_CORE=(0,0)。
- `--out` 写合法 test-run；越界 out 拒绝；越界脚本拒绝；不支持类型拒绝。
- 超时杀进程组；无 JSON 结果不伪造 pass；sandbox 内 test-run.json。
- 无效 task id 拒绝；项目目录零写入；CLI pass/fail 返回码。
- Windows 脚本类型：`.cmd`/`.bat` → `cmd /c`；`.exe` 直接执行；`.sh` 明确拒绝。

全量：`pytest -q` → **1650 passed + 1 skipped**（2026-11-28）。

真实冒烟（Phase 3 T-005 34 例脚本）：

- 脚本：`/tmp/aiflow-real-vault/projects/realcrash/handoffs/T-20261127-005/test-script.py`
- 结果：**34/34 pass，0 failed，0 skipped，393ms**
- 输出：`test-run.p4-3.json`；`ENV-2` 记录 `RLIMIT_CORE=(0,0)`
- 证据 sandbox：`/tmp/aiflow-p43-data/test-runs/run-20261128T015500953923Z-536952-*`

## 5. 残余与后续

- 不是强沙箱；不可信脚本需要容器/命名空间或 P4-4。
- 不自动覆盖 handoff 的 test-run；`--out` 显式指定。
- POSIX 支持 `.py`/`.sh`/可执行文件；Windows 支持 `.py`/`.cmd`/`.bat`/`.exe`，`.sh` 明确拒绝并提示用 POSIX（2026-11-28 修复）。
- 日志会增长；sandbox 需后续 `aiflow clean` 或手动归档。

---

_最后更新：2026-11-28｜P4-3 实现/测试/真实 34 例冒烟完成；Windows 脚本类型已修（.cmd/.bat/.exe；.sh 拒绝）；未改动公司项目。_