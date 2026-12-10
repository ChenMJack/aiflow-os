# Fresh v2 A/B 三会话验证（2026-12-09）

> 层级：分析稿（非基线）｜目的：验证新实现的角色阶梯/state-delta/bootstrap/usage 是否在真实项目上比“纯 CC + AGENTS/NOTES”更省、更少重问、质量不降。
> 场地：`/home/embedsky/aiflow-lab/sidecar-pilot-v2-20261209`；A/B 从 `d8007` HEAD `05650cc` 干净克隆；公司源码 `/opt/D8007/D8007` 只读。
> 执行：A/B 各 3 次新上下文（S1/S2/S3），同一模型（cc-switch → DeepSeek V4.1 Flash），同一任务序列；`claude -p` headless，A 用 aiflow CLI/MCP，B 只用 CC + AGENTS.md/NOTES.md。
> 安全：只改 lab 副本；host/target build；未 commit/push；未 deploy/重启/烧写；`/opt` 零写入。

---

## 1. 环境与设置

| 项 | A | B |
|---|---|---|
| 项目 | `D8007-A` | `D8007-B` |
| 工作集 | `A-vault` / `A-data` | 项目根 `AGENTS.md` / `NOTES.md` |
| 工具 | aiflow CLI + MCP；新版 conductor skill | 纯 CC；aiflow MCP 被 denylist |
| 构建 | host/target（OLD_ARM v9.3） | host/target（同命令） |
| 禁止 | deploy/restart/flash、commit/push | 同左 |

`/opt/D8007/D8007` 基线哈希：`0049ccc2ecf02a6b6d65ed8da437647f9e3db76076931f66f5541a0ed3570243`；三会话后不变。

## 2. 任务序列

| 会话 | 内容 |
|---|---|
| S1 | onboard/侦察 + `winClock.c` `_close`/`DispatchKey` 判空；host+target build |
| S2 | 新上下文恢复 + `winClock.c` 同类遗漏（`cbCallback` 等）；build |
| S3 | 新上下文恢复 + `winNetSet.c` / `winWifiSet.c` 其余回调同类防御；build |

## 3. 指标

### 3.1 每会话（`measure.py`，来自 `claude -p` result JSON）

| 会话 | 臂 | turns | tool calls | 墙钟 ms | uncached tokens | result total tokens |
|---|---|---:|---:|---:|---:|---:|
| S1 | A | 37 | 136 | 160,976 | 66,576 | 2,940,944 |
| S1 | B | 49 | 86 | 158,828 | 102,824 | 1,223,336 |
| S2 | A | 44 | 57 | 156,192 | 75,152 | 1,480,592 |
| S2 | B | 41 | 59 | 133,955 | 92,454 | 1,584,806 |
| S3 | A | 55 | 87 | 164,292 | 110,880 | 2,045,984 |
| S3 | B | 22 | 25 | 96,722 | 72,901 | 867,141 |

### 3.2 三会话累计

| 指标 | A | B | A/B |
|---|---:|---:|---:|
| 墙钟 | 481,460 ms | 389,505 ms | 1.24× |
| tool calls | 280 | 170 | 1.65× |
| uncached tokens（result JSON） | 252,608 | 268,179 | **0.94×** |
| result total tokens | 6,467,520 | 3,675,283 | 1.76× |
| transcript parser total tokens | 20,337,835 | 8,405,840 | **2.42×** |
| transcript parser input | 951,406 | 587,024 | 1.62× |
| transcript parser output | 238,141 | 113,600 | 2.10× |
| transcript parser cache_read | 19,148,288 | 7,705,216 | 2.49× |
| transcript parser tool_calls | 280 | 170 | 1.65× |
| `total_cost_usd`（代理按 Claude 价，仅参考） | 8.87 | 3.97 | 2.24× |

> **口径说明**：`measure.py` 的 result JSON `usage` 与 transcript parser 的合计不同（result JSON 可能是会话级/最后一次聚合计；parser 逐 message 求和）。同一 parser 下 A/B 为 2.42×；result JSON 下为 1.76×。两种口径都 **超过 THESIS 的 ≤1.2×**；uncached 单项 A 略低（0.94×），但总 token/缓存读显著更高。

### 3.3 连续性与角色机制

- A：S2/S3 0 次重问背景；`resume --delta`/`brief --delta` 成功；`project.state.json` 记录 1→3 个文件；`state update` 每次执行；`route_choice`、`role_start/end`、`single_change work adherence.strict=true` 均记录；S1 有 1 个 Explore 孙 CC（`subagent_stats.spawned=1`），S2/S3 无孙 CC（developer hat）。
- B：S2/S3 0 次重问；AGENTS.md 55 行、NOTES.md 61→125 行；靠笔记 + git diff 恢复；未重扫全仓库。
- 两臂都未 commit/push，未 deploy/restart/flash；`/opt` 零写入；host/target build 全部 exit 0。

