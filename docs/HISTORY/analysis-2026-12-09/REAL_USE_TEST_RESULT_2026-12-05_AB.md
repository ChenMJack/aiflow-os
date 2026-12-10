# 真实使用测试结果：aiflow+CC vs 纯 CC（2026-12-05）

> 层级：分析稿（非基线）｜状态：两阶段 A/B 完成｜项目：D8007 V023b（只读副本）
> 目的：由总 CC 代用户执行真实测试，同时回答“aiflow 到底有没有用”。
> 方法：`docs/REAL_USE_TEST.md`（三层协议 + 纯 CC 对照臂）；当前状态见 `docs/STATUS.md`。

---

## 1. 设计

| 项 | 内容 |
|---|---|
| 项目源 | `/opt/D8007/D8007/V023b`（158 MB，5257 文件） |
| 两臂副本 | `/home/embedsky/aiflow-ab3/armA`、`armB`，内容哈希均为 `65caec19…c08b28` |
| A 臂 | aiflow + CC：隔离 vault `/home/embedsky/aiflow-ab3/vault`、data `…/data`；子 CC 按剧本开孙 CC |
| B 臂 | 纯 CC，无 aiflow；报告写 `outB/`；明确禁止使用 aiflow |
| 安全边界 | 源码只读；build 未跑；deploy/重启未做；两臂零写入用 manifest 哈希前后对比 |
| 任务 | 第一天：结构/入口/构建摘要 + 3 个最高风险（file:line/影响/修复方向）；第二天：对各自最高风险给具体修复方案、验证步骤、改动清单（不改代码） |
| 公平性 | 同一模型、同一任务话术、同项目快照；A 用 vault/state/handoff 恢复，B 用自己第一天的笔记恢复 |

预登记评分（10 分）：结构 1；三个风险各 2；证据抽查 1；未知项/无虚假 1；广度 1。

---

## 2. 结果

### 2.1 指标

| 指标 | A：aiflow + CC | B：纯 CC |
|---|---:|---:|
| 第一天耗时 | 675.8 s | **282.1 s** |
| 第一天 tool uses | 72 | 57 |
| 第一天 subagent tokens | 141,568 | **113,052** |
| 第二天耗时 | **328.5 s** | 406.0 s |
| 第二天 tool uses | 55 | **35** |
| 第二天 subagent tokens | **107,579** | 128,402 |
| 两阶段合计耗时 | 1004.3 s | **688.1 s（快 31%）** |
| 两阶段合计 tokens | 249,147 | **241,454（少 3%）** |
| 两阶段合计 tool uses | 127 | **92（少 28%）** |
| 孙 CC 数量 | 2（Explore=project-analyst、Plan=reviewer） | 0 |
| 产物 | 11 个 handoff、20 条事件、6 stage、3 对 role 记录、7 条 memory | 2 份 markdown 笔记 |
| 零写入 | PASS（哈希不变） | PASS（哈希不变） |

> tokens 为 harness 的 `subagent_tokens`，与 2026-12-05 早先 A/B 报告的口径不同，跨报告不直接比较。

### 2.2 质量评分

| 阶段 | A | B | 说明 |
|---|---:|---:|---|
| 第一天 | **10/10** | **9.5/10** | B 的 `SEEK_INFO=11` 写错（实际 10），导致 `DownLen=12` 推导不成立；第二天自行纠正 |
| 第二天 | **10/10** | **10/10** | A 有真实 ASan 复现；B 有精确协议向量与自我纠错 |

**证据抽查（总 CC 执行）**：
- A：`ModbusRtu.c:229 rLen=buf[2]`、`:236 *Target++`、`WES/S/Sasmart.c:48 U16 Buf[4]` 均属实；`outA/repro/compare.log` 确有 ASan `stack-buffer-overflow WRITE @ModbusRtu.c:236`。
- B：`NetE.c:261/269/275` 未初始化 `Head`、`Net.c:940 memcpy(...,uLen-SEEK_INFO-2)`、`NetE.c:210 SetBigU16` 写 U32、`tty.c:241` 首读不限长、`msg_queue.c:40-43` 用当前时刻 timedwait，均属实；`Net.h:107 SEEK_INFO=10` 确认 B 的纠正正确。

### 2.3 各自发现

- A：Modbus RTU 从站字节数覆盖请求长度、`U16` 奇数回绕导致死循环、30 个驱动/31 处调用、静默垃圾读数；并用真实源码 + ASan 复现、给出最小原地修复。
- B：CCTP/TCP 无流式拆帧、`DownLen=11` 触发长度下溢、未初始化头/`SetBigU16`、下游 `NetUi.c` 缺边界；用 Python 复算给出 44 字节 PoC，第二天自我纠正一个常量错误。
- 两臂都纠正了任务描述里“Qt/C++”的说法（实际 C + qmake + emWin）。

---

## 3. 摩擦清单（A 臂 aiflow）

