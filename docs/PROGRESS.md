> 📋 层级：L3 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-06

# aiflow 开发进度（跨对话交接）

> **本文件用途**：记录"现在做到哪、还缺什么、接手时要注意什么"。架构、目标、路线见 `ARCHITECTURE.md`。使用和契约见 `README.md`。
> **最后更新**：2026-11-06，阶段 11 进行中：串口采集打通、MCU 11 节点骨架就位、auto 自动选链接入、资源锁接入、双轨清理完成。测试 660。

---

## 0. 当前状态速览

### 阶段完成度

| 阶段 | 内容 | 状态 | 关键 commit |
|---|---|---|---|
| 0 | 骨架 + 最小安全闸门 | ✅ | `afe7793` |
| 1 | 垂直切片（ssh/scp/build/logs） | ✅ | `e1ca549` |
| 2 | doctor/init/redact | ✅ | `57ad038` |
| 3 | 图 + LLM + 异步任务 | ✅ | `38143cb` |
| 4 | Git 链路 + policy 三档 | ✅ | `4d43eb8` |
| 5 | 观测 + summary | ✅ | `82724d8` |
| 6 | daemon / offline / 多 namespace / 资源锁 | ✅ | `ccb4a0c` / `a857a88` / `254de13` / `e6e0c72` |
| 7 | MCU（WinHost / build_keil / deploy_keil / measurement） | ✅ 核心 | `ae35bbf` / `345cde4` / `59b0af5` / `f62e5ee` |
| 8 | 项目识别 / doctor 就绪 / multi-system / skill prompt 外置 | ✅ 核心 | `7f116f3` / `1940a54` / `14e5625` / `464a391` |
| **9** | **编排层 + 认知层骨架** | ✅ | `addaace`…`b473d27` |
| **10** | **Qt-Linux 完整闭环** | ✅ 端到端真机验证成功 | `24fbb3b`…`532dfdd` |
| **11** | **MCU 闭环 + 认知增强** | 🟡 **进行中**（串口/MCU骨架/选链/锁 已通） | `be2f92d`…`f54e737` |
| **12** | **通用化 + 沉淀** | ⬜ 未开始 | — |

### 关键数字

- **测试**：663 passed，0 failed
- **MCP 工具**：29 个
- **CLI 子命令**：23 个顶层（policy 下 4 个、daemon 下 3 个）
- **项目类型**：14 种（`aiflow init` 识别）

### 阶段 9 完成情况

**代码全部完成**（测试 532 passed），§8 九项任务均落地：

- `core/project_knowledge.py` / `cognition/analyze.py` / `cognition/retrieve.py`
- `core/workflow_engine.py`（注册/YAML/选链）+ `workflows/qt_debug_crash.yaml`（12 节点）
- `nodes/`（4 老节点 + qt 真 retrieve 节点 + 7 骨架节点）+ `runner` 接 engine + token_budget 刹车
- MCP 29 工具、CLI `analyze`/`retrieve`

**真机验收已完成**（2026-11-06，两个真实项目，副本测完即删，未碰原目录）：
- `/opt/App/Tool_App`（67 文件 Qt）：980 符号（小项目真实上限）；`retrieve` 精确命中类定义/实现/声明
- `/opt/App/Temp/V023b`（1870 文件 C，分层布局）：**9908 符号**；`retrieve` 精确命中，0.45s
- 过程中发现并修复 3 个真实问题：`write_paths` 为空崩溃、符号提取盲区（类内声明/构造初始化列表/枚举注释吞值）、`init` 子目录识别
- 遗留限制：跨行函数声明仍靠单行正则，彻底解决留阶段 10 评估 ctags

### 阶段 10 完成情况

**端到端整链真机验证成功**（测试 638 passed）。qt_debug_crash 12 节点全部真实现：

- 10a apply_patch：unified diff + workspace 检查 + `git apply --recount --check` 预验 + no-op 检测
- 10b build_x86/build_cross：复用 dispatcher；失败抛异常，不部署坏构建
- 10c verify：crash pattern（含 Segmentation fault / status=11/SEGV / 中文段错误）+ 中文 bigram 软信号；
  **只看 deploy 后新日志**（deploy 记录板子本地时间作 since）
