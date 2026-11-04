# aiflow 开发进度（跨对话交接）

> **本文件用途**：新对话读 README + 本文件即可无缝接手。每个阶段完成后更新。
> **最后更新**：2026-11-04，阶段 6 部分完成（提交 `55a67ae`）

---

## 0. 当前状态速览

| 项 | 值 |
|---|---|
| 阶段 0（骨架 + policy） | ✅ commit `afe7793`。验证：`git show afe7793 --stat \| head -3` |
| 阶段 1（ssh/scp/build/logs） | ✅ commit `e1ca549`。验证：`test -f aiflow/tools/ssh.py` |
| 阶段 2（doctor/init/redact） | ✅ commit `57ad038`。验证：`test -f aiflow/doctor/checks.py` |
| 阶段 3（图 + LLM + 异步） | ✅ commit `38143cb`。验证：`grep -q 'analyze_crash_logs' aiflow/core/llm.py` |
| 阶段 4（git + policy 三档） | ✅ commit `4d43eb8`。验证：`grep -q 'class PolicyStore' aiflow/core/policy.py` |
| 阶段 5（观测 + summary） | ✅ commit `82724d8`。验证：`grep -q 'write_summary_artifact' aiflow/core/runner.py` |
| 阶段 6 前半（registry/host/build/ninja） | ✅ commit `55a67ae`。验证：`grep -q '^def build(' aiflow/tools/build.py && test -f aiflow/tools/build_ninja.py` |
| 阶段 6 剩余（daemon / offline / 多 namespace） | ⬜ 未做 |
| 阶段 7（MCU） | ⬜ 未做 |
| 阶段 8（持续演进） | ⬜ 未做 |

**测试总数**：345 passed，0 failed
**CLI 子命令**：13 个（ping/serve/ssh-run/scp-put/build/logs/doctor/init/start/status/cancel/submit/policy/list/show/task-logs/stats/clean）
**MCP 工具数**：25 个

---

## 1. 环境状态（这台机器）

| 项 | 值 |
|---|---|
| 用户 | `embedsky@ubuntu` |
| OS | Ubuntu 22.04.5 LTS |
| Python | 3.10.12（venv：`~/aiflow/.venv`） |
| 交叉编译器 | `/opt/EmbedSky/TQ3568/tools/aarch64-linux-gcc-v9.3/bin` |
| RK3568 板子 | `192.168.31.172`，用户 `root`，SSH 免密已配 |
| DeepSeek API Key | `~/.bashrc` 里 `export DEEPSEEK_API_KEY="sk-..."`，运行前 source |
| 演练沙盒 | `~/tmp/merge-demo`（**不要再在 ~/aiflow 里跑 git reset --hard**） |
| aiflow 仓库 | `~/aiflow`（**这是源码仓库，禁止在上面演练 git 冲突**） |

### ⚠️ 板子特殊设置（一次性）

RK3568 出厂镜像把 `/root` 属主设成 `1001:spi`、权限 `775`，会导致 SSH 拒绝公钥。**已修复**：

```
chown root:root /root && chmod 700 /root
chown -R root:root /root/.ssh && chmod 700 /root/.ssh && chmod 600 /root/.ssh/authorized_keys
```

新板子第一次接入时必须先跑一次，或者靠 `aiflow doctor --target` 检测出来。

---

## 2. 已完成阶段详解

### 阶段 0：骨架 + 最小安全闸门
- `core/result.py`：ToolResult + 4 factory（`make_success/failure/denied/not_implemented`）
- `core/errors.py`：11 错误类型 + 重试策略
- `core/policy.py`：**最小版**硬编码底线 + 默认档 + workspace 越界
- `core/redact.py`：API key + Bearer + 别名映射
- `tools/ping.py`：双入口共用
- `cli.py` / `mcp_server.py`：双入口
- 双入口契约测试：CLI 与 MCP 返回结构一致

### 阶段 1：垂直切片（真实 SSH）
- `core/profile.py`：`load_profile`，workspace 路径**加载时绝对化**（阶段 4 修复）
- `tools/ssh.py`：`ssh_run` / `scp_put`，真机跑通，BatchMode 强制免密
- `tools/build.py`：`build_cmake`（阶段 6 重构为 dispatcher）
- `tools/telemetry.py`：`service_logs` / `dmesg`
- `profiles/rk3568-demo.yaml`：示例 profile

### 阶段 2：探测与分析
- `doctor/checks.py`：本机 + 工程 + 目标板检查，`/root` 权限检查项在这里
- `doctor/report.py`：文本渲染
- `tools/init.py`：扫目录生成 profile 草稿
- `core/redact.py`：**补齐**内网 IP 自动识别 + alias_map