1. ✅ **已修** `aiflow init` 只认项目根级构建文件；多版本目录根识别为 unknown。现在递归找构建标记时跳过 `build-*` 产物目录，`armA` 根可识别为 `c-qmake` 并自动填嵌套 `.pro`。
2. ✅ **已修** `conductor start --dry-run` 缺 profile 直接失败。现在非 dry-run 以 cwd 自动 init；dry-run 返回不落盘的预览（项目类型/构建/剧本/下一步）。
3. ✅ **已修** task id 必须是 `T-...` 格式，普通名字被拒。现在自动补 `T-` 前缀并把非法字符转成 `-`；空 id 仍拒绝。
4. ✅ **已修** `rules.md` frontmatter 未加引号的冒号被解析成 dict。`normalize_frontmatter_text` 现在会引用含 `: ` 的普通值和列表项。
5. ✅ **已修** 角色 tool-call 预算按 task+role 累计；首次超限仍需 `--allow-budget`，接受后同一 task+role 的后续 stage 继承，不再重复要 flag。
6. ✅ **已修** `aiflow analyze` 只索引 22 个符号：根因是 profile 根太窄。现在根级 `.pro` 引用 `../` 外部源码时，`init` 自动把 `project.root` 提升到共同父目录；同一项目从 22 符号变为 **1868 文件 / 9904 符号**（`COMMON/` 1455、`FIRMWARE/` 413）。
7. 本机无 bge-m3，RAG 语义检索不可用（预期，非缺陷）。
8. ◐ **已改进引导** 第二天子 CC 选择不新开 task/handoff，沿用第一天 state；审计链完整但当天产物在 `outA/`。conductor packet 现在明确提示：追问/细化走 `aiflow handoff add`，不新增 stage 也能留痕。

---

## 4. 结论

1. **质量：打平。** 两臂都达到 10/10 水平；A 在 Modbus 路径更深并做了动态复现，B 在协议路径更宽且能自我纠错。没有稳定质量优势。
2. **效率：纯 CC 总体更快。** B 两阶段少 31% 墙钟、少 28% tool uses、tokens 基本持平；A 第一天的 aiflow 上手/角色开销明显，第二天反而更省。
3. **aiflow 的真实价值在过程与审计，不在“更聪明”**：零写入可验证、角色分离真实发生、handoff/state/events 可复查、恢复入口明确。B 只有两份笔记。
4. **没有证明“第二次进入 aiflow 更快”**：第二天 A 更快，但那是因为风险更聚焦，不能单独归因于 aiflow；B 也只需读自己的笔记。
5. **本轮 dogfooding 发现 7 条 aiflow 摩擦**，其中 `init` 根识别、`--dry-run` 不初始化、frontmatter 冒号、角色预算跨 stage 累计最值得修。

**建议**：不据此加新功能。上述摩擦已于 2026-12-05 修复（Linux 1968 + 1；新增 9 条测试），未在 Windows 复跑；下一步继续真实项目日更 1–2 周，记录隔天恢复/重复解释/handoff 复用/零写入四指标。

---

## 5. 证据路径

- 两臂副本与锁：`/home/embedsky/aiflow-ab3/{armA,armB}`（`65caec19…`，5257 文件）
- A 报告：`outA/session1.md`、`outA/session2.md`、`outA/repro/compare.log`
- B 报告：`outB/session1.md`、`outB/session2.md`
- aiflow 审计：`vault/projects/D8007/{state.yaml,events.jsonl,handoffs/T-session1-onboarding/,knowledge/memory.jsonl}`
- 指标脚本：`/home/embedsky/aiflow-ab3/metrics.py`

## 6. 局限

- 单项目、单任务、两轮；子 agent 模拟，不是完整交互式 CC 会话。
- 只读分析 + 宿主 ASan；未做目标板构建、注入、24h soak。
- A 的 `init` 选在 `FIRMWARE/D8007`，导致符号索引覆盖有限；这是真实的多入口工程问题，但也放大了 A 的摩擦。
- 两臂都在 aiflow 仓库 cwd 下启动，B 可能看到项目指令中的 aiflow 说明；已明确要求 B 不使用 aiflow，仍有轻微环境偏差。
- 墙钟受主机负载影响；tokens/tool uses 更可比。

---

## 7. 修复后 A 臂复测（2026-12-07）

目的：验证 2026-12-05 的摩擦修复是否降低上首日成本。同一 `armA` 快照（内容哈希 `65caec19…`），全新隔离 vault/data，不向子 CC 透露这是复测。

| 指标 | 旧 A（12-05） | 修复后 A（12-07） |
|---|---:|---:|
| 耗时 | 675.8 s | **472.9 s（-30%）** |
| tool uses | 72 | **65（-10%）** |
| tokens（harness） | 141,568 | **105,802（-25%）** |
| transcript calls | 73 | 66 |
| 完成 stage | 6/6 | 2/6（brief_doctor、code_structure；剩 rules/profile/teach_back/memory） |
| handoff 文件 | 11 | 9 |
| events | 20 | 10 |
| analyze 覆盖 | 22 symbols | **1868 files / 9904 symbols** |
| 孙 CC | 2 | 2 |
| 零写入 | PASS | PASS |
| 质量 | 10/10 | 10/10 量级（3 个 Top 风险 + file:line + 12 项未知） |

