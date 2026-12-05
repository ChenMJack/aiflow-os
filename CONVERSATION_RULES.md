# aiflow 开发/使用规则（CC 原生版 v4）

> 层级：L1 规则｜状态：✅ 当前有效｜最后更新：2026-11-27
> 上位：`docs/WHAT_IT_IS.md`、`docs/BLUEPRINT.md`、`ARCHITECTURE.md`
> 本文只保留**当前有效**的规则；旧 P/W/C 流程已归档，不再作为主线。

---

## 零、最高元规则

### R-Meta-1｜蓝图优先

- 先读 `docs/BLUEPRINT.md`；新功能必须说明“服务哪个阶段/角色/剧本”。
- 旧文档/旧 ADR 只作现状证据；与蓝图冲突时，先报告指挥官，不擅自按旧文档做。
- 不把“旧文档说不行”当作“新需求不能做”；也不把“AI 说可以”当作“用户需要”。

### R-Meta-2｜无痕是硬约束

- 已有项目：分析/开发阶段未授权零写入。
- 新建项目：`scaffold` 显式授权 + dry-run + manifest + rollback。
- 不建 `.aiflow/`、`.mcp.json`、项目 `CLAUDE.md`；不改公司项目 `.gitignore`。
- 不改全局 `pip.conf`/终端环境；全局写入仅限 `~/.aiflow/` 下的配置/策略/默认值/token/pid/备份（含 `defaults.yaml`、`policy.global.yaml`）、`~/.claude.json` 的 MCP 条目、可选 `~/.claude/skills/`；均 opt-in、可卸载。
- **判断标准**：这次改动是否在用户的项目里留下未授权痕迹？是 → 停下报告。

### R-Meta-3｜证据优先

- 结论引用 `evidence_id`/artifact/日志/文件；证据不足说 `unknown`。
- 构建/烧写以 return code 为确定性判据；日志文本只是辅助。
- 不凭文件名猜架构；不把推断写成事实。
- 用户描述与证据冲突：两边都列，标 `conflict`，不站队。

### R-Meta-4｜知识外置

- 代码只做加载/调度/执行。
- 项目配置 → `profile.yaml`；角色 → `vault/roles/`；剧本 → `vault/playbooks/`；记忆 → `vault/projects/`；工具链差异 → adapters。
- 新增项目类型/角色/剧本/适配器，不应改 Python 核心。
- 检测启发式（init/doctor）逐步外置；不新增硬编码领域知识。

### R-Meta-5｜契约必须执行

- 定义 schema 必须校验；定义 gate 必须 `validate_answer`；定义无痕必须有测试；定义预算必须有数据接线。
- **没有测试的契约等于没有契约。**

### R-Meta-6｜决定归属

- 每个重大改动必须用**用户自己的话**写：解决什么问题、服务哪个阶段/角色、什么证据、什么情况下撤回。
- AI 可起草，用户必须改写/批准；记录在 `docs/DECISIONS.md`。
- 这是防止“AI 说没问题”带偏的唯一可靠机制。

### R-Meta-7｜先报告，不擅自改

- 发现不一致/冲突/旧文档过时：先报告，不擅自改。
- 发现不相关 bug/改进点：记 `IDEAS.md` 或 `docs/FUTURE_BACKLOG.md`，不顺手开工。

### R-Meta-8｜最小改动 + 原子单元

- 一次只做一个可验证的改动；完成 → 测试 → 文档 → 停下报告。
- 即使指挥官说“继续”，也在每个原子单元边界停一次。
- 一个对话只做一个主题（文档重构/一个 Phase/一个角色），做完即停。

### R-Meta-9｜自主循环刹车

- 每个原子单元（一个改动/一个 Phase 子任务/一个角色或剧本）= 完成后停下报告。
- 不“顺手多做”；不把发展路线混进当前任务。

### R-Meta-10｜文档纪律

- **单一状态源**：测试数/平台状态只写 `docs/STATUS.md`。
- 其他文档引用 STATUS，不重复。
- 旧文档归档到 `docs/archive/`，不留在活跃目录。
- 新设计先写 `docs/FUTURE_BACKLOG.md` 或 ADR，确认后再进活跃文档。
- 文档中的命令/路径/测试数必须与 STATUS 一致；不一致先修 STATUS。

---

## 一、接手顺序（下一个对话）

1. 读 `docs/BLUEPRINT.md`（L0）。
2. 读 `docs/STATUS.md`（**§0 当前态 vs 目标态**、当前断点/Phase -1）。
3. 读 `ARCHITECTURE.md`（分层/红线）。
4. 读 `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`（按任务）。
5. 跑 sanity check：
   - 关键文件存在；
   - `git status --porcelain` 干净（除预期）；
   - `pytest -q` 基线（STATUS 记录）；
   - `aiflow serve --check` 10 工具；
   - STATUS 的测试数与实际一致。
6. 发现不一致 → 先报告，不擅自改。
7. 写本轮计划，问指挥官做哪一项。

**读完一句话总结“读懂了什么”，再动手。**

---

## 二、执行边界（三档）

