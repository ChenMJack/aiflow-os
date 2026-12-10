> 📋 层级：L3 记录｜状态：🚧 初稿｜必读：按任务查｜修改权限：只追加，不修改历史
> **用途**：记录"为什么这么选"。当新对话想推翻某个设计时，先读对应 ADR。
> **格式**：每条 ADR 含 日期 / 背景 / 选项 / 选择 / 理由 / 后果 / 复评条件。

# 架构决策记录（ADR）

---

## ADR-001：集中式编排，而非多 Agent

- **日期**：2026-11 之前（具体日期不可考，PROGRESS 阶段 9~10 时确立）
- **背景**：aiflow 需要编排"证据采集 → 分析 → 修复 → 验证"多步工序。业界有两种主流形态：多 Agent 协作 vs 集中式编排。
- **选项**：
  - A. 多 Agent 协作（每个 Agent 独立决策、消息传递、仲裁）
  - B. 集中式编排（单一 orchestrator 调度确定性节点）
  - C. 混合（集中式为主，困难任务拆子 Agent）
- **选择**：B
- **理由**：
  - DeepMind 2025 研究数据：独立多 Agent 错误放大 17.2×，集中式编排 4.4×，混合架构以 515% 协调开销换约 2% 边际增益。
  - aiflow 的部署形态是"单用户、本地工具、CC 是唯一大脑"，多 Agent 的"自主决策"与"CC 是大脑"的定位冲突。
  - 嵌入式排错的工序是**相对固定**的（采集→分析→修复→验证），不需要 Agent 自主探索。
- **后果**：
  - 接受了 4.4× 错误放大，因此**编排层的异常隔离质量是系统可靠性的乘数因子**。`except Exception: pass` 在集中式编排下是可靠性架构的否决项（对应 P1-11）。
  - 工作流的"动态选链"决策权在 CC 侧，aiflow 只做被动机执行。
- **复评条件**：如果单 Agent 在困难任务上的准确率严重下降（例如连续 10 个真实项目闭环失败率 > 50%），重新评估选项 C。

---

## ADR-002：SQLite + WAL + busy_timeout 作为状态层

- **日期**：2026-11 之前（PROGRESS 阶段 3~4 时确立）
- **背景**：工作流需要持久化任务、工件、决策、锁。业界选项包括 Temporal、Redis、PostgreSQL、SQLite。
- **选项**：
  - A. Temporal（完整 durable execution 引擎）
  - B. Redis（内存数据库 + 持久化）
  - C. PostgreSQL（重型关系数据库）
  - D. SQLite（嵌入式单文件数据库）
- **选择**：D
- **理由**：
  - aiflow 定位是"单用户、本地工具、零网络面"。Temporal/Redis/PostgreSQL 都需要独立服务进程，与"拷贝文件夹即换电脑"的无痕目标冲突。
  - SQLite 的 WAL 模式支持多进程并发读 + 单写者，配合 `busy_timeout=5000` 和 `BEGIN IMMEDIATE` 足以应对 MCP 子进程 + daemon + CLI 的并发场景。
  - SQLite 是标准库 `sqlite3` 自带，无额外依赖。
- **后果**：
  - 接受了"写入者串行"的代价，因此 daemon 的 `poll_once` 不能把"执行任务"和"消费队列"耦合在同一循环（对应 P1-11）。
  - 接受了"无分布式锁"的代价，因此多机场景不支持（见 ADR-005 的复评条件）。
- **复评条件**：如果未来需要"跨机器协作"（多台开发机共享同一项目的记忆），重新评估选项 A 或 C。

---

## ADR-003：Explicit Deny 安全模型

- **日期**：2026-11 之前（PROGRESS 阶段 0~1 时确立）
- **背景**：aiflow 会执行危险操作（烧录、部署、SSH 执行命令、`git push`）。需要安全模型。
- **选项**：
  - A. 黑名单（列出禁止的操作，其余放行）
  - B. 白名单（列出允许的操作，其余禁止）
  - C. Explicit Deny（硬编码底线 + 可配置策略，deny 永远覆盖 allow）
- **选择**：C
- **理由**：
  - 黑名单无法覆盖所有注入向量（`shell=True` + `;`、`&&`、`$()`）。
  - 白名单太严格，每次新增工具都要改核心代码，违反知识外置（ADR-004）。
  - Explicit Deny 与 AWS IAM 模型一致：硬编码底线（dangerous pattern、force push、protected branch）在 store 加载之前返回 deny，项目/全局规则无法覆盖。
- **后果**：
  - 硬编码底线必须完整覆盖已知危险模式，且必须持续补充（见 P0-1、P0-2）。
  - 可配置策略的三档（allow / always_ask / ask_once_then_allow）必须**真的被执行**，不能只定义（见 P1-8、结论 AG）。
- **复评条件**：如果出现"硬编码底线误杀合法操作"的高频反馈，重新评估"底线清单"的粒度，但不改变 Explicit Deny 模型本身。

---

## ADR-004：知识外置，代码只做加载/调度/执行

- **日期**：2026-11-12（九轮审计后明确）
- **背景**：九轮审计发现，代码里硬编码了大量领域知识（`mcu-`/`linux-`/`qt-` 前缀、`*.uvprojx`/`*.ewp` 特征、`kernel`/`third_party` 目录名、`mcu_dead` 等标签名）。这导致"换公司换项目只改 profile"（G1）无法达成。
- **选项**：
  - A. 继续在代码里硬编码，但"尽量少"
  - B. 全部外置，代码只做加载/调度/执行
  - C. 混合（核心路径硬编码，边缘路径外置）
- **选择**：B
- **理由**：
  - aiflow 的核心价值是"跨公司跨项目通用"（G1）。任何硬编码的领域知识都是通用性的反面。
  - "防硬编码"不能只防"死机/卡死"这种口语，必须扩展到"项目类型/目录名/工作流名/标签名"这种深层知识。
  - 混合方案（C）在实践中退化为 A——"核心路径"的边界永远有争议。
- **后果**：
  - 新增项目类型、新增工序、新增领域，都不应改 Python 代码（见 `ARCHITECTURE.md` 红线 4）。
  - ~~`init` 的启发式保留为"默认建议"，但必须允许 `profile.scan_hints` 覆盖（见 P2-3）~~ ✅ 已实现（P2-3）。
  - ~~`_SELECT_RULES` / `_STATE_SUMMARIZERS` 移到 workflow YAML（见 P2-2）~~ ✅ 已完成（W4-2 外置 selection；P2-2 外置 summary 渲染器）。
- **复评条件**：如果外置导致"配置过于复杂，用户无法手写"，重新评估"配置的抽象层级"（例如引入 profile 生成向导），但不改变"知识外置"原则本身。

---

## ADR-005：绝对无痕，而非便利优先

- **日期**：2026-11-12（九轮审计后明确）
- **背景**：九轮审计发现，`init` 修改 `.gitignore`、`doctor` 修改 `pip.conf`、`--db` 默认在 CWD 建 `.aiflow/`、`clean --purge` 删除"绝不生成"的文件。这些行为与 `VISION.md` §3.2 的无痕承诺直接冲突。
- **选项**：
  - A. 便利优先（允许修改用户文件以换取"开箱即用"）
  - B. 绝对无痕（不修改任何用户已有文件、不创建未授权目录、不修改全局配置）
  - C. 分级无痕（核心文件不碰，配置文件可以碰）
- **选择**：B
- **理由**：
  - 无痕是 aiflow 与所有其他嵌入式工具的根本区别，是"用户敢进入"的前提条件。
  - 修改用户文件就是污染，不管改的是什么（`.gitignore`、`.mcp.json`、`CLAUDE.md`）。"只是加了一行忽略规则"不是豁免理由。
  - 分级无痕（C）在实践中退化为 A——"配置文件"的边界永远有争议。
- **后果**：
  - `--db` 默认值必须改为 `data/workspaces/<hash>/aiflow.db`（见 P0-6）。
  - `init` 删除 `.gitignore` 追加逻辑（见 P0-6）。
  - `doctor` 删除 `pip config set` 调用（见 P0-6）。
  - `clean --purge` 删除 `CLAUDE.md` / `.mcp.json` 的逻辑（见 P0-6）。
  - 必须有无痕契约测试：运行 `aiflow init .` 后 `git status --porcelain` 为空（见 `CONVERSATION_RULES.md` R14.1）。
