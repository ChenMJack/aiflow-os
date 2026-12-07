# `aiflow conductor start`：一键进入结构化流程

> 层级：L2 操作｜状态：✅ 已实现（32 条契约测试，2026-12-02）｜最后更新：2026-12-02
> 目的：P0 可用性——让 conductor/roles/playbook/handoff 成为默认路径，而不是主 CC 的可选项。

---

## 1. 为什么

A/B 第一轮发现：agent 在 25 次预算下会跳过 `analyze/retrieve/playbook/roles/handoff`，直接读代码。  
`conductor start` 把这些动作合并成**一次调用**，并产出可直接执行的 packet。

## 2. 用法

```bash
# 绿色纯净版
~/aiflow-green/runtime/aiflow conductor start --intent onboard

# 仓库开发（绿色 runtime + 仓库源码）
AIFLOW_DEV_REPO=$PWD runtime/aiflow conductor start --intent architecture
AIFLOW_DEV_REPO=$PWD runtime/aiflow conductor start --intent change --task T-CHANGE-20261201

# 新会话恢复（一屏：state + summary + 最近记忆 + 下一步）
AIFLOW_DEV_REPO=$PWD runtime/aiflow resume --project <p>
```

| 参数 | 说明 |
|---|---|
| `--profile` | 省略时按 cwd 向上解析 |
| `--project` | vault 项目名；省略用 profile.name |
| `--intent` | `onboard`（默认）/ `architecture` / `change` / `bug` |
| `--task` | 指定 task；省略时同 playbook 复用 `active_task`，切换 playbook 自动新建 |
| `--playbook` | 显式指定，覆盖 intent 映射 |
| `--vault-root` / `--data-root` | 隔离环境 |
| `--no-analyze` | 跳过 analyze（大项目/离线） |
| `--no-attach` | 项目未 attach 时直接失败，不自动创建 |
| `--dry-run` | 只输出 packet，不建 task/state/events |
| `--json` | 机器可读输出 |

## 3. 它做什么

1. 解析 profile（`--profile` 或 cwd 向上）。
2. 跑 `brief` + `doctor`（+ 默认 `analyze`）。
3. 选择 playbook：`onboard→existing_code_onboarding`、`architecture→architecture_review`、`change→feature_development`、`bug→debug_crash`。
4. 自动 `project attach`（若 vault 项目不存在）、创建 `handoffs/<task>/task.md`。
5. 更新 `state.yaml`（phase/role/playbook/active_task/roles_used），追加 `events.jsonl`。
6. 写 `handoffs/<task>/packet.md`，内容：
   - 项目快照（type/root/brief/doctor/analyze）；
   - 剧本阶段（role/entry/outputs）；
   - 第一个动作 + 精确命令（`role show`/`playbook show`/`retrieve`）；
   - 约束（不重复跑工具、不编需求、批量提问、每 stage 更新 handoff/state/events）。

## 3.1 一次定位：`conductor context`

```bash
aiflow conductor context "LCD_Update" --profile <profile> --top-k 5
```

一次返回：

- 模块表（files/symbols）；
- 命中符号/文件行的 `file:line` 与 snippet；
- warnings；
- 下一步建议。

用途：替代“先想用 analyze 还是 retrieve”的决策；agent 一次调用就能拿到定向上下文。索引缺失时会自动跑一次 `analyze`。

召回规则（2026-12-01 改进）：

- 按符号频率做 IDF 近似，`main`/`window` 等泛词降权；
- 文件路径命中加分（如 `InPlcComm.c` 的 `plc`）；
- 过滤第三方目录（JPEG/FreeType/libpng/minizip 等）噪声，除非 query 明确命中路径；
- ASCII token 用标识符/camel 边界匹配（`serial` 不命中 `Serialize`，`winMain` 仍命中 `main`）；
- 最终结果每文件最多 2 条，避免一个窗口文件占满。

## 3.2 stage 自动化

```bash
# 开始一个 stage：建 handoff 骨架 + 设 role + event
aiflow conductor stage start --project <p> --stage scope

# 结束：校验产物 frontmatter、更新状态、记录预算
aiflow conductor stage finish --project <p> --stage scope \
  --status ready_for_review --evidence docs/architecture.md:1-10 --tool-calls 5

# 角色报告直接落盘（`-` 读 stdin），替代主 CC 手抄
aiflow conductor stage finish --project <p> --stage scope --report - \
  < role-report.md
```

- 产物路径来自 playbook 的 `outputs`，自动替换 `<task>`。
- `.json` 产物写成合法 JSON（不是 Markdown frontmatter）；`finish` 只校验 JSON 可解析。
- `.md` 产物用 handoff frontmatter；`confidence: high/medium/low/mixed` 会归一为
  `inferred/unknown` 并 warning；`mixed (verified/inferred)` 这类带括号写法也能识别。
