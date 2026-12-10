# aiflow：个人用的项目连续性工作台

> 版本：v6（purpose-first + 侧车）｜最后更新：2026-12-10
> 这是**个人跨公司/跨项目**用的工具：用长期迭代的角色按你的方式理解项目；用外置记忆接上上下文；用自适应流程做分析/开发/调试/评审；零写入公司项目。
> 不是团队产品、通用 agent 框架、通用 RAG 平台。

## 先读这三份

1. [PURPOSE](docs/PURPOSE.md)：为什么存在、非协商项、反目标、失败判据（用户签字）。
2. [NOW](docs/NOW.md)：当前阶段、唯一目标、证据、缺口、下一步。
3. [CLAUDE.md](CLAUDE.md)：会话入口、7 行推理契约、硬规则、路由表。

任务相关参考按需读：[ARCHITECTURE](ARCHITECTURE.md)（边界/红线/事实源）、[OPERATIONS](docs/OPERATIONS.md)（工具/角色/测试）、[PROFILES](docs/PROFILES.md)（profile v2 字段）。历史/审计在 [docs/HISTORY/](docs/HISTORY/)，默认不读。

## 安装（绿色纯净版）

```bash
git clone https://github.com/ChenMJack/aiflow-os.git
cd aiflow-os
./aiflow-installer            # Windows: 双击 aiflow-installer.cmd
```

- 解压/安装即用，不依赖系统 Python，不创建 `.venv`，不写系统目录/全局 pip。
- `vault/`、`data/` 在工具侧（或仓库根，gitignored）；项目代码不复制进 aiflow。
- 离线/内网：`./aiflow-installer --runtime-zip <本地 runtime 包>`。

## 快速上手

```bash
runtime/aiflow onboard <project_dir>     # 新项目第一次：profile + attach + seed
runtime/aiflow brief <project_dir>       # 只读简报：verified/inferred/unknown
runtime/aiflow doctor --profile <p>      # 环境/能力检查
runtime/aiflow resume --project <p>      # 继续上次：state + summary + 记忆 + next
runtime/aiflow build --profile <p> --host|--target
```

- **tool-first**：build/run/deploy 用 aiflow 工具 + profile；不手跑 qmake/make，不写项目根构建脚本。
- `build.target` 缺失时：停下问用户补 profile，不手改生成 Makefile。
- 仅授权 lab/副本/个人项目根内，小改动直接做；多文件/高风险/新项目才升级角色/剧本。
- **零写入**：公司/未授权项目只读分析、返回 patch；个人 lab/授权项目根才可直接改。

## 文档结构

| 层 | 文件 | 何时读 |
|---|---|---|
| 方向 | [PURPOSE](docs/PURPOSE.md) | 每次会话开始 |
| 当前 | [NOW](docs/NOW.md) | 每次会话开始 |
| 入口/协议 | [CLAUDE.md](CLAUDE.md) | 每次会话开始 |
| 边界 | [ARCHITECTURE](ARCHITECTURE.md) | 设计/权限/跨层改动前 |
| 工具 | [OPERATIONS](docs/OPERATIONS.md)、[PROFILES](docs/PROFILES.md) | 使用对应工具前 |
| 账本 | [DECISIONS](docs/DECISIONS.md)、[BACKLOG](docs/BACKLOG.md) | 改既有决策/想加功能时 |
| 历史 | [docs/HISTORY/](docs/HISTORY/) | 只查“当时为什么” |

**文档预算**：默认 3 份 + 按需 3 份（ARCHITECTURE/OPERATIONS/PROFILES）+ 2 份账本 = 8 份核心事实源；README/harness/schema/HISTORY 不计入。新增文档必须先合并/删除一份。不再写分析编年史。

## 开发/维护

```bash
scripts/test.sh fast      # 日常
scripts/test.sh full      # 合并/发布前
runtime/aiflow serve --check
git status --porcelain
```

- 分支从 `main` 开短分支；完成 ff-only 合并/删除；push 先确认。
- 证据必须是 file:line/命令/exit code/产物；无证据写 `unknown`。
- guard 拦截即停，不换 shell/python/heredoc 绕过。

## Codex（可选）

Codex 的最小规则模板在 [docs/harness/codex/AGENTS.md](docs/harness/codex/AGENTS.md)；旧配置说明在 [docs/HISTORY/HARNESS_CODEX_2026-12-09.md](docs/HISTORY/HARNESS_CODEX_2026-12-09.md)。