# SESSION_CONTRACT：每个 CC 会话的开工/收工纪律

> 层级：L0 锚点｜状态：✅ 当前有效｜最后更新：2026-12-09
> 目的：让不同对话的 CC 都保持同一套判断力：先想清楚为什么做，再动手；一次只做一个目标。

---

## 1. 开工前必须写 5 行（不写不开工）

```text
serves: <THESIS 的哪条价值 / SCENARIOS 的哪个场景>
goal: <本次唯一目标>
hypothesis: <如果这样做，应该看到什么>
pass/fail: <什么结果算成功；什么算失败>
not doing: <本次明确不做什么>
```

- 5 行写不出来 → 说明目标不清，先问用户/读锚点，不要开始改代码。
- 一次会话**只允许一个 goal**。用户中途提新想法 → 记 `BACKLOG.md`，不在本会话做。
- 发现当前工作偏离 `THESIS.md`/`SCENARIOS.md` → 停下报告，不“顺手做”。

## 2. 读什么、不读什么

- 只读锚点：`THESIS.md` → `SCENARIOS.md` → `FOCUS.md` → 本文 → `ARCHITECTURE.md`。
- 按任务查 reference（见 `READING_MAP.md`）；**不读** `docs/archive/**`、`docs/analysis/**` 当基线。
- 项目本身：先 `aiflow onboard`（新项目）/ `resume`（已有记忆），再定向读相关文件；不先扫全仓库。

## 3. 三种 stance（思考位置，不是派 agent 的仪式）

| stance | 只问 | 产出 |
|---|---|---|
| Product Owner | 为什么做？不做会怎样？删掉它会怎样？ | 做/不做/缩小范围 |
| Skeptic | 哪里可能错？什么证据会推翻？ | 风险/反例/停止条件 |
| Builder | 最小改动是什么？怎么验证？ | diff/build/证据/handoff |

一个 session 明确当前 stance；需要换时显式说“切到 Skeptic/Builder”。**不要用 12 个角色替代思考。**

## 4. 硬规则（不可协商）

1. **无痕**：未授权不写公司项目；不建项目 `.aiflow/`/`.mcp.json`/`CLAUDE.md`。
2. **不可逆先确认**：部署/重启/烧写/推送/删除先问用户。
3. **证据优先**：结论带 file:line、命令、exit code、日志/产物；没有证据写 `unknown`。
4. **不绕过守卫**：被 write guard 拦截就停，不换 shell/python/heredoc 绕过。
5. **单一 owner**：一个项目一个主 CC；角色是工人，不自治、不投票。
6. **知识外置**：项目流程/角色 skill/工具配方进 vault，不进 Python 核心。

完整红线见 `ARCHITECTURE.md`；旧规则历史见 `docs/archive/2026-12-09-reset/CONVERSATION_RULES.md`。

## 5. 测试/验证纪律

- 测试必须先写 `hypothesis` 与 `pass/fail`；没有这两项，不跑真实测试。
- 单次任务指标不能证明产品价值；多会话价值看 `THESIS.md` §6。
- 测试结果无论成败都写进 `STATUS.md`（证据）与 `DECISIONS.md`（若改变行为）。
- 不在小评测集上调参数；过拟合视为失败。

## 6. 收工前必须做

1. 更新**一个**事实源：`FOCUS.md`（目标进展）、`STATUS.md`（证据）、`DECISIONS.md`（行为决定）之一。
2. 写一条紧凑 handoff/记忆（标题+首行+锚点+证据）；不写聊天全文。
3. 把未做的事/新想法写 `BACKLOG.md`，标触发条件；不当场做。
4. 报告：做了什么、证据、没做什么、下一步；不写编年史。

## 7. 跑偏自检（出现任一条就停）

- 目标从“验证/交付”变成“继续加功能”。
- 开始读 aiflow 源码/大量 help 来猜怎么用 → 先补 `onboard`/文档入口，不现场考古。
- 同一个测试集反复调参。
- 文档在记录工作量，而不是约束选择。
- 用户没有要求，但你想“顺手多做”。