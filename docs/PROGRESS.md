# aiflow 开发进度（跨对话交接）

> **本文件用途**：新对话读 README + 本文件即可无缝接手。每个阶段完成后更新。
> **最后更新**：2026-11-05，**阶段 8（持续演进）核心项完成**（commits `7f116f3` / `1940a54` / `14e5625` / `464a391`；不做项见 §5）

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
| 阶段 7（MCU，部分完成） | 🟡 WinHost `ae35bbf` / build_keil `345cde4` / deploy_keil `59b0af5` / record_physical_measurement `f62e5ee`；剩余见 §4 |
| 阶段 8（持续演进，核心项完成） | ✅ init `7f116f3` / doctor `1940a54` / multi-system.md `14e5625` / skill `464a391`；不做项见 §5 |

**测试总数**：460 passed，0 failed
**CLI 子命令**：21 个顶层（ping/serve/ssh-run/scp-put/build/deploy/measurement/logs/doctor/init/start/status/cancel/submit/policy/list/show/task-logs/stats/clean/daemon），policy 下 show/set/revoke/approve 4 个，daemon 下 start/stop/status 3 个
**MCP 工具数**：27 个（阶段 6 结束 25，加 deploy → 26，加 record_physical_measurement → 27）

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

### 阶段 7：MCU 支持（部分完成）

已完成：
- `core/host.py`：`get_host` 增 `deploy.adapter=win → WinHost` 分支（`ae35bbf`）；优先级高于 `host_val`（WinHost 是本机 Windows 语义，不看 host）
- `tools/build_keil.py`：Keil UV4 build adapter（`345cde4`）
  - 自动从 `.uvprojx` 的 `<TargetName>` 读 target 列表（utf-8-sig / utf-8 / gbk 三编码兼容）
  - **成功判定双条件**：log 里 `0 Error(s)` + (`axf` mtime 变化 或 exit=0)。`UV4.exe` 返回码不可靠（同 PROGRESS §7-1 类问题），不能只看 exit code
  - 复用 `profile.raw["build"]["keil"]` 配置（uv4_path / project / target），不改 `profile.py`
- `tools/deploy.py` + `tools/deploy_keil.py`：deploy dispatcher + Keil flash adapter（`59b0af5`）
  - `rebuild=True` 默认先 build 再 flash；build 失败直接返回**不烧旧固件**
  - flash 走 `UV4.exe -f`，**实际读 `.uvoptx` 的 JLink 配置**，`.uvprojx` 里的 `UL2CM3` 是死字段
  - 成功判定：log 里 `Flash Load finished`；`Verify OK` 单独出现不算成功（缺 `Flash Load finished` 时按失败处理）
  - 真机验证：HC32L110C4UA + JLink V9，`Erase Done.Programming Done.Verify OK.` + `Flash Load finished`，板子自动运行
- `tools/measurement.py`：`record_physical_measurement` 工具（`f62e5ee`）
  - 8 种仪器：oscilloscope / multimeter / logic_analyzer / spectrum_analyzer / power_supply / current_probe / temperature / other
  - 请求态（`observed=""`）/ 结果态（`observed` 非空）双文件
  - task_id 有 → 落 `.aiflow/artifacts/<task_id>/measurement-NNN-{request,result}.md` + DB artifact 表
  - task_id 无 → 落 `.aiflow/measurements/<ts>-{request,result}-<slug>.md`，只落文件
  - **命名说明**：README §8 原名 `ask_user_for_reading`（文本读数），实测需求覆盖多种物理仪器，本实现改名 `record_physical_measurement`，语义严格扩展
- `profiles/hc32l110-demo.yaml`：HC32L110 + Keil + JLink 示例

Windows 侧环境：
- Python 3.12.10 官方版装 `E:\soltware\python\py3.12`（Store 版 3.14 SSL 损坏，已弃用）
- `SSL_CERT_FILE` 指向 `C:\Users\PC\.aiflow\cacert.pem`（venv 外稳定文件，见 §7-6）
- aiflow 源码通过 `git clone ssh://embedsky@192.168.31.189/home/embedsky/aiflow-bare.git` 同步（bare repo，不走 GitHub）

### 阶段 8：持续演进（核心项完成）

已完成：
- `tools/init.py` 项目类型识别（`7f116f3`）
  - 14 种类型：mcu-keil / mcu-iar / mcu-platformio / mcu-gcc / linux-arm / qt-cmake / qt-qmake / linux-generic-cmake / linux-arm-make / generic-make / python / node / rust / unknown
  - `ScanResult` 新增 `project_type` / `toolchain_hints` / `detected_files`，`build_system` 保留向后兼容
  - 按 type 预填 build.adapter / deploy.adapter / toolchain；MCU 项目自动生成 keil 配置块
- `doctor/checks.py` 项目识别 + 就绪检查（`1940a54`）
  - `DoctorReport` 新增 `project_recognition` / `ready` 两字段（无 profile 时保持原输出）
  - `=== Project Recognition ===` 显示项目类型、detected_files、targets（mcu-keil 时）
  - `=== Ready ===` 推导"能跑什么命令"、"还缺什么"