- 10d propose_fix：真调 DS（Beta 前缀续写），合并 retrieve+locate 两轮检索结果；gate 展示 diff
- deploy（ssh adapter 新实现，artifact 从 build_cross 显式传递）/ summarize（qt 结构化摘要）/ locate（llm_causes 二次检索）
- 10e doctor 交叉工具链自动探测；llm.py 适配 deepseek-flash（见 `docs/DEEPSEEK_API_NOTES.md`）
- 新增 `build_qmake` / `deploy_ssh` adapter（此前 init 承诺 qmake/ssh 但无实现）

**真机端到端实录**（2026-11-06，bug-demo 空配置越界 bug，RK3568 + deepseek-flash）：
collect→retrieve→analyze(661 token)→locate→propose_fix→review_diff gate→apply→build_cross→deploy→verify(通过)→summarize，
**status=succeeded**，token 2013，用户仅 1 次 gate 决策。DS 生成正确根因修复（`lines.empty()` 检查），verify 确认崩溃消失。

**端到端 + B 系列暴露并修复的 15 个真机问题**（mock 全绿也发现不了）：
init 承诺 qmake/ssh 无实现、crash pattern 漏 Segmentation fault 全称、漏 systemd status=11/SEGV、
service 名取不到、propose_fix 不吃 locate 结果、patch 行号不准（--recount）、no-op patch 放行、
build 产物没传给 deploy、verify 拉历史日志误判、时区差 8 小时、_board_now 挂错装饰器、基线恢复脚本格式、registry 注册测试盲区、**回退不还原工作区（B3）**、**apply_patch 失败静默继续（B3）**。

**已知缺口**（见 §3.3）：deploy/verify 失败暂未接入回退循环（build/apply 已接）；其余已补。

### 下一步是什么

**阶段 11：MCU 完整闭环 + 认知增强**（详见 `ARCHITECTURE.md` §8）：
- MCU 链路：串口/RTT 采集、JLink 断点脚本、mcu_debug_crash.yaml
- 向量检索（含中文 query，解决 retrieve 中文限制）
- 物理证据视觉闭环（拍照/截图→DS 视觉，`docs/VISION.md` §2 C/D 类）
- （B 系列已完成：时间本地化+环境画像、token_budget 接 profile、on_fail 回退循环）

**先读 `ARCHITECTURE.md` 理解"为什么"，再读 `docs/VISION.md` 了解终局，再读本文了解"现在到哪"。**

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
| 演练沙盒 | `~/tmp/merge-demo`（**不要在 ~/aiflow 里跑 git reset --hard**） |
| aiflow 源码仓库 | `~/aiflow`（**禁止在上面演练 git 冲突**） |
| Windows 侧 aiflow | `E:\aiflow\aiflow-git`，通过 `git clone ssh://embedsky@192.168.31.189/home/embedsky/aiflow-bare.git` 同步 |
| Windows Python | 3.12.10 官方版 `E:\soltware\python\py3.12`（Store 版 3.14 SSL 损坏，已弃用） |
| Windows SSL_CERT_FILE | `C:\Users\PC\.aiflow\cacert.pem`（venv 外稳定文件，见 §3-6） |


> ⚠️ **所有 Python 命令必须在 `.venv` 激活后执行**（提示符前有 `(.venv)`）。
> 未激活会：`ModuleNotFoundError`（找不到 aiflow 包） / `PEP 668` 拒绝 pip 安装 / `aiflow` 命令找不到。
> 激活命令：`source ~/aiflow/.venv/bin/activate`

### ⚠️ 板子特殊设置（一次性）

RK3568 出厂镜像把 `/root` 属主设成 `1001:spi`、权限 `775`，会导致 SSH 拒绝公钥。**已修复**：

```
chown root:root /root && chmod 700 /root
chown -R root:root /root/.ssh && chmod 700 /root/.ssh && chmod 600 /root/.ssh/authorized_keys
```

新板子第一次接入时必须先跑一次，或者靠 `aiflow doctor --target` 检测出来。

---

## 2. 遗留待办（阶段 7-8 中明确推迟的项）

这些是**故意不做**的，不是遗漏。何时做见备注。

