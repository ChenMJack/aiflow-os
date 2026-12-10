# UI 工作台与角色工作流可视化

> **Reference，非路线**：只读看板够用；原生表单/深链等按真实摩擦再做。
> 当前目标见 `docs/FOCUS.md`，不要为 UI 扩平台。

> 层级：L2 操作｜状态：✅ P0-P4 已实现（2026-12-03）；残项见 `docs/STATUS.md`｜上位：`ARCHITECTURE.md`
> 目的：把“主 CC 在 VS Code 里执行剧本”和“UI 里看当前角色/产物、轮次结束后改角色/剧本”合成一个可持续演进的形态。

---

## 0. 一句话

**CC 在 VS Code 里跑剧本；UI 在后台显示当前 stage / 当前角色 / 下一个角色 / 角色产物；一轮结束后，UI 才允许安全地修改角色或剧本。**

---

## 1. 用户愿景（整理）

1. 正式使用 aiflow 时（首次配置之后），后台自动启动 UI。
2. UI 能看到当前主 CC 的剧本：当前 stage、当前角色、下一个角色、之前角色的产物（中转结论、交接文件、记忆）。
3. 不需要在 UI 里看角色“怎么思考”；思考过程在 VS Code 的 CC 里看，UI 只看**产物**。
4. 一轮问答结束后，才能修改/保存角色与剧本；运行中只读或只存草稿。
5. 后续可以从 UI 发起一次正式 aiflow 对话（非首次配置）。
6. 一轮结束后，根据实际使用情况优化角色/剧本；下次类似场景更顺。
7. 视觉上希望看到“主 CC 开了子角色对话、当前谁在工作”，但**不要求原始推理**。

---

## 2. 现状盘点（2026-12-02）

| 能力 | 现状 | 缺口 |
|---|---|---|
| 只读看板 | `aiflow dashboard --serve` 读 `state/events/handoffs`，单/多项目 HTML | 与可写 UI 分离；无当前角色生命周期；无编辑 |
| 角色/剧本编辑 | `aiflow edit serve`：角色表单、剧本流程拖拽/增删 stage/排序/缩放/全屏、preview/apply/history/rollback | 不读 handoffs/events；无“整角色/剧本新建/删除”；手动启动 |
| 剧本执行 | `conductor start/suggest/stage start/stage finish`：task/handoff/state/events/packet、产物校验、预算门禁 | 派角色仍由主 CC 手工做；无 role 生命周期事件 |
| 角色间产物 | `handoffs/<task>/packet.md`、stage 产物、`state.yaml`、`events.jsonl`、`knowledge/` | UI 不展示；主 CC 需手工把 bounded 文件传给角色 |
| 循环/重试 | `stage finish --status changes_requested` 超过 `max_review_loops` 会拒绝（`--allow-loop` 例外）；`blocked` 不受限 | UI 不展示已用轮次 |
| 角色工具 | `conductor role start` 校验 role.yaml 存在、stage 角色一致（`--allow-hat` 例外）、`--tool` 白名单；`role guard` 可直接调用 | UI 表单不展示 role guard 结果 |
| 真实使用证据 | 2026-12-02 场景 A-E：E 派 architect 角色，9 次工具调用，报告落 handoff | UI 完全没用到；多角色完整闭环未跑 |

**结论**：骨架有，展示层和执行层是分离的；这轮只用了执行层的一半。

---

## 3. 设计原则（硬边界）

1. **vault 是唯一事实源**：UI 只是视图 + 编辑器，不引入第二份状态；缓存可重建。
2. **UI 不展示原始 chain-of-thought**：只展示角色状态、提问、报告、产物、工具调用数、事件。
3. **单一 Conductor**：UI 不并发起自治角色；派发仍由主 CC 决定。
4. **一轮结束才可改**：stage 运行中有锁；UI 可预览，apply 需等 stage finish，或写 pending 草稿。
5. **只写 vault**：UI 不改公司源码、不改 `/opt/D8007`、不建项目 `.aiflow/`。
6. **默认本机**：loopback + token；不做远程多用户。
7. **跨平台**：Linux/Windows 都要真实验收后再宣称完成。
8. **不新增执行器**：P0/P1 不改变 conductor 的“建议而非执行器”定位（ADR-052）。

---

## 4. 使用场景

### 场景 A：正式会话自动拉起 UI

用户在 VS Code 里对主 CC 说“继续 D8007”。
主 CC 执行 `conductor start/resume`；若用户配置开启 `ui.autostart`，后台确保 UI 在跑，并打印 URL/token。
UI 打开后显示当前 task/playbook/stage/role，不打断 CC。