- **复评条件**：如果用户明确要求"便利优先"（例如某公司希望 aiflow 自动写 `.mcp.json`），提供**显式的、需要用户确认的** `aiflow setup --project-local` 命令，但不改变默认行为。

---

## ADR-007：重试计数按 (target, retry_kind) 隔离

- **日期**：2026-11-14（P0-7 完成时确立）
- **背景**：P0-7 修复前，`apply_patch` / `build_cross` / `verify` 三类失败都回 `propose_fix`，共享 `retry_counts["propose_fix"]`，导致 build 用掉的次数蚕食 verify 的重试预算。
- **选项**：
  - A. 继续共享 `retry_counts["propose_fix"]`（简单，但 build 失败会吃掉 verify 的预算）
  - B. key 改为 `(target, retry_kind)`（target=回退目标，retry_kind=失败类型）
  - C. 每个节点独立 `retry_counts["<node>"]`（节点名本身就是 kind，但回退目标不等于失败节点）
- **选择**：B
- **理由**：
  - 回退目标是 `propose_fix`，但失败类型不同（apply / build / verify），语义上应该隔离
  - key 用 `f"{target}:{kind}"` 字符串（`retry_counts` 存 JSON，tuple 无法序列化）
  - `_retry_kind` 由节点在 `_retry_from` 中声明，缺省 `"default"`（兼容旧 state）
- **后果**：
  - `apply_patch` 失败声明 `_retry_kind="apply"`
  - `build_cross` 失败声明 `_retry_kind="build"`
  - `verify` 失败声明 `_retry_kind="verify"`
  - `node_verify` 读取 `retry_counts["propose_fix:verify"]`
  - 旧 state 的 `retry_counts["propose_fix"]` 失效（读为 0），但 `retry_counts` 用于限流，旧 task 已是历史，无影响
- **复评条件**：如果未来出现"多个失败类型共享预算"的合理场景（例如 deploy 和 verify 共享一个"部署后验证"预算），可以增加组合 kind，但不改变隔离原则。

---

## ADR-008：副作用节点声明类型 + 失败路径携带补偿信息

- **日期**：2026-11-14（P0-3 完成时确立）
- **背景**：P0-3 修复前，`apply_patch` 失败时不返回 `backup_dir` / `backup_manifest`，`_restore_applied_backup` 以 `ok` 为门槛（`if not ap.get("ok"): return`），导致部分失败时备份永远不会被恢复，脏工作区被带进下一轮 `propose_fix`（结论 AJ，严重度高）。对 `git apply` 中途失败和非 Git 的 `apply_unified_diff` 部分失败尤其危险。
- **选项**：
  - A. 继续以 `ok` 为门槛（简单，但"部分失败不恢复"的缺口已被证实）
  - B. 引入 `side_effects_started` 标志 + 失败路径也返回备份
  - C. 完整实现 durable execution 引擎（节点声明副作用 + runner 统一补偿调度 + idempotency key）
- **选择**：B
- **理由**：
  - A 已证明有"部分失败不恢复"的缺口，不能继续。
  - C 超出 P0 范围（P0 只求"不污染"，不求"完整重放"）；完整的 durable execution 属于 P1+ 议题（P1-2 心跳 / P1-3 超时隔离 / R3-1 deploy 补偿）。
  - B 成本最低：节点在调用副作用操作前置 `side_effects_started=True`，runner 检查这个标志而非 `ok`。改动面小，语义清晰。
- **后果**：
  - `apply_patch` 所有返回点（成功 / 失败 / no-op）都携带 `side_effects_started` / `backup_dir` / `backup_manifest`：
    - git apply 真失败 / python fallback 失败 / no-op → `side_effects_started=True`
    - git apply --check 失败（文件尚未被修改）→ `side_effects_started=False`
  - `_restore_applied_backup` 门槛从 `ok` 改为 `side_effects_started`；旧 state 无 `side_effects_started` 字段时退化到 `ok`（向后兼容）
  - `_apply_retry` 恢复条件改为 `started and "apply_patch" not in completed`，覆盖失败场景
  - `deploy` / `scp_put` / `git_commit` 等其他有副作用节点**本轮不动**，P1+ 阶段按同一模式扩展 `_side_effects: ["workspace", "target_device", "remote"]` 分类（见结论 R3-1）
- **复评条件**：如果未来 `deploy` / `scp_put` / `git_commit` 也需要补偿（P1 阶段），沿用 `side_effects_started` 原则扩展，但引入 `_side_effects` 分类来区分"哪些副作用需要补偿、哪些是幂等覆盖操作"。如果 P1 阶段实现完整的 durable execution 引擎（节点声明副作用 + runner 统一调度），则 ADR-008 作为过渡方案被取代，但 `side_effects_started` 的语义（"副作用是否已发生"）保留。

---

## ADR-009：心跳线程与 SQLite 连接隔离

- **日期**：2026-11-14（P1-2 完成时确立）
- **背景**：P1-2 修复前，`state.heartbeat()` 存在但零调用，`run_workflow_sync` 只 `acquire_lock(lease_minutes=30)` 一次，30 分钟租约无续租。Deep Track 工作流（`deploy` 超时 600s、`debug_jlink` 卡顿、`verify` 循环）可能超 30 分钟，锁过期后另一任务可抢占，原任务 `release_lock` 的 `rowcount=0` 静默失败，形成"两个任务并发改同一项目"的竞态（结论 H）。
- **选项**：
  - A. 不修（接受长任务锁过期风险，文档声明"任务不应超过 30 分钟"）
  - B. 心跳线程每 `lease/3` 续租（`state.heartbeat` 内部新开连接）
  - C. 完整 fencing token（资源端拒绝旧 token 的写入）
- **选择**：B
- **理由**：
  - A 的"任务不应超过 30 分钟"是未声明假设，Deep Track 很容易突破，失效模式静默。
  - B 成本最低：`state.heartbeat` 的 `_connect` 每次新开连接 + 设 WAL/busy_timeout，**天然满足"SQLite 连接不能跨线程"**，心跳线程直接调 `state.heartbeat` 即可，不复用主线程连接。
  - C 是正确性边界（防"被暂停的旧持有者覆盖新持有者"），但单机单用户场景下 B 已覆盖"租约过期"的可用性问题；fencing token 留给未来多实例场景。
- **后果**：
  - `run_workflow_sync` 新增 `heartbeat_interval_seconds: float | None = None` 参数；默认 `None` → `30*60/3 = 600` 秒（每 `lease/3` 续租）。
  - 新增模块级 `_heartbeat_loop(db_path, resource_id, task_id, interval, stop_event)`：`stop_event.wait(interval)` 控制节奏；调 `state.heartbeat(..., lease_minutes=30)`；锁丢失（`r.ok is False`）→ `stop_event.set()` 并 `return`；异常记 `logging.getLogger("aiflow.heartbeat").warning` 后 `continue`（R29 不吞错，`busy_timeout` 瞬时竞争不中断任务）。
  - `acquire_lock` 成功后启动 `daemon=True` 心跳线程；`finally` 里**先 `stop_event.set()` + `join(timeout=5)`，再 `release_lock`**——顺序不能反，先释放锁会让心跳线程对已删除的锁做 UPDATE 产生无意义 failure。
  - 测试可用 `heartbeat_interval_seconds=0.05` 注入短间隔，不必等 10 分钟。
- **复评条件**：如果未来引入多实例/跨机器协作，需要 fencing token（ADR-002 的复评条件同步触发）；届时在 `resource_locks` 加 `fencing_token` 列，`update_task` 的 WHERE 条件包含 token，旧持有者写操作影响 0 行时立即停止。当前单用户单机场景下，心跳线程已足够。

---

## ADR-010：节点超时用线程 + join(timeout) 包装