- `docs/multi-system.md`（`14e5625`）
  - 双系统/多项目/跨系统决策指南
  - 一项目一 profile 原则、不跨机器 MCP 的三条理由
- `core/skill.py` prompt 外置（`464a391`）
  - 只做 prompt 外置，不做 skill.yaml 的 allowed_tools / 验收标准 / 重试策略
  - `llm.py` 优先读 `skills/analyze_crash/prompt.md`，找不到 fallback 到内置
  - 改 prompt 不用改 Python 代码

不做（有合理理由，见 §5 + §6）：
- skill.yaml 完整框架：runner 一行不读，做了是死代码
- `feature_dev` 图：`debug_crash` + `deploy` 链已够
- `aiflow migrate`：全仓只有 version=1，无真实迁移场景
- 容器隔离测试工作区：个人使用不需要
- `push_mode: review`、SVN adapter：无环境，留接口不实现

**阶段 8 收尾时的判断**：aiflow 核心能力（Linux 部署 / MCU 烧写 / 物理测量 / 项目识别 / doctor 就绪检查 / skill prompt 外置）已完整。剩余项都是 nice-to-have，不是 must-have。**接下来应该由真实使用痛点驱动，而不是继续按 README 清单做。**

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

- [x] Windows PC 侧装 aiflow —— **2026-11-05 完成**（Python 3.12.10 官方版，`E:\soltware\python\py3.12`；Store 版 3.14 有 SSL 问题，弃用）
- [x] `tools/build_keil.py` —— **2026-11-05 完成**（commit `345cde4`）；`build_iar.py` **不做**（无 IAR 环境验证，README §9 "留接口不实现"原则）
- [x] `tools/deploy_keil.py` —— **2026-11-05 完成**（commit `59b0af5`，走 `UV4.exe -f` 复用 Keil 的 JLink 配置）；`deploy_openocd.py` / `debug_jlink.py` **不做**（Keil 的 -f 已覆盖，standalone 方案无收益）
- [x] `WinHost` 派发 —— **2026-11-05 完成**（commit `ae35bbf`，`deploy.adapter=win` → WinHost，优先级高于 host_val）；真机跨平台验证已由 Windows 侧 `aiflow build/deploy` 链路达成
- [x] `profiles/hc32l110-demo.yaml` —— **2026-11-05 完成**（HC32L110 + Keil + JLink 示例）；`stm32-demo.yaml` **推迟**（无 STM32 环境验证）
- [ ] `doctor/checks.py` 加 Windows 组检查 —— **推迟**（优先级低，Windows 侧 `aiflow --version` / `serve --check` 已能自检）
- [x] ~~CC 同时连两个 MCP Server（vm + win）~~ —— **2026-11-05 决策不做跨机器 MCP**。理由：MCP 是本地子进程 stdio 协议，跨机器需 `serve --http` 常驻 + 网络配置，收益小；工程实践上"一个项目 = 一个系统"，两个系统各配一份 `.mcp.json` 即可
- [x] ~~`ask_user_for_reading` 文本读数工具~~ —— **2026-11-05 实现为 `record_physical_measurement`**（commit `f62e5ee`，8 种仪器，README 原名在 §6 记录改名原因）

---

## 5. 阶段 8（持续演进）

- [x] 项目类型识别 —— **2026-11-05 完成**（commit `7f116f3`）。init 扩展到 14 种类型，`build_system` 保留向后兼容
- [x] doctor 项目识别 + 就绪检查 —— **2026-11-05 完成**（commit `1940a54`）。`=== Project Recognition ===` / `=== Ready ===` 两段
- [x] `docs/multi-system.md` —— **2026-11-05 完成**（commit `14e5625`）。双系统/多项目/跨系统决策指南
- [x] skill prompt 外置 —— **2026-11-05 完成**（commit `464a391`）。`skills/analyze_crash/prompt.md` + `core/skill.py`，llm.py 优先读 skill
- [x] ~~`feature_dev` 图~~ —— **不做**。`debug_crash` + `deploy` 链已够
- [x] ~~skill.yaml 完整框架~~ —— **不做**（见 §6-14）。runner 不消费 allowed_tools/验收/重试
- [x] ~~容器隔离测试工作区（D8）~~ —— **不做**。个人使用不需要
- [x] ~~`push_mode: review` 完整实现（Gerrit `refs/for/`）~~ —— **不做**。无 Gerrit 环境
- [x] ~~SVN adapter~~ —— **不做**。无 SVN 环境
- [x] ~~`aiflow migrate` 版本迁移~~ —— **不做**（见 §6-15）。全仓只有 version=1，无真实迁移场景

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

