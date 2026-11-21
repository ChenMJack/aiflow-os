> 📋 层级：L2 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-19
> **上位文件**：`docs/WHAT_IT_IS.md`（锚点）、`ARCHITECTURE.md`（红线与路线图）、`RESUME.md`（当前断点）。
> **本文件用途**：记录"项目整体处在哪个批次、每个 P0/P1/P2 条目的状态"。**当前这一轮做到哪**见 `RESUME.md`，本文件不重复。
>
> **2026-11-19 阅读提示**：§1 的批次 0/P0/P1/P2 与 §5 案例是**历史记录**；当前主线是 `docs/ROUTE.md` 的 W0-W6。新对话不要按旧批次开工；本文件只用于查质量债/指标。

---

## 0. 一句话状态

**批次 0 完成 ｜ P0 12/12 ｜ P1 19/19 ｜ P2 20/20 ｜ W0-W5 完成 ｜ W6-1 diff、W6-2 薄适配器、W6-3 公司数据隔离、W6-4 case 复用完成 ｜ Stage B 三切片（TestTool Qt / upper_pc_sim3 Python / D86 IAR）均只加 profile 闭环 ｜ 见 `docs/ROUTE.md`。**

---

## 1. 批次状态机

> 批次定义见 `ARCHITECTURE.md` §8。**批次内未完成，不进入下一批次。**

### 路线 W0-W6（2026-11-19，当前主线）

> 权威定义见 `docs/ROUTE.md`。旧 P0/P1/P2 是质量债，不是当前主线。

| 阶段 | 内容 | 状态 |
|---|---|---|
| W0 | 文档 / 清理 / 三份真实 profile | 🟡 D8013 + HC32 profile 完成；Windows 残留已移工具侧备份；D500 profile pending（无设备） |
| W1 | D8013 Qt/Linux 闭环（kit/build/run/deploy/gdbserver/core） | ✅ 完成：build/run/deploy/debug/core/logs/dmesg 全部真机验证 |
| W2 | D500 IAR/LPC 闭环（IAR 7.3 / JLink / debug / serial） | 🟡 代码+单测完成；**D500 暂无设备**，真机 build/flash 暂缓；CMSIS 版本探测待做 |
| W3 | HC32 Keil 闭环（UV4 / JLink / serial / policy） | ✅ Windows 真机完成：UV4 0 Error(s)、JLink VerifyBin、COM17/9600 启动行；`--reset` 可选后续 |
| W4 | Profile v2 / adapter 契约 / capability / fallback | ✅ W4-1~4 完成（v2 契约 + D500 模板 + 选链外置 + adapter capability + brief/fallback） |
| W5 | evidence 模式 / 10 工具 / session ledger | ✅ W5-1（MCP 10 工具）、W5-2（evidence + ledger）、W5-3（P1-11/P1-19 + 无痕指引） |
| W6 | collect / env diff / 其他公司 / case 复用（可选） | 🟡 collect（W5-1）、diff（W6-1）、OpenOCD/ST-Link/PlatformIO 薄适配器（W6-2，mock）、公司数据隔离（W6-3）、case 复用（W6-4：save/list/show/search）完成；datasheet RAG/行业集可选 |
| Stage B | 泛化首个切片：新项目只改 profile | ✅ 2026-11-20 Check_Rk/TestTool：host/target build、deploy、service active、GUI 窗口；仅工具侧 profile + policy，无核心代码改动 |
| Stage B-2 | 第 2 切片：非 Qt 工具链（Windows Python） | ✅ 2026-11-21 upper_pc_sim3（HC32 上位机，PyQt5）：源码拷工具侧，只加 profile，brief/doctor/run --host 闭环，GUI 窗口证据；发现 `build.adapter: ""` 默认成 cmake（已由 G7 修复） |
| Stage B-3 | 第 3 切片：IAR/C 工具链（Windows） | ✅ 2026-11-21 D86（IAR 7.3 / LPC17xx / C）：拷 `V009` + 上级 `lib`/`Font`，只加 profile，brief/doctor/build 闭环（Errors: 0）；发现的 `deploy` 缺省默认 ssh 已由 G8 修复（T-5.43） |

