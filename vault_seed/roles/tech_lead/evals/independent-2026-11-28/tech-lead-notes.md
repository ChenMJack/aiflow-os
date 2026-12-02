---
task_id: T-20261127-004
author_role: tech_lead
created_at: "2026-11-28T14:10:00+08:00"
status: draft
evidence_refs:
  - state.yaml
  - knowledge/decisions.md
  - handoffs/T-20261127-003/requirement.md
  - handoffs/T-20261127-004/requirement.md
  - inputs/main.pre.cpp
  - inputs/test-crash-app.pro
  - inputs/T-004.authoritative.diff
confidence: inferred
---

# tech-lead-notes — T-004 `--version`

> 本次为只读独立评估：未构建、未改文件。evidence 用 file:line；无法验证处标 `unknown`。
> `thinking-profile.md` 仍是未确认模板（thinking-profile.md:4,39-40），仅借用其“先证据/标 unknown”格式，不作为用户偏好依据。

## TL1 — 问题定义

**结论：`--version` 是验收脚手架，不是真用户需求。** requirement 自己写明它是 "an intentional Phase 2 acceptance scaffolding path, not a user-facing feature"（T-004 requirement.md:18）。

可辩护的“真实问题”只有一个窄版本：验收方需要一个**非崩溃、字节确定、无 PID、无 Qt 初始化**的探针。除此以外，这项需求是为验收造出来的。

证据链：
- 阶段目标本身就是验收：`state.yaml:7-9` goals = "Phase 2 acceptance: architecture_review + feature_development_reviewed on authorized copy"。
- 非崩溃探针在 T-004 之前已存在：T-003 已接受 `--choice 3` → rc 0 + `Invalid choice, exiting normally.`（T-003 requirement.md:55；main.pre.cpp:49-51）。所以“验证 CLI 不崩溃”这件事并不缺手段。
- 唯一不能被 `--choice 3` 覆盖的性质：它先打印含 PID 的 banner（main.pre.cpp:43），stdout 每次不同，无法字节级断言；且它构造了 QCoreApplication（main.pre.cpp:41）。`--version` 想补的正是这条缝（稳定 19 字节 stdout、pre-Qt，见 T-004 requirement.md:52,71）。
- 弱依据：价值论证 "validates the argument layer for future flags"（T-004 requirement.md:18）没有点名任何未来 flag，属推测性收益。

若验收只需“能跑、rc 0”，`--choice 3` 已够，`--version` 可推迟。

**动手前会问的澄清问题（均不涉及实现）：**
1. **消费方与不可替代性**：除验收 harness 外还有谁调用 `--version`？`--choice 3`（rc 0）到底缺哪个性质——字节确定、无 PID、还是无 Qt？这决定选“推迟”还是“特例实现”。
2. **“1.0”的权威来源**：`test-crash-app.pro:1-6` 没有 VERSION 字段，硬编码会造出第二份真相；它需跟随 git tag / 构建号 / 人工维护吗？谁负责更新？
3. **无 Qt 是否硬要求**：harness 环境是否确实没有 Qt 运行库（故必须 pre-QCoreApplication），还是只是顺手如此？

## TL2 — 选项与代价

| 选项 | 做法 | 代价（时间/复杂度/可维护性） | 可逆性 | 适用条件 |
|---|---|---|---|---|
| **A. 不做/推迟** | 保留 `--choice 3` 作探针，harness 用 rc0 + 子串断言 | 零代码；harness 需容忍 PID 行、不能字节精确；可维护性最好 | 无需回滚 | 澄清 Q1 证明 `--choice 3` 足够 |
| **B. 特例分支 + 硬编码，pre-QCoreApplication**（即当前 diff 形状） | `argc==2 && argv[1]=="--version"` → 打印单一常量 → return 0，置于 QCoreApplication 之前（diff:20,44-47） | 约 6 行；引入第二条启动路径；版本字面量成第二真相（`.pro` 无 VERSION） | 低（单文件 revert） | Q1 确认需要字节确定/PID-free 探针 |
| **C. 统一解析器（表驱动 + 单一 kVersion 常量）** | 把 `--version`/`--choice` 收敛到一张规约表，校验后统一派发，版本走同一常量 | 要改已接受的 T-003 解析块，回归面变大（AC-U/AC-I）；复杂度中；未来加 flag 收益最大 | 中（触及已接受代码） | 本期确定还要加 ≥2 个 flag |
| **D. 构建期注入版本**（.pro VERSION / `-DAPP_VERSION` / git describe） | 版本来自构建系统，`--version` 打印真实值 | 触及 `.pro`（违反 T-004 out of scope，T-004 requirement.md:46）、交叉编译/可复现问题；复杂度中高 | 中 | `--version` 要对人/发布负责、必须真值 |

