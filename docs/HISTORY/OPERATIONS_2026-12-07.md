# 操作手册（OPERATIONS）

> 层级：L2 操作｜状态：✅ 当前有效｜最后更新：2026-12-07
> 本文合并 setup/conductor start/qmake/deploy preflight 四份单一操作手册；历史原文在 `docs/archive/operations-legacy/`。

## setup --status

<!-- merged from SETUP_STATUS.md -->

> 层级：L2 操作｜状态：✅ 已实现（3 条契约测试，2026-12-01）｜最后更新：2026-12-01
> 目的：把“MCP 有没有注册、是否 stale、skills 是否缺失/过期、RAG 是否可用”收成一个只读入口，并直接给下一步动作。

---

### 1. 用法

```bash
aiflow setup --status          # 人类可读
aiflow setup --status --json   # 机器可读
aiflow setup --status --strict # 有 issue 时退出码 1（CI/脚本）
```

只读：不写 `~/.claude.json`、不装 skills、不改配置。

### 2. 报告内容

- **python/runtime**：当前解释器、是否绿色纯净版 runtime、期望的 MCP 启动器；
- **MCP**：`~/.claude.json` 是否注册、命令是否存在、是否指向当前 runtime、serve 状态（pid/fingerprint/stale）；
- **skills**：已安装数量、缺失、过期（按 manifest 源文件 sha256 对比）；
- **RAG**：`lancedb` / `sentence_transformers` 是否可用；
- **next actions**：需要执行的命令（如 `aiflow setup`、`setup --install-cc-skills`、Reload Window）。

### 3. 典型输出

```text
aiflow setup status (v0.1.0)
python: 3.11.18 /home/user/aiflow/runtime/python/bin/python3
runtime: /home/user/aiflow/runtime/aiflow

MCP: registered=True command_exists=True matches_expected=True stale=True
  config: /home/user/.claude.json
  command: /home/user/aiflow/runtime/aiflow
  expected: /home/user/aiflow/runtime/aiflow

skills: installed=7 missing=[] outdated=[]
  root: /home/embedsky/.claude/skills

RAG: available=True missing=[]

next actions:
- MCP server stale: reload VS Code window / start a new CC session
```

### 4. 边界

- 不自动重启 MCP/CC；stale 只给动作提示。需要脚本判断时用 `aiflow serve --check --json`：运行中 server stale 会退出 1，并给出 CLI 替代/重载建议。
- 不自动安装/覆盖 skills；缺失/过期只给命令。
- 不判断项目是否需要 RAG；只报告依赖是否存在。
- `--strict` 仅用于脚本判定，不改变普通 status 的只读语义。

### 5. 测试

`tests/contract/test_setup_status.py`：

- 空 HOME → MCP 未注册、skills 缺失、给出 `aiflow setup`；
- 安装 skills + 伪造 MCP 条目 → 识别已注册/命令存在/skills 不缺，并提示 MCP 与当前 runtime 不一致；
- CLI `setup --status --json` 可解析。

### 6. 默认工作集（2026-12-02，ADR-085）

持久工作集不必每次传 `--vault-root/--data-root`：

```bash
aiflow setup --default-workspace /home/embedsky/aiflow-real-8007
aiflow setup --show-defaults
```

- `--default-workspace <ws>` 要求 `<ws>/vault` 与 `<ws>/data` 都存在，原子写入 `~/.aiflow/defaults.yaml`；`--dry-run` 只展示。
- 解析优先级：`AIFLOW_VAULT_ROOT`/`AIFLOW_DATA_DIR` > `defaults.yaml` > 工具目录 `vault/`、`data/`。
- 已有 MCP server 需重启/Reload Window 才能读到新 defaults。
- `--show-defaults` 只读，显示 defaults 文件、已配置值与实际生效值。

---

## conductor start

<!-- merged from CONDUCTOR_START.md -->

> 层级：L2 操作｜状态：✅ 已实现（32 条契约测试，2026-12-02）｜最后更新：2026-12-02
> 目的：P0 可用性——让 conductor/roles/playbook/handoff 成为默认路径，而不是主 CC 的可选项。

---

### 1. 为什么