### 批次 0：文档体系重构（✅ 已完成）

| # | 动作 | 状态 | 产出 |
|---|---|---|---|
| D-1 | 新增 `docs/WHAT_IT_IS.md`（L0 锚点） | ✅ | 宪法性定义，四块内容 |
| D-2 | 重写 `docs/VISION.md`（L0 终局） | ✅ | G1-G8 可测化，新增对齐表 |
| D-3 | 重写 `ARCHITECTURE.md`（L1 架构） | ✅ | 新增架构红线 + 设计原则 + 批次路线图 |
| D-4 | 重写 `CONVERSATION_RULES.md`（L1 宪法） | ✅ | 6 步接手 + R-Meta-4/5/6 + 红线速查 + R1.4 扫描驱动协议 |
| D-5 | 新增 `RESUME.md`（L2 断点） | ✅ | 中断恢复点模板 |
| D-6 | 重写 `docs/PROGRESS.md`（L2 状态） | ✅ | 本文件 |
| D-7 | 新增 `DECISIONS.md`（L3 ADR） | ✅ | 5 条核心决策初稿 |
| D-8 | 新增 `TESTING.md`（L3 验收） | ✅ | 6 类验收标准、30 条测试断言 |
| D-9 | 更新 `README.md`（契约修正） | ✅ | `--db` 默认值说明、`scp_put` 源路径约束、`start_workflow` 参数说明、§7 加 ROADMAP |
| D-10 | 更新 `CLAUDE.md`（签名对齐） | ✅ | `start_workflow` 参数名与 `mcp_server.py` 逐字对齐 |
| D-11 | 删除 `BOOTSTRAP.md` | ✅ | 内容已并入 `CONVERSATION_RULES.md` R1 |
| D-12 | 合并 `docs/adding-*.md` 为 `docs/extending.md` | ✅ | 三份合并为一份 |
| D-13 | 合并 `docs/multi-system.md` + `docs/env-and-testing.md` 为 `docs/environment.md` | ✅ | 两份合并为一份 |
| D-14 | `docs/DEEPSEEK_API_NOTES.md` 局部更新 | ✅ | 补实现状态列、P1-1 偏差说明 |
| D-15 | 新增 `docs/archive/ROADMAP.md`（发展路线） | ✅ | 完善路线 vs 发展路线区分 + 4 阶段 MVT + 4 层扩展模型 + hook 3 条边界 |
| D-16 | `CONVERSATION_RULES.md` R1.4 从"5 处清单"重写为"矩阵 + 扫描驱动协议 + 不改清单" | ✅ | `grep -rn "<P 编号>"` 覆盖所有散落标注 |

### 批次 P0：安全与正确性（✅ 已完成 12/12）

**共同特征：不修会导致设备损坏、代码污染、或安全漏洞。12 条，无内部依赖，可并行。**