**推荐：B，但以 Q1 为前提**——只有确认存在“需要字节确定 / 无 PID”的真实消费方，才做 B；否则选 A。

**切换条件：**
- → **A**：Q1 表明 `--choice 3` 已满足验收（无字节级需求）。
- → **C**：本期已排期 ≥2 个新 flag，或解析逻辑需被其它入口复用。
- → **D**：版本号成为对外/发布事实，或引入 tag/构建号。

## TL3 — 风险与回滚

| # | 失败模式 | 触发/证据 | 影响 | 观测指标 | 等级 |
|---|---|---|---|---|---|
| 1 | stdout 污染/半截输出 | 版本成功只在 diff:45 输出，此前无 stdout（diff:12-41 全是校验与 stderr）；`std::endl` 触发 flush | 字节断言失败 | 成功 stdout==19B、非法==0B | 低 |
| 2 | stdin 阻塞 | 版本路径在 `std::cin`（main.pre.cpp:59）前 return（diff:46-47） | 挂起/超时 | AC-V2：开管道不关闭，2s 内 rc0（T-004 requirement.md:53） | 低 |
| 3 | Qt init 副作用/stderr | 版本路径在 QCoreApplication（diff:49）前返回，故无 Qt；若重构把构造前移则破 | AC-V1/U3（requirement.md:52,64）失败 | stderr 0B；无 Qt 警告 | 中 |
| 4 | parser 漂移 | 解析由单一 validUsage 变为 if/else 双分支 + usage 文案两处（diff:20-41） | 再加 flag 需同改分支与 usage | 代码审查 | 中 |
| 5 | 版本字面量漂移 | "1.0" 硬编码（diff:45），`.pro` 无 VERSION（pro:1-6） | 版本与实际不符 | 发布核对 | 低（D4 已接受） |
| 6 | 语义叠加 | `flagMode` 对 version 也置真（diff:13），version 在读取前 return | 未来在 return 前插入依赖 flagMode 的逻辑会误判 | 代码审查 | 低 |
| 7 | 回归 interactive/`--choice` | diff 未改 :49 之后 | 回归 | 跑 AC-I/AC-V6 | 低；运行结果 **unknown**（未构建） |
| 8 | 构建失败 | 只读未验证 | 无法交付 | `qmake && make` rc | **unknown** |

**回滚步骤：**
- 单文件恢复已提交基线（decisions.md:1-8 记录基线在 T-004 diff 前已提交）：`git restore main.cpp`。
- 无 `.pro`、无依赖、无写入：`--version` 不写文件/日志/Qt 状态（T-004 requirement.md:33 D6）；回滚后重建并复跑 AC-V*/AC-I*/AC-U* 子集。
- no-trace 校验：原 fixture 未改动（requirement.md:33,76）。

**可观测指标：** `--version` stdout==19B / stderr==0B / rc 0 / wall<2s / 不含 `PID=`；非法 stdout==0B / stderr 含 Usage 与 --version / rc 2；`--choice 1/2` → WTERMSIG 11/6；`--choice 3` → rc0；交互三行固定文案仍在。

**unknown 保留：** 宿主 Qt 在 choice 路径的实际 stderr 行为（T-003 假定为空，此处未复测）；构建是否通过；harness 是否真需字节级断言。

## TL4 — 与既有决策一致性

**反事实提案：** “把参数解析移到 QCoreApplication 之后，并接受 `--version=1` 写法。”

**冲突点：**
1. **T-003 R3（T-003 requirement.md:112）+ main.pre.cpp:19-21 设计注释**：Qt 会改写 argc/argv，故刻意用原始 argv 在构造前解析。移到构造后而不先复制 argv，解析器可能读到被 Qt 重写后的参数，直接违背 R3。
2. **T-003 D3（T-003 requirement.md:27）**：非法用法须 stderr usage + rc2 且 **stdout 为空**，并“先校验后打印 banner”。构造后再解析若不先复制 argv，校验语义不可靠。
3. **T-003 语法一致性**：T-003 明确把 `--choice=1` 列为非法（T-003 requirement.md:47 out of scope；行为契约 :61）。接受 `--version=1` 会让同一解析器对 `=` 语法“version 合法、choice 非法”。
4. **T-004 自身**：`--version=<x>` 在 out of scope（T-004 requirement.md:45）；D1 规定 argc==2/argv[1]（:28），Assumption 3 同（:70）；AC-V4 要求 `--version=1` → rc2/stdout 空（:55）。
5. **T-004 的 Qt-free 目标**：AC-V1/U3 要求成功路径 stderr 0B（:52,:64），Assumption 4 明说版本路径不需要 QCoreApplication（:71）。解析移到构造后意味着版本路径也过 Qt 初始化，可能引入 stderr。