- **日期**：2026-11-14（P1-3 完成时确立）
- **背景**：P1-3 修复前，`run_workflow_sync` 里 `delta = fn(merged)` 直接调用，无超时包装。如果某个节点内部阻塞（`ssh_run` 超时由节点自己处理，但节点本身可能无限循环，或 `debug_jlink` 子进程卡死），整个工作流会永久挂起。`lease_minutes=30` 的锁会在 30 分钟后过期，但任务状态仍是 `running`；daemon 的 `poll_once` 只处理 `created` 任务，`recover_running_tasks` 只在启动时调用——一个卡死的工作流，在 daemon 持续运行期间会永久 `running`，锁过期后其他任务可抢占，但该任务本身永不清理（结论 I）。
- **选项**：
  - A. `signal.alarm` + `SIGALRM`（仅主线程有效）
  - B. `threading.Thread` + `join(timeout)` + `queue.Queue` 透传结果
  - C. `multiprocessing.Process` + `join(timeout)` + `terminate()`
  - D. 子进程（`subprocess` 包装节点执行）
- **选择**：B
- **理由**：
  - A 只在主线程有效，`_workflow_thread` 已经在线程里跑，`signal.alarm` 在非主线程会抛 `ValueError`，不可用。
  - C 需要 state 序列化（`merged` dict 可能含不可 pickle 的对象）、SQLite 连接跨进程、节点闭包函数无法直接传给子进程（需要 `fork` 或 `spawn`），成本过重。
  - D 同理，且节点函数是 Python 闭包，不是可执行文件。
  - B 成本最低：`threading.Thread` 已有，`queue.Queue` 透传返回值/异常，`join(timeout)` 是标准超时机制，`daemon=True` 保证不阻塞进程退出。
- **后果**：
  - **超时后节点线程后台跑完为止，不强杀**——threading 无法强杀线程，这是**已选择的牺牲**（与 `WHAT_IT_IS.md` 牺牲 1“智能↔可控选可控”一致：宁可留个后台线程跑完，也不引入 `multiprocessing` 的复杂度）。
  - `TimeoutError` 被 `run_workflow_sync` 现有的 `except Exception as e:` 捕获，标 `failed` + `current_node="error"` + `outcome["error"]` 含 "timeout"，不新增专用错误类型（避免 `result.py` 枚举膨胀）。
  - `node_timeout_seconds` 不暴露到 `start_workflow` / MCP，只走默认 600s（与 `build_timeout` / `deploy_timeout` 的 600s 约定一致）；若未来要暴露，需同步 `README.md` §5.1 params 表。
  - 节点异常（`BaseException`）通过 `queue` 透传给主线程，保证 `SystemExit` / `KeyboardInterrupt` 不被 `q.get()` 卡死。
- **复评条件**：如果“反复超时的节点累积后台线程”成为真实问题（例如 daemon 模式下同一卡死节点被反复 claim、每次超时都留一个后台线程），考虑引入 `multiprocessing` 或子进程隔离；届时需要先解决 state 序列化问题（可能要把 `merged` 改成可 pickle 的纯数据）。

---

## ADR-011：Profile v2（host/target/run/debug/probe/service）

- **日期**：2026-11-19（按 D8013/D500/HC32 真实环境）
- **背景**：旧 `Profile` 只有一个 `build` 块；真实项目有 host（Qt 5.14.2）与 target（TQ3568 Qt 5.15.4）两套 kit，还需要 run/deploy service/debug/probe/telemetry。
- **选项**：
  - A. 保持扁平 profile，用 `raw` 读任意字段；
  - B. 显式 `build.host` / `build.target` + `run` + `deploy.service` + `debug` + `probe` + `telemetry`；
  - C. 每个 adapter 自己定义配置，核心不统一。
- **选择**：B
- **理由**：真实项目需要 host/target 分离；统一 schema 让 `brief`/`doctor` 能检查；adapter 只读自己的字段。
- **后果**：profile v2；v1 仍可读（向后兼容）；新增项目只改 profile。
- **复评条件**：如果 schema 过于复杂，按 adapter 拆分配置文件。

---

## ADR-012：Evidence-first（默认 MCP 不调内部 DS）

- **日期**：2026-11-19
- **背景**：`start_workflow` 内部调 DS 做分类/分析/修复/JLink 脚本；用户用 CC+DS 时等于两个大脑，增加 token。
- **选项**：
  - A. 只保留 workflow 自主模式；
  - B. evidence 模式（默认 MCP）返回结构化证据 + autonomous 模式（CLI/daemon 可选）；
  - C. 完全移除内部 LLM。
- **选择**：B
- **理由**：符合 `WHAT_IT_IS` "CC 是大脑，aiflow 是神经系统"；保留无人值守能力；token 可控。
- **后果**：MCP 工具默认不调 DS；`start_workflow` 仅 autonomous；需要 evidence_id/artifact。
- **复评条件**：如果 autonomous 成为主用法，重新评估默认模式。

---

## ADR-013：MCP 工具面 33 → 10 + CLI

- **日期**：2026-11-19
- **背景**：33 个平铺工具 schema 常驻约 3.3k-8.9k tokens（AUDIT 结论 C）；CC 选择成本高。
- **选项**：
  - A. 保留 33；
  - B. 10 个高层工具 + 低层走 CLI；
  - C. progressive discovery。
- **选择**：B（后续可加 C）
- **理由**：高层工具覆盖 brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow；低层原语 CLI 足够。
- **后果**：`mcp_server.py` 收缩；CLI 保留；README/serve 检查更新。
- **复评条件**：如果某低层工具每天用，提升回 MCP。

---

## ADR-014：Adapter + Capability 契约（面向未来项目）

- **日期**：2026-11-19
- **背景**：换公司/换项目需要不同工具链；通用 workflow 框架会膨胀。
- **选项**：
  - A. 每接一个项目加临时 adapter；
  - B. 薄 adapter 契约 + capability descriptor + fallback brief；
  - C. 万能 workflow。
- **选择**：B
- **理由**：核心稳定；项目差异外置；没有 adapter 也能 brief + 原语 + CC 分析。
- **后果**：`detect/validate/build/run/deploy/debug/collect` 契约；`doctor` 汇总 capabilities；`init` 类型必须映射。
- **复评条件**：如果 adapter 数量爆炸，引入插件注册/hook（ROADMAP L3）。

---

## ADR-015：项目不复制，数据在工具侧，按公司隔离

- **日期**：2026-11-19
- **背景**：个人跨公司使用；无痕；NDA/合规。
- **选项**：
  - A. 把项目复制进 `data/`；
  - B. profile 指向原路径；数据/证据在 `data/workspaces/`；per-company root/purge；
  - C. 云同步。
- **选择**：B
- **理由**：无痕；不复制公司代码；现场只读 collect；可清理。
- **后果**：profile/brief/case/artifacts 在工具侧；`clean --purge`；redact；不把 `data/` 提交 git。
- **复评条件**：如果现场离线需要项目副本，用显式 `collect` bundle + 用户批准。

---

## ADR-016：RAG/数据策略（brief/符号/case/datasheet 优先）

- **日期**：2026-11-19
- **背景**：通用代码 RAG 有固定分块/模型重载/全量重建等问题；token 收益不确定。
- **选项**：
  - A. 通用代码 RAG 作为默认；
  - B. brief + 符号索引 + case + datasheet/行业集；RAG 按需；
  - C. 不做 RAG。
- **选择**：B
- **理由**：CC 的定向检索通常更准；embedded 更需要 datasheet/故障集；避免默认索引成本。
- **后果**：RAG 可选 CLI；datasheet/行业集优先；先修 P1-6/7/9 再扩展。
- **复评条件**：如果大项目/多项目复用证明通用 RAG 值得，再做默认。

---

## ADR-017：IAR 多版本（D500 用 7.3，不默认最新）

- **日期**：2026-11-19
- **背景**：D500 工程在 IAR 7.3 headless 构建 0 errors；IAR 9.2 因 CMSIS 缺 `core_cmFunc.h` 失败。
- **选项**：
  - A. 默认用最新 IAR；
  - B. profile 显式 `exe` + `doctor` 检查 CMSIS/版本；
  - C. 自动探测并试错。
- **选择**：B（后续可加 C）
- **理由**：项目绑定特定工具链；自动选最新会误判；不改公司工程。
- **后果**：profile `build.target.exe` 指定 IAR 7.3；`doctor` 提示 `core_cmFunc.h`；`build_iar` 失败给明确版本建议。
- **复评条件**：如果 IAR 版本兼容性改善，可自动探测。

---

## ADR-018：Profile v1/v2 兼容与真实 profile 工具侧落盘