| # | 动作 | 状态 | 对应审计结论 |
|---|---|---|---|
| P0-1 ✅ | `gdb_attach` 的 `process_name` 用 `shlex.quote` | ✅ | AD |
| P0-2 ✅ | `scp_put` 的 `startswith` 改为 `Path.is_relative_to()` | ✅ | AE |
| P0-3 ✅ | `apply_patch` 失败路径返回补偿信息；`_restore_applied_backup` 检查 `side_effects_started` | ✅ | AJ |
| P0-4 ✅ | `text_patch.apply_unified_diff` 改为两阶段（先全算后全写）；顺带修删除目标 `/dev/null`→`old_path` 的 path bug | ✅ | L |
| P0-5 ✅ | `deploy_ssh` 改为 scp 临时文件 + `ssh remote mv -f`（临时名每次唯一，防并发冲突；mv 失败返回 failure） | ✅ | X |
| P0-6 ✅ | `init` 删除 `.gitignore` 追加；`doctor` 删除 `pip config set` | ✅ | AS / AT |
| P0-7 ✅ | `retry_counts` key 改为 `(target, retry_kind)`（key 用 `f"{target}:{kind}"` 字符串；apply/build/verify 独立计数；`_retry_kind` 缺省 `"default"`） | ✅ | AK |
| P0-8 ✅ | `mcu_debug_crash.yaml` 的 `collect_physical` 移到 `verify` 之后 | ✅ | AU |
| P0-9 ✅ | `policy.check` 增加 `source_path` 校验 | ✅ | O |
| P0-10 ✅ | `ssh_run` 在 `policy.action == "ask"` 时返回 `policy_denied` | ✅ | AG |
| P0-11 ✅ | `deploy_ssh` 的 `target_dir` 用 `shlex.quote` 或改 SFTP | ✅ | AA |
| P0-12 ✅ | `default_project_policy_path` 无痕化（工具侧 `data/workspaces/<name>_<hash>/policy.yaml`） | ✅ | R4-2 补充 |

### 批次 P1：核心承诺接线（✅ 完成，19/19）

**共同特征：不是 bug，是"文档承诺了但代码没执行"的功能。19 条。**

| # | 动作 | 状态 | 对应审计结论 |
|---|---|---|---|
| P1-1 ✅ | token 预算完全接线 | ✅ | G |
| P1-2 ✅ | `run_workflow_sync` 启动心跳线程 | ✅ | H |
| P1-3 ✅ | `fn(merged)` 用线程 + `join(timeout)` 包装 | ✅ | I |
| P1-4 ✅ | `classify_symptom` 增加 schema 校验 + validate-repair-retry | ✅ | W |
| P1-5 ✅ | `skills/classify_symptom/prompt.md` 增加多标签/unknown 规则 | ✅ | AR |
| P1-6 ✅ | `_chunk_code_file` 升级为函数边界启发式或 tree-sitter | ✅ | T |
| P1-7 ✅ | `embedder.get_model()` 改为模块级单例缓存 | ✅ | R |
| P1-8 ✅ | `submit_gate` 调用 `gate.validate_answer` | ✅ | R4-4 |
| P1-9 ✅ | `gate_type` 语义化（`collect_physical` / `user_execute_script` 用 `gap_answer`，方案 G） | ✅ | AP |
| P1-10 ✅ | `start_workflow` 创建任务前调 `workflow_requires` 校验 | ✅ | AX |
| P1-11 ✅ | `daemon_loop` 吞异常改为记录 + 连续失败上限（max_failures，默认 5） | ✅ | A / R3-4 |
| P1-12 ✅ | `retrieve.py` 的 RAG fallback 附加 `warnings` | ✅ | S |
| P1-13 ✅ | `debug_jlink` 检查 `returncode`；不静默回退 `.uvprojx` 的 `<Device>` | ✅ | AF / R7-4 |
| P1-14 ✅ | 所有工具失败信息携带"可恢复建议"（make_failure 加 next_actions；build 6 处 / build_keil 9 处 / start_workflow 不存在时列可用 workflow） | ✅ | K / R3-5 |
| P1-15 ✅ | `CMakeAdapter.command` 去掉 `shell=True` + 元字符拒绝（多命令改用 steps） | ✅ | Y |
| P1-16 ✅ | `KeilAdapter` 成功判定：构建前删旧日志（`axf_updated` 为空时不再信任 returncode + 旧日志） | ✅ | Z |
| P1-17 ✅ | `vision.analyze_image` 对 `evidence_quality` 做后置校验 | ✅ | R7-7 |
| P1-18 ✅ | `classify_symptom` 增加评估集（≥100 条口语变体 + 负面样本） | ✅ | R1-6 |
| P1-19 ✅ | `user_execute_script` 降级到人工前记录自动执行失败的 warnings | ✅ | AM |

### 批次 P2：一致性与可维护性（✅ 20/20）