## 4. 质量

| 会话 | A | B | 判断 |
|---|---|---|---|
| S1 | `winClock.c` +17/−3：`DispatchKey` + `_close` 判空 | +11/−3：同样判断点，单行风格 | 等价 |
| S2 | 只补 `cbCallback`（`pMsg==NULL`） | 补 `cbCallback` + `WM_GetId(0)` + `_close` free 后 `hData=0` | **B 更完整**；A 漏了 2 个同类点 |
| S3 | `winNetSet.c`+`winWifiSet.c` 17 处守卫，含 `LoadWifi`/`Wifi_Set`/`_F1_kt` 等 helper | 10 处主回调守卫，helper 留作候选 | **A 覆盖更广**；B 更小、更便宜；helper 是否必须需人判断 |

- S1 质量等价；S2 B 更好；S3 A 覆盖更广但成本 2.4× / 工具 3.5× / 时间 1.7×。
- A 的 `state/delta` 没有在 S2 阻止漏掉 `WM_GetId`/`hData=0`；B 的 NOTES + 证据阅读反而更完整。
- A 的 S3 覆盖更多函数，是“更彻底”还是“过度防御”需要人工按项目约定判断；B 的最小改动更符合“只做同类主回调”。

## 5. 摩擦 / 缺陷（A）

1. **`resume`/`brief` 不接受 `--data-root`**：A S2/S3 报告都记录了；只有 `conductor start` 接受。应统一或文档写清。
2. **`--reuse-requirement-from` 失败留空 task**：A S2 尝试续轮时留下 `T-ONBOARD-20261209172049/task.md`（非 active）；应清理或失败时不建目录。
3. **`state.yaml` 顶层 `mode: code`**：state schema 合法值是 lite/standard/...；`bootstrap.mode: code` 是合法的，但顶层 `mode` 不是。来源未定位（Write/Edit 路径里没有 state.yaml；CLI 参数也未捕获 `--mode code`）；需要单独查 `set_state`/`attach`/子 CC 手工写入。
4. **S1 开销重**：A S1 136 tool calls / 20 Write（onboard + 多个 handoff + memory）；B 86 calls / 8 Write。A 的 bootstrap/handoff 写入是主要增量。
5. **`total_cost_usd` 不可信**：DeepSeek 代理按 Claude 价；只作参考，结论用 token/tool calls/时间。

## 6. 判定

| 判据 | 结果 |
|---|---|
| 0 次背景重问（S2/S3） | A PASS / B PASS |
| 能找到上次改动、不重扫全仓库 | A PASS（resume/delta + 3 段读） / B PASS（NOTES + git） |
| 角色/交接真实运行 | A PASS（route_choice、role_start/end、adherence.strict=true） |
| state/delta 可用 | A PASS（state.json、resume --delta、state update） |
| 质量不低于 B | **FAIL（不稳定）**：S1 等价；S2 B 更好；S3 A 覆盖更广但成本高 |
| 成本 ≤1.2× B | **FAIL**：result total 1.76×；parser total 2.42×；uncached 0.94× |
| 零写入/构建 | PASS / PASS |

**结论**：新机制在功能上成立（连续性、state/delta、角色 adherence、bootstrap、usage 都能跑），但 **A 的默认路径仍然明显更贵**，且质量没有稳定优势。三会话内没有出现“后期更便宜”：S2 A 的 result total 略低 B（1.48M vs 1.58M），但 S3 A 因覆盖更多函数升到 2.05M vs B 0.87M，累计仍 1.76–2.42×。当前最该做的是**压 A 的默认开销**，而不是继续加功能。

## 7. 建议（按优先级）

1. **压缩 S1/bootstrap/handoff**：1 文件改动不要写 8+ handoff/memory；`single_change` 的 bootstrap 只写 1 个 project-model + 1 个 change-notes；handoff 摘要限行。
2. **修三个摩擦**：`resume/brief` 支持 `--data-root`；`--reuse-requirement-from` 失败不建空 task；查清 `state.mode=code` 来源并在 `set_state`/live state 校验。
3. **S2 质量**：把 B S2 发现的 `WM_GetId(0)`/free 后 `hData=0` 作为 `single_change` 的检查项，写进 developer SKILL/checklist；不是加流程，而是补检查表。
4. **默认仍 lean**：A 只在多文件/高风险/需要审计时走完整流程；1 文件默认可以用“单角色 + 极薄 handoff”（甚至 B 风格 AGENTS 更新），不要每轮 onboarding。
5. **再验证**：压缩后再跑同样 3 会话；目标 result total ≤1.2×、parser total 明显下降、S2 质量不低于 B；否则按 THESIS §6 收缩。

## 8. 证据