### 场景 B：会话中看时间线

UI 的“会话”页展示：

- 顶部：项目、playbook、active task、当前 stage、当前角色、状态（idle/running/waiting_user）。
- 时间线：已完成 stage（角色、产物、提问数、工具调用）；当前 stage（角色状态）；下一个 stage + 角色。
- 产物区：`packet.md`、stage 产物、报告、memory candidates 的链接/摘要。
- 事件区：最近 N 条 `events.jsonl`。

### 场景 C：一轮结束后改角色/剧本

stage 运行中：UI 的 apply 返回 409，提示“当前 stage 运行中，已保存为 pending 草稿”。
stage finish 后：UI 提示“可以应用 pending 草稿”，应用走 schema + `.history` + rollback。

### 场景 D：会话后优化

任务完成后，UI 显示“本轮回顾”：每个 stage 的角色、工具调用、提问、产物、阻塞点。
用户按需修改角色 prompt/预算/剧本顺序；改动有历史和回滚；下一次类似任务复用。

### 场景 E：从 UI 发起正式对话（后续）

UI 提供“开始会话”按钮/深链；由 VS Code 侧执行，不由 aiflow Web 服务直接控制 CC。
在没有 bridge 之前，UI 只提供“生成启动提示词/复制命令”。

---

## 5. 信息架构

合并现在的 `dashboard --serve` 与 `edit serve` 为一个 workbench（可保留两个端口做兼容，但页面统一）：

| 页面 | 内容 | 读写 |
|---|---|---|
| `/` 工作台 | 项目卡、当前 playbook/stage/role、最近事件、快捷入口 | 只读 |
| `/session/<project>` | 会话时间线、角色状态、产物、事件、pending 草稿 | 只读（P0）；编辑入口（P1） |
| `/roles` `/roles/<name>` | 角色列表/表单；新建/删除（P2） | 编辑 |
| `/playbooks` `/playbooks/<name>` | 流程可视化、stage 增删排序、预算；新建/删除（P2） | 编辑 |
| `/projects` `/projects/<name>` | state、产物、handoff、历史 | 编辑 state |
| `/history/<kind>/<name>` | 版本列表/回滚 | 编辑 |
| `/guide` | 使用指南 | 只读 |

---

## 6. 数据与事件模型

### 6.1 现有

- `vault/projects/<p>/state.yaml`：`active_task`、`active_stage`、`playbook`、`role`、`roles_used`。
- `events.jsonl`：`conductor_start`、`route`、`stage_start`、`stage_end`。
- `handoffs/<task>/packet.md` + 各 stage 产物 + `task.md`。
- `knowledge/`、`requirements/`、`candidates/`。

### 6.2 新增（append-only，不破坏现有事件）

| 事件 | 写入者 | 字段 |
|---|---|---|
| `role_start` | 主 CC / `conductor role start` | task, stage, role, agent_ref, started_at |
| `role_question` | 主 CC | task, stage, role, count, blocking, summary |
| `role_end` | 主 CC / `conductor role end` | task, stage, role, status, tool_calls, artifacts[], report_path |
| `artifact` | conductor/stage finish | path, kind, bytes, status |
| `session_start` | `conductor start` | project, playbook, task, started_at |

### 6.3 运行时快照（可选缓存）

`vault/projects/<p>/runtime.yaml`：当前 session/role/status/last_event/lock 持有者。
**可由 state + events 重建**；UI 读不到时回退到事件重放。不要把它当第二事实源。

### 6.4 角色产物

- 角色返回的报告 → stage 第一个 Markdown 产物（现有 `stage finish --report`）。
- 提问 → `role_question` 事件 + 可选 `questions.md`。
- 交接 → `handoffs/<task>/`。
- 记忆候选 → `knowledge/candidates/`，用户确认后写 sessions/decisions。

---

## 7. 角色派发执行器（与 UI 的关系）

目标：让“当前谁在工作”可记录，但不引入自治。

```bash
aiflow conductor role start --project <p> --stage <id> --role <role>
# 写 role_start；输出 bounded packet 路径 + 角色提示词模板 + 预算
aiflow conductor role end --project <p> --stage <id> --role <role> \
  --status done --tool-calls <n> --report <file>
# 写 role_end + artifacts；校验预算
```

- 主 CC 在起子 agent 前/后调用；子 agent 仍只读、仍由主 CC 派发。
- UI 只读这些事件，显示“当前角色/工具调用数/产物”，不显示推理。
- 后续可让 `role start` 直接输出可粘贴的 prompt，减少主 CC 手工拼装。

**不做**：`role start` 自动 spawn agent；并发多角色；绕过用户确认。

