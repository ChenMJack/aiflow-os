> 📋 层级：L2 契约｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-07

# README：aiflow 使用与契约参考（v4.0）

> **本文档是“怎么用”和“接口是什么”。** 哲学、架构、路线见 `ARCHITECTURE.md`（v4.0）。进度、缺口见 `docs/PROGRESS.md`。新对话接手清单见 `BOOTSTRAP.md`。
> **注意**：本文件不写开发路线，只写接口契约与安装步骤。

---

## 1. 一句话定位

**aiflow 是嵌入式开发的“神经系统”**：把编译、部署、SSH、串口、GDB、Git、项目分析、环境探测等能力封装成确定性函数，通过 CLI 供人直接调用，通过 MCP 供 Claude Code 在对话中调用；**所有经过 aiflow 工具的动作，在执行前都经过统一的安全闸门检查**；复杂多步链路用工作流引擎编排，状态落库，支持中断与恢复。

**核心判据**：如果一个功能点，**CC 直接 bash + 一句话也能做到**，那 aiflow 不该做这个功能（除非它带来安全闸门 / 审计 / 复用价值）。

**详细的目标、哲学、五层架构、Agent 进化路线 → 见 `ARCHITECTURE.md`。**

---

## 2. 三层角色（全项目地基）

```
┌──────────────────────────────────────────────┐
│  大脑（思考）      DeepSeek API               │
│  负责：理解自然语言、推理、决定下一步做什么    │
├──────────────────────────────────────────────┤
│  嘴 + 调度器       Claude Code（CC）          │
│  负责：对话入口、把上下文发给大脑、             │
│        把大脑的决定转成"调哪个工具、传什么参数" │
│  注：CC 自身有 shell 能力，aiflow 不控制这部分 │
├──────────────────────────────────────────────┤
│  工具箱（能力）    aiflow                     │
│  负责：编译、部署、SSH、串口、GDB、Git、       │
│        项目分析、环境探测、缺口检测……          │
│  不会思考，不会对话，只在被调用时执行确定性逻辑 │
│  所有工具执行前先过 policy 检查                │
└──────────────────────────────────────────────┘
```

**MCP** 是"工具箱的目录说明书"，让 CC 能发现和调用 aiflow 的工具。

---

## 3. 双入口，一套代码

- **CLI**：终端敲 `aiflow xxx`，不经过 CC 和 DS，装完就能用。适合验证、调试、脚本化、CI、降级。
- **MCP**：CC 在对话中通过 MCP 调用同一批函数。适合需要理解意图、多步推理的任务。
- **两个入口共用 `tools/` 和 `graphs/`，改逻辑只改一处；policy 检查在工具函数入口处，两个入口都会经过。**

---

## 4. 快速上手

### 4.1 安装

```bash
git clone <aiflow 仓库> ~/aiflow
cd ~/aiflow
./install.sh                       # 默认 core
```

### 4.2 自检

```bash
source .venv/bin/activate
aiflow --version                   # 0.1.0
aiflow ping                        # {"ok": true, "policy_decision": {...}}
aiflow serve --check               # 33 tool(s) exposed: [...]（具体以 PROGRESS §0 为准）
```

### 4.3 接入 CC（零痕迹幽灵模式）

**废弃 `.mcp.json`**。只需在终端运行一次全局注册命令：

    aiflow setup

该命令会自动将 aiflow 注册到 CC 的全局配置（`~/.claude.json`）。以后无论你在任何项目目录下启动 CC，输入 `/mcp` 都能直接看到 aiflow 的 32 个工具，无需在项目中添加任何多余文件。彻底卸载请运行 `aiflow clean --purge --global-cache --yes`。

### 4.4 RAG 语义检索配置（可选）

aiflow 内置了基于 `LanceDB` 和 `bge-m3` 的本地语义检索，作为 `grep` 的强力兜底：

    # 首次使用前（如未安装组件）
    pip install -e ".[rag]"
    # 国内网络建议设置镜像加速
    export HF_ENDPOINT=https://hf-mirror.com

    # 构建项目代码索引
    aiflow rag index <profile_path>

    # 测试语义检索（支持中文描述搜英文代码）
    aiflow rag search <profile_path> "空指针导致界面崩溃"