- **日期**：2026-11-19
- **背景**：文档与真实环境已用 Profile v2（`build.host/target`、run/deploy/debug/service），但 `load_profile` 只接受 v1；真实 profile 放仓库又会把公司路径带进 git。
- **选项**：
  - A. 只支持 v2，强制所有项目迁移；
  - B. loader 同时接受 v1/v2，v2 字段增量解析、target 映射到扁平 build；真实 profile 只放 `data/workspaces/`；
  - C. 两套 loader 长期并存。
- **选择**：B
- **理由**：v1 存量 adapter/测试不受影响；v2 才能表达 host/target kit；`data/` 已 gitignore，满足无痕与公司数据隔离。仓库只放脱敏模板。
- **后果**：`Profile.version` 返回真实版本；v2 缺 target 时回退 host；`doctor` 对 v2 逐侧检查 qmake/pro_file/sysroot 并输出 `unknown`；W1 可直接消费 `build_host/build_target`、`run/debug`。
- **复评条件**：W4 泛化时若 v1 存量归零，可移除 v1 分支；若需要 `linux-qmake` 等别名，在 W4 统一做。

---

## ADR-019：交叉 qmake 的 sysroot 由 kit 注入，不传 `-sysroot`

- **日期**：2026-11-19
- **背景**：W1-1 真实 target 构建时，TQ3568 的 qmake 5.15.4 报 `***Unknown option -sysroot`；Qt Creator 生成的 Makefile 已含 `--sysroot=<sysroot>`，来源是 kit 的 mkspec/`QT_SYSROOT`。
- **选项**：
  - A. 继续给 qmake 传 `-sysroot`；
  - B. 不传 `-sysroot`，由 kit mkspec 注入；profile 的 `build.sysroot` 只用于 doctor 校验和 debug `set sysroot`；
  - C. 手工拼 `QMAKE_CFLAGS+=--sysroot`。
- **选择**：B
- **理由**：实测该 qmake 不支持该选项；mkspec 已正确注入 CFLAGS/CXXFLAGS/LFLAGS，重复注入有风险；profile 仍保留 sysroot 供调试使用。
- **后果**：QMakeAdapter 的 argv 只含 qmake/pro/-spec/qmake_args/DEFINES；`build.sysroot` 进入结果 data 与 doctor 检查；测试断言 Makefile 级别的 sysroot 由 kit 负责。
- **复评条件**：换到支持 `-sysroot` 的标准 Qt 且 kit 未配置 sysroot 时，可在 adapter 增加能力探测后再传。

---

## ADR-020：run 的 host/target 语义与 policy 档位

- **日期**：2026-11-19
- **背景**：D8013 是 GUI 程序，host 运行会长期驻留；target 运行本质是重启 systemd 服务，属于不可逆副作用。
- **选项**：
  - A. host 默认后台启动；
  - B. host 默认前台 + 超时，另提供 `--background` 返回 pid+日志；target 走 `restart_service` policy + settle + is-active + journal；
  - C. 只做 target service，不做 host。
- **选择**：B
- **理由**：前台+超时能拿到退出码/输出且不会留下孤儿进程；需要常驻时显式 `--background` 并落工具侧日志。target 重启必须有人确认，且要验证服务真的 active、抓本次 journal。
- **后果**：`policy._DEFAULT_MODES` 增加 `run=allow`（本地 argv 执行，仍过危险命令底线）；`restart_service` 保持 `ask_once_then_allow`，ask/deny 都阻断；`ssh_run` 支持 `deploy.port`。
- **复评条件**：如果 host 运行需要固定环境（DISPLAY/权限）或 W5 改为 evidence 模式，可把输出 artifact/ledger 接入。

---

## ADR-021：deploy 的 service 语义与 SIGTERM 事实

- **日期**：2026-11-19
- **背景**：D8013 是 systemd 服务；旧 deploy 只做 scp+mv+restart，不验证服务是否真的起来，也不抓本次启动日志。真机重启时发现旧 `D8013.bin` 忽略 SIGTERM，systemd 在 stop-sigterm 超时后 SIGKILL。
- **选项**：
  - A. 只 restart，不验证；
  - B. restart → settle → `systemctl is-active` → `journalctl --since`，inactive 即失败；
  - C. 重启前先 stop，再 start。
- **选择**：B（C 留待应用支持优雅退出后再评估）
- **理由**：部署成功的判据必须是服务真实 active，而不是 restart 命令返回 0；journal 用 restart 前的板子本地时间作为 `--since`，避免漏掉启动日志。
- **后果**：`deploy.service/settle_seconds/artifact/port` 进入执行路径；artifact 先找 root，再找 build_target/build_host/build_dir；inactive 返回 failure + next_actions。应用忽略 SIGTERM 时，restart 会多等 ~10s 并被 SIGKILL，属既定行为，不擅自改公司服务配置。
- **复评条件**：如果应用改为优雅退出，可缩短 settle/超时；如果 journald 仍不落新启动日志，再单独排查 unit 的 StandardOutput/rate limit。

---

## ADR-022：gdbserver 的 `set sysroot target:` 与 apport core 的诚实返回

- **日期**：2026-11-19
- **背景**：W1-5 用本地 sysroot 连 gdbserver 时，板端库在 `/lib/aarch64-linux-gnu`，本地 sysroot 没有该目录，80 个库符号全是 `??`；W1-6 发现 SSH shell `ulimit -c=0`，但服务 `LimitCORE=infinity`，且 `/var/crash` 放的是 apport `.crash` 元数据而不是 ELF core。
- **选项**：
  - A. 复制板端库到本地 sysroot（污染工具侧、易失配）；
  - B. `set sysroot target:` 让 gdb 从板端读库；`sysroot_mode` 放 profile（默认 target，可回退 local）；
  - C. 只返回寄存器，不解决符号。
- **选择**：B + core 只识别/建议、不伪装
- **理由**：实测 `set sysroot target:` 能把栈符号化到 `NetE.c:435`、`main.c:236`、`winMain.c:3790`；板端库版本天然匹配。apport `.crash` 不是 ELF core，直接 gdb 会假装有栈；必须返回 apport-unpack 或 gdbserver 的下一步。
- **后果**：profile `debug.target.sysroot_mode`（默认 `target`）；`core_dump_info` 读 `systemctl show <svc> -p LimitCORE` 并识别 `*.crash`；`.crash` backtrace 返回 `apport_crash` + next_actions，不调用 gdb/readelf。
- **复评条件**：如果板端 gdb/gdbserver 不支持 target sysroot，或需要离线 core（apport-unpack 已获批准），再加 unpack/gdb 分支。

---

## ADR-023：IAR build 与 JLink flash 的判据

- **日期**：2026-11-19
- **背景**：D500 需要 IAR 7.3、HC32 需要 JLink 烧写；两个工具的 returncode 都不完全可靠，且烧写是不可逆副作用。
- **选项**：
  - A. 只看 returncode；
  - B. IAR：returncode + `Errors: N` 双判据，0 errors 才成功；JLink：returncode + `Verify OK` 双判据；
  - C. 解析完整日志结构。
- **选择**：B
- **理由**：IAR 可能在有 error 时仍返回 0；JLink 可能返回 0 但未真正 Verify。烧写必须先过 `deploy` policy（ask/deny 阻断），脚本落工具侧 workspace，不写工程。
- **后果**：`build_iar` 失败带 exit/errors/warnings；`deploy_jlink` 生成 device/si/speed/loadfile/r/g 脚本，缺 `Verify OK` 即失败；本版 `rebuild` 参数不自动 build，避免误烧旧固件（先 `aiflow build` 再 `aiflow deploy`）。
- **复评条件**：Windows 真机验证后，如 IAR/JLink 输出格式不同，再补正则/字段；不为了兼容而放宽成功判据。

---

## ADR-024：Keil 烧写前删除旧 flash log

- **日期**：2026-11-19
- **背景**：`deploy_keil` 用 `UV4 -f -o Objects/flash_<target>.log` 判定成功；若本次未写出新日志，上次的 `Flash Load finished/Verify OK` 会被误读为本次成功。
- **选项**：
  - A. 只依赖 returncode；
  - B. 烧写前删除旧 log，再读新 log；删除失败直接报错；
  - C. 每次用唯一 log 名。
