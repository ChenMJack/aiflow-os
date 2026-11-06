> 📋 层级：L2 契约｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-06

# README：aiflow 使用与契约参考（v3.0）

> **本文档是"怎么用"和"接口是什么"。** 哲学、架构、路线、深链设计见 `ARCHITECTURE.md`（v3.0）。进度、缺口、已知问题见 `docs/PROGRESS.md`。新对话接手清单见 `BOOTSTRAP.md`。
>
> **v3.0 相对 v2.1 的变化**：
> - **删除**：8 阶段路线、核心决策表 D1-D22、总体架构图、扩展钩子表、设计原则 P1-P16、费用表、当前进度（这些全部迁移到 ARCHITECTURE.md 或 PROGRESS.md）
> - **保留**：三层角色、双入口、接口契约（返回结构 / task 状态 / SQLite / gate / artifact / profile）、安全模型、术语表、安装流程
> - **新增**：指向 ARCHITECTURE / PROGRESS / BOOTSTRAP 的顶部导航

---

## 1. 一句话定位

**aiflow 是嵌入式开发的"神经系统"**：把编译、部署、SSH、串口、GDB、Git、项目分析、环境探测等能力封装成确定性函数，通过 CLI 供人直接调用，通过 MCP 供 Claude Code 在对话中调用；**所有经过 aiflow 工具的动作，在执行前都经过统一的安全闸门检查**；复杂多步链路用工作流引擎编排，状态落库，支持中断与恢复。

**核心判据**：如果一个功能点，**CC 直接 bash + 一句话也能做到**，那 aiflow 不该做这个功能（除非它带来安全闸门 / 审计 / 复用价值）。

**详细的目标、哲学、五层架构、两条深链、token 经济学 → 见 `ARCHITECTURE.md`。**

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

```
                    ┌─────────────────────────┐
                    │  aiflow 工具函数         │
                    │  tools/build.py         │
                    │  入口处统一 policy 检查  │
                    └───────────┬─────────────┘
                                │
              ┌─────────────────┴─────────────────┐
     ┌────────▼────────┐                ┌────────▼────────┐
     │  CLI 入口        │                │  MCP 入口        │
     │  aiflow build    │                │  @mcp.tool()     │
     │  （人敲命令）     │                │  （CC 调用）      │
     └─────────────────┘                └─────────────────┘
```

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
# 需要检索时：./install.sh --with-retrieval
```

**详细步骤（含 CC + DeepSeek + cc-switch 全流程）→ 见附录 A。**

### 4.2 自检

```bash
source .venv/bin/activate
aiflow --version                   # 0.1.0
aiflow ping                        # {"ok": true, "policy_decision": {...}}
aiflow serve --check               # 29 tool(s) exposed: [...]（具体以 PROGRESS §0 为准）
```

### 4.3 接入 CC

在项目根目录写 `.mcp.json`：

```json
{
  "mcpServers": {
    "aiflow": {
      "command": "/home/<user>/aiflow/.venv/bin/aiflow",
      "args": ["serve"],
      "cwd": "/home/<user>/work/<your-proj>"
    }
  }
}
```

CC 启动后 `/mcp` 能看到 aiflow 的 29 个工具（具体以 PROGRESS §0 为准）。

### 4.4 第一次进新项目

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

**`ok = (status == "success")`**。deny 时 `ok=false`、`status="denied"`、`errors[0].type="policy_denied"` 或 `"workspace_denied"`。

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

CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT);
```

**索引建议**：
```sql
CREATE INDEX idx_tasks_status ON tasks(status);
CREATE INDEX idx_tasks_project ON tasks(project);
CREATE INDEX idx_artifacts_task ON artifacts(task_id);
CREATE INDEX idx_decisions_task ON decisions(task_id);
CREATE INDEX idx_locks_expires ON resource_locks(lease_expires_at);
```

### 5.4 Human Gate 协议

**等待输入时的返回**：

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

**提交接口**：

```python
submit_gate(task_id: str, gate_id: str, answer: dict, scope: str = "once") -> dict
```

**answer schema 随 gate_type**：

| gate_type | answer |
|---|---|
| `review_diff` | `{"value": "accept"\|"reject"\|"edit", "comment": str\|None}` |
| `conflict_strategy` | `{"value": "ours"\|"theirs"\|"manual"\|"ai_suggest", "files": [...]}` |
| `push_approval` | `{"value": "approve"\|"reject", "target_branch": str}` |
| `gap_answer` | `{"value": str, "gap_id": str}` |
| `hardware_anomaly` | `{"value": "continue"\|"abort", "note": str}` |
| `workspace_override` | `{"value": "allow_once"\|"deny", "path": str}` |