### 阶段 3：图 + LLM + 异步任务
- `core/state.py`：SQLite 完整实装（tasks/artifacts/decisions/resource_locks/schema_version + 索引）
- `core/runner.py`：**节点列表 + completed_nodes 游标 + gates 记录** 的多 gate 调度
- `core/llm.py`：DeepSeek 客户端，脱敏 + 强制 JSON + token 统计
- `graphs/debug_crash.py`：`collect_evidence → analyze_crash → review_gate → verify`
- 真机验证：101 行 sshd 日志被 LLM 分析出 crash 假设，676 tokens

### 阶段 4：Git 链路 + policy 三档
- `core/policy.py`：**完整三档**（allow / deny / always_ask / ask_once_then_allow）+ 作用域 + 持久化 YAML
  - `PolicyStore` 类，`make_policy_store(project_root)` 构造
  - 硬编码底线永远 deny，policy 无法覆盖
  - `ask_once_then_allow` 靠 `approved` 字段记忆
- `tools/git.py`：`git_status/diff/list_conflicts/commit/push/apply_strategy`
  - `git_commit` 的 `files=None` 时从暂存区读文件列表做 workspace 检查
  - `git_push` 支持 `push_mode: review`（返回 not_implemented，阶段 8 实现）
  - `git_apply_strategy` **必须先 `git checkout --ours` 再 `git add`**，否则冲突不会被标记为 resolved（这是踩过的坑）
- `graphs/git_merge.py`：**多 gate**（`strategy_gate` → `push_gate`），无冲突时自动跳过两个 gate
- CLI `policy show/set/revoke/approve`，MCP 对应 4 个工具

### 阶段 5：观测与总结
- `core/summary.py`：**纯规则生成** markdown，不调 LLM，输入只有 tasks/artifacts/decisions
- 任务成功时 `runner.py` **自动**调 `write_summary_artifact`
- CLI：`list/show/task-logs/stats/clean`
- MCP：`task_stats/task_summary`
- `clean` 默认 dry-run，`--yes` 才真删

### 阶段 6：扩展性（部分完成）
- `core/registry.py`：`@register_adapter(category, name, version, description)` + `resolve_adapter`（硬查）+ `get_registry_snapshot`
- `core/host.py`：`LocalHost` / `SshHost` / `WinHost` 真实实现 + `get_host(profile)` 派发
  - **SshHost 真机验证通过**（`uname -a` / `pwd` 都能跑）
- `tools/build.py`：dispatcher，按 `profile.build.adapter` 从 registry 拿 adapter
- `tools/build_ninja.py`：**纯新增文件**演示扩展性，不改核心代码
- **验收**：新增 ninja adapter 只加 1 个文件；CLI/MCP 自动支持

---

## 3. 阶段 6 剩余待办

按文档 §8 阶段 6：

- [ ] `daemon` 模式：`aiflow daemon start`，脱离 CC 也能跑任务
- [ ] `install.sh --offline` + `wheels/` 真打包（当前 `--offline` 显式报“阶段 6 再做”）
- [ ] `docs/adding-a-tool.md` / `adding-a-graph.md` / `adding-an-adapter.md` 三份文档（本对话已给简版，见下）
- [ ] MCP 多 namespace：`aiflow_vm.build` / `aiflow_win.build`（阶段 7 前置）
- [ ] 资源锁并发测试：两个任务抢同一板子，一个等待或失败（`state.py` 有 API，缺图级集成）

---

## 4. 阶段 7（MCU）待办

- [ ] Windows PC 侧装 aiflow（Python 3.10 for Windows）
- [ ] `tools/build_keil.py` / `build_iar.py`
- [ ] `tools/deploy_openocd.py` / `debug_jlink.py`
- [ ] `WinHost` 真实跨平台验证（当前在 Linux 上是按 LocalHost 兜底的）
- [ ] `profiles/stm32-demo.yaml`
- [ ] `doctor/checks.py` 加 Windows 组检查
- [ ] CC 同时连两个 MCP Server（vm + win）
- [ ] `ask_user_for_reading` 文本读数工具

---

## 5. 阶段 8（持续演进）待办

- [ ] `feature_dev` 图
- [ ] skill 库沉淀
- [ ] 容器隔离测试工作区（D8）
- [ ] `push_mode: review` 完整实现（Gerrit `refs/for/`）
- [ ] SVN adapter（有环境时）
- [ ] `aiflow migrate` 版本迁移

---

## 6. 累积的文档缺口（README v2.1 vs 实际）

以下是开发过程中发现的、README v2.1 未覆盖或过时的点：