- **选择**：B（C 可作为后续）
- **理由**：与 `build_keil` 的 P1-16 修复一致；删除旧证据比信任 returncode 更可靠。日志在 `Objects/` 构建产物目录，不碰源码。
- **后果**：`deploy_keil` 在调用 UV4 前 unlink 旧 log；失败时不会把旧 `Verify OK` 当成功。
- **复评条件**：如果 Keil 强制固定 log 名且并发烧写，再改为唯一 log 名。

---

## ADR-025：Profile 契约校验只做结构，类型映射外置

- **日期**：2026-11-19
- **背景**：W4-1 要给 Profile v2 建立可验证契约。若 `validate_profile` 在 core 里维护"已知 project.type"列表，会把项目类型知识写进代码，违反红线 4；若完全不校验，三项目同 schema 无法验收。
- **选项**：
  - A. core 维护已知类型 + 每类型必需字段；
  - B. core 只做结构校验（build 侧/adapter/exec section 形状），未知 type 不判 error；类型→adapter/workflow 映射交给 W4-2 外置；
  - C. 不做校验，只靠 doctor。
- **选择**：B
- **理由**：结构校验能挡住"v2 声明了 build 但两侧都空""ssh deploy 缺 host""capabilities 写成字符串"这类契约违约；类型映射是项目知识，应在 W4-2 用外置映射（workflow/registry）表达。未知类型必须允许 brief + 原语 fallback，不能一刀切 error。
- **后果**：`validate_profile` 返回 `ok/errors/warnings/unknowns`；`project.type` 为空才进 unknowns；`_BUILD_ADAPTER_REQUIRED` / `_DEPLOY_ADAPTER_REQUIRED` 暂放 `profile.py` 作为 adapter 字段契约，W4-3 迁移到 `adapter.validate()` / capability descriptor；W4-1 契约测试断言未知类型不判 error。
- **复评条件**：W4-2 建立类型→adapter/workflow 映射后，`brief` 负责把未映射类型列为 unknown；W4-3 完成后删除 profile.py 里的 adapter 字段表。

---

## ADR-026：workflow 选链外置到 YAML，requires 支持 v1/v2 字段组

- **日期**：2026-11-19
- **背景**：`workflow_engine._SELECT_RULES` 在 Python 里写死 `mcu-` / `linux-` / `qt-` 前缀（红线 4 的已知违背）；`mcu_debug_crash.requires` 只认 v1 `build.keil.uv4_path` 和 `mcu-keil`/`mcu-generic`，D500（`mcu-iar`）与 HC32 v2（`build.target.*`）被拒。
- **选项**：
  - A. 保留 Python 前缀，只补 `mcu-iar`/v2 字段特判；
  - B. 选链规则进 workflow YAML `selection`（intents + project_types），requires 用 `profile_fields_any` OR 组；
  - C. 建独立类型映射表，由 runner 读取。
- **选择**：B
- **理由**：selection 与 workflow 定义同处一文件，新增类型只改 YAML；`profile_fields_any` 能同时表达 v1/v2 字段而不引入公司/芯片知识。类型→默认 build adapter 由 `init.build_adapter_for_type` 提供，无 adapter 的类型显式空串。
- **后果**：删除 `workflow_engine._SELECT_RULES`；`select_workflow(profile_type, intent, search_dir=None)` 遍历 YAML；`missing_required_fields` 成为 runner 与契约测试共用入口；`init` 对 make/python/node/rust/unknown/platformio 不再输出误导性的 `adapter: cmake/make`。`test_auto_select.py` 的 fixture 按新 requires 补齐字段（不删测试）。
- **复评条件**：若 workflow 数量增长导致排序歧义，加 `priority` 字段；若同一类型需要多个 workflow，按 intent 扩展 selection。

---

## ADR-027：Adapter capability descriptor 与 validate 的来源

- **日期**：2026-11-19
- **背景**：W4-1 把 adapter 字段表暂放 `profile.py`（`_BUILD_ADAPTER_REQUIRED` / `_DEPLOY_ADAPTER_REQUIRED`）；W4-3 需要把字段契约归还给 adapter，并让 `doctor` 能列出能力。若继续在 core 维护字段表，adapter 实现与校验会漂移。
- **选项**：
  - A. 保留 `profile.py` 字段表，registry 只存名字；
  - B. adapter 声明 `actions` / `required_fields`，registry 生成 capability descriptor；`validate_profile` 调 `adapter.validate()`；`doctor` 输出 `adapters`；
  - C. 独立 YAML 描述 adapter 能力。
- **选择**：B
- **理由**：adapter 是工具链差异的归属地，descriptor 与实现同文件、不会漂移；注册时校验未知 action，声明与方法必须一致。core 只做加载/调度/执行。
- **后果**：`registry.ADAPTER_ACTIONS` / `AdapterCapability` / `capabilities()` / `contract_errors()` 成为契约入口；`BuildAdapter` / `DeployAdapter` 提供默认 `detect()` / `validate()`；qmake/iar/keil/ssh/jlink 声明 `required_fields`；`profile.py` 删除旧字段表；`doctor` 输出 `adapters`；`tools/adapters.py` 按前缀加载内置 adapter。`test_registry` fixture 改为测试后恢复注册，避免同进程污染。
- **复评条件**：若 run/debug/collect adapter 类化，复用同一 descriptor；若 descriptor 需要用户可见的成本字段（费用/耗时），再扩展 `AdapterCapability`。

---

## ADR-028：brief 只读三栏与永久 fallback

- **日期**：2026-11-19
- **背景**：W4 需要给 CC 一个统一的只读侦察入口；有 profile、无 profile、无 adapter 三种情况都要能工作。若 brief 只在有 profile 时可用，会破坏"没有 adapter 也能用"的永久退路；若自动生成 profile，会写项目或工具侧状态，超出只读。
- **选项**：
  - A. brief 只在有 profile 时可用；
  - B. brief 三栏 + `fallback=True`；无 profile 时扫描目录并给 `init`/`doctor` 建议；
  - C. brief 自动生成并写入 profile。
- **选择**：B
- **理由**：B 让 CC 只问真正的未知项；扫描有界（最多 50 个顶层模块、每模块 2000 文件、20 个入口），避免 token 爆炸。跨平台 profile 的 root 不存在时不失败（标记 unknown），与本机 doctor 的 warning 语义一致。C 会破坏无痕。
- **后果**：新增 `aiflow/tools/brief.py` 与 CLI `aiflow brief <dir> [--profile P] [--json]`；`init` 新增公共只读入口 `scan_project`；MCP `brief` 暂不注册，留到 W5 收敛 10 工具时统一决定。
- **复评条件**：W5 证据模式需要 brief 输出 `evidence_id` / artifact 时再扩展；若大仓库扫描开销明显，把上限移入 profile 配置。

---

## ADR-029：MCP 10 工具面 + workflow 多路复用

- **日期**：2026-11-19
- **背景**：33 个平铺 MCP 工具的 schema 常驻开销大；workflow 的 gate/status/cancel/list/artifacts 仍需保留；RAG 与低层原语需要可用的 CLI 入口。
- **选项**：
  - A. 保留 33 个平铺工具；
  - B. 10 个高层工具 + `workflow` 多路复用 + 低层能力走 CLI；
  - C. 12 个工具（保留 `get_task`/`submit_gate`）。
- **选择**：B（指挥官 2026-11-19 确认：严格 10、workflow 多路复用、RAG 移 CLI、collect 最小实现）
- **理由**：减少 schema 开销；按动作聚合 workflow 操作；内部 `runner.start_workflow` / `submit_gate` 的契约校验不变，MCP 只是薄包装。低层能力已有 CLI（git/collect 本次补齐）。
- **后果**：`mcp_server.py` 重写为 10 工具；`workflow(action=start|status|submit|cancel|list|artifacts)` 取代 6 个平铺工具；RAG/代码检索/ssh/scp/git/policy/init/analyze/retrieve 走 CLI；`collect` 写工具侧 bundle；`CLAUDE.md` B 部分与 README 同步；测试改为“面契约”而不是逐个工具断言。
- **复评条件**：如果 CC 无法用 `workflow(action=...)` 驱动 gate（参数不够），再加专用 status/submit；如果 RAG 频繁使用且 CLI 切换成本高，W6 再评估单开 `knowledge` 工具。

---

## ADR-030：MCP evidence 默认 + JSONL session ledger

