# A/B 验收第二轮：aiflow + CC vs 纯 CC（2026-12-02）

> 计划：`docs/archive/acceptance/AB_ACCEPTANCE_PLAN.md`｜第一轮：`docs/analysis/AB_ACCEPTANCE_2026-12-01.md`
> 层级：分析稿（非基线）｜状态：第二轮完成
> 目的：修正第一轮“A 组没用结构化能力”的问题，验证 conductor/roles/handoff 是否带来质量增益、以及耗时是否可接受。

---

## 1. 执行摘要

| 指标 | A：aiflow + CC | B：纯 CC |
|---|---:|---:|
| 模型 | 同会话默认子 agent | 同会话默认子 agent |
| tokens | 88,522 | 67,992 |
| 工具调用 | 31 | 30 |
| 任务耗时 | 202.4s（3.4 min） | 127.6s（2.1 min） |
| 用户干预 | 0 | 0 |
| 交付文件 | 3（另有 6 份 handoff） | 3 |
| 评分（预定表） | **6/10** | **3/10** |

- **H1（质量/证据更好）：按预定评分表成立**（6 vs 3）；A 找到了第一轮两队都漏的 `COMMON→FIRMWARE` 反向依赖，并发现 `msg_queue` 条件变量立即超时导致忙等。
- **H2（耗时 ≤1.5×）：未成立**（202.4 / 127.6 = **1.58×**，略超阈值）；tokens 为 1.30×。
- **关键结论**：结构化流程确实改变了行为（A 用了 conductor/context/role/playbook/retrieve/handoff），但代价是**约 58% 额外耗时**；并且出现两个流程摩擦点：A 总调用 31 次超过 25 预算却没被硬门禁拦住（预算按单 stage 上报，不是累计），以及 `interfaces.md` 用 `--allow-placeholder` 绕过模板门禁。

## 2. 环境与准备

| 项 | A 组 | B 组 |
|---|---|---|
| 项目副本 | `/home/embedsky/aiflow-ab/armA` | `/home/embedsky/aiflow-ab/armB` |
| 来源 | lab `d8007` pre-fix `cfe0a5b`（ODR 未修复） | 同源同 commit |
| 运行时 | `/home/embedsky/aiflow-ab/green-r2/runtime`（2026-12-02 重建，sha256 `8b557f55…`） | 无 aiflow |
| 初始化 | `init` + `conductor start --intent architecture`（profile/vault/analyze/packet 已备） | 无 |
| 隔离 | 独立 vault/data/output | 独立 output |
| 准备时间 | init 0s + conductor start 0–2s（vault 注入 playbooks/roles 另计，<1s） | 0 |

任务 prompt 两组核心相同：只读架构评审，产出 `architecture-summary.md` / `risks.md` / `evidence.md`，≤20 分钟、≤25 次工具调用，不改源码、不 build、不联网、不提问。

A 组额外要求（本轮实验变量）：按 packet 显式使用 `conductor context`、`role show architect`、`playbook show architecture_review`、`retrieve`、`conductor stage start/finish --report`；不开子 agent。

## 3. 评分（先定后跑，逐项核对源文件）

| 项 | 分值 | A | B | 说明 |
|---|---:|---:|---:|---|
| 反向依赖/循环（COMMON↔app） | 2 | **2** | 0 | A 明确 `COMMON/uC-GUI/GUI_X/GUI_X.c:15-17` → `CommonSub.h`/`PrgProcess.h`（L1→L3）；B 只提 app→sys 的 extern 耦合，未指出反向 include |
| PLC 扫描在 GUI 线程 | 2 | 0 | 0 | 两队都漏：`PrgProcess()` 由 `winNetSet.c:199`、`winWifiSet.c:313` 在窗口回调里调用 |
| ODR 重复定义（Font.h/wifi.h） | 3 | 0 | 0 | 两队都漏：`Font.h` 82 个 `GUI_FONT` 定义、`wifi.h:12-13` 全局、`.pro:1609 --allow-multiple-definition` |
| 二进制 ABI 配置（Param/Gutta） | 2 | 0 | 1 | B 提到 `Param.c` 裸 `write(sizeof(PARAM_LIST))`，但只按“掉电非原子”分析，未指出结构布局/位域兼容风险；A 未提 |
| 构建/死代码漂移 | 1 | **1** | **1** | A：`（复件）` 未入构建、V526/V550、无测试；B：同类 + 1118 源引用核对 |
| 证据准确（file:line 抽检 5） | 2 | **2** | 1 | A 抽检 5 条全部成立；B 的 `winUpdateFirmware.c:1299-1303` 实为 `1281/1289`（`:1340` 正确），存在行号硬伤 |
| 产物完整（3 文件） | 1 | **1** | **1** | 均非空 |
| **合计** | **10** | **6** | **3** | |

