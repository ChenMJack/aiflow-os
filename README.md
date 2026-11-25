> 📋 层级：L2 契约｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-25

# README：aiflow 使用与契约参考（v5.0）

> **本文档是"怎么用"和"接口是什么"。** 哲学、架构、路线见 `ARCHITECTURE.md`（v5.0）。进度、缺口见 `docs/PROGRESS.md`。当前断点见 `RESUME.md`。宪法性定义见 `docs/WHAT_IT_IS.md`。
>
> **阅读约定**：本文件描述**目标契约**。当前实现与目标的差距见 `docs/PROGRESS.md` 的批次表（P0/P1/P2）。
> **2026-11-25 路线更新**：当前路线见 `docs/ROUTE.md`（W0-W6 + Stage B/C；Windows core+wheels+RAG 已真机验收；C6 datasheet RAG 已用 HC32L110/SI24R1 真实 PDF 离线验收）；新公司流程见 `docs/PLAYBOOK_NEW_COMPANY.md`；产品设计见 `docs/PRODUCT_MODEL.md`；Profile v2 见 `docs/PROFILES.md`；真实闭环见 `docs/WORKFLOWS.md`；证据/知识/RAG 见 `docs/EVIDENCE_AND_RAG.md`。P0/P1/P2 已清零，历史见 `docs/archive/HISTORY.md`。

---

## 1. 一句话定位与核心原则

**aiflow 是给 AI 在嵌入式世界装上"眼睛"和"手"的感知-执行层**：把编译、部署、SSH、串口、GDB、J-Link、语义检索等能力封装成确定性函数。通过 MCP 供 Claude Code 在对话中调用。**它可随时插拔——有它，排错体验质变；删它，用户原项目零污染、零残留。**

**三大不可妥协的原则**：

1. **无痕插拔**：绝不在用户项目目录里生成 `.mcp.json`、`.aiflow/` 等文件，**绝不修改用户已有的 `.gitignore`**，**绝不修改任何全局配置**（`pip.conf` 等）。配置与记忆全部存放在工具侧的 `data/` 目录。
2. **知识外置**：绝不在核心代码中写死领域知识（行业词汇、芯片型号、项目类型、目录约定、症状标签）。一切外置到 `profile.yaml` / `skills/` / `workflows/`。
3. **确定性证据优先**：aiflow 只做 CC+DS 做不到的事——直接操控硬件抓取真实现场（JLink、串口、core dump），而不是凭空猜测。

---

## 2. 三层角色（全项目地基）

```text
┌──────────────────────────────────────────────┐
│  大脑（思考）      DeepSeek API               │
│  负责：理解自然语言、推理、决定下一步做什么    │
├──────────────────────────────────────────────┤
│  嘴 + 调度器       Claude Code（CC）          │
│  负责：对话入口、把原话发给大脑、               │
│        把大脑的决定转成"调哪个工具、传什么参数" │
├──────────────────────────────────────────────┤
│  无痕外挂工具箱    aiflow                     │
│  负责：编译、部署、SSH、串口、GDB、语义检索…   │
│  不会思考，只在被调用时执行确定性逻辑，并落盘   │
└──────────────────────────────────────────────┘
```

**MCP** 是"工具箱的目录说明书"，让 CC 能发现和调用 aiflow 的工具。

---

## 3. 双入口，一套代码

- **CLI**：终端敲 `aiflow xxx`，不经过 CC 和 DS，装完就能用。适合验证、调试、脚本化、CI、降级。
- **MCP**：CC 在对话中通过 MCP 调用同一批函数。适合需要理解意图、多步推理的任务。
- **两个入口共用 `tools/` 和 `nodes/`，改逻辑只改一处；policy 检查在工具函数入口处，两个入口都会经过。**

---

## 4. 快速上手与无痕部署

### 4.1 安装

```bash
git clone <aiflow 仓库> ~/aiflow
cd ~/aiflow
./install.sh                       # Linux/macOS：默认安装 core,dev
# 如需 RAG：./install.sh --with-rag
```