| 项 | 状态 | 何时做 |
|---|---|---|
| `build_iar.py` | 不做 | 有 IAR 环境验证时 |
| `deploy_openocd.py` / `debug_jlink.py` standalone | 不做 | Keil 的 `UV4.exe -f` 已覆盖烧写；standalone 无收益 |
| `doctor/checks.py` Windows 组检查 | 推迟 | Windows 侧 `aiflow --version` / `serve --check` 已能自检，优先级低 |
| `profiles/stm32-demo.yaml` | 推迟 | 无 STM32 环境验证 |
| 跨机器 MCP（`serve --http`） | 不做 | 工程实践"一个项目 = 一个系统"，两系统各配 `.mcp.json`（见 `docs/multi-system.md`） |
| skill.yaml 完整框架（allowed_tools / 验收 / 重试） | 不做 | runner 一行不读；做了是死代码 |
| `feature_dev` 图 | 不做 | `debug_crash` + `deploy` 链已够；阶段 10-11 完成后评估 |
| `aiflow migrate` | 不做 | 全仓只有 version=1，无迁移场景 |
| 容器隔离测试工作区（D8） | 不做 | 阶段 12 再说 |
| `push_mode: review` / SVN adapter | 不做 | 无环境，留接口 |

**阶段 9-12 的新待办见 `ARCHITECTURE.md` §8。**

---

## 3. 已知缺口与瑕疵

### 3.1 文档缺口（老 README v2.1 与实际不符的地方）

> README v3.0 已重写，以下问题大部分已消失，仅作历史参考。

1. **MCP SDK 实际是 2.3.0**（老 README 按 1.x 写，类名 `MCPServer` 不是 `FastMCP`）
2. **`make_failure` 补齐了 `policy_decision` 参数**（老 README §5.1 未明说）
3. **`profile.workspace.write_paths` 加载时绝对化**（老 README §5.6 说相对 repo path）
4. **`analyze_crash` artifact type 从 `summary` 改为 `analysis`**
5. **runner 节点协议**：`fn(state_dict) -> dict`，返回 `{"_gate": ...}` 触发 gate，`{}` 表示已答跳过
6. **CLI 子命令数**：实际 21 个顶层（老 README §1.3 只列 3 个）
7. **MCP 工具数**：实际 29 个（老 README §6.1 列 6 个）
8. **老 README §5.3 `resource_locks` 建表语句重复**：`resource_id TEXT PRIMARY KEY` 出现两次（**代码正确，README 笔误**，README v3.0 已修）
9. **老 README 附录 H.2 双 MCP Server 示例有 bug**：同一份 `.mcp.json` 放两个不同系统的路径不可能（README v3.0 已加注记）
10. **`ask_user_for_reading` 改名为 `record_physical_measurement`**：原名只覆盖"文本读数"，实测需求覆盖 8 种物理仪器
11. **MCP 工具数 25 → 27**：加 `deploy` → 26、加 `record_physical_measurement` → 27；每次加 tool 必须同步 3 处测试断言
12. **`tools/deploy.py` 阶段 1 从未实现**：老 README §8 阶段 1 说"`deploy` 是组合函数"，实际阶段 7 才新增 dispatcher + `deploy_keil`
13. **`aiflow doctor --project` 参数不存在**：实际是 `--profile <path>`（README v3.0 已修）
14. **skills/ 完整框架未实现**：只做 `prompt.md`，没做 `skill.yaml`
15. **`aiflow migrate` 未实现**：全仓只有 version=1

### 3.2 已知小瑕疵（不阻塞）

1. ~~`git_push` 返回的 `data.branch` 空串~~ —— **已修**（227/242/261 行用 `git rev-parse --abbrev-ref HEAD` 回填）
2. `aiflow task-logs` 遇到 DB 有记录但磁盘文件丢失时显示 `(file missing on disk)`，可考虑加 `--prune-missing`
3. ~~`_WORKFLOWS` daemon 热加载~~ —— **已覆盖**（daemon 每轮 `poll_once` 调 `run_workflow_sync`，改 workflow 需重启 daemon）
4. `test_runner.py` 里 `test_success_auto_writes_summary_artifact` 断言 `finished_at is not None`（旧 DB 里的历史数据不受影响）
5. ~~`acquire_lock` 竞态~~ —— **已修**（`e6e0c72`，`BEGIN IMMEDIATE` + UPSERT 原子化 + WAL + busy_timeout，6 个并发测试）
6. **Windows Python `SSL_CERT_FILE` 必须指向 venv 外稳定文件**：官方 3.12 首次安装后 pip 报 `SSLError(WRONG_VERSION_NUMBER)`，修法见 `C:\Users\PC\.aiflow\cacert.pem`；每台新 Windows 机器都要做一次
7. **`profiles/rk3568-demo.yaml` 的 `root: .` 语义**：示例 profile 在 `profiles/` 目录，`root: .` 解析成 `profiles/` 而不是 `~/aiflow`；用户复制到真实项目时改 `root: ..`。不是 bug，但直接拿 example 跑会误导