9. **README 附录 H.2 双 MCP Server 示例有 bug**：示例在同一份 `.mcp.json` 里放了 `/home/user/aiflow` 和 `C:\aiflow\` 两个不同系统的路径，同一台机器不可能同时拥有
   - MCP 是本地子进程 stdio 协议，**不能跨机器**；`AIFLOW_MCP_NAMESPACE` 是同一台机器上区分多个 aiflow 实例（如 WSL + Windows 原生），不是跨系统
   - **2026-11-05 已在 README H.2 加注记**（见本轮 README patch），不改 json 结构，只加说明

10. **README §8 阶段 7 的 `ask_user_for_reading` 改名**：实际实现为 `record_physical_measurement`
    - 原名只覆盖"文本读数"，实测需求是示波器/万用表/逻辑分析仪/频谱仪/电源/电流探头/温度等多仪器，改名准确表达语义
    - 语义严格扩展：包含原 `ask_user_for_reading` 的所有场景（"万用表读数"= `instrument=multimeter, observed="3.3V"`）

11. **MCP 工具数 25 → 27**：阶段 6 结束是 25；加 `deploy` → 26（commit `59b0af5`）；加 `record_physical_measurement` → 27（commit `f62e5ee`）
    - 每次加 tool 必须同步 3 处测试断言（`tests/contract/test_ping_cli_mcp.py` 的 `"N tool(s)"`、`tests/unit/test_mcp_namespace.py` 的 `== N`、`tests/unit/test_mcp_server.py` 的 `EXPECTED_TOOLS`）
    - 这是契约测试的本意（防误删/误加），不是技术债

12. **`tools/deploy.py` 阶段 1 从未实现**：README §8 阶段 1 写"`deploy` 是组合函数，调 `scp_put` + `ssh_run(restart)`"，但实际从未实现过（PROGRESS §2 阶段 1 只列了 ssh/build/telemetry）
    - 阶段 7 新增了 `deploy.py` dispatcher + `deploy_keil.py`，`deploy.adapter` 可派发
    - 未来补 `deploy_ssh.py`（Linux 侧 scp + restart）时可直接注册到 `deploy` 分类

13. **README §8 阶段 2 "aiflow doctor --project" 参数不存在**：实际参数是 `--profile <path>`
    - 代码行为正确（`--profile`），README §8 和 PROGRESS §8 接手第一步都写错
    - 不改 README（v2.1 定稿原则），此处记录备查
    - 用户实际用法：`aiflow doctor --profile .aiflow/profile.yaml`

14. **skills/ 完整框架未实现**：README §7.2 提到的 `skills/<name>/skill.yaml`（含 `allowed_tools` / 验收标准 / 重试策略）实际只做了 `prompt.md`
    - runner 一行都不读 skill.yaml，做了是死代码
    - 阶段 8 只做 prompt 外置（`skills/analyze_crash/prompt.md` + `core/skill.py`）
    - 未来真要消费 skill.yaml 时再做

15. **`aiflow migrate` 未实现**：README 附录 G 描述版本迁移，但全仓只有 version=1
    - `profile.py:95` / `policy.py:218` / `state.py` 都写死 1；`core/migrations/` 目录不存在
    - 现有的 `!= 1 raise` 就是"无迁移器则拒绝加载"的最小实现（符合 README 附录 G）
    - 真出现 version 1→2 升级场景时再做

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

6. **Windows Python `SSL_CERT_FILE` 必须指向 venv 外稳定文件**（阶段 7 环境部署时踩的坑）
   - 现象：Windows 官方 Python 3.12 首次安装后，`pip install` 报 `SSLError(SSL: WRONG_VERSION_NUMBER)`，但 curl / PowerShell 的 TLS 正常（走 schannel，不是 OpenSSL）
   - 根因：Python 3.12 找不到 `C:\Program Files\Common Files\SSL\cert.pem`，内部 fallback 到 Windows 证书存储时状态异常，报误导性错误
   - 修法：`pip install certifi` → 复制 `certifi` 的 `cacert.pem` 到 `C:\Users\PC\.aiflow\cacert.pem` → 设用户级环境变量 `SSL_CERT_FILE` 指向它 → 卸载 certifi（避免 venv 重建后路径失效）
   - **不要**把 `SSL_CERT_FILE` 指向 venv 内的 certifi 路径：venv 重建瞬间 certifi 还没装，pip 跑不了，死循环
   - Windows 侧每台新机器都要做一次，future 加进 `install.ps1` 或 `doctor` 检查项

7. **`profiles/rk3568-demo.yaml` 的 `root: .` 语义**（阶段 8 用 doctor 输出时发现）
   - 该 profile 在 `profiles/` 目录，`root: .` 解析成 `profiles/`（README §7.3 规则：相对 profile 所在目录）
   - `aiflow doctor --profile profiles/rk3568-demo.yaml` 显示 `Root: /home/embedsky/aiflow/profiles`
   - 示例 profile 的 `root: .` 是占位符，实际用户复制到项目里改，不是 bug
   - 如果直接拿 example 跑会误导（`detected_files: []` 因为 `profiles/` 下没有构建文件），未来可考虑改 `root: ..` 或加注释
   - 不阻塞，记录备查

---

## 8. 新对话接手第一步

```
1. 读 README.md（总纲）
2. 读本文件 docs/PROGRESS.md（进度 + 缺口）
3. cd ~/aiflow && source .venv/bin/activate
4. python -m pytest -q  # 确认 460 passed
5. aiflow serve --check  # 确认 27 tools
6. git log --oneline -10  # 看最近 commits
```

然后按 §3/§4/§5 的待办清单选择下一步。