---

## 8. 编辑锁（一轮结束才能改）

- `conductor stage start` 获取项目级锁：`vault/projects/<p>/.locks/stage.lock`（pid/owner/started_at/heartbeat）。
- `stage finish` 释放锁；`role start/end` 刷新心跳。
- UI apply 规则：
  1. 锁存在且心跳新鲜（< N 分钟）→ 只允许 preview；apply 返回 409，可保存 pending 草稿。
  2. 锁不存在或心跳过期（进程已死）→ 允许 apply，提示“锁已过期”。
  3. 用户显式“强制应用”需要二次确认，并写 warning/event。
- pending 草稿：`vault/.history/pending/<kind>/<name>/<ts>.yaml`；stage finish 后 UI 提示应用。
- 所有写入仍走 schema + `.history` + rollback。

---

## 9. 自动启动与生命周期

- `aiflow ui ensure` / `aiflow edit serve --daemon`：
  - 绑定 `127.0.0.1`；端口固定或自动选择；token 文件 `~/.aiflow/ui-token`；pid 文件 `~/.aiflow/ui.pid`。
  - `aiflow ui status/stop`；启动失败不阻塞 CC。
- 自动启动策略：用户级配置 `~/.aiflow/defaults.yaml` 增加 `ui.autostart: true`（默认 false），或 `aiflow setup --ui-autostart`。
- 首次配置/onboarding 不自动拉起；正式会话（`conductor start/resume`）才检查。
- 长驻进程属于需确认动作：只在用户显式开启 autostart 后自动启动。
- Windows：用 detached process + pid 文件；不做 Windows 服务，先保证 `ui status/stop` 可用。

### 9.1 体验层 Target（2026-12-03 用户澄清）

- **自动拉起**：正式会话（`conductor start/resume` 或首个 `role start`）在 `ui.autostart=true` 时调用 `aiflow ui ensure`；可增加 `--open` 用系统默认浏览器打开前台页面。首次 onboarding 不自动拉起。
  - **当前已实现（2026-12-03）**：`aiflow ui ensure --open --project <p>` 启动/复用 daemon 并打开 `/session/<p>` 会话页；页面显示 phase/playbook/task/stage/当前角色/下一 stage、角色时间线、最近事件、active handoff。`ui.autostart=true` 时 `conductor start` 会自动 ensure 并打开该页；UI 失败只 warning，不阻塞 conductor。
- **前台/后台关系**：后台 daemon 只负责 HTTP 与静态页；前台是浏览器标签。浏览器关闭**不会**自动通知服务端；默认策略是“后台保持、下次需要时重新打开 URL”。若要检测前台关闭，需要页面 JS 心跳/WebSocket（可选，不做硬依赖）。
- **一键恢复**：`aiflow ui status` 显示 pid/healthy/url/token；后台在但前台没了 → 重新打开 URL；后台没了 → `aiflow ui ensure` 重启后打开 URL。不要依赖 Windows 服务。
- **一页两态**：默认显示“剧本进行时”（只读）；stage 结束后同一页面切到“编辑角色/剧本”。运行中提交走 pending 草稿，stage finish 后 apply。
- **实时内容**：当前 playbook/stage/角色、已完成 stage、当前角色的产物链接、role 时间线、工具调用数、stage 耗时、stage token（CC 经 `stage finish --tokens` 上报）、最近事件、记忆候选。
- **指标边界**：aiflow 能记录工具调用/耗时/产物/事件；**模型 token 数在 CC 侧**，aiflow 不读取；CC 用 `stage finish --tokens` 上报后，页面展示该 stage 与 task 的累计，不假装能自己算 token。
- **Web 优先**：跨平台、无额外运行时；PyQt/Tauri 壳后置，不阻塞主流程。

---

## 10. 资产生命周期

现有：编辑已有角色/剧本；剧本内 stage 增删/排序；history/rollback。

新增（P2）：

- `aiflow edit role --new <name> --from <template|file>`；UI“新建角色”。
- `aiflow edit playbook --new <name> --from ...`；UI“新建剧本”。
- 删除：移到 `vault/.history/trash/<kind>/<name>/<ts>/`，不直接 `rm`；需 `--yes`。
- 校验：name 正则、role 存在、playbook validate、schema；失败零写入。
- 角色模板：最小 `role.yaml` + `SKILL.md`；剧本模板：最小 stage + budgets。

---

## 11. 从 UI 发起对话（后续）

**边界**：aiflow Web 服务不直接控制 Claude Code。

可行路线：