A/B 第一轮发现：agent 在 25 次预算下会跳过 `analyze/retrieve/playbook/roles/handoff`，直接读代码。  
`conductor start` 把这些动作合并成**一次调用**，并产出可直接执行的 packet。

### 2. 用法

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

### 3. 它做什么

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

### 3.1 一次定位：`conductor context`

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

### 3.2 stage 自动化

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

### 4. 意图 → 状态

| intent | playbook | phase | 首角色 |
|---|---|---|---|
| onboard | existing_code_onboarding | 保持 `code_init` | project-analyst |
| architecture | architecture_review | `code_init → requirement` | architect |
| change | feature_development | `code_init → requirement` | requirement |
| bug | debug_crash | `code_init → requirement` | debugger |

非法阶段转移不会强改，会在 `warnings` 里提示，由用户显式 `aiflow state set`。

### 5. 安全与边界

- 只写工具侧 `data/` 与 `vault/`；不写项目源码。
- `--dry-run` 零写入；`--no-attach` 禁止自动建项目。
- 不替代主 CC 的路线确认：packet 是建议 + 初始化，阶段推进仍需用户确认。
- 不自动起子 agent；角色派发仍由主 CC 执行。

### 6. 验证

- 契约测试：`tests/contract/test_conductor_start.py`（32 条：start 12 + context 3 + stage 17）。
- 真实 CLI 冒烟：绿色 runtime 在 8007 armA 上 `--intent architecture` 成功写入 task/state/events/packet。
- **2026-12-01 全新目录验收**：`init`（c-qmake）→ 在项目 cwd 直接 `conductor start --intent architecture`（不传 `--profile`）→ `stage start scope` → `stage finish scope --status ready_for_review`；packet/state/handoff frontmatter/events/next stage/`conductor context` 全部通过，源码零写入。
- **2026-12-01 第六轮新 CC 自主测试**（13 次 Bash，首次无阻断）：接管全链路通过；仅剩 `doctor --profile <目录>` 报错不友好、子目录 `.pro` 不参与 analyze 指纹（已修）。
- **2026-12-01 第五轮新 CC 自主测试**（25 calls）：核心接管链路稳定；暴露并已修复 `init --json` 缺失、`--project` 未说明是项目名、`init --output` 自定义目录被 conductor 误拒、packet 的 `retrieve` 命令签名错误、`doctor` 无 profile 不按 cwd 自动解析、小写 `pro` 命中 `PROGBAR`。
- **2026-12-01 第四轮新 CC 自主测试**（24 calls）：同一流程在带模板门禁的新 runtime 上通过；暴露并已修复 `--industry/--mode` 不覆盖已 attach 项目、`--data-root` 隔离环境找不到 profile、符号 snippet 只显示前一段闭合括号。
- **2026-12-01 第三轮新 CC 自主测试**（25 calls 内）：真实 d8007 副本上跑通 `init → conductor start → brief_doctor → code_structure` 两阶段，源码零修改；暴露并已修复 5 个卡点：`doctor --json` 与其他命令信封不一致、task id 错误缺示例、`confidence: mixed (...)` 被拒、stage start 模板可被直接 finish、packet 命令缺 `--vault-root`。
- 与 `playbook next`（ADR-084）配合：onboarding 结束后的路由仍在 playbook 里声明。

---

## qmake preflight

<!-- merged from QMAKE_PREFLIGHT.md -->

> 层级：L2 操作｜状态：✅ 已实现（3 条契约测试，2026-12-01）｜最后更新：2026-12-01
> 背景：D8007 的 README 指定 `/opt/Qt5.14.2/.../qmake`，但 `init` 曾预填 PATH 上的 `/usr/bin/qmake`，可能让 host build 用错 Qt。

---

### 1. init 的行为

对 `qt-qmake` / `c-qmake` 项目，`aiflow init` 会：

1. 从 `README*` 与 `docs/*.md` 提取绝对 qmake 路径（如 `export QMAKE=/opt/Qt5.14.2/.../qmake`）；
2. 若**恰好一个**候选在当前主机存在 → 预填 `build.host.qmake`，并加 gap `auto-detected from docs (verify)`；
3. 若**多个**候选存在 → 不猜，加 gap `multiple qmake candidates ... choose one`，回退 PATH；
4. 若 docs 提到但主机上不存在 → 加 gap 提示路径不存在；
5. 若 docs 没有候选 → 沿用 PATH 上的 qmake（原行为）。