- **日期**：2026-11-19
- **背景**：W5-1 后 `workflow(action="start")` 仍会直接启动 autonomous；且没有统一账本证明"工具优先是否真的省 token"。
- **选项**：
  - A. 保持 `start` 默认 autonomous；
  - B. `start` 默认 evidence，autonomous 显式 `mode="autonomous"`；ledger 用工具侧 JSONL；
  - C. ledger 用 SQLite 新表。
- **选择**：B + JSONL
- **理由**：evidence-first 是路线默认；autonomous 仅 CLI/daemon/明确需要。JSONL 追加简单、可读、不污染现有 DB schema；`state.update_task` 是内部 token 的唯一写入点，runner 的 `_apply_retry` 是重试的唯一写入点，MCP 10 工具是输出字节入口。
- **后果**：`workflow` 增加 `mode` 参数（默认 evidence）；`core/ledger.py` 写 `data/workspaces/<name>_<hash>/ledger.jsonl`；`aiflow ledger --json` 汇总；MCP 工具记录 tool 事件；D8013 token 基线待真机。
- **复评条件**：ledger 体积明显时加轮转/压缩；需要跨会话聚合统计时再迁移 SQLite。

---

## ADR-031：daemon 连续失败上限、JLink 降级记账与无痕指引

- **日期**：2026-11-20
- **背景**：`daemon_loop` 用 `except Exception: pass` 静默吞掉 poll 异常；`user_execute_script` 在 JLink 自动执行失败时直接降级人工、不记录原因；`init` 生成的 `profile.md` 仍引导用户编辑 `.aiflow/profile.yaml`，与无痕承诺冲突。
- **选项**：
  - A. 保持静默/无限重试；
  - B. daemon 记录异常并在连续失败达上限（默认 5）后停止；JLink 失败写入 `warnings`；修正 `.aiflow` 指引与残留注释；
  - C. daemon 指数退避重试。
- **选择**：B（C 留后续）
- **理由**：静默失败不可观测；无限重试会让 daemon 空转且无人知道；JLink 降级必须让用户看到失败原因；`.aiflow` 指引会把用户带向已放弃的污染路径。
- **后果**：`daemon_loop` 增加 `max_failures`（默认 5）与测试用 `max_polls`，用 `logging.getLogger("aiflow.daemon")` 记录；`user_execute_script` 在降级前把失败原因写入 `warnings`；`init` 的 `profile.md` 改为工具侧 profile + doctor 命令；`analyze/project_knowledge/policy` 注释与 RAG 未使用常量同步清理。
- **复评条件**：若瞬时故障频繁，加指数退避；若 daemon 需要自愈，改为状态文件 + 外部 supervisor，不在循环里无限重试。

---

## ADR-032：环境 diff 采用结构化 bundle 对比

- **日期**：2026-11-20
- **背景**：W6-1 需要比较 dev 与 field 的现场证据包。直接 diff 原始日志会把噪声全部倒给 CC，且可能泄露密钥/客户数据；完全不 diff 又无法定位环境差异。
- **选项**：
  - A. 原始日志逐行 diff；
  - B. 结构化对比 collect bundle 的 `versions.json` / `profile_summary.json` / `summary.json` entries，输出差异 + `next_actions`；
  - C. 依赖外部 diff/监控服务。
- **选择**：B
- **理由**：结构化字段（版本、adapter、项目/板卡、evidence ok/bytes）最接近"环境差异"根因；只读、无需外部服务；severity 区分 info（dev/field 预期差异）与 warn（可能故障）；日志逐行 diff 噪声大，留到有脱敏/聚焦需求时再做。
- **后果**：新增 `aiflow/tools/envdiff.py` 与 CLI `aiflow diff <dev> <field> [--json]`；输出 area/path/kind/severity、summary、next_actions；diff 只读并记入 session ledger。
- **复评条件**：若现场问题只在日志内容（非版本/配置）体现，再增加"按 pattern 聚焦的日志 diff + redact"；不默认全量逐行 diff。

---

## ADR-033：per-company data root 与 workspaces-only purge

- **日期**：2026-11-20
- **背景**：`PROFILES.md` 早就声明了 `company.data_root` / `purge_on_switch`，但 loader 不解析，所有公司数据混在全局 `data/workspaces/`；换公司时只能整体 purge 全局数据。
- **选项**：
  - A. 继续只用全局 data root；
  - B. `Profile.company` + `workspace_dir` 覆盖 + `aiflow company purge` 只删 `<data-root>/workspaces`（默认 dry-run、危险路径拒绝）；
  - C. per-company 全量加密。
- **选择**：B（加密与自动发现暂缓）
- **理由**：B 让"换公司只换 root"可落地，同时把 destructive 范围限制在 workspaces；dry-run 与路径 guard 防止误删 `$HOME`/工具根/全局数据。加密与 company root 自动发现会显著增加复杂度，留到有明确需求时再做。
- **后果**：`paths.workspace_dir_for()`；`Profile.workspace_dir`；ledger/collect 写 company root；新增 `tools/company.py` 与 CLI `aiflow company show/purge`；`purge_on_switch` 仅声明，不自动执行。
- **复评条件**：若需要从任意 cwd 自动发现 company profile，加 `AIFLOW_COMPANY_ROOT` 或注册表；若合规要求静态加密，再在 company root 层加加密/密钥管理。

---

## ADR-034：OpenOCD/ST-Link/PlatformIO 薄适配器（W6-2）

- **日期**：2026-11-20
- **背景**：ROUTE W6-2 要求覆盖 OpenOCD / ST-Link / PlatformIO；此前只有 JLink/Keil flash 与 qmake/cmake/iar/keil build，`mcu-platformio` 在 `init` 中显式声明"无 adapter"，OpenOCD/ST-Link 只能靠 CC 手工拼命令，既绕过 policy 也无法沉淀项目知识。
- **选项**：
  - A. 为每个探针写完整 adapter（含 GDB server / RTT / 断点）；
  - B. 只做 build/flash 最小闭环的薄 adapter，工具专属配置走 `profile.raw`，成功判定 fail-closed；
  - C. 不写 adapter，继续 fallback 手工命令。
- **选择**：B。
- **理由**：A 超出 W6 与"最小工具集合"边界；C 让烧写绕过 policy/gate 且不可复用。B 不改核心派发器（新增文件即注册），把工具差异（argv、成功标记、校验方式）关在 adapter 内，profile 只声明路径/地址/env。
- **后果**：新增 `build_platformio`、`deploy_platformio`、`deploy_openocd`、`deploy_stlink`；`init` 把 `mcu-platformio → platformio`；新增 3 份模板。OpenOCD 必须见 `Verified OK`、ST-Link 必须见校验标记、PlatformIO 必须见 `SUCCESS`；全部烧写在 policy `ask/deny` 时阻断。真机成功标记可能随版本变化，`deploy.verify_marker` 可覆盖。
- **复评条件**：真机验证后回填实际标记/参数；若需要 OpenOCD/ST-Link 的 GDB server 调试，再引入 debug adapter（不在本 ADR）。

---

## ADR-035：症状分类评估采用双层（离线基线默认 + 真实 LLM opt-in）

- **日期**：2026-11-20
- **背景**：P1-18 要求 `classify_symptom` 有 ≥100 条口语变体 + 负面样本的评估集，并达到标签准确率阈值。但 `classify_symptom` 依赖外部 LLM，CI 不能依赖网络/API key，也不应把评估成本变成每次提交的固定开销。
- **选项**：
  - A. 每次 CI 调真实 LLM；
  - B. 只用关键词基线；
  - C. 双层：数据集契约 + 关键词基线默认执行；真实 LLM 评估 opt-in（`AIFLOW_ENABLE_LLM=1` + `AIFLOW_RUN_LLM_EVAL=1`），阈值 exact ≥0.85、负面 ≥0.90。
- **选择**：C。
- **理由**：A 不稳定且有外发/成本；B 无法验证 LLM 本身。C 让 CI 有确定性回归下限，又把真实 LLM 验收保留为可重复的显式命令；没有测量就不声称达标。
- **后果**：新增 `tests/evaluation/`（126 条数据 + 指标 harness + 4 条测试）；`skills/symptom_keywords/default.yaml` 补 `comm_failure` 词表；2026-11-20 实测 exact 0.873 / 负面 0.958（110/126）。模型或 prompt 变更后需重跑 opt-in 评估。
- **复评条件**：若接入 CI 专用脱敏 LLM 端点，可把 opt-in 改为固定门禁；若阈值长期无余量，优先改 prompt/数据，不降阈值。
- **状态（2026-11-25）**：随 ADR-044 退役；评估集与 opt-in LLM 测试已删除。