1. **VS Code 扩展命令**（推荐）：UI 按钮调用 `vscode.commands.executeCommand('aiflow.startSession', {project, playbook})`；扩展负责打开 CC/发送提示词。
2. **深链/复制提示词**：UI 生成 `conductor start` 命令或提示词，用户粘贴到 CC。
3. **受控 bridge**：本地 socket/HTTP 到 VS Code 扩展；需 token + 只允许本机 + 明确用户点击。

在 bridge 落地前，UI 只做“生成启动提示词”，不宣称能一键起会话。

---

## 12. 分阶段路线

### P0：会话时间线（只读）✅ 已实现（2026-12-02）

- `aiflow conductor role start|end` 写 `role_start/role_end` 事件（task/stage/role/status/tool_calls/artifacts/report）。
- `aiflow dashboard`（文本/JSON/HTML/`--serve`）显示：当前角色、role 时间线、下一个 stage+角色、active task 的 handoff 产物；读 `state/events/handoffs`，只读。
- 仍不做锁、不做自动启动、不做新建/删除。
- 验收：`tests/contract/test_conductor_roles.py` + `test_dashboard.py` 覆盖 role 事件、dry-run、未知角色/stage、预算 warning、dashboard 时间线与下一个角色；全量测试通过；零源码写入。
- 用法：派角色前 `conductor role start`，收报告后 `conductor role end`；`aiflow dashboard --project <p>` 查看。

### P1：自动启动 + 编辑锁 ✅ 2026-12-02

- **stage 锁**：`stage start` 取项目级锁 `vault/projects/<p>/.locks/stage.lock`，`stage finish` 释放；`role start/end` 刷新心跳；心跳 45 分钟过期可接管。
- **UI apply**：有新鲜锁时返回 409，把提交内容存到 `vault/.history/pending/<kind>/<name>/<ts>.yaml`；`aiflow edit pending list/apply` 在 stage finish 后应用。
- **daemon**：`aiflow ui ensure/status/stop`；pid/token/log 在 `AIFLOW_HOME`；`setup --ui-autostart/--no-ui-autostart` 写 `ui.autostart`/`ui.port`（setup 本身不启动常驻进程）。
- **跨平台**：POSIX `start_new_session`，Windows `DETACHED_PROCESS`；探活统一 `core.process.pid_alive`。
- 验收：`test_session_lock.py`、`test_edit_server.py`（409+pending+apply）、`test_ui_daemon.py`、`test_defaults.py`（autostart）。
- 未做：UI pending 列表页（当前 CLI）；conductor 自动拉起 daemon（仅配置，由 VS Code task/用户调用）。

### P2：资产生命周期 ✅ 2026-12-03

- CLI：`aiflow edit create role|playbook <name> [--from <yaml>] [--yes] [--force]`；`aiflow edit delete role|playbook <name> [--yes]`。
- 模板：role 写 `role.yaml` + 最小 `SKILL.md`；playbook 写 conductor 起点的最小流程；schema 校验失败零写入。
- 删除：移到 `vault/.history/trash/<kind>/<name>/<ts>/`；stage 锁新鲜时拒绝；默认 dry-run。
- UI：`/new/role`、`/new/playbook` 表单；角色/剧本页“删除”按钮（token + confirm）。
- 验收：`test_asset_lifecycle.py` + `test_edit_server.py`（create/delete）；全量通过。
- 未做：重命名；UI pending 列表页。

### P3：对话 bridge ✅ 2026-12-03（最小 bridge）

- UI `/start` + CLI `aiflow ui request/requests/accept`：写 `vault/.ui/requests/<id>.json`，生成启动提示词/conductor 命令；不直接控制 CC。
- `aiflow ui accept <id> --yes` 才真正 `conductor start`（生成 task/state/packet）；stage 锁新鲜时拒绝；默认 dry-run 返回提示词。
- 验收：`test_ui_bridge.py` + `test_edit_server.py`（/start）；全量通过。
- 未做：VS Code 扩展/深链（当前由用户复制提示词或主 CC 调 accept）。

### P4：会话回顾与优化 ✅ 2026-12-03

- `aiflow dashboard`（文本/JSON/HTML/`--serve`）新增 Session review：task/status、每 stage 的 roles/tool_calls/questions/status、artifacts、blockers。
- 建议改动（启发式，不自动应用）：无 role 事件、超预算、提问过多、changes_requested/blocked、任务未收口。
- 验收：`test_dashboard.py` 覆盖 roles/tool_calls/blockers/suggestions；全量通过。
- 未做：一键应用建议（仍需用户/主 CC 编辑角色/剧本）。

### P5：会话页 + 手动打开 ✅ 2026-12-03（体验层第一步）

