# Phase 4 backlog（按需）

> 层级：L2 backlog｜状态：P4-1~P4-9 已实现；P4-4 Linux/Windows 验收 PASS；P4-10 RAG 外挂包离线实现 + Linux/Windows 真实验收 PASS｜日期：2026-11-30
> 上位：`docs/BLUEPRINT.md` §6、`docs/STATUS.md` §7、`docs/PHASE3_REPORT.md`
> 原则：Phase 4 是**按需**能力；没有触发条件不启动。每个条目必须先回答“服务哪个阶段/角色/剧本”。

---

## 0. 触发条件（先看）

Phase 4 任一条目启动前，至少满足一项：

1. Phase 1-3 的真实使用中出现明确痛点（记录在 `IDEAS.md`/issue）；
2. 现有 CLI/角色能力无法在合理成本内解决；
3. 用户明确要求并确认成本/风险；
4. 有测试/评估证明收益 > 维护成本。

**不做**：自治 Agent 蜂群、多角色投票/协商、全自动写代码、全自动修复、互联网/Web 通用包。

---

## 1. 候选条目

### P4-1 只读本地看板 UI

- 现状：**✅ 已实现（2026-11-28）**；`aiflow dashboard --serve` 本地只读 HTTP（stdlib、仅 loopback、固定路由、无写接口）；文本/JSON/静态 HTML 保留。
- 增量：本地 Web 只读看板；读 state/events/handoffs；不控制 CC。
- 触发：多项目日常使用、需要一眼看阶段/待办。
- 风险：UI 过度；需保持只读、独立进程、崩了不影响流程。**已按最小范围控制**：单项目、无认证、仅本机。
- 前置：多项目注册表稳定（P2-1/P1-1）；多项目视图仍属 P4-8。
- 证据：`docs/PHASE4_P4-1_REPORT.md`、`tests/contract/test_dashboard_serve.py`。

### P4-2 角色/剧本/state UI 编辑器

- 现状：**✅ 后端 + 本地 UI 已实现（2026-11-28）**；`aiflow edit role|playbook|state` + `aiflow edit serve`（中文工作台、角色表单、剧本流程卡片拖拽/蛇形/缩放/全屏编排；loopback + token，preview/apply/rollback）。
- 增量：编辑角色/剧本/state；dry-run、版本、rollback；草稿不自动生效。
- 触发：角色/剧本数量增长、手改易错。
- 风险：变成通用 workflow DSL；必须“建议，不调度”。**本版只做资产编辑，不调度流程**。
- 前置：P4-1；schema 稳定。
- 证据：`docs/PHASE4_P4-2_REPORT.md`、`tests/contract/test_asset_edit.py`、`tests/contract/test_edit_server.py`。

### P4-3 测试自动化 runner

- 现状：**✅ 已实现（2026-11-28）**；`aiflow test run --script`，工具侧 sandbox、RLIMIT_CORE=0、超时杀进程组、test-run 归一化。POSIX 支持 `.py`/`.sh`/可执行文件；Windows 支持 `.py`/`.cmd`/`.bat`/`.exe`（`.sh` 拒绝）。
- 增量：沙箱执行 test-script、收集 test-run、超时/隔离/证据。**本版为 best-effort 隔离，不是强沙箱**。
- 触发：测试用例增多、手工运行成本高。Phase 3 34 例手工运行已触发。
- 风险：执行不可逆/环境污染；脚本限制在 vault/data//tmp，输出限制 allowed roots。
- 前置：P3-1；V-10 工具白名单。
- 证据：`docs/PHASE4_P4-3_REPORT.md`、`tests/contract/test_test_runner.py`；真实 34/34 冒烟。

### P4-4 内嵌 Python 运行时（绿色版）

- 现状：**✅ Linux + Windows 已实现/验收（2026-11-28）**；`scripts/bundle_runtime.sh` → python-build-standalone 3.11 + app + core 依赖 + `aiflow` 启动器；Linux 48MB 包；Windows HEAD `3f432f7` 重建包 11.3 #1~#7 全过、10 工具。测试基线见 `docs/STATUS.md` §3。
- 增量：python-build-standalone（Linux）/ Windows embeddable + site-packages + 启动脚本；完全不 pip。
- 触发：公司电脑无 Python/禁止装 Python。
- 风险：体积大、原生库/torch 需逐项验证；模型/大包分离。**本版只含 core，不含 RAG。**
- 前置：offline 审计（P3-8）；便携文档。
- 证据：`docs/PHASE4_P4-4_REPORT.md`、`tests/contract/test_portable_runtime.py`。

### P4-5 并行只读 agent（fan-out）

- 现状：**✅ 规划器 + 协议已实现（2026-11-28）**；`aiflow fanout plan` 生成有界只读 agent 分组；单 conductor 合并；不自动起 agent。
- 增量：并行只读分析（如多模块/多文档），仍由单一 conductor 汇总；预算/配额。
- 触发：大型项目分析耗时。
- 风险：token 爆炸、上下文污染；只读、有限并发、可取消。**本版用 max_agents/max_files 硬上限 + 默认跳过二进制/大文件。**
- 前置：角色评估基线（P3-11）；预算接线。
- 证据：`docs/PHASE4_P4-5_REPORT.md`、`tests/contract/test_fanout.py`、`docs/CONDUCTOR.md` §7.5。

### P4-6 Hooks 硬化安装

- 现状：**✅ 已实现并安装（2026-11-28）**；严格子 agent 模式（仅注册项目内生效）+ 策略/安装/卸载 + 34 条契约测试 + `/tmp` 端到端。
- 增量：opt-in 安装 PreToolUse write guard，硬拦子 agent 写公司项目；可卸载。
- 触发：真实公司项目需要硬零写入保证。
- 风险：Bash 仅 best-effort；主 CC 被信任；必须先 `/tmp` 验证。
- 前置：用户批准安装；P3-10 模板已由 P4-6 取代。
- 证据：`docs/PHASE4_REPORT.md`、`tests/contract/test_hooks_write_guard.py`。

