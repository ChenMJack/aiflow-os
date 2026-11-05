# aiflow 开发进度（跨对话交接）

> **本文件用途**：新对话读 README + 本文件即可无缝接手。每个阶段完成后更新。
> **最后更新**：2026-11-05，**阶段 6 全部完成**（commits `55a67ae` / `254de13` / `ccb4a0c` / `a857a88`）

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
| 阶段 6 剩余（daemon / offline / 多 namespace） | ✅ namespace `254de13` / daemon `ccb4a0c` / offline `a857a88` |
| 阶段 7（MCU） | ⬜ 未做 |
| 阶段 8（持续演进） | ⬜ 未做 |

**测试总数**：373 passed，0 failed
**CLI 子命令**：19 个顶层（ping/serve/ssh-run/scp-put/build/logs/doctor/init/start/status/cancel/submit/policy/list/show/task-logs/stats/clean/daemon），policy 下 show/set/revoke/approve 4 个，daemon 下 start/stop/status 3 个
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

- [x] `daemon` 模式 —— **2026-11-05 完成**（commit `ccb4a0c`）。`aiflow daemon start/stop/status`；SQLite 队列 + `claim_task` 原子 CAS + 孤儿任务恢复；`start_workflow`/`submit_gate` 增 daemon 分支；10 个单测。
- [x] `install.sh --offline` + `wheels/` 真打包 —— **2026-11-05 完成**（commit `a857a88`）。`--offline` 走 `--no-index --find-links wheels/`；新增 `scripts/pack_wheels.sh`；独立 venv `--no-index` 安装验证通过（42 wheels / 18M）。
- [x] `docs/adding-a-tool.md` / `adding-a-graph.md` / `adding-an-adapter.md` 三份文档 —— **2026-11-04 核实：三份均存在且内容完整**（105/142/124 行，含模板与示例），此前误标未做
- [x] MCP 多 namespace —— **2026-11-05 完成**（commit `254de13`）。`AIFLOW_MCP_NAMESPACE` 控制 server.name 前缀（aiflow / aiflow_vm / aiflow_win），工具名不变；5 个 namespace 测试。
- [x] 资源锁并发测试 —— **2026-11-04 完成**（commit `e6e0c72`）。`acquire_lock` 改 `BEGIN IMMEDIATE` + UPSERT 原子化；`_connect` 开 WAL + busy_timeout；新增 `get_lock`；`tests/unit/test_state_lock.py` 6 个测试（含 10 线程并发抢锁、零异常冒泡）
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
   - README §5.6 说"相对 repo path"，我们在 `load_profile` 里解析成绝对
   - 下游工具直接用于 `Path.resolve` 比较，不用再猜相对谁

4. **`analyze_crash` artifact type 从 `summary` 改为 `analysis`**（阶段 5 修）
   - 避免和最终的 `summary.md` 撞名

5. **runner.py 节点协议**：`fn(state_dict) -> dict`，返回 `{"_gate": ...}` 触发 gate，`{}` 表示已答跳过
   - README §7.2 没有明确这个协议，需要补入 `docs/adding-a-graph.md`

6. **CLI 子命令数**：README §1.3 只列了 3 个，实际顶层已 **18** 个（PROGRESS 旧版误写 13）

7. **MCP 工具数**：README §6.1 列 6 个，实际 25 个

8. **README §5.3 `resource_locks` 建表语句重复**：`resource_id TEXT PRIMARY KEY,` 出现两次，贴进 SQLite 会报 `duplicate column name`
   - 实际 `core/state.py` 的 `SCHEMA_SQL` 只写一次，**代码正确、README 笔误**
   - README 为 v2.1 定稿不改，此处记录备查

---

## 7. 已知小瑕疵（不阻塞，未来顺手修）

> **第 5 条是 bug 不是瑕疵，优先级最高，修完再继续阶段 6 剩余。**

1. ~~`git_push` 返回的 `data.branch` 在 `target_branch=""` 时是空字符串~~ —— **2026-11-04 核实：已修**。`git_push` 在 `branch=""` 时调 `git rev-parse --abbrev-ref HEAD` 回填；`data.branch` 与 policy context 的 `target_branch` 均使用回填值（`tools/git.py` 227/242/261 行）。
2. `aiflow task-logs` 遇到 DB 有记录但磁盘文件丢失时显示 `(file missing on disk)`，可考虑加 `--prune-missing` 参数
3. ~~`_WORKFLOWS` daemon 热加载~~ —— **2026-11-05 已覆盖**（commit `ccb4a0c`）。daemon 每轮 `poll_once` 调 `run_workflow_sync`，改 workflow 需重启 daemon（与 systemd 托管一致），不需要热加载。
4. `test_runner.py` 里 `test_success_auto_writes_summary_artifact` 断言 `finished_at is not None`，但 summary 里 `Finished: -` 的历史数据曾出现过（已修复顺序，旧 DB 里的历史数据不变）
5. ~~**【BUG】`acquire_lock` 竞态**~~ —— **2026-11-04 已修**（commit `e6e0c72`）。SELECT-then-INSERT 改为 `INSERT ... ON CONFLICT(resource_id) DO UPDATE ... WHERE lease_expires_at <= now OR task_id = excluded.task_id` 单语句原子化；`_connect` 新增 `immediate=True` 走 `BEGIN IMMEDIATE`；全连接开 `journal_mode=WAL` + `busy_timeout=5000`；新增 `get_lock(resource_id)`。并发测试见 `tests/unit/test_state_lock.py`。
   - 触发条件：单进程多线程即可触发，daemon 多进程更严重
   - 修法方向：改为 `INSERT ... ON CONFLICT(resource_id) DO UPDATE ... WHERE lease_expires_at <= now` 单语句原子化；`_connect` 加 `PRAGMA journal_mode=WAL` + `PRAGMA busy_timeout`
   - 附带缺口：缺 `get_lock(resource_id)` 查询函数，并发测试无法直接断言锁持有者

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