- `aiflow ui ensure --open --project <p>`：启动/复用 daemon，打开 `/session/<p>`。
- `/session/<p>`：只读显示 phase/playbook/task/stage/当前角色/下一 stage、角色时间线、最近事件、active handoff、pending candidates。
- 验收：`test_edit_server.py` 会话页 + `test_ui_daemon.py` 打开 URL；全量通过。
- 已做：`ui.autostart=true` 时 `conductor start` 自动 ensure + 打开 `/session/<p>`；会话页有“项目状态/角色/剧本”编辑入口，并在 stage 锁新鲜时提示“只读/pending”；会话页每 2s 自动刷新，显示 stage 耗时与 stage 工具调用数；编辑页用同源 iframe 嵌在会话页（`frame-src 'self'`）。
- 未做：纯原生化表单（目前 iframe 嵌入现有编辑页）；模型 token（需 CC 上报）；VS Code 内嵌面板。

---

## 13. 指标

- UI 打开到看到“当前角色” < 2s；事件延迟 ≤ 2s（轮询）。
- 会话中 apply 冲突次数 = 0 丢失编辑；409 提示可理解。
- 真实任务中，主 CC 手工拼角色 prompt 的次数下降。
- 一轮结束后修改角色/剧本的步骤 ≤ 3 次点击 + 1 次确认。
- 零公司源码写入；UI 只写 vault。
- 自动拉起不阻塞 CC；后台失败只提示，不中断会话。
- 页面能看到当前 stage/角色/产物/工具调用/stage 耗时/stage token；token 由 CC 上报，未上报显示 0，不伪造。

---

## 14. 风险与不做

- **不做原始推理展示**：只展示事件/产物/摘要。
- **不做 UI 自治**：P0-P2 不让 UI 自动 spawn 角色。
- **不做第二状态源**：runtime 缓存可重建。
- **不做远程多用户**：loopback + token；远程需 SSH 隧道。
- **并发**：UI 编辑与 stage 读取冲突用锁 + 原子写 + history 处理。
- **长驻进程**：token/pid/端口/崩溃恢复要测；Windows 需单独验收。
- **UI 设计债**：现有 `edit serve` 是单文件 HTML，扩展时要防止变成不可维护的大文件。

---

## 15. 决策记录

### 已确认（2026-12-02）

1. **P0 加角色生命周期事件**：新增 `role_start` / `role_end`（以及可选 `role_question`）和 `conductor role start|end`；UI 才能显示“当前哪个角色在工作、工具调用数、产物”。不改变执行模型。
2. **编辑锁用 stage 级**：`stage start` 取锁，`stage finish` 释放；运行中 UI 只允许 preview / pending 草稿，apply 等 stage finish。带心跳与过期锁恢复。
3. **UI 启动先做后台 daemon**：`aiflow ui ensure` 起本地 loopback 服务，pid/token/status/stop；可配置 `ui.autostart`。VS Code 扩展/task 作为后续薄入口。

### 已确认（2026-12-03）

4. **Web 优先**：先用现有 `dashboard --serve` + `edit serve` 统一页面；PyQt/Tauri 壳后置。
5. **自动拉起是 Target**：`conductor start`/首个 `role start` 可在 autostart 开启时 ensure + open；浏览器标签关闭不反向杀后台。
6. **一页两态**：进行时只读、结束后可编辑；运行中只允许 pending 草稿。
7. **指标诚实**：aiflow 只展示工具调用/耗时/token（CC 上报）/产物/事件；模型 token 不读取。

### 仍待决策

8. 新建资产：模板向导 vs 空白 YAML？
9. `runtime.yaml` 是否必要，还是每次从 events 重建？
10. 端口/token 策略：固定端口 vs 自动；token 文件权限？
11. 是否合并 `dashboard --serve` 与 `edit serve`，还是保留两个入口？
12. P3 bridge 的技术路线：VS Code 命令优先，还是本地 socket？
13. `role_start/end` 由主 CC 手工调用，还是 `stage start` 自动写默认 role？

---

## 16. 与现有 ADR / 文档

- ADR-052：playbook 是建议，不是执行器。
- ADR-075：安全 YAML 资产编辑后端。
- ADR-080：本地 UI 独立服务 + token。
- ADR-085：defaults.yaml 默认根（UI autostart 配置可放这里）。
- `docs/COMPANY_CONTEXT_MODEL.md`：公司/项目/个人规则分层；“规则检查器”并入本文的会话页。
- 决策落定后新增 ADR；本文保持为计划稿。

---

_最后更新：2026-12-03｜P0-P4 已实现（时间线/锁/pending/daemon/资产生命周期/请求 bridge/会话回顾）。_