---

## ADR-036：脱敏安全优先（P2-12）

- **日期**：2026-11-20
- **背景**：`redact()` 原先先做 alias 替换、再用内置密钥规则扫描。若 alias 恰好切断了密钥（如把 `sk-abcdefghijklmnop...` 的前缀换成 `<PROJ_KEY>`），内置规则不再匹配，密钥尾部会泄漏到 prompt/证据。
- **选项**：
  - A. 保持 alias 优先，仅在命中时补记 `hits`；
  - B. 改为内置密钥规则先扫原始文本，alias/custom 之后再二次扫描；
  - C. 只对原始文本扫描，不改变输出（仅记账）。
- **选择**：B。
- **理由**：A/C 都只"知道"泄漏而不消除；B 保证密钥在 alias 处理前已被替换，二次扫描再兜住 alias/custom 拼出的密钥形状。代价是"密钥形状的字符串"不再被 alias 语义化——安全应优先于别名可读性。
- **后果**：`redact()` 顺序改为内置→alias→custom→内置→内网 IP；`hits` 的密钥 label 去重。非密钥 alias 行为不变（旧测试全绿）。
- **复评条件**：若未来支持"用户显式声明某密钥可保留"，需单独的 allowlist 机制，不能靠 alias 绕过内置规则。

---

## ADR-037：LLM API key 只读环境变量（P2-6）

- **日期**：2026-11-20
- **背景**：`_get_api_key` 在 `DEEPSEEK_API_KEY` 缺失时会读 `~/.claude/settings.json` / `~/.claude.json`，取 `ANTHROPIC_AUTH_TOKEN` 或 `DEEPSEEK_API_KEY`。这越界读取了 Claude Code 的凭据，也与"不读取/不打印密钥"的红线冲突；不同工具共用 token 还会掩盖配置错误。
- **选项**：
  - A. 保留回退读取（方便）；
  - B. 只读 `DEEPSEEK_API_KEY`，缺失即报错；
  - C. 增加 `AIFLOW_LLM_API_KEY` 专用变量并保留回退。
- **选择**：B。
- **理由**：aiflow 不应消费其他工具的凭据；显式环境变量让"是否配置了 LLM"可诊断、可审计。专用变量留到确有需要时再加。
- **后果**：`_get_api_key` 一行实现；错误信息改为 "Please set DEEPSEEK_API_KEY."；不再读取任何本地配置文件。使用 CC 内嵌 token 的旧用法需显式 `export DEEPSEEK_API_KEY=...`。
- **复评条件**：若需要多供应商，引入 `AIFLOW_LLM_API_KEY` / `AIFLOW_LLM_BASE_URL`，仍不读第三方配置文件。
- **状态（2026-11-25）**：随 ADR-044 退役；aiflow 不再读取任何 key。

---

## ADR-038：Windows 进程探活统一走 `core.process.pid_alive`（2026-11-20）

- **背景**：`os.kill(pid, 0)` 在 POSIX 是探活；在 Windows 是 `TerminateProcess`，会杀掉目标进程。`daemon.py` 曾修过并留下注释；G2 新增的 `mcp_server.pid_alive` 又写了一次 `os.kill(pid, 0)`，导致 Windows `pytest -q` 在 logging 处莫名 `KeyboardInterrupt`、MCP server 可能被杀。
- **选择**：新增 `aiflow/core/process.py`；`daemon` 与 `mcp_server` 共用；Windows 走 `OpenProcess + GetExitCodeProcess`，仅 POSIX 使用 `os.kill(pid, 0)`。
- **理由**：同一坑已复发两次；共享 helper + 单一入口比“记住不要用”可靠。
- **后果**：新增任何进程探活代码只允许调用 `pid_alive()`；`rg "os\.kill\([^,]+, 0\)" aiflow/` 只应命中 `core/process.py` 的 POSIX 分支。
- **测试**：`tests/unit/test_daemon.py::test_pid_alive_windows_branch_does_not_kill`；`tests/contract/test_mcp_stale_detection.py::test_pid_alive_delegates_to_safe_helper`。
- **症状识别**：Linux 全绿、Windows 测试无故 `KeyboardInterrupt` / 进程消失 → 先查 `os.kill(pid, 0)`。

---

## ADR-039：Windows 测试可移植性规则（2026-11-20）

- **背景**：Windows 首次跑全量时 6 条测试失败：`test_jlink_process_group` 用 `monkeypatch.setattr(os, "name", "posix")` 模拟平台（Windows 无 `os.getpgid`，`pathlib` 仍生成 `WindowsPath`）；`test_profile_company` 硬编码 `/tmp/...` 与 `/` 分隔符。Linux 全绿、Windows 红。
- **选择**：
  1. POSIX-only 语义测试用 `@pytest.mark.skipif(os.name != "posix", ...)`，不模拟平台；
  2. 路径断言用 `tmp_path`/`Path`/`resolve()`，不硬编码 `/tmp` 或分隔符；
  3. 平台相关断言分支（如 `start_new_session` 仅 POSIX 检查）。
- **理由**：测试必须反映真实运行平台；`os.name` monkeypatch 不会改变 `pathlib` 的类选择，只会制造假象。
- **后果**：Windows 全量应与 Linux 同等通过，差异只来自平台 skip（无 bash 时 3 条 install；POSIX-only 2 条；LLM 1 条）；当前基线以 `RESUME.md` 为准。新增测试必须按此规则写。
- **检查**：Windows `pytest -q` 与 Linux 同等通过；出现“Linux 绿、Windows 红”先查硬编码路径与平台模拟。

---

## ADR-040：子进程输出解码统一走 core/proc.py（2026-11-20）

- **背景**：G5 发现测试脚手架在中文 Windows 用 GBK 解码 UTF-8 输出直接崩溃；生产代码 19 个文件、35 处 `subprocess.run(..., text=True)` 同样依赖平台默认编码。Linux / Git Bash 工具输出 UTF-8，Keil/UV4/IAR 在中文 Windows 输出 GBK——任何单一 `encoding` 都顾此失彼。
- **选择**：
  1. 新增 `aiflow/core/proc.py`：`run_capture` 以 bytes 捕获，`decode_output` 按 **UTF-8 → GBK → Latin-1** 严格回退；
  2. 超时分支用 `decode_output(e.stdout/e.stderr)`；后台 `Popen` 日志写原始字节，读取走 `core/textio.read_text_fallback`；
  3. 测试替身返回 `str` 时原样透传，现有 `monkeypatch.setattr(<模块>.subprocess, "run", ...)` 打桩继续生效。
- **备选与否决**：① `text=True, encoding="utf-8"`——GBK 工具中文变乱码；② 平台默认编码——UTF-8 输出在 GBK 环境抛 `UnicodeDecodeError`；③ 每个调用单独 try 解码——重复且易漏。
- **后果**：所有工具输出共享同一解码语义；新增子进程调用必须走 `run_capture`，禁止 `text=True`。
- **检查**：`rg -n "text=True" aiflow/` 只应命中 `proc.py` 的说明文字；契约见 T-5.41（`tests/contract/test_proc_decode.py`）。

---

## ADR-041：角色/路由属于 CC skill 层，不属于 aiflow 核心（2026-11-21）

- **背景**：用户希望“架构师/开发/经理/QA/产品”等视角、意图路由、项目分析能力。若做成 aiflow 内部 LLM 节点，会把“感知-执行层”变成 agent 框架，并引入多 Agent/意图推断，违背 ADR-001 与 `WHAT_IT_IS.md`。
- **选择**：角色、路由、onboarding 放 Claude Code skills（`cc_skills/`，可安装到 `~/.claude/skills`）；aiflow 只提供 brief/evidence/knowledge/tools。角色是**同一 CC 内的视角**，不并发、不投票、不绕过 gate。
- **理由**：Claude Code skills 原生支持渐进披露；比多 Agent 更省 token、更可控；aiflow 保持通用，换公司只换 profile/skill，不改核心。
- **后果**：`docs/PRODUCT_MODEL.md` §8 承载角色/路由设计（原独立文档已归档）；`skills/` 只放 case 模板/症状词表等确定性知识；`cc_skills/` 放 CC skill；内部 LLM 已由 ADR-044 退役。角色工具分配是建议，硬边界仍是 policy/gate。