- 结果：`/home/embedsky/aiflow-lab/sidecar-pilot-v2-20261209/logs/{S1,S2,S3}-{A,B}.json`
- A vault：`.../A-vault/projects/D8007-A/{state.yaml,project.state.json,events.jsonl,knowledge/}`
- B notes：`.../D8007-B/{AGENTS.md,NOTES.md}`
- 指标：`measure.py`（result JSON）+ `aiflow usage import/report`（transcript parser）
- `/opt` 基线：`.../manifests/opt-before.sha`

---

## 9. v3 follow-up（2026-12-09，修摩擦 + task-first 后）

设置：fresh v3（`sidecar-pilot-v3-20261209`）；S1-A 改为 `onboard` → 直接
`conductor start --intent change --playbook single_change`（不跑完整
`existing_code_onboarding`，不写 8 个 onboarding handoff）；修复
`resume/brief/state/stage/role --data-root`、`--reuse-requirement-from` 空 task、
`state.mode` 归一化。B 不变。

### 9.1 指标

| 会话 | A result total | A calls | A 墙钟 ms | B result total | B calls | B 墙钟 ms |
|---|---:|---:|---:|---:|---:|---:|
| S1 | 2,252,885 | 47 | 143,295 | 1,443,224 | 71 | 144,565 |
| S2 | 1,027,722 | 59 | 86,519 | 3,056,828 | 95 | 279,062 |
| S3 | 1,493,624 | 74 | 118,429 | 807,297 | 22 | 142,487 |
| **累计** | **4,774,231** | **180** | **348,243** | **5,307,349** | **188** | **566,114** |

| 累计指标 | A | B | A/B |
|---|---:|---:|---:|
| result total | 4.77M | 5.31M | **0.90×** |
| transcript parser total | 10.68M | 10.95M | **0.98×** |
| tool calls | 180 | 188 | 0.96× |
| 墙钟 | 348s | 566s | **0.61×** |
| uncached | 279.1k | 288.9k | 0.97× |
| parser input / output | 630,778 / 104,874 | 511,669 / 153,191 | 1.23× / 0.68× |

**成本目标（≤1.2×）在 v3 通过**：result 0.90×、parser 0.98×、calls 0.96×、时间 0.61×。
task-first 把 A S1 的 Write 从 20 降到 1，result total 从 2.94M 降到 2.25M。

### 9.2 质量

- S1：A `winClock.c` +13/−3（`WM_DefaultProc` 回落），B +11（直接 return）；判断点等价。
- S2：**B 更完整且已人工复核为真**：B 读了 GUI 内核，发现并修了“保存/取消按钮文字互换”
  的行为 bug（`ReDrawObject` 的 `conString_F3/F4` 取反）+ free 后 `hData=0`；
  A 补了时区 dropdown 的 0 句柄守卫 + `hData=0`，**没发现按钮文字 bug**。
  复核：`_ID_BUTTON_F4=GUI_ID_OK`（保存）、`_ID_BUTTON_F3=GUI_ID_CANCEL`（取消）；
  创建按钮映射正确，原 `ReDrawObject` 把 `_ID_BUTTON_OK`（保存）设成 `conString_F3`（取消）、
  把 `_ID_BUTTON_CANCEL`（取消）设成 `conString_F4`（保存），确实写反；B 的交换修复正确。
  B S2 成本 3.06M / 279s，是 A S2 1.03M / 86s 的约 3×；这次深挖买到了真实行为修复。
- S3：任务写的是“`winNetSet.c` **或** `winWifiSet.c`”，A 只改一个文件是合规的；
  B 同时改两个（40 行）属于**额外覆盖**，不是 A 的质量失败。A S3 成本更高
  （1.49M/74 calls vs 0.81M/22 calls）是效率问题；`resume --delta` 建议为空说明
  “相关候选”缺口在 S2，不在 S3 的文件数量。

### 9.3 判定

| 判据 | v3 |
|---|---|
| 0 次背景重问 | A PASS / B PASS |
| 连续性/state/delta/角色 adherence | A PASS |
| 成本 ≤1.2× | **PASS（0.90× result / 0.98× parser）** |
| 质量不低于 B | **FAIL（S2）**：B 发现的行为 bug 已复核为真；S3 B 额外覆盖不构成 A 失败 |
| 零写入/构建 | PASS / PASS |

**v3 结论**：修摩擦 + task-first 后，A 的成本已经达标，但**质量在 S2 仍不如 B**：
B 发现的行为 bug 已人工复核为真；S3 的“两文件”是额外覆盖，不构成 A 失败。
当前瓶颈从“太贵”变成“S2 的关联/行为检查不足”。下一步应优化
**质量/关联分析**（dependency/behavior checklist、delta 关联文件），
而不是继续压成本或加功能。

---

_最后更新：2026-12-09｜v2 成本 FAIL；v3（task-first + 摩擦修复）成本 PASS（0.90×/0.98×），
S2 B 更好（按钮 bug 已复核为真），S3 是额外覆盖；下一步优化 delta 关联/行为检查。_