**20 条，逐条状态见 `ARCHITECTURE.md` §8 批次 P2 表。本文件不重复。**

### 批次 2 之后：发展路线（见 `docs/archive/ROADMAP.md`）

**P2 修完后不结束。** 发展路线（阶段 B / C / D / E，泛化 / 增强 / 组合 / 进化）见 `docs/archive/ROADMAP.md`。当前 P0 阶段不读 ROADMAP，P2 快完成时才开始规划。**不要因为 ROADMAP 存在就"顺手多做"**。

---

## 2. 关键指标的当前真实值

> ⚠️ **本节是状态快照**（不是静态定义）。修任何 P 编号时，必须按 `CONVERSATION_RULES.md` R1.4.2 步骤 2.5 过一遍本节：测试通过数、P0/P1/P2 未修条数、无痕契约测试覆盖、契约执行覆盖率是否要跟着变？本表字面不含 P 编号，`grep "<P 编号>"` 扫不到它，只能靠主动检查。
>
> **这些数字是"当前真实值"，不是"目标值"。** 每次批次完成后更新。

| 指标 | 当前真实值 | 目标值 | 备注 |
|---|---|---|---|
| 测试通过数 | Windows 1167（+3 skipped）；Linux 预计 1169（+1 skipped） | 随功能增长 | 以 `pytest -q` 为准；skipped 为 opt-in 真实 LLM 评估（P1-18）；P2-19 +4、P2-17 +4、P2-9 +4、P2-1 +3（删除 test_locks.py 2 条）、P2-4 +4、P2-18 +2、P2-10 +3、P2-15 +1、P2-13 +1、P2-2 +3、P2-3 +5、P2-7 +2、P2-8 +5、P2-11 +2、P2-16 +2、W6-4a +6、W6-4b +7、W6-4c +6、S1 +1、S2 +3、S3 +2、S4 +1、G1 +1、G2 +7、G3 +1、G4 +0、G5 +0、G6 +8、G7 +7、G8 +5 |
| MCP 工具数 | 10 | ≤10 | W5-1 已收敛；以 `aiflow serve --check` 为准 |
| CLI 顶层子命令数 | 36 | 随功能增长 | 以 `aiflow --help` 为准（W6-3 新增 `company`；W6-4a 新增 `case`） |
| 真实 profile | 2 / 3 | 3 | D8013 ✅（Linux 工具侧）；HC32 ✅（Windows 工具侧）；D500 v2 模板已就绪（`profiles/templates/d500-iar-v2.yaml`），真机 profile pending（无设备） |
| 核心文档数 | 21 | 稳定 | 根 8 + docs 13（含新增 5 份） |
| **P0 未修条数** | **0** | **0** | 重启前清零 |
| **P1 未修条数** | **0** | **0** | ✅ P1 全部清零 |
| **P2 未修条数** | **0** | **0** | P2-12/P2-6/P2-20/P2-19/P2-17/P2-9/P2-1/P2-4/P2-18/P2-10/P2-5/P2-14/P2-15/P2-13/P2-2/P2-3/P2-7/P2-8/P2-11/P2-16 全部完成 |
| **无痕契约测试覆盖** | **5 条** | **≥3 条** | T-1.1（init）/ T-1.2（doctor）/ T-1.3（clean）/ T-1.4（--db）/ T-1.5（.gitignore），全部 ✅ |
| **契约执行覆盖率** | **100%** | **100%** | `validate_answer`（P1-8）/ `workflow_requires`（P1-10）/ `token_used_delta`（P1-1）/ `always_ask` 阻断（P0-10）/ `evidence_quality` enforcement（P1-17）全部已接线 |
| **session ledger** | ✅ `ledger.jsonl` | 工具侧 | W5-2：tool/output_bytes/llm_tokens/retries；D8013 只读基线 4 calls/14,478B/0 tokens；W-5.4 autonomous 回放 10,113 tokens / +1 MCP call / +334B / 0 retries（到达 review gate）；S4 离线回放 6,361 tokens / sources=[] / retrieved 10；W1 历史对比仍不可数值化 |

