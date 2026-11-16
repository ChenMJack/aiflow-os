> 📋 层级：L2 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-14
> **上位文件**：`docs/WHAT_IT_IS.md`（锚点）、`ARCHITECTURE.md`（红线与路线图）、`RESUME.md`（当前断点）。
> **本文件用途**：记录"项目整体处在哪个批次、每个 P0/P1/P2 条目的状态"。**当前这一轮做到哪**见 `RESUME.md`，本文件不重复。

---

## 0. 一句话状态

**批次 0（文档体系重构）完成 ｜ P0 已完成（12/12，组 A + 组 B + 组 C + 组 D 全部修复）。**

---

## 1. 批次状态机

> 批次定义见 `ARCHITECTURE.md` §8。**批次内未完成，不进入下一批次。**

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
| D-15 | 新增 `docs/ROADMAP.md`（发展路线） | ✅ | 完善路线 vs 发展路线区分 + 4 阶段 MVT + 4 层扩展模型 + hook 3 条边界 |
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

### 批次 P1：核心承诺接线（⬜ 未开始，P0 完成后进入）

**共同特征：不是 bug，是"文档承诺了但代码没执行"的功能。19 条。**

| # | 动作 | 状态 | 对应审计结论 |
|---|---|---|---|
| P1-1 ✅ | token 预算完全接线 | ✅ | G |
| P1-2 ✅ | `run_workflow_sync` 启动心跳线程 | ✅ | H |
| P1-3 | `fn(merged)` 用线程 + `join(timeout)` 包装 | ⬜ | I |
| P1-4 | `classify_symptom` 增加 schema 校验 + validate-repair-retry | ⬜ | W |
| P1-5 | `skills/classify_symptom/prompt.md` 增加多标签/unknown 规则 | ⬜ | AR |
| P1-6 | `_chunk_code_file` 升级为函数边界启发式或 tree-sitter | ⬜ | T |
| P1-7 | `embedder.get_model()` 改为模块级单例缓存 | ⬜ | R |
| P1-8 | `submit_gate` 调用 `gate.validate_answer` | ⬜ | R4-4 |
| P1-9 | `gate_type` 语义化（`collect_physical` 用 `hardware_anomaly`） | ⬜ | AP |
| P1-10 | `start_workflow` 创建任务前调 `workflow_requires` 校验 | ⬜ | AX |
| P1-11 | `daemon_loop` 吞异常改为记录 + `retry_count` 限制 | ⬜ | A / R3-4 |
| P1-12 | `retrieve.py` 的 RAG fallback 附加 `warnings` | ⬜ | S |
| P1-13 | `debug_jlink` 检查 `returncode`；不静默回退 `.uvprojx` 的 `<Device>` | ⬜ | AF / R7-4 |
| P1-14 | 所有工具失败信息携带"可恢复建议" | ⬜ | K / R3-5 |
| P1-15 | `CMakeAdapter.command` 去掉 `shell=True` 或 policy 检测 `;`/`&&`/`$()` | ⬜ | Y |
| P1-16 | `KeilAdapter` 成功判定：构建前删/改名旧日志，`axf_updated` 为空时不无条件信任 `returncode==0` | ⬜ | Z |
| P1-17 | `vision.analyze_image` 对 `evidence_quality` 做后置校验 | ⬜ | R7-7 |
| P1-18 | `classify_symptom` 增加评估集（≥100 条口语变体 + 负面样本） | ⬜ | R1-6 |
| P1-19 | `user_execute_script` 降级到人工前记录自动执行失败的 warnings | ⬜ | AM |

### 批次 P2：一致性与可维护性（⬜ 未开始，P1 完成后进入）

**20 条，见 `ARCHITECTURE.md` §8 批次 P2 表。本文件不重复。**

### 批次 2 之后：发展路线（见 `docs/ROADMAP.md`）

**P2 修完后不结束。** 发展路线（阶段 B / C / D / E，泛化 / 增强 / 组合 / 进化）见 `docs/ROADMAP.md`。当前 P0 阶段不读 ROADMAP，P2 快完成时才开始规划。**不要因为 ROADMAP 存在就"顺手多做"**。

---

## 2. 关键指标的当前真实值

> ⚠️ **本节是状态快照**（不是静态定义）。修任何 P 编号时，必须按 `CONVERSATION_RULES.md` R1.4.2 步骤 2.5 过一遍本节：测试通过数、P0/P1/P2 未修条数、无痕契约测试覆盖、契约执行覆盖率是否要跟着变？本表字面不含 P 编号，`grep "<P 编号>"` 扫不到它，只能靠主动检查。
>
> **这些数字是"当前真实值"，不是"目标值"。** 每次批次完成后更新。

