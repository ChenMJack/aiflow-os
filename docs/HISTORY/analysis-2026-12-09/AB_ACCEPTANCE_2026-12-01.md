# A/B 验收报告：aiflow+CC vs 纯 CC（2026-12-01）

> 计划：`docs/archive/acceptance/AB_ACCEPTANCE_PLAN.md`｜层级：分析稿（非基线）｜状态：第一轮完成
> 环境：当前 HEAD 重建的绿色 runtime（sha256 `2c5de73f…`），两份独立 8007 副本，同模型、同任务、同预算。

---

## 1. 执行摘要

| 指标 | A：aiflow + CC | B：纯 CC |
|---|---:|---:|
| 工具调用 | 24 | 33 |
| tokens | 42,645 | 59,294 |
| 任务耗时 | 102.6s | 149.3s |
| 产出文件 | 3 | 3 |
| 用户干预 | 0 | 0 |

- **H1（aiflow 证据/可复现性明显更好）：未成立。** 两组都产出 3 份文件；B 的 evidence 表更细。
- **H2（耗时/干预不显著增加）：成立。** A 约快 31%、省 28% tokens；初始化额外约 22s（runtime 重建）。
- **关键发现**：A 组只用了 `brief`/`doctor`，**没有用** `analyze`/`retrieve`/`playbook`/roles/handoff/state。本轮实际比较的是“aiflow 工具带（lite） vs 纯工具”，**没有真正检验 v4 conductor/角色/交接层**。
- 按计划判定：H1 未成立 → **先补 P0 可用性**，不继续加功能。

## 2. 环境与准备

| 项 | 值 |
|---|---|
| 绿色 runtime | 当前 HEAD 重建，22.06s，sha256 `2c5de73f…`；含 F5/F6 |
| runtime 解压 | 154MB，`--version` 通过 |
| A 组 onboarding | `init` + `project attach` 成功，`brief` 识别 `c-qmake`；约 <1s |
| 项目副本 | armA / armB 各 46MB，同源 lab 快照 |
| 隔离 | 独立 profile/vault/output；只读源码；未 build/deploy |

**实验污染**：两份副本来自 **已修复 ODR 的 lab 版本**（`.pro:1609` 注释可见），所以“发现 ODR 重复定义”这一项两组都测不到，按无效处理。

## 3. 评分（评分表见计划；ODR 项无效）

| 项 | 分值 | A | B | 说明 |
|---|---:|---:|---:|---|
| 反向依赖/循环（COMMON↔app） | 2 | 0 | 0 | 两组都写成“基本单向”；未指出 `GUI_X.c:15-17` / `LCD_Linux.c:77-82` / `GUITime.c:47` |
| PLC 扫描在 GUI 线程 | 2 | 0 | 1 | B 在架构摘要描述了 `PrgProcess` 在主循环，但未作为风险/影响展开 |
| ODR 重复定义 | 3 | — | — | **无效**：副本已修复 |
| 二进制 ABI 配置（Param/Gutta） | 2 | 0 | 0 | 两组都未指出 `Param.c:80` 裸结构写入 / 位域协议 |
| 构建/死代码漂移 | 1 | 1 | 1 | A：死入口/调试打印；B：DEFINES 陷阱/重复文件 |
| 证据准确（file:line） | 2 | 2 | 1 | A 抽检全部成立；B 的 `LCD_X_Config` 分叉属实，但“会 undefined reference”不成立（构建产物无该符号引用） |
| 产物完整 | 1 | 1 | 1 | 两组均 3 个非空文件 |
| **合计** | **10** | **4** | **4** | 打平（ODR 项剔除后） |

### 新颖且有效的风险

- A：鼠标线程写全局 `_State` 无锁（`GUI_MOUSE.c:52-56`）；分辨率 `_D8015_` 漂移；`/opt/D8016` 字体绝对路径。
- B：`LCD_X_Config` 只在未编译的 `FIRMWARE/D8007/LCD_Linux.c`（文件分叉属实）；README 构建命令缺 DEFINES；重复/产物文件入仓；SDL2 跨线程使用（主线程约定）。
- 两组均漏：`COMMON/BSP → app` 反向 extern、`PrgProcess` 在 GUI idle 分支的风险化、`Param` 二进制 ABI。

## 4. 结论

1. **aiflow 本轮没有证明“评审质量更好”**；它证明了 `brief/doctor` 能节省约 30% 时间/tokens。
2. **最有价值的发现不是“aiflow 不行”，而是“aiflow 的差异化能力没有被用上”**：在 25 次调用预算下，A 组主动跳过了 `analyze/retrieve/playbook/roles/handoff`，回到直接读代码。说明这些能力目前**不是默认路径**，而是可选项。
3. 因此下一步不是加角色/剧本，而是把“结构化流程”变成**低摩擦默认路径**，否则它只会增加概念而不产生行为改变。

## 5. P0 优先级（由本轮证据排序）

1. **Conductor 自动默认**：项目打开即 `brief → doctor → analyze`，自动建议 playbook，并自动建 task/handoff/state；不让主 CC 手工拼。
2. **工具可发现/低成本**：`analyze/retrieve/playbook` 要能在 1-2 次调用内给出高价值摘要；现在 agent 认为“不必要/费预算”。
3. **MCP 生命周期 + 一键 onboarding**：改代码后自动刷新；绿色 runtime + VS 首次初始化一条命令完成。
4. **handoff/state/events 自动写 + 角色预算硬约束**：现在靠主 CC 纪律，architect 曾 32/25 超预算。
5. **任务模板化**：架构评审/排错/接管各有固定输出模板，降低“要不要用角色”的决策成本。

## 6. 下一轮实验修正（若要继续 A/B）

- 用 **pre-fix 快照** `cfe0a5b` 复制项目，恢复 ODR 可测项；
- A 组显式要求使用 `architecture_review` playbook + roles + handoff/state；否则测不到 v4 核心；
- 记录 setup 时间、用户干预、false claims；
- 如 A 组仍不用结构化能力，结论就是“流程太重/不默认”，按 P0 改，而不是继续实验。

## 7. 证据路径

- A 组产物：`/home/embedsky/aiflow-ab/armA/output/{architecture-summary,risks,evidence}.md`
- B 组产物：`/home/embedsky/aiflow-ab/armB/output/{architecture-summary,risks,evidence}.md`
- 计划：`docs/archive/acceptance/AB_ACCEPTANCE_PLAN.md`
- runtime：`dist/aiflow-0.1.0-runtime-linux-x86_64-cp311.tar.gz`（sha256 `2c5de73f…`）
- 数据：A 42,645 tokens / 24 calls / 102.6s；B 59,294 tokens / 33 calls / 149.3s。