### 4.5 彻底无痕卸载

aiflow 是外挂式幽灵工具，绝不污染原有项目目录：

    aiflow clean --purge --global-cache --yes

该命令会自动移除项目中的 `.aiflow/`（如有），从全局 `~/.claude.json` 注销 aiflow 服务，并彻底删除工具目录下的 `data/` 资产。卸载后产品目录纯洁如初，CC 依然可正常裸跑。

### 4.6 第一次进新项目

```bash
cd <your-project>
aiflow init .                      # 扫描识别 → 生成 .aiflow/profile.yaml
cat .aiflow/profile.md             # 看识别结果 + 待填信息
# 手填 .aiflow/profile.yaml 里的 gaps（uv4_path / toolchain.path / board IP）
aiflow doctor --profile .aiflow/profile.yaml
# 输出 === Ready === 里 Missing 为空 = 可以直接干活
```

---

## 5. 接口契约参考

### 5.1 统一返回结构（所有工具必须遵守）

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
**错误类型枚举**：`env` | `build` | `deploy` | `network` | `permission` | `timeout` | `cancelled` | `llm_schema` | `policy_denied` | `workspace_denied` | `unknown`

### 5.2 Task 状态枚举与状态机

```
created → running → succeeded
                  → failed
                  → awaiting_input → running（submit_gate 后）
                  → cancelled
                  → timeout
```

### 5.3 SQLite 四表 Schema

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
    type            TEXT NOT NULL,      -- diff|build_log|deploy_log|runtime_log|summary|patch|analysis|measurement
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

### 5.4 Human Gate 协议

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
**提交接口**：`submit_gate(task_id: str, gate_id: str, answer: dict, scope: str = "once") -> dict`

### 5.5 profile workspace 模型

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

---

## 6. 安全模型

### 6.1 硬编码底线（代码里不可协商）
| 动作 | 规则 |
|---|---|
| `git push --force` / `-f` | **永远 deny** |
| `rm -rf` / `rm -r` 作用于项目根、`/`、`~` | **永远 deny** |
| 直接 `git push` 到 `main` / `master` / `release/*` | **永远 deny** |
| `scp_put` 目标路径越出 `profile.deploy.target_dir` | **永远 deny** |
| 写文件 / patch / commit 目标路径越出 `write_paths` | **永远 deny** |
| `ssh_run` / `build.command` 匹配危险模式 | **永远 deny** |

### 6.2 policy 三档
- `allow`（自动执行）
- `ask_once_then_allow`（本项目首次询问，之后自动）
- `always_ask`（每次询问）
- `deny`（永远拒绝）

**作用域**：`~/.aiflow/policy.global.yaml`（全局）< `.aiflow/policy.yaml`（项目）。项目级覆盖全局级，硬编码底线覆盖两者。

---

## 7. 参考文件索引

| 文件 | 用途 |
|---|---|
| `ARCHITECTURE.md` | **架构主纲**：哲学、五层架构、Agent 进化路线、token 经济学 |
| `docs/VISION.md` | **终局场景与验收哲学**：真实故障四分类、证据节点族 |
| `docs/PROGRESS.md` | 进度、缺口、已知问题、当前阶段状态 |
| `BOOTSTRAP.md` | 新对话接手必做清单 |
| `CONVERSATION_RULES.md` | 开发对话硬规则（R1-R34）+ 教训 + 每轮自查 |
| `CLAUDE.md` | 约束 CC 行为的系统提示词模板 |
| `docs/adding-a-tool.md` | 加新工具 |
| `docs/adding-a-workflow.md` | 加新工作流 |
| `docs/adding-an-adapter.md` | 加新 adapter |
| `docs/multi-system.md` | 双系统/多项目决策指南 |
| `docs/env-and-testing.md` | Win/Linux 环境差异与避坑 |
| `docs/DEEPSEEK_API_NOTES.md` | DeepSeek API 快照 |

---

## 附录 A：环境安装流程

*（注：完整且最新的 Windows/Linux CC 环境配置，请务必参考 `docs/env-and-testing.md`）*

核心组件：Node.js + Claude Code + cc-switch + DeepSeek API。
aiflow 侧：确认 Python 3.10+ → `./install.sh` → `aiflow init .` → 手填 profile。