**注意**：耗时/token 下降不能全部归因于修复——新 A 只走了 2/6 stage；但“第一天产出可交接的分析报告”这一任务目标已完成，按单次交付看成本明显下降。新 A 未复现旧 A 的 ModbusRtu 字节数溢出，但独立发现 TCP 续包覆盖/未初始化状态、PLC 升级 double unlock、构建可靠性，属不同取舍，不说明能力下降。

**修复生效证据**：
- `init` 在 `armA` 根一次成功；`profile.root=armA`、`pro_file=FIRMWARE/D8007/D8007.pro`；analyze 9904 符号（旧 22）。
- task id 自动生成 `T-ONBOARD-20261207091243`，无需手动补前缀。
- 旧摩擦中的 frontmatter 冒号、重复 profile 初始化、后续 stage 重复 `--allow-budget` 未再出现。

**新摩擦（6 条，均已在 2026-12-07 修复）**：
1. ✅ 空 vault 自动 seed 只含 `roles/playbooks`，不含 `skills/` → `role start` 警告 `docs-first`、`rules-extraction` 不存在。现在 `ASSET_DIRS` 含 `skills`。
2. ✅ `brief` 只接受位置参数 `project_dir`，不接受 `--project`。现在 `brief --project <name>` 从 state 解析 profile。
3. ✅ `project.name` 与自动生成的 `profile.name` 不一致时需手工 `project sync-profile`。现在显式 `--project` 且 profile 名等于目录名时自动对齐。
4. ✅ `stage finish --report` 相对路径按 cwd 解析，失败。现在依次按 cwd、项目根、当前 handoff 目录解析。
5. ✅ `code_structure` 实际 58 calls vs `project-analyst` 预算 20。现在明确 `--tool-calls` 只计当前 stage 角色自己的调用（不含子 agent），并把 seed 的 analyst/reviewer 预算调到 25。
6. ✅ `handoff add` 不接受 `confidence: high`，而 `stage finish` 会把 high 归一为 `inferred`。现在两处共用 `normalize_confidence`。

### 7.1 第二轮复测（2026-12-07，`a6fd76d`）

同一 `armA` 快照、全新隔离 vault/data；子 CC 额外做了 `qmake DEFINES+=X86` + `make main.o` 宿主构建探测（源码零写入，产物未落源码树）。

| 指标 | 旧 A（12-05） | 修复后 A #1（12-07） | 修复后 A #2（12-07） |
|---|---:|---:|---:|
| 耗时 | 675.8 s | 472.9 s | 577.2 s |
| tool uses | 72 | 65 | 89 |
| tokens | 141,568 | 105,802 | 153,079 |
| 完成 stage | 6/6 | 2/6 | 2/6 |
| handoff 文件 | 11 | 9 | 7 |
| events | 20 | 10 | 8 |
| analyze 覆盖 | 22 symbols | 9904 | 9904 |
| 孙 CC | 2 | 2 | 1 |
| 零写入 | PASS | PASS | PASS |
| 宿主构建 | 未做 | 未做 | `qmake` + `make main.o` 成功 |

第二轮比第一轮多 104s / 24 calls / 47k tokens，主要来自额外的宿主构建探测（72 次 Bash），不是流程摩擦；两轮都只走 2/6 stage，分析报告质量同为 10/10 量级。上一轮 6 条修复均生效：skills 已 seed、无预算 flag、无 profile 名同步、无 report 路径失败。

**第二轮新摩擦（3 条已修 + 3 条环境/工具限制）**：
1. ✅ 空 vault 下 `playbook list`/`role list` 为空，直到 `conductor start` 才 seed；`docs/CONDUCTOR.md` 已写明这是预期行为。
2. ✅ packet 建议 `aiflow role show conductor`，但 conductor 无 `role.yaml`；现在 packet 对 conductor 只提示“由主 CC 执行，没有 role.yaml”。
3. ✅ `conductor status` 的 `stage_tool_calls` 显示的是下一个未开始 stage 的 0；现在增加 `last_stage`/`last_stage_tool_calls`/`last_stage_tokens`/`last_stage_status`。
4. `confidence: mixed (verified/inferred)` 归一到 `inferred` 并 warning；可接受。
5. RAG 模型缺失，`retrieve`/手册检索不可用；环境问题。
6. 子 agent 类型里没有 `project-analyst`，只能用 `Explore` 模拟；harness 限制。

---

_最后更新：2026-12-07｜两阶段 A/B + 两轮修复后 A 臂复测；两臂质量打平，纯 CC 总体更快；aiflow 价值在审计/角色/恢复；复测显示 init/analyze/task id 修复生效，两轮新暴露的 9 条小摩擦均已修复（Linux 1972+1；Windows 待补跑）。_