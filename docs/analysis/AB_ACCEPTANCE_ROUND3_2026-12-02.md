# A/B 验收第三轮：aiflow + CC vs 纯 CC（2026-12-02）

> 计划：`docs/archive/acceptance/AB_ACCEPTANCE_PLAN.md`｜前两轮：`AB_ACCEPTANCE_2026-12-01.md`、`AB_ACCEPTANCE_ROUND2_2026-12-02.md`
> 层级：分析稿（非基线）｜状态：第三轮完成
> 目的：验证第二轮发现的两个摩擦点（累计预算、placeholder 留痕）修复后，结构化流程是否改善质量/成本；同时观察流程稳定性。

---

## 1. 执行摘要

| 指标 | A：aiflow + CC | B：纯 CC |
|---|---:|---:|
| tokens | 92,988 | 66,515 |
| 工具调用 | 25 | 22 |
| 任务耗时 | 193.6s（3.2 min） | 123.7s（2.1 min） |
| 用户干预 | 0 | 0 |
| 交付文件 | 3（但 architecture stage 未成功 finish，handoff 不一致） | 3 |
| 评分（预定表） | **7/10** | **9/10** |

- **H1（质量/证据更好）：本轮未成立**（7 vs 9）。B 精确命中 `COMMON→app` 反向依赖和 `PrgProcess()` 在 GUI 主循环，两项 A 未拿满。
- **H2（耗时 ≤1.5×）：仍未成立**（193.6/123.7 = **1.56×**；tokens 1.40×，调用 1.14×）。
- **关键结论**：第二轮的摩擦点修复在机制上生效（累计预算/事件留痕正确），但**没有带来稳定的质量增益**；第三轮结果与第二轮相反，说明 A/B 差异在 run-to-run 方差内。结构化流程的固定成本（约 +56% 耗时、+40% tokens）仍然存在。
- **新摩擦点**：多产物 stage 中，agent 覆盖第二个产物时丢失 frontmatter，`stage finish` 两次失败，导致 A 的 architecture stage 未落盘、handoff/state 不一致。

## 2. 环境

| 项 | A 组 | B 组 |
|---|---|---|
| 项目副本 | `/home/embedsky/aiflow-ab/armA3` | `/home/embedsky/aiflow-ab/armB3` |
| 来源 | lab `d8007` pre-fix `cfe0a5b` | 同源同 commit |
| 运行时 | `green-r3/runtime`（2026-12-02 重建，sha256 `45e86462…`，含累计预算/占位留痕） | 无 aiflow |
| 初始化 | `init` + `conductor start --intent architecture`（setup 3s） | 无 |

任务 prompt 核心与第二轮相同；A 额外要求每 stage 上报 `--tool-calls` 和 `--report`。

## 3. 评分（先定后跑，逐项核对源文件）

| 项 | 分值 | A | B | 说明 |
|---|---:|---:|---:|---|
| 反向依赖/循环（COMMON↔app） | 2 | 1 | **2** | B：`COMMON/uC-GUI/.../xDialog.c:14-16` extern `GUI_Process/LCD_Update`，精确命中框架→应用；A：只指出 `netupdatectrl.c:58` 服务→UI（同属 FIRMWARE，非 COMMON→app） |
| PLC 扫描在 GUI 线程 | 2 | 0 | **1** | B：架构摘要写明 `XDIALOG_ExecCreated` 主循环调用 `PrgProcess()`（`xDialog.c:~573`），但未作为风险/影响展开；A 只提启动期 `PrgProcess_Init` |
| ODR 重复定义（Font.h/wifi.h） | 3 | **2** | **2** | 两队都定位 `.pro:1609 --allow-multiple-definition` + 重复源文件/链接风险；均未点名 `Font.h`/`wifi.h` 具体符号 |
| 二进制 ABI 配置（Param/Gutta） | 2 | 0 | 0 | 两队均未指出裸结构写入/位域兼容 |
| 构建/死代码漂移 | 1 | **1** | **1** | V526/V550、“复件”文件、硬编码工具链 |
| 证据准确（file:line 抽检 5） | 2 | **2** | **2** | 抽检：`netupdatectrl.c:58/186`、`xDialog.c:14-16/573`、`app.c:42-44/75`、`.pro:1609` 均成立；B 的 `Variable.h` extern 计数 49 vs 实际 52 属统计口径差异，未计硬伤 |
| 产物完整（3 文件） | 1 | **1** | **1** | 均非空 |
| **合计** | **10** | **7** | **9** | |