### 2. doctor 的行为

- 运行 `qmake -query QT_VERSION`，在 `doctor` 输出 `qmake_version`（info）；失败则 warn。
- 若 profile 的 `build.host.qmake` **不等于** README/docs 中存在的候选，输出 `qmake_candidates` warn，提示构建前核对。

### 3. 真实例子

D8007 lab：

```text
README: export QMAKE=/opt/Qt5.14.2/5.14.2/gcc_64/bin/qmake
init  → build.host.qmake 自动填该路径
doctor → qmake_version: /opt/Qt5.14.2/.../qmake: Qt 5.14.2
```

### 4. 测试

`tests/contract/test_qmake_preflight.py`：

- README 单一 qmake → init 预填；
- README 多候选 → gap；
- profile qmake 与 README 不一致 → doctor warn。

### 5. 边界

- 只解析绝对路径 `/.../qmake`（含 Windows `C:/.../qmake`）；不做版本排序/自动选择。
- 不修改项目源码/构建；只影响 profile 草稿与 doctor 提示。
- 需要用户/团队确认 kit 时，仍以 `doctor` 的 warning 为准。

---

## deploy preflight

<!-- merged from DEPLOY_PREFLIGHT.md -->

> 层级：L2 操作｜状态：✅ 已实现（2026-12-03）｜相关：`docs/PROFILES.md`、`docs/EVIDENCE_AND_RAG.md`
> 目的：在 `scp`/`mv` 之前发现 SSH、目录、服务、policy、二进制一致性和备份问题，避免“文件已换、进程未重启”的半部署。

---

### 1. 用法

```bash
aiflow deploy --profile <profile.yaml> --no-rebuild \
  --artifact <build-target/D8007.bin> --preflight
```

- `--preflight` 只读：不 mkdir、不上传、不重启。
- 也可以先用 `aiflow deploy --help` 查看；`--artifact` 可省略（用 profile `deploy.local_artifact`）。

### 2. 检查项

| 项 | 说明 |
|---|---|
| SSH / target_dir | `ssh <host> test -d <target_dir>`；不可达/目录不存在直接失败 |
| 服务 | `systemctl is-active <service>`（配置了 service 时） |
| 二进制一致性 | 本地 sha256 vs 远端 `sha256sum`；相同则 warning：部署只会重启 |
| 备份 | 远端 `*.bak-*` 是否存在；没有则 warning 并给出 `cp -p` 命令 |
| restart policy | 先 `policy.check(ssh_run, restart_cmd)`；`ask/deny` 时 warning，建议先 approve |
| 产物 | 本地 artifact 是否存在 |

### 3. 输出示例（D8007，2026-12-03）

```json
{
  "same_binary": true,
  "backup": "/userdata/D8007/Firmware/D8007.bin.bak-20261203-085155",
  "policy_blocked": true,
  "service_active": true,
  "warnings": [
    "remote binary already matches the local artifact; deploy would only restart the service",
    "restart would be blocked by policy: ssh_run requires first-time confirmation"
  ]
}
```

### 4. 正常 deploy 的变化

- restart policy 检查已移到 **mkdir/scp 之前**：`ask/deny` 时直接失败，**不再上传**。
- 错误信息会写 `Nothing was uploaded (preflight policy check)`。
- **自动备份**：替换前在同一次 ssh 内 `cp -p` 旧二进制到 `.bak-<timestamp>`；备份失败则中止，不替换。返回 `backup_created` / `backup_path`。
- **服务详情**：重启后返回 `new_pid` / `n_restarts` / `service_result` / `service_started_at`；旧进程 stop-sigterm 超时被 KILL 不再被误读为部署失败（以 `service_active` 和新进程为准）。
- `--preflight` 只读；真正的 deploy 仍需要用户确认重启/部署。

### 5. 边界

- 仅 SSH deploy adapter 支持 `--preflight`；其它 adapter 会明确失败。
- 自动备份已实现；preflight 仍只报告已有备份，不写远端。
- 业务层验收（界面/串口/网络）仍需用户提供判据。

---