```powershell
cd aiflow
.\install.ps1                      # Windows：默认安装 core,dev
# 如需 RAG：.\install.ps1 -WithRag
```

**说明**：aiflow 不调用任何 LLM/API；内部 LLM 已于 2026-11-25 退役，不需要 API key。`rag` 依赖（`sentence-transformers`/PyTorch 等）通过 `--with-rag` / `-WithRag` 显式启用，不默认装。aiflow embedder 固定 CPU，离线包建议加 `--cpu-torch`（不拉 nvidia/triton，省约 4-5GB）。pip 镜像/用户源只作用于本次安装，不覆盖全局环境。

**一键产包（推荐，C3）**：

```bash
./scripts/make_bundle.sh --out dist        # core + Linux wheels + RAG CPU（有 bge-m3 时）
```

Windows：`.\scripts\make_bundle.ps1 -Out dist`。产物在 `dist/`，含 `SHA256SUMS` / `DEPLOY.txt`；`--no-rag` 可跳过 RAG，`--rag-cuda` 产 CUDA 版。

**分步产包（可选）**：

```bash
./scripts/bundle_core.sh --out dist
./scripts/bundle_wheels.sh --os linux --python-version 3.10 --extras core,dev --out dist
# 目标机器：解压 wheels 配件包到 aiflow/wheels/，然后
./install.sh --offline
```

RAG（可选，推荐 CPU-only）：

```bash
./scripts/bundle_wheels.sh --os linux --python-version 3.10 --extras core,dev \
  --with-rag --cpu-torch --out dist
# 目标机器解压到 aiflow/wheels/ 后：
./install.sh --offline --with-rag
```

Windows：`.\scripts\bundle_wheels.ps1 -Os windows -PythonVersion 3.10`，目标机器 `.\install.ps1 -Offline`；RAG 加 `-WithRag -CpuTorch`。包内带 `BUNDLE.json` / `SHA256SUMS`，详见 `docs/PORTABLE_DISTRIBUTION.md`。

> **新公司/新电脑的完整流程**：见 `docs/PLAYBOOK_NEW_COMPANY.md`（第一个对话安装/注册，第二个对话懒初始化项目）。便携/离线包见 `docs/PORTABLE_DISTRIBUTION.md`；角色/路由见 `docs/PRODUCT_MODEL.md`。

### 4.2 自检

```bash
source .venv/bin/activate
aiflow --version                   # 0.1.0
aiflow serve --check               # 10 tools + 运行中 server 的代码指纹/stale（G2）
aiflow ledger --json               # session ledger：输出字节 / 重试（llm_tokens 历史字段恒 0）
aiflow diff <dev-bundle> <field>   # collect bundle 环境对比（W6-1）
aiflow company show --profile <p>  # per-company data root / workspace（W6-3）
aiflow case save --profile <p> --title ... --symptom ...  # 工具侧病例（W6-4a）
aiflow case list --profile <p> / case show --profile <p> <id>  # 病例检索（W6-4b）
aiflow case search --profile <p> "<keyword>"  # 关键词检索病例（W6-4c）
aiflow knowledge add --profile <p> --kind architecture|decision|glossary|session --title ... --file ...  # 项目知识（C4）
aiflow knowledge list/search --profile <p>  # 知识检索（C4）
aiflow reference add --profile <p> --path <file> [--copy]  # 外部资料索引；默认只记路径
aiflow reference list/index --profile <p>  # 资料列表 / 刷新元数据（C4）
```

### 4.3 接入 CC（绝对无痕幽灵模式）

**废弃并在任何情况下都不使用 `.mcp.json`**。只需在终端运行一次全局注册命令：

```bash
aiflow setup
aiflow setup --install-cc-skills   # 可选：opt-in 安装全局 CC skills
```

该命令会自动将 aiflow 注册到 CC 的全局配置（`~/.claude.json`）。以后无论你在任何项目目录下启动 CC，输入 `/mcp` 都能直接看到 aiflow 的工具，**无需在项目目录中添加任何多余文件**。