### 评分表之外的额外有效发现（不计分）

- **A**：`msg_queue.c:40-43` 用 `clock_gettime` 的当前时间直接作 `pthread_cond_timedwait` 绝对截止时间，`msg_queue_get` 空队列循环 → 忙等/高 CPU（High）；`NetE.c:457,488` 每连接建线程且 `listeners[]` 未 join；`GUI_ALLOC_SIZE` 64MB 固定。
- **B**：`system()/popen()` 路径拼接注入面（`winUpdateFirmware.c:1281/1289/1332/1340`、`tty.c:170-186`，High）；固定缓冲区 + 644 处无界字符串函数（Medium-High）；配置持久化无原子替换（Medium）。
- 结论：**B 的原始质量并不低**，只是风险选择偏离了预定评分表（更偏安全/持久化）。评分表衡量的是“是否命中预设架构风险”，不是总价值。

## 4. 流程与摩擦点（本轮新证据）

1. **预算按单 stage 上报，不是累计**：A 自计 31 次调用、实测 31 次，超过 25 预算，但 `stage finish --tool-calls` 每次只报单阶段值，未触发上一轮新增的硬门禁。→ 待评估：累计预算。
2. **模板门禁可被绕过且不留强提醒**：A 的 `interfaces.md` 仍是 stage-start 模板，用 `--allow-placeholder` 通过；该文件进入 handoff 但不是真实交付。→ 建议：`--allow-placeholder` 时在 handoff/event 记显式 warning。
3. **A 组耗时主要来自结构化步骤**：conductor context/retrieve/role/playbook + 4 个 stage 的 start/finish + 报告落盘；B 直接读代码，调用数相同但更快。
4. **A 的证据可定位性更好**：A 每个风险都带 file:line 且抽检成立；B 有一条行号硬伤，并自述多处 confidence 只能 Medium。

## 5. 判定与下一步

- **H1：成立（按预定表）**；**H2：未成立**（1.58× > 1.5×，差距不大）。
- 按第一轮约定：H2 明显不成立才先补 P0；本轮只是略超，且质量提升明确。建议：
  1. 保留结构化默认路径，但**缩短 A 的固定开销**（packet 已把命令合并；可评估 `--no-analyze` 或减少 stage 数）；
  2. 做**累计预算**（conductor 记录 task 级 tool_calls，不只单 stage）；
  3. 强化 `--allow-placeholder` 的可见性；
  4. 评分表应补充“安全/持久化”类风险，避免低估 B 类发现。

## 6. 证据路径

- A 产物：`/home/embedsky/aiflow-ab/armA/output/{architecture-summary,risks,evidence}.md`
- A handoff/state/events：`/home/embedsky/aiflow-ab/armA/vault/projects/armA/`
- B 产物：`/home/embedsky/aiflow-ab/armB/output/{architecture-summary,risks,evidence}.md`
- 计划：`docs/archive/acceptance/AB_ACCEPTANCE_PLAN.md`；第一轮：`docs/analysis/AB_ACCEPTANCE_2026-12-01.md`
- 实测用量：A 88,522 tokens / 31 tool_uses / 202,372 ms；B 67,992 / 30 / 127,603 ms