---

## 3. 叙事完成 vs 工程完成：必须区分的两种"完成"

> ⚠️ **本节是状态快照**（不是静态定义）。修任何 P 编号时，必须按 `CONVERSATION_RULES.md` R1.4.2 步骤 2.5 过一遍本节：该 P 编号是否让某阶段的"工程完成"列从 🟡 变 ✅？结尾统计句"还有 N 条 P0/P1 未修"是否要改？本表字面不含 P 编号，`grep "<P 编号>"` 扫不到它，只能靠主动检查。
>
> **这是本文件最重要的一节。** 旧版 `PROGRESS.md` 把"阶段 15/16 真机验证通过"写成"✅ 已完成"，导致新对话以为"可以往下走了"。**错。** 真机演示通过 = "叙事完成"，不等于"工程完成"（P0/P1 全部修完 + 有测试断言）。

| 旧叙事 | 叙事完成 | 工程完成 | 差距 |
|---|---|---|---|
| 阶段 0~8（基础工具、配置、Git、MCU adapter） | ✅ | ✅ | 无明显差距 |
| 阶段 9~10（编排层 + 认知层骨架、Qt-Linux 闭环） | ✅ 端到端真机验证 | 🟡 有 P0/P1 未修 | `apply_patch` 失败不回滚、`text_patch` 非原子 |
| 阶段 11（MCU 闭环 + 认知增强） | ✅ CLI 全链路真机跑通 | 🟡 有 P0/P1 未修 | `gdb_attach` 命令注入、`debug_jlink` 不检查 returncode |
| 阶段 11.5（交互层驯化与零配置） | ✅ Windows 侧验证 | 🟡 有 P0 未修 | `init` 改 `.gitignore`、`doctor` 改 pip 配置 |
| 阶段 13（本地 RAG 与无痕架构） | ✅ RAG 体系与全局挂载 | ✅ 无 P1 阻塞 | RAG 分块按函数边界（P1-6 ✅）；embedder 单例缓存（P1-7 ✅） |
| 阶段 15（动态调试器融入工作流） | ✅ 真机验证通过 | ✅ 无 P1 阻塞 | `evidence_quality` 已 enforcement（P1-17 ✅）；`snippets` 恒为空属非 P1 缺口 |
| 阶段 16（意图解析重构与配置化） | ✅ 真机验证通过 | ✅ 无 P1 阻塞 | `classify_symptom` schema/重试/评估集均已补（P1-4/5/18 ✅） |
| 阶段 14（全平台通用化生态） | 🟡 部分开始 | 🟡 mock 完成 | IAR ✅；OpenOCD/ST-Link/PlatformIO 薄适配器 ✅（mock，真机后续）；pyocd 未做 |

**结论**：阶段 0~16 全部是"叙事完成"，工程上 **P0 12/12、P1 19/19 均已清零**，剩 **3 条 P2**（P2-12/P2-6/P2-20/P2-19/P2-17/P2-9/P2-1/P2-4/P2-18/P2-10/P2-5/P2-14/P2-15/P2-13/P2-2/P2-3/P2-7 已完成）。**新对话不得因为"阶段 16 已完成"就跳过 P2。**

**2026-11-19 更新**：当前主线改为 `docs/ROUTE.md` 的 W0-W6（D8013 → D500 IAR → HC32 Keil → 泛化 → 证据/Token）。P0/P1/P2 是质量债，不阻塞真实闭环；修 P 编号不改变 W 路线。

---

## 4. 环境状态（这台机器）