| 指标 | 当前真实值 | 目标值 | 备注 |
|---|---|---|---|
| 测试通过数 | 779 | 随功能增长 | 以 `pytest -q` 的 `collected` 行为准 |
| MCP 工具数 | 33 | 分组后可能减少 | 以 `aiflow serve --check` 为准 |
| CLI 顶层子命令数 | 23 | 随功能增长 | 以 `aiflow --help` 为准 |
| **P0 未修条数** | **0** | **0** | 重启前清零 |
| **P1 未修条数** | **17** | **0** | P0 完成后清零 |
| **P2 未修条数** | **20** | **0** | P1 完成后清零 |
| **无痕契约测试覆盖** | **5 条** | **≥3 条** | T-1.1（init）/ T-1.2（doctor）/ T-1.3（clean）/ T-1.4（--db）/ T-1.5（.gitignore），全部 ✅ |
| **契约执行覆盖率** | **约 45%** | **100%** | `validate_answer` / `workflow_requires` / `evidence_quality` enforcement / `always_ask` 阻断（`token_used_delta` 已于 P1-1 接线） |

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
| 阶段 13（本地 RAG 与无痕架构） | ✅ RAG 体系与全局挂载 | 🟡 有 P1 未修 | `embedder` 无缓存、RAG 固定 50 行分块 |
| 阶段 15（动态调试器融入工作流） | ✅ 真机验证通过 | 🟡 有 P1 未修 | `evidence_quality` 无 enforcement、`snippets` 恒为空 |
| 阶段 16（意图解析重构与配置化） | ✅ 真机验证通过 | 🟡 有 P1 未修 | `classify_symptom` 无 schema 校验、无重试 |
| 阶段 14（全平台通用化生态） | ⬜ 未开始 | ⬜ 未开始 | IAR / OpenOCD 未做 |

**结论**：阶段 0~16 全部是"叙事完成"，但工程上 **P0 已全部清零（12/12）**，剩 **19 条 P1 + 20 条 P2** 未修。**新对话不得因为"阶段 16 已完成"就跳过 P1/P2。**

---

## 4. 环境状态（这台机器）

| 项 | 值 |
|---|---|
| 主开发环境 | Ubuntu 22.04（Python 3.10） |
| 目标板 | RK3568（IP: 192.168.31.220），HC32L110（通过 JLink 连 Windows） |
| Windows 侧 | `E:\aiflow\aiflow-git`（Python 3.12），已配置华为云镜像、ModelScope 模型库、UTF-8 终端环境 |
| 环境避坑 | 更新工具前必须先退出 CC，防止 `WinError 32` 占用；PowerShell 必须 `chcp 65001` 防乱码。详见 `docs/environment.md` §5。 |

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

> **本文件不再维护"技术债清单"和"待验证清单"的独立版本**——它们已全部转化为 AUDIT 的 P0/P1/P2 编号，见 `AUDIT.md` 和 `ARCHITECTURE.md` §8。
>
> 旧版 `PROGRESS.md` §3 的"技术债"和"待验证"内容，已映射如下：
> - `runner.py` 吞异常 → P1-11（A / R3-4）
> - Windows `sys.argv` 编码 → 未列入 P0/P1，属于"已知环境限制"，在 `docs/environment.md` §5 维护
> - 资源锁 heartbeat 未接入 → P1-2（H）✅ 已修复（2026-11-14）
> - 跨行 C/C++ 函数声明未索引 → P1-6（T）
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

_最后更新：2026-11-14｜P1-2 完成：§1 P1-2 行 ⬜→✅、§2 P1 未修 18→17、测试通过数 775→779（新增 `test_lock_heartbeat.py` 4 条）、§6 已知缺口映射 P1-2 加注已修复。上一版（P1-1）：§2 测试通过数 771→775；P1-1 行 ✅、P1 未修 19→18、契约覆盖率 40%→45%。历史改动：§2 和 §3 标题下加"⚠️ 本节是状态快照"提示，指向 `CONVERSATION_RULES.md` R1.4.2 步骤 2.5（语义扫描）——本表字面不含 P 编号，grep 扫不到，只能靠主动检查。§1 批次 P0 标题"🚧 进行中 11/12"→"✅ 已完成 12/12"；P0-6 / P0-12 行编号补 ✅ 前缀（与 P0-1~P0-11 格式对齐）；§2 测试通过数 771→775（P1-1 完成时新增 `test_token_budget_wiring.py` 3 条 + `test_token_budget_zero.py` 1 条）；**P1-1 完成**：§1 P1-1 行 ⬜→✅、§2 P1 未修 19→18、契约覆盖率约 40%→约 45%（备注移除 `token_used_delta`）；§3 结论文本"11 条 P0 + 19 条 P1"→"P0 已全部清零（12/12），剩 19 条 P1 + 20 条 P2"。**历史改动**：批次 0（文档体系重构）全部完成，D-1 ~ D-16 状态 ✅；P0 从 8 条扩为 11 条再补 P0-12 共 12 条；P1 从 14 条扩为 19 条；P2 从 16 条扩为 20 条；§4 环境避坑引用 `docs/environment.md`；§6 同步修正引用路径。_