### P4-7 记忆/决策检索增强

- 现状：**✅ 已实现（2026-11-28）**；`aiflow recall --project --query` 跨 vault 记忆（决策/需求/会话）、workspace knowledge/cases、references index；关键词 + anchors；不建 RAG。
- 增量：按 anchors 检索决策/案例；可选 RAG 本地索引；不默认大包。**本版不启用 RAG**。
- 触发：项目记忆增长、检索变慢。
- 风险：RAG 体积/隐私；默认关闭。**本版无新依赖、只读**。
- 前置：记忆写入（P2-7）；脱敏。
- 证据：`docs/PHASE4_P4-7_REPORT.md`、`tests/contract/test_recall.py`。

### P4-8 多项目看板 / Career 指标

- 现状：**✅ 已实现（2026-11-28）**；`aiflow dashboard --serve` 不带 `--project` → 多项目索引 + Career 计数；`/projects.json`、`/p/<name>`。
- 增量：多项目阶段/待办；Career 复盘完成率/能力地图覆盖。**本版只做阶段/待办 + Career 计数**。
- 触发：同时 2+ 项目。
- 风险：隐私/公司数据混用；按项目隔离。**已实现不暴露 code_root/路径、不返回 Career 正文**。
- 前置：P4-1；Career 完整（P2-4）。
- 证据：`docs/PHASE4_P4-8_REPORT.md`、`tests/contract/test_dashboard_multi.py`。

### P4-9 export/import 加密与审计

- 现状：**✅ 已实现（2026-11-28）**；`export --encrypt` / `import --decrypt`（AIFLOW-ENC1 AES-GCM）+ 本地 audit JSONL + `company purge --confirm`。
- 增量：导出加密、审计日志、company purge 二次确认。
- 触发：公司合规要求。
- 风险：密钥管理；不默认云同步。**本版口令由用户提供，不存口令；cryptography 可选依赖。**
- 前置：P3-6；合规需求。
- 证据：`docs/PHASE4_P4-9_REPORT.md`、`tests/contract/test_audit_crypto.py`。

### P4-10 RAG 绿色运行时外挂包

- 现状：**✅ 离线实现 + Linux/Windows 真实验收 PASS（2026-11-30）**；`rag_addon.py` + `runtime add-rag` + `bundle_rag_addon.sh` + 契约测试；runtime 48MB（Linux）/70MB（Windows）、addon 524MB/74 wheels（Linux）/436MB/73 wheels（Windows）、模型 1.3GB；106 页/164 块/1024 维，检索命中 C6 基线。Windows 首跑发现并修复 F1（绿色启动器 yaml 文件锁）与 F2（addon 漏 marker 依赖）；文档原命令安装、doctor、检索均通过。见 `docs/PHASE4_P4-10_REPORT.md`、`docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。
- 增量：`aiflow runtime add-rag` 安装/卸载/状态 + `scripts/bundle_rag_addon.sh`；独立 `-rag-addon-*-cp311-cpu` 包 + 单独 bge-m3 模型包；核心 runtime 不变。
- 缺口：现有 1.8G RAG 包是 cp310/`.venv` 路径；P4-4 cp311 绿色运行时无 RAG。
- 触发：公司电脑无 Python/禁 venv，且真实项目需要 datasheet RAG。
- 风险：2GB 依赖 + 2.2GB 模型；cp311 wheel 兼容性；首版 CPU-only、默认关闭、不自动下载。
- 前置：P4-4；用户确认联网构建。
- 证据：`docs/PHASE4_RAG_ADDON_PLAN.md`（测试计划 §5）；实现后补报告与契约测试。

---

## 2. 优先级建议

**P4-1~P4-9 均已实现（2026-11-28）**；原排序（P4-6 → P4-1 → P4-4 → P4-3 → 其余）只作历史记录，不再代表待启动队列。

当前真实残余（均按需，不默认启动）：

1. P4-10 RAG 绿色运行时外挂包：Linux + Windows 均已验收 PASS（F1/F2 已修；定向 148 passed；全量 1623 passed + 51 skipped, 0 failed，235.77s）。

P4-4 Windows 已于 2026-11-28 PASS（HEAD `3f432f7`，11.3 #1~#7）；最终 HEAD `35e41de` 重建包快速验证 10 工具；Windows 全量 1600 passed + 51 skipped，基线见 `docs/STATUS.md` §3。

（P3-11 tech_lead/mentor 独立评估已于 2026-11-28 完成，见 `docs/ROLE_EVAL_INDEPENDENT_2026-11-28.md` §4.5；不属 Phase 4。）

任何新条目仍须先满足 §0 触发条件；**不排序即不启动**；每项先写 ADR + 测试计划。

---

## 3. 与 Phase 3 残余的关系

- P3-10 hooks 模板 → P4-6 已取代并安装。
- P3-11 独立评估 → 持续任务（非 Phase 4 功能）。
- tester/manager 契约漂移 → 用契约测试/SKILL 固化（Phase 3 后续或 Phase 4 前置）。

---

_最后更新：2026-11-30｜P4-6 已实现/安装；P4-1/P4-8 看板、P4-3 test runner、P4-7 recall、P4-2 编辑后端+UI、P4-4 Linux+Windows runtime、P4-9 加密/审计、P4-5 fan-out、P4-10 RAG 外挂包（Linux + Windows 真实验收 PASS）已实现；其余 Phase 4 条目仍按需。_