### 额外有效发现（不计分）

- **A**：升级非原子/无校验（`netupdatectrl.c:79-81,186-190`）、线程创建失败直接 `exit`、`system()` 注入面；`D8007.pro` 全量阅读（1-1619）。
- **B**：`InitSDL()` 失败静默返回（`app.c:42-44`）、每连接无上限线程（`NetE.c:450-460`）、`Variable.h`/`Prototype.h` extern 规模、`udp_remote.c:174` `strcpy(buf, language)`。

## 4. 流程与修复效果

**生效的部分**（对比第二轮）：

1. **累计预算接线正确**：A 的 `stage_end` 记录 `scope:14`、`risks:1`（architecture 两次失败无事件）；`tool_calls_cumulative` 分别为 14、1，未触发误报（architect 14+8=22 ≤ 25）。
2. **未再使用 `--allow-placeholder`**：A 改为补真实内容；事件 `placeholder_accepted=false`。
3. 预算硬门禁与 missing-warning 不再静默。

**新暴露的问题**：

1. **多产物 stage 的 frontmatter 契约**：A 覆盖 `interfaces.md` 时丢掉 frontmatter，`stage finish` 报 `missing frontmatter`；两次失败后 A 仍继续 `risks`，最终 `architecture` stage 没有 `stage_end`，handoff/state 不一致。→ 建议：packet/文档明确“每个 output 必须保留 frontmatter”；或给 `stage finish` 增加 `--secondary-report`/自动补 frontmatter 的显式选项。
2. **stage 顺序未强制**：architecture 失败后 risks 仍可开始；playbook 是建议而非执行器，但失败后继续会扩大不一致。→ 可评估 `finish` 失败时在 state/event 记 `blocked_stage`，或在 packet 提示顺序约束。
3. **质量结果不稳定**：第二轮 A 6 vs B 3，第三轮 A 7 vs B 9；两轮相同的 prompt/评分表，差异主要来自检索到了哪些文件。→ 不应据单轮结论调整产品；需要更多轮次或固定检索覆盖。

## 5. 判定

- **H1 未成立（本轮）**、**H2 未成立**（1.56×）。
- 两轮合并看：A 质量 6/7、B 3/9，均值 A 6.5 vs B 6；**没有稳定优势**，但 A 的成本稳定更高。
- 建议下一步（按价值排序）：
  1. 修“多产物 frontmatter”摩擦（直接影响 handoff 完整性）；
  2. 考虑把 `--tool-calls` 设为必填或由 conductor 自动计数；
  3. 若继续 A/B，固定检索命令/覆盖面，减少 run-to-run 方差；否则停止实验，回到真实项目使用反馈。

## 6. 证据路径

- A：`/home/embedsky/aiflow-ab/armA3/output/`、`armA3/vault/projects/armA3/`（注意 architecture stage 未 finish）
- B：`/home/embedsky/aiflow-ab/armB3/output/`
- 运行时：`dist/aiflow-0.1.0-runtime-linux-x86_64-cp311.tar.gz`，sha256 `45e86462cd75b10afae017b029c2886bdff5f88b5d67cae8f7390f7e208d14bf`
- 实测用量：A 92,988 tokens / 25 tool_uses / 193,596 ms；B 66,515 / 22 / 123,699 ms