| 档 | 命令/动作 | 说明 |
|---|---|---|
| **可自主** | 读文件（`cat`/`rg`/`sed`）、git 只读、`pytest`、本仓库内 `Write`/`Edit`（**L0/L1 文档除外**） | 随便做，但改前必须先读 |
| **必须确认** | `git commit`、`git push`、`pip install`、改 `pyproject.toml`、改 L0/L1 文档、单文件 `rm`、`mv`/`cp` 覆盖、`git restore`/`amend`/`rebase`、仓库外写入、改 `.claude/settings.json`、改本仓库 `.gitignore`、公司项目工程文件（`.ewp`/`.uvprojx`/`.pro`/`CMakeLists` 等）、加依赖/改构建配置、重启生产设备、起子 agent、联网命令、长驻进程 | 先问指挥官 |
| **绝对禁止** | `sudo`、`rm -rf`、`git reset --hard`、`git push --force`、`git add .`、`git commit -am`、`pip config set`、写公司项目 `.aiflow/`/`.mcp.json`、改公司项目 `.gitignore`、`curl \| bash`、读/打印密钥 | 任何理由都不行 |

**拿不准时按“更高一档”处理。**

**不可逆动作清单**（即使不在上表，也先确认）：烧写/部署/重启生产设备/改工程文件/加依赖/删除文件/推送到远程/覆盖配置。

---

## 三、代码修改与验证

1. **先读相关文件/测试；不读整个仓库；不凭文件名猜；不直接开始改代码。**
2. 红 → 绿：先写/确认失败测试，再改实现。
3. 跑相关测试；再跑全量。
4. 同步文档（STATUS/ARCHITECTURE/ROLES/PLAYBOOKS/VAULT 按影响）。
5. `git status` 确认无多余文件；只提交本次相关文件。
6. 停下报告；等确认再提交。
7. **每次只做一件事**：build 失败先看错误，不同时改代码/烧写/重启。
8. **不可逆动作先确认**：烧写/部署/重启生产/改工程文件/加依赖；不为了“省事”绕过 policy/无痕。
9. **不 force、不推保护分支**；push 前展示 diff/文件清单/目标分支；公司禁止 push 时只 commit/生成 patch。
10. **分支纪律**：每个任务从 `main` 开短分支（`feat/...`/`fix/...`），完成后 `git switch main && git merge --ff-only <branch>`，push 后再删除本地/远端分支；不要让一条长期分支装多个主题。分支收口后只保留 `main`。

**不写公司仓库；不复制公司代码（文档读原路径或你放 `docs/`，aiflow 不自动复制）；不把公司数据写入测试夹具；不在项目里写 `.mcp.json`/`CLAUDE.md`/`.aiflow/`。**

---

## 四、工具优先（使用 aiflow 时）

1. 先 `brief`/`doctor`：项目类型、构建/运行/部署/调试、工具链、未知项。
2. 再 tool-first：`build → run → deploy/flash → logs → debug → serial`。
3. 再测试/最小命令。
4. 最后才自己 `rg`/读文件/搜索。
5. 未知项一次问用户；工具能查的不问。
6. 工具没有的能力：自己查 → 回填 profile/adapter → 再 doctor；不硬编命令。
7. 结论引用 evidence/artifact；证据不足说“未验证”。
8. 不可逆动作先确认。
9. 工具失败先看结构化错误/`next_actions`；出现 `aiflow server stale` 时重启 MCP/CC 再继续。
10. 只问工具查不到的：物理事实/权限合规/选择项/不可逆/凭据；一次列全；凭据只问是否可用，不要求明文。

---

## 五、项目接管（使用 aiflow 时）

1. 在项目根打开 CC；`brief`/`doctor`。
2. 没有 profile：`aiflow init <root>`（工具侧 `data/workspaces/<name>_<hash>/`；`vault/projects/` 存记忆 + `state.yaml`/`handoffs/`，`project attach` 已实现）。
3. 只问工具查不到的字段（工具链 exe、project、target、board、deploy host/service、串口）。
4. 填 profile；`doctor` 到 Missing 明确。
5. 可选 host build 冒烟；**不自动 flash/deploy**。
6. 写 case/knowledge/reference；进入需求。
7. 项目目录零写入。

---

## 六、角色/剧本使用（v4）

- 角色/剧本在 `vault/roles/`、`vault/playbooks/`；不在项目目录。
- 主 CC 是 conductor：读 state/playbook，提路线，派角色子对话。
- 角色提问经主 CC 批量中转；最多 3 轮。
- 开发默认 patch-based；主 CC 应用；复审看权威 diff；build/run 通过才复审。
- 复审只读；不改代码。
- 记忆由主 CC 汇总、用户确认；不存聊天全文。
- 详见 `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`。

---

## 七、文档纪律（重要）

- 活跃文档：以 `docs/READING_MAP.md` 为准（唯一文档地图）；入口 `CLAUDE.md`，状态 `STATUS.md`；安装/换公司看 `ONBOARDING.md`。
- 归档文档：`docs/archive/`；不读全文，按编号/关键词检索。
- 不新增重复状态文档；测试数/平台状态只写 `STATUS.md`。
- 文档中的旧 P/W/C 编号只作历史，不作为主线。
- v4 文档必须标 **Current/Target**；已实现命令以 `STATUS.md` §0 Current 列为准，计划/未实现项必须标 Target，不得写成当前可用。
- 新功能必须先回答“服务哪个阶段/角色/剧本”，否则不做。

---

## 八、停止规则

- 每个原子单元完成 → 停下报告。
- 复审循环最多 3 轮；超过 → 停下问用户。
- 同一错误 3 次 → 停下，要求新证据。
- 同一文件改 3 次仍失败 → 停下，要求评审。
- 30 分钟无进展 → 总结 + 问下一步。
- 证据不足 → `unknown`，不硬猜。

---

_最后更新：2026-11-27｜v4.2 规则；补回 commit/push、工程文件、不可逆、stale 等旧规则；旧 P/W/C 流程已归档。_