---

### 3.3 已知的"文档 vs 实现"落差（可能在阶段 9-12 中解决）

> 2026-11-06 更新：本轮通过代码 + 文档核对，补充新缺口，修订旧条目。以代码为真相（R19）。

- **🔴 `select_workflow` 是死代码**：`workflow_engine.select_workflow` 全仓无调用点；"CC 一句话 → aiflow 自动选链"目前不存在，入口仍必须由 CC 显式传 workflow_name。违反 ARCHITECTURE §5.2 承诺
- **🔴 选链假成功**：`_SELECT_RULES` 承诺 `debug_crash + mcu- → mcu_debug_crash`，但 `workflows/mcu_debug_crash.yaml` 不存在；`get_workflow()` 返回 None 被 `runner` 当 succeeded 处理。阻塞阶段 11，必须先堵
- **workflow 双轨现状**：`debug_crash` 已被 `qt_debug_crash` 替代，旧 `_WORKFLOWS` + `graphs/debug_crash.py` 是薄壳可删；`git_merge` 未迁 YAML，永远落回旧 dict（不携带 `requires/gates/locks`）
- **资源锁仍是死 API**：`state.acquire_lock` / `release_lock` / `heartbeat` 实现完整，但 `runner.py` / `workflow_engine.py` / `cli.py` 零调用；`daemon` 只调 `recover_running_tasks`。后果：阶段 11 的 JLink 争用会真发生
- **failed 路径无 summary / traceback 丢失**：`runner.py` 只有 succeeded 才写 summary；failed 时 `error` 只存 `str(e)`，丢 traceback。建议：failed 也生成"试过哪些假设"的失败摘要
- **R29 违规点**：`runner.py` 里 `except Exception: pass` 吞 summary 异常，应精确捕获
- **新 workflow 系统无文档**：`docs/adding-a-graph.md` 教的是旧 `_WORKFLOWS` 方式，新 YAML 系统缺操作文档
- **token 预算来源偏差**：实际读 `profile.raw.token_budget`，ARCHITECTURE §7.3 写的是 policy。已拍板以代码为准（改文档）。另有缺口：缺"单次 LLM 调用前预估"
- **daemon 模式从未真机跑过**：命令+单测存在，但真实任务通过 daemon 跑通从未验证
- **跨行 C/C++ 函数声明未索引**：跨行声明仍未索引，彻底解决留阶段 11 评估 ctags
- **失败回退循环（on_fail）**：deploy/verify 失败仍直接 failed，接入留阶段 11
- **物理证据只到填表**：无"拍照/截图 → DS 视觉分析 → 结构化结论"闭环；阶段 11 补
- **证据采集未抽象成节点族**：现在只有 `collect_evidence` 单节点；阶段 11 补

## 4. 新对话接手第一步

**严格按 `BOOTSTRAP.md` §1 的顺序读完必读文档。**

**环境自检**：

```bash
cd ~/aiflow && source .venv/bin/activate
./scripts/health_check.sh  # 全 PASS
git log --oneline -5       # 看最近 commits
```

**然后**：

- 按 `BOOTSTRAP.md` §2 复述并确认待办
- 按 `ARCHITECTURE.md` §8 "阶段 11" 或用户当次指定任务开始开发

**不要**：

- ❌ 按老 README v2.1 的"8 阶段路线"做事（已作废）
- ❌ 凭"我理解了"跳过 `BOOTSTRAP.md`
- ❌ 在 `~/aiflow` 上跑 `git reset --hard` / `git merge` 演练