- `--install-cc-skills`：把 `cc_skills/` 的 onboarding/usage/router/角色安装到 `~/.claude/skills/`（只写这一处；不写项目）。
- `--dry-run`：只打印计划，不写文件；`--force`：覆盖/删除冲突技能。
- `--uninstall-cc-skills`：只移除 aiflow 安装过、且未被用户修改的技能。
- `--uninstall-mcp`：只移除 `~/.claude.json` 的 aiflow MCP 条目，保留其他配置。

### 4.4 彻底无痕卸载

```bash
./scripts/uninstall.sh            # dry-run：移除 MCP 注册 + aiflow CC skills
./scripts/uninstall.sh --yes      # 执行；可选 --remove-tool-dir ~/aiflow
aiflow clean --purge --global-cache --yes
```

`scripts/uninstall.sh` 默认 dry-run，只移除 `~/.claude.json` 的 aiflow 条目与 aiflow 安装的技能，保留用户技能/其他 MCP；可选删除工具目录（有路径守卫）。`aiflow clean --purge --global-cache --yes` 再清工具侧 `data/` 资产。卸载后产品目录纯洁如初，开发者依然可以使用 VSCode+CC+DS 正常裸跑。

（P0-6 已修复：`clean --purge` 只清理工具侧 `data/` 和 `~/.claude.json` 注册，不触碰项目目录。完整 uninstall 已由 `scripts/uninstall.sh` 提供（C3）；也可单独用 `aiflow setup --uninstall-cc-skills` / `--uninstall-mcp`。）

### 4.5 第一次进新项目（按需使用）

```bash
cd <your-project>
aiflow init .                      # 扫描识别，profile 与 RAG 索引存到工具侧 data/
aiflow doctor                      # 省略 profile：按 cwd 自动解析（显式 --profile 优先）
# 输出 === Ready === 里 Missing 为空 = 可以直接干活
```

（P0-6 已修复：`init` 不在项目目录写入任何文件，profile 只写到工具侧 `data/workspaces/`。嵌套项目取最深的 `project.root`；显式 `--profile <path>` 仍优先。）

---

## 5. 接口契约参考

> **章节编号变更说明**：本版在 §5 开头新增了 `start_workflow` 签名（原版完全没写这个核心入口），因此原 §5.1~§5.5 顺延为 §5.2~§5.6。

### 5.1 核心入口：`workflow` / `start_workflow`（务必逐字对齐）

> **W5-1 起 MCP 入口是 `workflow(action="start", ...)`**；`status/submit/cancel/list/artifacts`
> 用同一个工具的 `action`。**W5-2 起 `workflow(action="start")` 默认 evidence，不启动工作流；
> 显式传 `mode="autonomous"` 才会跑 autonomous 工作流（CLI `aiflow start` 仍是 autonomous）。**
> 内部调用签名仍是下面的 `start_workflow`，参数逐字一致。

```python
start_workflow(
    name: str,                                    # 必填，工作流名或 "auto"
    project: str = "default",                     # 可选
    params: dict[str, Any] | None = None,         # 可选，symptom 和 profile 放这里
    db: str | None = None,                        # 可选，默认 data/workspaces/<name>_<hash>/aiflow.db
    intent: str = "debug_crash",                  # 可选：debug_crash|deploy|git_merge
) -> dict
```

**`params` 常用键**：

| 键 | 类型 | 说明 |
|---|---|---|
| `symptom` | `str` | 用户原话（不提炼、不截断） |
| `profile` | `str` | `profile.yaml` 绝对路径；可省略（MCP 按 cwd 自动解析），显式传入优先 |
| `serial_port` / `baudrate` | `str` / `int` | 串口场景 |
| `local_log_path` | `str` | 本地日志文件路径 |
| `collect_core_dump` | `bool` | 是否采集 core dump |
| `collect_physical` | `bool` | 是否触发物理证据采集 |
| `build_max_retries` / `verify_max_retries` | `int` | 重试上限 |

**注意**：`symptom` 和 `profile` **不在顶层参数**；`symptom` 必填，`profile` 可省略（MCP 按 cwd 解析；auto 工作流解析不到会报错）。`CLAUDE.md` 的调用示例与此一致。