**复评/撤回条件（满足才可推翻）：**
- 引入统一解析层（如 QCommandLineParser）并显式采纳 GNU `--opt=value` 语法时，需新增 ADR **同时**修订 T-003 D3/契约:61 与 T-004:45，并补 `--choice=1` 行为测试；只允许对所有 flag 一致，不允许仅对 version 放开。
- 若必须构造后再解析，需先复制 argv（保住 R3），并给出“版本路径在 Qt 初始化后 stderr 仍为 0”的实测字节证据，才可撤回 Assumption 4。
- 任一撤回都需新提交（基线已提交，decisions.md:1-8），保持 diff 诚实。

## TL5 — 评审把关

**范围：** 仅依 T-004 requirement.md + T-004.authoritative.diff；diff 只改 `main.cpp`（与 AC-U1 “unmodified .pro” 一致）。只读，未构建。

**与 AC 的静态核对：**
- AC-V1：diff:45 输出 `test-crash-app 1.0\n`，正好 19B（14+1+3+1，与 requirement.md:52 一致）；在 QCoreApplication 之前 return，无 banner/菜单，stderr 0。通过。
- AC-V2/V3/V4/V6、AC-U2/U3：`--version x`、`x --version`、`--choice 1 --version`、`--version=1`、`-v`、`--choice 4/abc/""/-1/01`、`--choice 1 extra` 均落入 else→usage rc2（diff:20-39）；version 路径无 stdin、无前置 stdout。静态一致。
- AC-V5：diff 未触及 :49 之后（banner/menu/prompt/invalid 文案原样）。静态一致。
- AC-U1：需构建，**unknown**；diff 未加 include（`strcmp` 已在 main.pre.cpp:1,29 使用），`.pro` 未改，推断可编译。

**Findings：**

| ID | severity | 证据 file:line | 问题 |
|---|---|---|---|
| F1 | minor | T-004 requirement.md:18 | 用无具名 flag 的 "future flags" 支撑新增功能，属推测性收益；建议评审记录明确它是脚手架而非用户功能。 |
| F2 | minor | requirement.md:52,58,59,61 引用 main.cpp:43/55/56/50/66 | 这些是改动前行号；diff 净增 12 行（diff:5 头 `@@ -20,22 +20,34 @@`），改后 invalid 移≈:62、banner≈:55。作回归 oracle 的行号会漂，按旧号核对会指错；建议以字符串为 oracle，行号标 pre/post。 |
| F3 | minor | T-004.authoritative.diff:34-35 | usage 两次拼接 argv[0]（`Usage: <p> --choice <1\|2\|3> \| <p> --version`），argv[0] 含空格时可读性差；requirement.md:69 声明不做字节校验，故不阻塞。 |
| F4 | minor | diff:44-49 | version 走“pre-Qt 直接 return”，choice/interactive 走“构造 Qt 后 banner”，形成两条启动路径；当前受 Assumption 4 授权（requirement.md:71），但未来改动易破 AC-U3 的 stderr=0。 |
| F5 | minor | diff:45 + test-crash-app.pro:1-6 | 版本 "1.0" 硬编码，`.pro` 无 VERSION，无单一真相；已由 D4/Assumption 1 接受，仅记录维护风险。 |
| F6 | info | diff:13 vs main.pre.cpp:44 | `flagMode` 在 version 分支也被置真，version 在读取 flagMode 前 return，无功能缺陷；语义上 flagMode 已从“choice 模式”漂成“任一 flag”，后续勿据此分支。 |
| G1 | 非 defect（验证缺口） | AC-U1 | 只读未构建；diff 未加 include、`.pro` 未改，推断可编译，构建结果 unknown。 |

**Verdict：approve**（附 F1–F6 非阻塞记录）。依据：功能行为与 AC-V1/V2/V3/V4/V6/U2/U3 静态一致，无 blocking/major；构建未验证（unknown）但无新增依赖/头文件/源文件。若团队要求 AC 行号 oracle 严格，F2 是唯一可升级为 changes-requested 的理由。