- `finish --evidence` 会**合并**已有 `evidence_refs`，不会覆盖。
- 缺产物/ frontmatter 非法时 `finish` 拒绝；`--tool-calls` 按 **同一 task + 同一 role 累计**，超过角色预算（`stop_rules.max_tool_calls`）默认**拒绝**，确认超支合理时加 `--allow-budget`（会留 warning/event）。
- 不传 `--tool-calls` 时预算无法校验，`finish` 会写 `tool_calls not provided; role budget ... not enforced`；packet 已把 `--tool-calls <n>` 写进建议命令。
- `--report <file|->` 把角色报告正文写入该 stage 的**第一个 Markdown 产物**：保留 frontmatter，替换占位正文，随后照常改 status/合并 evidence；`stage_end` event 会带 `artifacts`。报告为空/读不到则拒绝，不写任何文件。
- 多产物 stage：`--report` 只写第一个 Markdown；其余产物必须保留 stage start 的 frontmatter。整文件覆盖导致 frontmatter 丢失时，加 `--repair-frontmatter` 补默认元数据并继续，同时写 warning/event（`frontmatter_repaired: true`）。
- **占位内容门禁**：stage start 写入的模板正文（`Created by aiflow conductor stage start` /
  JSON `note`）未被替换时，`finish` 到 `ready_for_review|verified|approved|done` 会被拒绝；
  确实要保留模板时加 `--allow-placeholder`，此时会写 warning/event（`placeholder_accepted: true`），下游可识别。
- 输出下一步 stage 名称，便于主 CC 继续。
- **注意**：顶层 `aiflow stage advance` 是旧 workflow 的门禁命令；playbook 阶段请用
  `aiflow conductor stage start|finish`（conductor packet 会直接给出这两条命令，并带上
  `--vault-root`，新会话不必再靠环境变量）。
- task id 必须是 `T-<字母数字/连字符>`，例如 `T-takeover-recon`；错误信息会给出示例。

## 4. 意图 → 状态

| intent | playbook | phase | 首角色 |
|---|---|---|---|
| onboard | existing_code_onboarding | 保持 `code_init` | project-analyst |
| architecture | architecture_review | `code_init → requirement` | architect |
| change | feature_development | `code_init → requirement` | requirement |
| bug | debug_crash | `code_init → requirement` | debugger |

非法阶段转移不会强改，会在 `warnings` 里提示，由用户显式 `aiflow state set`。

## 5. 安全与边界

- 只写工具侧 `data/` 与 `vault/`；不写项目源码。
- `--dry-run` 零写入；`--no-attach` 禁止自动建项目。
- 不替代主 CC 的路线确认：packet 是建议 + 初始化，阶段推进仍需用户确认。
- 不自动起子 agent；角色派发仍由主 CC 执行。

## 6. 验证

- 契约测试：`tests/contract/test_conductor_start.py`（32 条：start 12 + context 3 + stage 17）。
- 真实 CLI 冒烟：绿色 runtime 在 8007 armA 上 `--intent architecture` 成功写入 task/state/events/packet。
- **2026-12-01 全新目录验收**：`init`（c-qmake）→ 在项目 cwd 直接 `conductor start --intent architecture`（不传 `--profile`）→ `stage start scope` → `stage finish scope --status ready_for_review`；packet/state/handoff frontmatter/events/next stage/`conductor context` 全部通过，源码零写入。
- **2026-12-01 第六轮新 CC 自主测试**（13 次 Bash，首次无阻断）：接管全链路通过；仅剩 `doctor --profile <目录>` 报错不友好、子目录 `.pro` 不参与 analyze 指纹（已修）。
- **2026-12-01 第五轮新 CC 自主测试**（25 calls）：核心接管链路稳定；暴露并已修复 `init --json` 缺失、`--project` 未说明是项目名、`init --output` 自定义目录被 conductor 误拒、packet 的 `retrieve` 命令签名错误、`doctor` 无 profile 不按 cwd 自动解析、小写 `pro` 命中 `PROGBAR`。
- **2026-12-01 第四轮新 CC 自主测试**（24 calls）：同一流程在带模板门禁的新 runtime 上通过；暴露并已修复 `--industry/--mode` 不覆盖已 attach 项目、`--data-root` 隔离环境找不到 profile、符号 snippet 只显示前一段闭合括号。
- **2026-12-01 第三轮新 CC 自主测试**（25 calls 内）：真实 d8007 副本上跑通 `init → conductor start → brief_doctor → code_structure` 两阶段，源码零修改；暴露并已修复 5 个卡点：`doctor --json` 与其他命令信封不一致、task id 错误缺示例、`confidence: mixed (...)` 被拒、stage start 模板可被直接 finish、packet 命令缺 `--vault-root`。
- 与 `playbook next`（ADR-084）配合：onboarding 结束后的路由仍在 playbook 里声明。