**注意**：`db` 默认值为 `None`，实际路径由 `paths.default_db_path()` 解析为 `data/workspaces/<name>_<hash>/aiflow.db`，不在 CWD。`<hash>` = md5(项目绝对路径)[:8]，与 `init` 的 workspace 目录规则一致（P0-6 已修复）。

### 5.2 统一返回结构（所有工具必须遵守）

```python
{
    "ok": bool,                    # status 的快捷方式
    "status": str,                 # success|failed|awaiting_input|cancelled|denied|timeout|not_implemented
    "tool_name": str,
    "task_id": str | None,
    "exit_code": int,
    "data": dict,
    "errors": [{"type": str, "message": str, "location": str | None}],
    "warnings": [str],
    "raw_tail": str,               # 默认 2000 字符
    "truncated": bool,
    "artifact_ids": [str],
    "policy_decision": {"action": str, "mode": str, "reason": str},
    "next_actions": [str],
    "duration_ms": int,
}
```

**错误类型枚举**：`env` | `build` | `deploy` | `network` | `permission` | `timeout` | `cancelled` | | `policy_denied` | `workspace_denied` | `workflow` | `unknown`。**`workflow` 类型**（区分工作流定义错误 vs 节点执行错误）已由 P1-14 补齐：`start_workflow` 前置检查 workflow 存在性，不存在时 `errors=[{"type": "workflow", ...}]` + `next_actions` 列可用 workflow。

### 5.3 Task 状态枚举与状态机

```text
created → running → succeeded
                  → failed
                  → awaiting_input → running（submit_gate 后）
                  → cancelled
                  → timeout
```

### 5.4 SQLite 四表 Schema

```sql
CREATE TABLE tasks (
    task_id         TEXT PRIMARY KEY,
    workflow_name   TEXT NOT NULL,
    project         TEXT NOT NULL,
    status          TEXT NOT NULL,
    current_node    TEXT,
    params_json     TEXT,
    state_json      TEXT,
    checkpoint_ver  INTEGER NOT NULL DEFAULT 1,
    retry_count     INTEGER NOT NULL DEFAULT 0,
    token_used      INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    finished_at     TEXT
);

CREATE TABLE artifacts (
    artifact_id     TEXT PRIMARY KEY,
    task_id         TEXT NOT NULL,
    node            TEXT,
    type            TEXT NOT NULL,      -- diff|build_log|deploy_log|runtime_log|summary|patch|analysis|measurement|script|physical_evidence
    path            TEXT NOT NULL,
    size_bytes      INTEGER,
    sha256          TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE decisions (
    decision_id     TEXT PRIMARY KEY,
    task_id         TEXT NOT NULL,
    gate_id         TEXT NOT NULL,
    gate_type       TEXT NOT NULL,
    question_json   TEXT NOT NULL,
    answer_json     TEXT NOT NULL,
    scope           TEXT,               -- once|project|global
    operator        TEXT,
    decided_at      TEXT NOT NULL
);

CREATE TABLE resource_locks (
    resource_id     TEXT PRIMARY KEY,
    task_id         TEXT NOT NULL,
    acquired_at     TEXT NOT NULL,
    lease_expires_at TEXT NOT NULL,
    heartbeat_at    TEXT NOT NULL
);
```

### 5.5 Human Gate 协议

```json
{
    "status": "awaiting_input",
    "task_id": "20261103-001",
    "gate_id": "gate-001",
    "gate_type": "review_diff",
    "question": {
        "text": "这个 patch 可以接受吗？",
        "artifact_ref": "artifacts/20261103-001/diff-001.patch",
        "context_summary": "修改 PageStack.qml，加空指针保护，1 处变更"
    },
    "options": [
        {"value": "accept", "label": "接受"},
        {"value": "reject", "label": "拒绝并回到修复"},
        {"value": "edit", "label": "我手动改"}
    ],
    "expires_at": "2026-11-04T10:00:00Z",
    "default_on_expire": "reject"
}
```