### 5.5 Artifact 目录布局

```
.aiflow/
├── profile.yaml
├── project.yaml                # 阶段 9 起：认知数据（自动生成）
├── policy.yaml
├── redact.yaml
├── index/                      # 符号索引/向量索引（.gitignore）
├── artifacts/
│   └── <task_id>/
│       ├── diff-001.patch
│       ├── build-001.log
│       ├── deploy-001.log
│       ├── runtime-001.log
│       ├── analysis.json
│       ├── measurement-001-{request,result}.md
│       └── summary.md
└── cache/
```

`.gitignore` 模板：`.aiflow/index/`、`.aiflow/artifacts/`、`.aiflow/cache/`、`.aiflow/project.yaml`（如果不想进 git）、`.aiflow/doctor.json`。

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

modules:
  - path: app/
    source_available: true
  - path: libcore/
    source_available: false
    headers: include/libcore/

git:
  push_mode: direct                # direct / review（阶段 8 只实现 direct）

build:
  adapter: cmake                   # cmake / ninja / keil
  steps:
    - argv: ["cmake", "-B", "build", "-DCMAKE_TOOLCHAIN_FILE=toolchain.cmake"]
    - argv: ["cmake", "--build", "build", "-j"]
  command: null
  toolchain:
    path: /opt/rk/toolchain/bin
    prefix: aarch64-linux-gnu-

deploy:
  adapter: ssh                     # ssh / keil
  host: 192.168.1.50
  user: root
  target_dir: /opt/dashboard
  restart_cmd: "systemctl restart dashboard"

debug:
  adapter: gdbserver
  gdb: /opt/rk/toolchain/bin/aarch64-linux-gnu-gdb
  gdbserver_remote: /usr/bin/gdbserver
  sysroot: /opt/rk/sysroot

telemetry:
  - type: service_logs
    service: dashboard
  - type: dmesg