1. **MCP SDK 实际是 2.3.0**（README 按 1.x 写的）
   - 类名是 `MCPServer` 不是 `FastMCP`
   - 位置 `mcp.server.mcpserver`
   - 我们已在 `pyproject.toml` 锁 `mcp>=2.3,<3`
   - README §7.2 目录注释、附录 H、§6.1 代码示例需要更新

2. **`make_failure` 补齐了 `policy_decision` 参数**（阶段 1 修，README §5.1 未明说但合理）

3. **`profile.workspace.write_paths` 加载时绝对化**（阶段 4 修）
   - README §5.6 说“相对 repo path”，我们在 `load_profile` 里解析成绝对
   - 下游工具直接用于 `Path.resolve` 比较，不用再猜相对谁

4. **`analyze_crash` artifact type 从 `summary` 改为 `analysis`**（阶段 5 修）
   - 避免和最终的 `summary.md` 撞名

5. **runner.py 节点协议**：`fn(state_dict) -> dict`，返回 `{"_gate": ...}` 触发 gate，`{}` 表示已答跳过
   - README §7.2 没有明确这个协议，需要补入 `docs/adding-a-graph.md`

6. **CLI 子命令数**：README §1.3 只列了 3 个，实际已 13 个

7. **MCP 工具数**：README §6.1 列 6 个，实际 25 个

---

## 7. 已知小瑕疵（不阻塞，未来顺手修）

1. `git_push` 返回的 `data.branch` 在 `target_branch=""` 时是空字符串（实际 push 的 master），阶段 4 真机演练暴露。修法：从 `rev-parse` 结果回填。
2. `aiflow task-logs` 遇到 DB 有记录但磁盘文件丢失时显示 `(file missing on disk)`，可考虑加 `--prune-missing` 参数
3. `runner.py` 的 `_WORKFLOWS` 是模块级 dict，daemon 模式下可能需要热加载（阶段 6 daemon 时解决）
4. `test_runner.py` 里 `test_success_auto_writes_summary_artifact` 断言 `finished_at is not None`，但 summary 里 `Finished: -` 的历史数据曾出现过（已修复顺序，旧 DB 里的历史数据不变）

---

## 8. 新对话接手第一步

```
1. 读 README.md（总纲）
2. 读本文件 docs/PROGRESS.md（进度 + 缺口）
3. cd ~/aiflow && source .venv/bin/activate
4. python -m pytest -q  # 确认 345 passed
5. aiflow serve --check  # 确认 25 tools
6. git log --oneline -10  # 看最近 commits
```

然后按 §3/§4/§5 的待办清单选择下一步。

**重要工作方式（延续本对话）**：
- 一次只给一个或几个相关文件，完整代码（不碎片修改）
- 优先用 `cat > file <<'EOF'` heredoc，避免 python heredoc 的转义陷阱
- 每轮结束前让用户 commit
- 真机演练走 `~/tmp/merge-demo` 等沙盒，**不在 `~/aiflow` 上 `git reset --hard`**

---

## 9. 关键架构决策回顾

| # | 决策 | 原因 |
|---|---|---|
| D1 | result.py 用 dataclass + 派生 `ok` | 减少每处重复实现 |
| D2 | policy 三档 + 硬编码底线优先 | 硬编码不可被 yaml 覆盖，安全兜底 |
| D3 | runner 用节点列表 + completed_nodes 游标 | 同一图可多次 gate，无需拆多段 |
| D4 | workspace 路径加载时绝对化 | 避免下游工具相对谁解析的歧义 |
| D5 | git apply_strategy 后必须 git add | 否则冲突不会被标记 resolved |
| D6 | summary 纯规则生成不调 LLM | 可重复、0 token、无幻觉 |
| D7 | build 走 registry 派发 | 加新 adapter 不改核心 |
| D8 | host.py 抽象为独立层 | 阶段 7 MCU / Windows 用同一套 tools |
| D9 | DeepSeek 用 openai SDK + `base_url` 覆盖 | 100% 兼容，代码少 |
| D10 | 失败任务不写 summary.md | 摘要只反映已完成的事实 |

---

## 10. 未做但值得记的“将来做”

- 阶段 5 “LangGraph Studio 接入”（只读可视化）—— 当前用纯 Python 图，没有 LangGraph，可视化暂时不是刚需
- 阶段 4 “首次触发询问仅本次/本项目/全局”—— `PolicyStore` 有 scope 参数，但**交互流程**还没接 gate（阶段 4 没实装 scope 选择的 UI）
- 阶段 3 “gdbserver attach”—— 文档明确标“可选，不阻塞”，一直没做
- token 预算上限（README §5.1 N5）—— `token_used` 在记，但没在超 50k 时暂停任务