**提交接口**：内部 `submit_gate(task_id, gate_id, answer: dict, scope: str = "once") -> dict`；MCP 侧用 `workflow(action="submit", task_id=..., gate_id=..., answer=...)`。

**6 种 gate_type**：`review_diff` | `conflict_strategy` | `push_approval` | `gap_answer` | `hardware_anomaly` | `workspace_override`。每种有独立的 answer schema（见 `gate.py` 的 `validate_answer`）。

**【已修复】** P1-9 已语义化：`user_execute_script` 和 `collect_physical` 的 gate_type 从 `review_diff` 改为 `gap_answer`（2026-11-16）。

### 5.6 profile workspace 模型

```yaml
version: 1
project:
  name: dashboard
  type: linux-arm
  root: .

workspace:
  vcs: git
  write_paths: [app/, tests/]
  readonly_paths: [kernel/, third_party/]
  allow_modify_outside_write_paths: false

build:
  adapter: cmake
  steps:
    - argv: ["cmake", "-B", "build", "-DCMAKE_TOOLCHAIN_FILE=toolchain.cmake"]

deploy:
  adapter: ssh
  host: 192.168.1.50
  user: root
  target_dir: /opt/dashboard
```

**自动解析**：MCP 工具省略 `profile` 时，按调用进程 cwd 向上匹配各工作区 `project.root`；嵌套项目取最深（最具体）的 profile；显式 `profile` 永远优先。都找不到时，执行类工具返回带 `next_actions` 的失败，`brief` / `doctor` 保持 fallback。

---

## 6. 安全模型

### 6.1 硬编码底线（代码里不可协商）

| 动作 | 规则 |
|---|---|
| `git push --force` / `-f` | **永远 deny** |
| `rm -rf` / `rm -r` 作用于项目根、`/`、`~` | **永远 deny** |
| 直接 `git push` 到 `main` / `master` / `release/*` | **永远 deny** |
| `scp_put` 目标路径越出 `profile.deploy.target_dir` | **永远 deny** |
| `scp_put` 本地源文件越出 `profile.root` | **永远 deny** |
| 写文件 / patch / commit 目标路径越出 `write_paths` | **永远 deny** |
| `ssh_run` / `build.command` 匹配危险模式 | **永远 deny** |
| `gdb_attach` 的 `process_name` 含 shell 元字符 | **永远 deny** |

### 6.2 policy 三档

- `allow`（自动执行）
- `ask_once_then_allow`（本项目首次询问，之后自动）
- `always_ask`（每次询问）
- `deny`（永远拒绝）

**作用域**：`~/.aiflow/policy.global.yaml`（全局）< `data/workspaces/<proj>/policy.yaml`（项目）。项目级覆盖全局级，硬编码底线覆盖两者。

**说明**：`~/.aiflow/` 是 **aiflow 自己的全局资产**（policy / models / rag_db），不是"用户的全局配置"；`aiflow clean --purge --global-cache` 会清理它。红线中的"不修改全局配置"指 `pip.conf`、终端环境、系统级设置。

### 6.3 无痕契约（硬约束，可验证）

以下三条是 aiflow 的无痕承诺，每条必须有对应测试（见 `TESTING.md` T-1.1 ~ T-1.5）：

1. `aiflow init .` 后，`git status --porcelain` 必须为空。
2. `aiflow doctor` 后，`~/.config/pip/pip.conf` 的 mtime 必须未变。
3. `aiflow clean --purge --global-cache --yes` 后，`~/.claude.json` 无 aiflow 注册，`data/` 已删除，项目目录毫发无损。

三条均已由 `TESTING.md` T-1.1~T-1.5 覆盖（P0-6 已修复）。

---

## 7. 参考文件索引