gaps: []
```

**workspace 检查**：写文件 / patch / commit 前，目标路径必须在 `write_paths` 内，且不在 `readonly_paths` 内；否则按 `allow_modify_outside_write_paths` 走 deny 或 always_ask。

**阶段 9 起** profile 之外还有 `project.yaml`（认知数据，自动生成），两者分离。详见 `ARCHITECTURE.md` §4。

---

## 6. 安全模型

### 6.1 威胁模型边界

**aiflow 保证的**：所有**经过 aiflow 工具函数**的动作，都在入口处经过 policy 检查；硬编码底线优先于配置；CC 不能通过工具参数绕过。

**aiflow 不保证的**：**CC 自身的 shell / bash / 文件系统能力**。更强的隔离靠 CC 权限配置（`--allowedTools` / 权限模式）、专用低权限用户、容器/虚拟机隔离。

**设计含义**：aiflow 是"经过它的动作的安全闸门"，不是"CC 的完整沙箱"。

### 6.2 硬编码底线（代码里不可协商）

| 动作 | 规则 |
|---|---|
| `git push --force` / `-f` | **永远 deny** |
| `rm -rf` / `rm -r` 作用于项目根、`/`、`~` | **永远 deny** |
| 直接 `git push` 到 `main` / `master` / `release/*` | **永远 deny** |
| `scp_put` 目标路径越出 `profile.deploy.target_dir` | **永远 deny** |
| `scp_put` 源路径越出项目产物目录 | **永远 deny** |
| 写文件 / patch / commit 目标路径越出 `write_paths` | **永远 deny** |
| `ssh_run` / `build.command` 匹配危险模式（`rm -rf /`、`dd if=`、`mkfs`、`> /dev/sd*`、`curl\|bash`、`wget\|sh`、`chmod 777 /`） | **永远 deny** |

**不做**：不维护巨型正则黑名单；不追求覆盖所有变体；不实现完整 shell 解析器。

### 6.3 policy 三档

| 模式 | 含义 |
|---|---|
| `allow` | 自动执行 |
| `ask_once_then_allow` | 本项目首次询问，之后自动 |
| `always_ask` | 每次询问 |
| `deny` | 永远拒绝 |

**作用域**：`~/.aiflow/policy.global.yaml`（全局）< `.aiflow/policy.yaml`（项目）。项目级覆盖全局级，硬编码底线覆盖两者。

### 6.4 脱敏

**原则**：本地 artifact 保留原文；只在发给模型前脱敏。

| 类型 | 默认处理 | 可配置 |
|---|---|---|
| API key / Bearer token | 替换为 `***` | 不可关闭 |
| 内网 IP（`10.*` / `172.16-31.*` / `192.168.*`） | 替换为 `<INTERNAL_IP>` 并在 prompt 中给映射表 | `keep_private_ips: true` 可保留原文 |

**别名映射**：脱敏时维护 `alias_map`，prompt 中附带：

```
<alias_map>
<TARGET_IP> = 目标板地址
</alias_map>
```

---

## 7. 术语表

| 术语 | 含义 |
|---|---|
| **aiflow** | 本项目，Python 包，工具箱 |
| **CC** | Claude Code，对话入口和调度器 |
| **DS** | DeepSeek API，模型后端 |
| **MCP** | Model Context Protocol，AI 连接外部工具的标准协议 |
| **MCP Server** | 暴露工具的服务端，aiflow 就是一个 |
| **workflow** | 工作流，节点列表 + gate；定义在 `workflows/*.yaml`（阶段 9 起） |
| **节点（node）** | 工作流里的一个执行单元 |
| **skill** | 节点挂的 prompt 包；`skills/<name>/prompt.md` |
| **profile** | 项目环境配置，`.aiflow/profile.yaml`（手写、进 git） |
| **project.yaml** | 项目认知数据，`.aiflow/project.yaml`（自动生成，阶段 9 起） |
| **workspace** | profile 里的权限模型：`write_paths`、`readonly_paths`、`allow_modify_outside_write_paths` |
| **policy** | 权限策略，**只表达"边界内哪些要问"，不定义边界** |
| **硬编码底线** | 代码里不可协商的 deny 规则 |
| **adapter** | 某类动作的具体实现（cmake/keil/ninja 都是 build adapter） |
| **gap** | 信息缺口，结构化提问 |
| **artifact** | 任务产出的工件，落 `.aiflow/artifacts/<task_id>/` |
| **gate** | 人工卡点，有 `gate_id` 和标准协议 |
| **alias_map** | 脱敏别名映射表，prompt 中附带 |
| **trust boundary** | 信任边界，profile/policy/skill/日志均不可信 |

---

## 8. 常见误区

| 误区 | 纠正 |
|---|---|
| "aiflow 会对话" | aiflow 不会对话，只是被调用的工具函数 |
| "aiflow 没接 CC 就不能用" | aiflow 有 CLI 入口，装完就能用 |
| "doctor 会修改项目文件" | doctor 只读；写 profile 的是 init |
| "所有动作都要人工批准" | 只卡四个：diff、冲突策略、受保护分支 push、硬件异常；workspace 越界按配置走 deny 或 always_ask |
| "工具返回格式随便定" | 必须统一完整结构（见 §5.1） |
| "policy.yaml 是安全兜底" | 错。policy 可被编辑，只是"边界内哪些要问"的表达；安全边界在代码硬编码 |
| "policy 检查放图里就行" | 错。CC 可绕过图直接调原子工具，检查必须在工具函数入口 |
| **"CC 无法绕过 aiflow"** | **错。准确说法：CC 无法绕过 aiflow 工具入口的检查；aiflow 不控制 CC 自身 shell** |
| "CC 免费就不烧钱" | 错。客户端免费，烧的是接入模型的 token；token 预算是硬约束 |
| "测试独立性靠 prompt" | 错。靠目录隔离 / 只读挂载，物理上看不到被测源码 |

---

## 9. 参考文件索引

| 文件 | 用途 |
|---|---|
| `ARCHITECTURE.md` | **架构主纲**：哲学、五层架构、两条深链、token 经济学、阶段 9-12 路线 |
| `docs/VISION.md` | **终局场景与验收哲学**：真实故障四分类、证据节点族、三项技术落点、跨项目通用判据 |
| `docs/PROGRESS.md` | 进度、缺口、已知问题、当前阶段状态 |
| `BOOTSTRAP.md` | 新对话接手必做清单 |
| `CONVERSATION_RULES.md` | 开发对话硬规则（R1-R28）+ 教训 + 每轮自查 |
| `docs/adding-a-tool.md` | 加新工具（1 个函数 + policy + ToolResult） |
| `docs/adding-a-graph.md` | 加新工作流（节点注册 + workflow.yaml） |
| `docs/adding-an-adapter.md` | 加新 adapter（只新增 1 个文件，不改核心） |
| `docs/multi-system.md` | 双系统/多项目/跨系统决策指南 |
| `docs/DEEPSEEK_API_NOTES.md` | DeepSeek API 快照：模型名、前缀续写、视觉、缓存等（2026-11 实测+文档） |
| `profiles/rk3568-demo.yaml` | Linux/ARM 示例 profile |
| `profiles/hc32l110-demo.yaml` | MCU Keil 示例 profile |

---

## 附录 A：用户侧基础设施安装流程

> 用户在 Ubuntu 22.04 上实际跑通的流程，新机器参考。

**核心组件**：Node.js 20.x + Claude Code + cc-switch + DeepSeek API

**关键步骤**：

1. NodeSource PPA 装 Node.js 20
2. `npm config set registry https://registry.npmmirror.com`
3. 建 `~/.npm-global`，配 `npm config set prefix`，加 PATH
4. `npm install -g @anthropic-ai/claude-code`
5. 下载 cc-switch `.deb`，`dpkg -i` + `apt-get install -f`
6. `cc-switch` GUI 加 DeepSeek provider：base_url `https://api.deepseek.com/anthropic`，API 格式 Anthropic Messages，认证字段 `ANTHROPIC_AUTH_TOKEN`
7. 模型映射：Sonnet/Opus → `deepseek-v4-pro`，Haiku → `deepseek-v4-flash`
8. 勾选"跳过 Claude Code 初次登录校验"，或 `echo '{"hasCompletedOnboarding": true}' > ~/.claude.json`
9. `claude --bare` 验证

**环境实测**：Ubuntu 22.04、Node v20.20.2、npm 10.8.2、Claude Code 2.1.197、cc-switch 3.16.1、DeepSeek v4-pro / v4-flash。

**aiflow 侧新增步骤**：

- 确认 Python 3.10+
- `git clone <aiflow 仓库> ~/aiflow && cd ~/aiflow && ./install.sh`
- `aiflow doctor`（无 profile）确认本机环境
- 项目目录 `aiflow init .` + `aiflow doctor --profile .aiflow/profile.yaml`
- 写 `.mcp.json`

**Windows 侧特别注意**（阶段 7 踩的坑）：

- 用官方 Python 3.12，**不用** Store 版（SSL 栈有问题）
- `SSL_CERT_FILE` 指向 `C:\Users\<user>\.aiflow\cacert.pem`（venv 外的稳定文件）
- 详见 `PROGRESS.md` §7-6

---

## 附录 H：`.mcp.json` 示例

### H.1 项目级 `.mcp.json`

```json
{
  "mcpServers": {
    "aiflow": {
      "command": "/home/user/aiflow/.venv/bin/aiflow",
      "args": ["serve"],
      "cwd": "/home/user/work/proj",
      "env": {"AIFLOW_LOG_LEVEL": "INFO"}
    }
  }
}
```

### H.2 多实例（同一机器）

```json
{
  "mcpServers": {
    "aiflow_vm": {
      "command": "/home/user/aiflow/.venv/bin/aiflow",
      "args": ["serve"],
      "cwd": "/home/user/work/proj",
      "env": {"AIFLOW_MCP_NAMESPACE": "vm"}
    },
    "aiflow_win": {
      "command": "C:\\aiflow\\.venv\\Scripts\\aiflow.exe",
      "args": ["serve"],
      "cwd": "C:\\work\\mcu-proj",
      "env": {"AIFLOW_MCP_NAMESPACE": "win"}
    }
  }
}
```

**注意**：`AIFLOW_MCP_NAMESPACE` 是**同一台机器上**区分多个 aiflow 实例（如 WSL + Windows 原生）。它**不能**跨机器——MCP 是本地子进程 stdio 协议，`command` 必须在 CC 所在机器可执行。跨机器场景见 `docs/multi-system.md`。

### H.3 启动与验证

```bash
aiflow serve --check        # 握手成功，暴露 N 个工具
aiflow ping                 # 返回含 policy_decision
claude --bare               # CC 侧 /mcp 查看工具列表
```

---

**文档结束。本文件是 aiflow 的使用与契约参考（v3.0）。目标、哲学、架构、路线 → 见 `ARCHITECTURE.md`（v3.0）。**