---

## ADR-042：便携分发先做离线 wheels + 本地 venv（2026-11-21）

- **背景**：用户希望“开箱即用、无网络、不污染系统”。venv 不能跨机复制；Windows/Linux 原生依赖不同；RAG/torch 体积大。
- **选择**：
  1. 三包模型：本体包 + Windows 配件包 + Linux 配件包；RAG 为可选大包；
  2. 先实现**离线 wheels + 本地 venv**（`install.sh --offline` / `install.ps1 -Offline` 待补），所有依赖装进工具目录，不碰系统 pip/配置；
  3. 内嵌 Python（python-build-standalone/Windows embeddable）作为后续变体，验证后再承诺“零 pip”；
  4. 提供 uninstall 脚本（默认 dry-run），移除 `~/.claude.json` MCP 条目、可选删工具目录。
- **否决**：直接承诺 venv 可跨机复制；直接上 PyInstaller（动态 workflow/skills/MCP 风险高）；自动测速偷换镜像（不可预测）。
- **后果**：`docs/PORTABLE_DISTRIBUTION.md`；`scripts/bundle_*`/`uninstall_*` 待实现；Windows 离线安装是明确缺口。
- **实现状态（2026-11-25，C3）**：`bundle_core` / `bundle_wheels` / `uninstall`（sh + ps1）、`install.sh --offline` / `install.ps1 -Offline`、`aiflow setup --uninstall-mcp` 已落；Linux/Windows 包实测 `--no-index` 安装 → 10 tools（Windows core+wheels PASS @ e6c8657；RAG PASS @ 407000a）；Windows >2GB 归档走 `scripts/zip_util.ps1`（tar.exe/Zip64）。RAG 双平台包均已实产。

---

## ADR-043：aiflow 默认不配 LLM，evidence 模式永久可用（2026-11-21）

- **背景**：用户明确“aiflow 是工具，CC 才需要 API”。当前 `_get_api_key` 只读 `DEEPSEEK_API_KEY`，不读 CC/CCswitch 配置（ADR-037）。
- **选择**：默认不配置 aiflow LLM；build/run/deploy/serial/debug/logs/collect 等确定性工具永久可用；只有显式启用 autonomous workflow 时才检查 `DEEPSEEK_API_KEY`。Onboarding 只检查环境变量是否存在，不读取/回显/写盘。
- **理由**：去掉重复 API 配置与凭据扩散；公司禁止外发时仍可工作；保持“CC 思考、aiflow 执行”。
- **后果**：`PLAYBOOK_NEW_COMPANY.md` 默认“不配 API”；aiflow 内部 LLM 为 opt-in；不承诺无 key 时能跑 analyze/propose 类工作流。
- **实现状态（2026-11-25）**：先加 `AIFLOW_ENABLE_LLM=1` 硬开关；同日进一步由 **ADR-044 取代**（内部 LLM 已退役）。

---

## ADR-044：退役内部 LLM，aiflow 只做证据/执行（2026-11-25）

- **背景**：aiflow 的定位是“感知-执行层”，CC 才是大脑。实测内部 LLM 未被日常使用；C3/C4 的测试里还出现了 5 条未 mock 的真实 API 调用（有 key 时才暴露），说明它带来成本、凭据与测试风险，而 autonomous patch 仍要过 review gate，无法真正无人闭环。
- **选择**：
  1. 删除 `aiflow/core/llm.py`、`aiflow/tools/vision.py`、LLM-only 节点（LLM 版 classify/analyze、propose_fix、generate_jlink_script、vision collect_physical）与对应 prompts；
  2. debug workflows 改为确定性证据链：`collect_evidence → retrieve_context → analyze_crash(规则) → locate → summarize`；分析/补丁/构建/部署决策由 CC 调用工具完成；
  3. 移除 `openai` core 依赖；保留 `apply_patch`/`build_*`/`deploy`/`verify`/gate 等确定性节点给自定义 YAML；
  4. 测试删除 LLM/视觉/分类/eval 专属断言，保留证据、检索、构建、部署、串口、调试、gate 等契约。
- **否决**：保留默认关闭的内部 LLM（依赖/测试/误用面仍在）；多 Agent；把分析搬进 aiflow。
- **后果**：aiflow 默认与唯一路径都不调用 API；不需要 `DEEPSEEK_API_KEY`；`autonomous workflow` 变成确定性证据链，不再自动生成补丁。文档/测试/依赖同步删减。
- **复评条件**：只有出现明确的无人值守批量回归场景、且允许外发/有预算时，才考虑把 LLM 放到 CI/上层调度，而不是重新塞回 aiflow 核心。

---

## ADR-045：datasheet RAG 暂不做 OCR，扫描/混合 PDF 显式降级（2026-11-25）

- **背景**：C6 用真实手册（HC32L110 中文 69 页、SI24R1 英文 37 页）验收 datasheet RAG。发现两类问题：① `rag search` / `rag search-datasheet` 引用的 `embed_query` 根本不存在，检索入口一直 ImportError；② 旧索引对无文本页静默跳过，纯扫描 PDF 返回“成功但零文本”，无法区分“没索引”和“手册是图片”。
- **选择**：
  1. 补 `embed_query`，检索入口与索引共用 bge-m3/normalize；
  2. 每个 PDF 输出页级统计（total/with_text/without_text/empty_pages/kind/chunks）并原子写 `datasheet_meta.json`；
  3. 纯扫描 PDF → `status=not_implemented`、`exit_code=3`、`ocr_required=true`，不创建 LanceDB 表；`search-datasheet` 直接拒绝并给 `next_actions`；
  4. 混合 PDF → 文本页正常索引，`status=partial`，warnings 列出空页；
  5. **不引入 OCR**（tesseract/PaddleOCR 及中文模型、体积、准确率、维护成本均未验证）；需要时外部 OCR 后导出文本型 PDF 再索引；
  6. 检索改为“向量召回 + 确定性关键词重排”（`score` hybrid，附 `vector_distance`/`keyword_score`），解决 `RF_CH`/`P00` 等精确标识符被纯向量排序压后；
  7. 旧索引迁移：代码 manifest 升 v2（`version/model/files`），模型签名从 `data/models/bge-m3/config.json` 读取；manifest v1、模型变化、或表 `vector_dim` 与当前模型不一致 → `rag index` 自动整表重建；`aiflow rag status` 只读报告维度/stale/`next_action`；检索遇到维度不匹配返回明确重建命令。
- **否决**：静默跳过空页（用户会误以为能查）；把所有 PDF 都送 OCR（成本/依赖/公司合规）；用 LLM 改写查询（ADR-044 已退役内部 LLM）。
- **后果**：`EVIDENCE_AND_RAG.md` §6.3/§6.6；扫描版手册的能力边界诚实暴露；旧 512 维索引通过 `rag status` + `rag index` 迁移（Windows/Linux 同逻辑）；datasheet 索引仍是每次全量重建（手册更新频率低）；`prof.name` 索引目录隔离问题仍未改。
- **复评条件**：真实项目中扫描版手册成为常态，且能接受 OCR 依赖/体积/准确率成本时，再单独评估 OCR（优先外置工具，不塞进 aiflow 核心）。

---

## ADR-006 及以后：待追加

以下决策尚未正式记录为 ADR，等对应批次完成后追加：
- ~~重试计数按 `(node, reason)` 隔离（对应 P0-7）~~ ✅ 已追加为 ADR-007
- ~~副作用节点声明类型 + 补偿调度（对应 P0-3）~~ ✅ 已追加为 ADR-008
- ~~心跳线程与 SQLite 连接隔离（对应 P1-2）~~ ✅ 已追加为 ADR-009
- ~~工具 namespace 分组（对应 P2-5）~~ ✅ 由 ADR-029（MCP 收敛为 10 工具）覆盖，不另立 ADR

---

_最后更新：2026-11-25｜ADR-045 datasheet RAG OCR 边界/混合检索；ADR-044 内部 LLM 退役。_