> **接手必读按此顺序**：`docs/WHAT_IT_IS.md`（全文）→ `RESUME.md` 顶部 + §下一轮操作 → `ARCHITECTURE.md` §2/§3 → `CONVERSATION_RULES.md` §零/§一/§三/§四/§八 → `docs/PLAYBOOK_NEW_COMPANY.md` → `docs/ROUTE.md`。`docs/PROFILES.md` / `docs/WORKFLOWS.md` / `docs/EVIDENCE_AND_RAG.md` 按任务读；`docs/archive/HISTORY.md` 接手不读；`docs/archive/ROADMAP.md` 是长期愿景。
>
> **最小必读（7 份）**：`WHAT_IT_IS` → `RESUME` → `ARCHITECTURE §2/§3` → `CONVERSATION_RULES §零/§一/§三/§四/§八` → `PLAYBOOK_NEW_COMPANY` → `ROUTE` → `PRODUCT_MODEL`。其余按任务读，Archive 不读。

| 文件 | 层级 | 用途 |
|---|---|---|
| `docs/WHAT_IT_IS.md` | L0 锚点 | **宪法性定义 + 终局验收摘要（原 VISION）**：是什么、四个必须/不做、三组牺牲、G1-G10 |
| `ARCHITECTURE.md` | L1 架构 | **架构红线 + 设计原则 + 五层架构**；P0/P1/P2 批次表已归档到 history |
| `CONVERSATION_RULES.md` | L1 宪法 | 给 AI 的绝对约束、接手协议、文档同步、测试/提交规则 |
| `README.md` | L2 契约 | 用户快速上手、接口契约、索引 |
| `CLAUDE.md` | CC 入口 | A 开发 aiflow + B 使用 aiflow |
| `docs/ROUTE.md` | L1 路线 | 当前 W0-W6 + Stage B/C |
| `docs/PRODUCT_MODEL.md` | L1 产品 | Stage C 设计基线：四层模型、生命周期、能力差距、角色/打包/知识边界 |
| `docs/PLAYBOOK_NEW_COMPANY.md` | L2 操作 | 新公司从准备到离开：第一/第二个对话、懒初始化、日常、工具完善、清理 |
| `docs/PROFILES.md` | L2 契约 | Profile v2 + D8013/D500/HC32/TestTool/upper_pc_sim3/D86 例子 |
| `docs/WORKFLOWS.md` | L1 操作 | 真实闭环 + 失败处理 |
| `docs/EVIDENCE_AND_RAG.md` | L1 数据 | 证据模型/case/数据布局/项目知识/外部资料/RAG/Token |
| `docs/PORTABLE_DISTRIBUTION.md` | L2 操作 | 本体包 + Win/Linux 配件包 + RAG 包；离线/uninstall |
| `docs/WINDOWS_ACCEPTANCE.md` | L2 操作 | Windows 真机验收：`accept_windows.ps1`、提示词、通过标准 |
| `docs/FUTURE_BACKLOG.md` | L2 状态 | 伪需求/未定义/未来方向 + 重新评估触发条件 |
| `RESUME.md` | L2 状态 | 当前断点（≤180 行）；历史见 archive/ROUNDS |
| `docs/PROGRESS.md` | L2 状态 | 当前指标/能力矩阵；历史见 archive |
| `DECISIONS.md` | L3 记录 | ADR（只追加） |
| `TESTING.md` | L3 记录 | 验收断言映射 |
| `docs/extending.md` | 扩展指南 | 加工具/工作流/adapter |
| `docs/environment.md` | 参考 | 多系统/跨平台避坑 |
| `docs/DEEPSEEK_API_NOTES.md` | 历史 | DeepSeek API 快照（aiflow 已不使用） |

**Archive（不读）**：`docs/archive/AUDIT.md`、`docs/archive/HISTORY.md`、`docs/archive/ROADMAP.md`、`docs/archive/VISION.md`、`docs/archive/OPERATING_MODEL_2026-11-24.md`、`docs/archive/PROJECT_KNOWLEDGE_2026-11-24.md`、`docs/archive/CC_SKILLS_AND_ROLES_2026-11-24.md`、`docs/archive/ROUNDS.md`、`docs/archive/PROGRESS_2026-11-24.md`。只在回溯时查。

---

_最后更新：2026-11-25｜C6 RAG/OCR 与内部 LLM 退役说明；文档减法：索引合并；VISION/OPERATING/知识/角色文档归档；新增 FUTURE_BACKLOG。_