| 项 | 值 |
|---|---|
| 主开发环境 | Ubuntu 22.04（Python 3.10），192.168.31.66（旧 192.168.31.220） |
| 目标板 | RK3568 `192.168.31.172`（`main_application.service`，gdbserver 9.2）；HC32L110（Keil/JLink，Windows）；LPC1765（IAR/JLink，Windows） |
| Windows 侧 | `192.168.31.56`（DESKTOP-EHH195D，用户 PC）；旧 aiflow `E:\aiflow\aiflow-git`；Keil 工程 `E:\aiflow\test\wirelessLed`；IAR 工程 `E:\Temp_MJ\D500\main\V218`；IAR 7.3/9.2、Keil UV4 5.41、JLink V9.80 |
| 环境避坑 | D500 用 IAR 7.3（9.2 缺 `core_cmFunc.h`）；RK3568 core=apport/`LimitCORE=infinity`；Windows 优先 SSH key（凭据不落盘）；更新工具前退出 CC 防 `WinError 32`；PowerShell `chcp 65001` 防乱码。详见 `docs/environment.md` §0。 |

---

## 5. 曾经验证过的真实案例（保留为历史记录，不作为"已完成"的证明）

> **这些案例证明"链路曾经跑通过"，但**不证明**"工程上已完成"。它们的价值是：当 P0/P1 修完后，可以用同样的输入做回归验证。

### 案例 1：MCU 语义解析 + JLink 现场采集（阶段 15/16 时期）
- 输入：`--symptom "板子出问题了，好像死机卡住了"`（无日志）
- 链路：`classify_symptom` → `['mcu_dead']` → `debug_jlink`（Cortex-M0）→ 抓取 `PC = 00001E90, IPSR = 000 (NoException)` → LLM 推断"卡在 0x1E90 附近的忙等待轮询循环"
- **回归用途**：P1-4（`classify_symptom` schema 校验 + 重试）修完后，用同样输入验证不退化。

### 案例 2：Qt-Linux 改码闭环（阶段 9/10 时期）
- 链路：`collect_evidence` → `retrieve_context` → `analyze_crash` → `propose_fix` → `review_diff`(gate) → `apply_patch` → `build_x86` → `build_cross` → `deploy` → `verify`
- **回归用途**：P0-3（`apply_patch` 补偿）、P0-4（`text_patch` 原子性）、P0-5（`deploy_ssh` 原子性）修完后，用同样链路验证不退化。

---

## 6. 已知缺口：全部对接 AUDIT 编号，不另起一套

> **本文件不再维护"技术债清单"和"待验证清单"的独立版本**——它们已全部转化为 AUDIT 的 P0/P1/P2 编号，见 `docs/archive/AUDIT.md` 和 `ARCHITECTURE.md` §8。
>
> 旧版 `PROGRESS.md` §3 的"技术债"和"待验证"内容，已映射如下：
> - `runner.py` 吞异常 → P1-11（A / R3-4）
> - Windows `sys.argv` 编码 → 未列入 P0/P1，属于"已知环境限制"，在 `docs/environment.md` §5 维护
> - 资源锁 heartbeat 未接入 → P1-2（H）✅ 已修复（2026-11-14）
> - 跨行 C/C++ 函数声明未索引 → P1-6（T）✅ 已修复（2026-11-20，函数边界分块）
> - Datasheet RAG 准确率待评估 → P2 之后单独评估，不列入 P0/P1
> - 视觉分析多图联动 → P2 之后单独评估，不列入 P0/P1

**新对话若要查"还有什么没做"，只看 `ARCHITECTURE.md` §8 的批次表。不要相信任何其他"待办清单"。**

---

## 7. 更新纪律

- **每次批次状态变化时更新**（不是每轮对话）。
- **当前这一轮的断点**由 `RESUME.md` 维护，本文件不重复。
- **数字必须真实**：测试数、P0/P1/P2 未修条数、契约执行覆盖率，每次更新时重新核对，不用估算值。
- **不得把"叙事完成"写成"工程完成"**，见 §3。

---

_最后更新：2026-11-20｜G4 Windows 测试可移植性（POSIX-only skip + tmp_path/Path）；1149 passed + 1 skipped；Windows 预期 1144 passed + 6 skipped。上一版：G3。_
