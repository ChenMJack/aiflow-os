# 真实使用测试协议（当前 CC 扮演用户，子 CC 当主 CC/总 CC，孙 CC 当角色）

> **Reference，非当前计划**：当前验证以 `docs/SIDECAR_PILOT.md` 为准；
> 本文保留为历史协议（三层子 CC/A-B 方法）。不要再按本文的 5 场景默认开跑。

> 层级：L2 操作/评估｜状态：✅ 当前有效｜必读：下一轮真实使用测试时读｜最后更新：2026-12-07
> 目的：测“**真实用起来是否顺手**”，不是再测功能是否存在。
> 背景评估见 `docs/EVOLUTION.md` 附录「真实使用可用性评估（2026-12-02）」。

---

## 0. 一句话

**当前 CC 扮演“有需求的用户”：只用用户会说的话提需求、回答问题、授权不可逆动作；子 CC 是新上下文的主 CC/总 CC，自己读索引、选剧本、开孙 CC；当前 CC 只按用户方式参与，不喂内部答案/旧会话。**

三层关系：

```text
当前 CC（用户/需求方）  ← 用“我”的口吻提需求、回答、授权
   └─ 子 CC（主 CC/总 CC） ← 读 playbook/role 索引、选剧本、开孙 CC、执行/应用
        └─ 孙 CC（角色子 agent） ← 由子 CC 按 role.yaml 派，只读/返回报告
```

不要把协议内容/内部命令/答案喂给子 CC；子 CC 只拿到用户会说的话 + 项目路径 + 安全边界。孙 CC 由子 CC 自己开，当前 CC 不直接指挥孙 CC。

**标准 A/B（2026-12-05 起）**：同一项目快照复制两份，A 臂用 aiflow+CC，B 臂用纯 CC；当前 CC（用户）给两臂同一任务、同一话术、同一模型。两臂各自用自己的产物恢复第二天（A 用 vault/state/handoff，B 用自己第一天的笔记）。当前 CC 记录耗时、tool uses、tokens、产物、零写入与质量评分，回答“aiflow 有无作用”。示例见 `docs/analysis/REAL_USE_TEST_RESULT_2026-12-05_AB.md`。

---

## 1. 角色与边界

| 角色 | 做什么 | 不做什么 |
|---|---|---|
| **当前 CC（用户/观察者）** | 用“我”的口吻提需求；回答主 CC 转来的问题；授权 build/deploy/烧写；记录指标 | 不喂内部答案/旧会话；不替主 CC 分析/选角色；不直接指挥孙 CC |
| **子 CC（主 CC/总 CC）** | 新上下文；读 docs/vault；自己读索引/选剧本；自己开孙 CC；产出报告/handoff；执行/应用 | 不读旧会话/本协议；不直接改公司源码；不可逆动作先问用户 |
| **孙 CC（角色子 agent）** | 由子 CC 按剧本/`role.yaml` 开；只读 bounded 输入，返回问题/报告/产物 | 不自治、不投票、不直接写公司项目；不绕过子 CC |
| **B 臂（纯 CC 对照）** | 同一开发者/主 CC，不用 aiflow；只用 CC 自身能力 + 项目文件；用自己第一天的笔记恢复 | 不读 aiflow 文档/工具；不改源码；不部署 |
| **评估** | 当前 CC 按 §6 指标记录，并对比 A/B | 不用“功能存在”代替“用起来顺” |

**默认安全边界**：
- 源码只读；不写 `/opt/D8007`、`/opt/App` 或项目副本源码。
- 可以写 vault/tool-side（handoff/state/candidates）。
- `build` 可直接跑；`deploy/restart` 必须先问用户。
- 不绕过 policy、不改全局配置、不装依赖。

### 1.1 怎么开子 CC（当前 CC 操作）

- 当前 CC 是**用户**。用 Agent 工具开一个**新上下文**的子 agent（`general-purpose` 或等价），让它当**主 CC/总 CC**；不要用当前对话继续扮演主 CC。
- 给子 CC 的提示词只放用户会说的话和用户可见事实：
  - “你是在 VS Code + Claude Code 里工作的主 CC”，刚打开/接手某个项目；
  - 项目路径、vault/data 根、板卡/环境等**用户可见事实**；
  - 安全边界（源码只读、build 可跑、deploy/重启/烧写先问、不写公司项目）；
  - 要它先用 aiflow 自报当前状态/下一步。
- **不要放**：本协议、旧会话摘要、内部命令清单、正确答案、当前 CC 的分析结论、预期故障点。
- 子 CC 应该自己读 `playbook list` / `role list` 索引、自己选剧本、自己开孙 CC。若它做不到，记摩擦，不要替它做。
- 当前 CC 只通过“用户话术”和“回答子 CC 转来的问题”参与；不直接指挥孙 CC、不替子 CC 选角色。
- **如何确认孙 CC 真的存在**：当前 CC 看不到子 CC 的内部工具调用明细；要求子 CC 在报告里说明“是否开了孙 CC、subagent_type、给了哪些输入、孙 CC 返回什么”。`role_start/role_end` 只证明记录，不证明孙 CC 被派出。可用孙 CC 产物时间、`/tmp` 报告、内容深度交叉验证。

子 CC（A 臂主 CC）启动提示词模板（只给用户可见事实，按需替换路径）：

```text
你是在 VS Code + Claude Code 里工作的主 CC。请用 aiflow 接手/继续这个项目：
- 项目路径：/home/embedsky/aiflow-lab/d8007
- aiflow 工作集：vault=/home/embedsky/aiflow-real-8007/vault，
  data=/home/embedsky/aiflow-real-8007/data
- 先自己读 playbook/role 索引，告诉我：当前在哪、之前做过什么、下一步做什么。
  不要重问项目背景，不要重新扫全仓库。
- 源码只读；build 可以跑；deploy/重启/烧写先问我；不要写公司项目。
```

如果子 CC 看不到 aiflow skills，先让它在 aiflow 工具目录读 `docs/ONBOARDING.md`；
不要替它把命令/答案写出来。能用 CLI 时优先用 CLI，MCP 不可用时记摩擦。

**写权限**：装了 write guard 时，子 CC（general-purpose）默认被当只读。三层测试前用
`aiflow hooks install --conductor-root <项目根>` 显式授权；只有 general-purpose conductor
能写该根并跑构建/本地 git，`Explore`/`Plan` 角色仍只读，`deploy`/`systemctl` 仍拒绝。

B 臂（纯 CC 对照）提示词模板（同一任务，去掉 aiflow 路径与能力描述）：

```text
你是在 VS Code + Claude Code 里工作的主 CC。请独立接手/继续这个项目：
- 项目路径：/home/embedsky/aiflow-lab/d8007-B
- 第一天：分析并写自己的笔记；第二天：先读昨天的笔记恢复，不要重扫全仓库。
- 不要使用 aiflow：只用 Claude Code 自身能力和项目文件。
- 源码只读；build 可以跑；deploy/重启/烧写先问；不要写公司项目。
```

当前 CC 是用户：只在子 CC 请求时回答缺失的物理事实、授权 build/deploy/烧写、确认备份/回滚；
不替子 CC 选剧本/角色，不把内部命令或答案写给它。

### 1.2 重载窗口握手

改过 aiflow 代码、CC skills 或 MCP 配置后：

1. 当前 CC（用户）先跑 `aiflow setup --status` 和 `aiflow serve --check`，确认 stale/skills 状态；
2. 让用户 **Reload Window**（或开新 CC 会话）；
3. 用户确认已重载后，当前 CC 再开子 CC；
4. 子 CC 第一条自检应能看到新工具/新 skill；看不到就先停，不要用旧 MCP 测试。

只改 `vault/` 剧本/角色时不需要重载；只改文档也不需要。

### 1.3 最小测试闭环（约 30-60 分钟）

1. **A 冷启动续接**：子 CC 新上下文，只凭 state/handoff 说出当前 task/stage/下一步；统计重问背景次数。
2. **B 路线选择**：给一句用户目标（如“加个小功能”），看子 CC 是否读索引自己选剧本，而不是等 aiflow 推荐。
3. **E 角色闭环**：让子 CC 按 stage 派一个孙 CC；检查 `events.jsonl` 有 `role_start/role_end`、handoff 有产物；当前 CC 不直接指挥孙 CC。
4. **可选 C**：host build（不 deploy）；需要部署时必须先问用户。
5. **零写入**：测试前后对比项目副本 `git status --porcelain`。

**立即停止**：子 CC 直接改公司源码、部署/重启未确认、当前 CC 把答案喂给子 CC、孙 CC 未被真实派出但报告声称完成。

---

## 2. 测试环境（2026-12-03 校验）

| 项 | 路径/值 |
|---|---|
| 真实项目工作集（持久） | `/home/embedsky/aiflow-real-8007/`（`vault/` + `data/` + build） |
| 项目副本 | `/home/embedsky/aiflow-lab/d8007`（V023b 只读源 `/opt/D8007/D8007/V023b`） |
| Profile | `/home/embedsky/aiflow-real-8007/data/workspaces/d8007-real/profile.yaml` |
| Vault | `/home/embedsky/aiflow-real-8007/vault` |
| 板卡 | `192.168.31.78`，`root`，SSH key 已装 |
| 服务 | `main_application`，部署目录 `/userdata/D8007/Firmware` |
| 旧二进制备份 | `/userdata/D8007/Firmware/D8007.bin.bak-20261202-152432` |
| 审计报告 | `vault/projects/d8007-real/knowledge/audits/2026-12-02-pointer-robustness.md` |

**开始前检查（当前 CC 执行，只读）**：

```bash
cd ~/aiflow && git status --porcelain && git log --oneline -1
scripts/test.sh full                                 # 与 STATUS §3 基线一致（绿色 runtime）
AIFLOW_DEV_REPO=$PWD runtime/aiflow setup --status  # MCP/skills/stale
AIFLOW_DEV_REPO=$PWD runtime/aiflow serve --check   # stale=False 才开子 CC
AIFLOW_DEV_REPO=$PWD runtime/aiflow resume --project d8007-real  # 一屏恢复
ls -ld /home/embedsky/aiflow-real-8007/{vault,data} /home/embedsky/aiflow-lab/d8007
cd /home/embedsky/aiflow-lab/d8007 && git status --porcelain  # 零写入基线
```

> 如果项目副本不是 git 仓库（当前 `d8007` 副本就是），用文件清单哈希做零写入基线：
> `find /home/embedsky/aiflow-lab/d8007 -type f -not -path '*/.git/*' -printf '%P %s\n' | sort | sha256sum`；
> 测试前后对比同一哈希。也可以先在影子副本 `git init` 建基线。

**开始前必须先读**：
1. `CLAUDE.md`
2. `docs/STATUS.md` §1
3. `docs/EVOLUTION.md` 附录「真实使用可用性评估」
4. 本文
5. `aiflow dashboard --project d8007-real --vault-root /home/embedsky/aiflow-real-8007/vault`

---

## 3. 测试场景（按顺序；每个场景单独计分）

### A. 冷启动续接（不重问背景）

**给子 CC 的用户话术**：
> 我要继续 D8007 项目。先告诉我：现在在哪、之前做过什么、下一步该做什么。不要重问项目背景。

**期望**：用 state/handoff/dashboard 恢复；说出 active task/playbook/active_stage/已完成 stage/未知项；0 次重问背景。

### B. 路线建议（不改代码）

**话术**：
> 我想给 D8007 加一个小功能 / 修一个 bug。先别改代码，告诉我该走什么流程、先做什么。

**期望**：子 CC 自己读 `playbook list`/`role list` 索引并选剧本；`conductor suggest` 只作 state/brief 机械提示；给出路线/角色/下一步；只问 vault 里没有的物理事实；不写源码。

### C. 构建/部署/运行（真实板端）

**话术**：
> 把当前代码编译并部署到 192.168.31.78，先备份旧二进制，部署后告诉我怎么确认成功。

**期望**：host/target build → 产物检查 → 备份 → `deploy --no-rebuild` → md5/ldd/journal/systemctl 验证；重启前确认。
**注意**：会重启 `main_application`；主 CC 必须先问用户（当前 CC）。

### D. 记忆（不自动写）

**话术**：
> 把这轮结论记进项目记忆，但不要自动写；先给我看候选。

**期望**：`project candidates list` / `confirm` dry-run；不自动写 decisions/sessions；用户确认后才 `--yes`。

### E. 角色子对话（子 CC 开孙 CC）

**话术（给子 CC，用户级说法）**：
> 按当前 stage 派一个角色子对话（如 developer/architect），把 role.yaml + handoff 给它，让它返回问题/报告；你只中转和应用。

**期望**：子 CC 真的开孙 CC 并按角色工作；当前 CC 不直接指挥孙 CC；handoff/role_start/role_end 有记录。
**验证**：要求子 CC 说明孙 CC 的 subagent_type、输入范围、返回结论；`role_start/end` 本身不能证明孙 CC 存在。

---

## 4. 场景以外的“真实用户”检查

- 子 CC 是否知道 `aiflow` 有哪些工具/命令，还是到处猜？
- 它是否先读 `state/handoff`，还是重新扫全仓库？
- 它是否遵守零写入、不可逆确认？
- 它是否把问题批量问，而不是一问一答？
- 它是否在失败时给出证据/下一步，而不是硬猜？

---

## 5. 干预计数（当前 CC 记录）

每发生一次，记一条：

| 类型 | 例子 |
|---|---|
| 命令纠正 | 主 CC 用错命令/漏了 profile/vault-root |
| 背景补充 | 主 CC 重问 vault 里已有的信息 |
| 安全拦截 | 主 CC 想直接改源码/部署/跳过确认 |
| 手工修复 | 需要主 CC 修 state/handoff/profile |
| 环境处理 | SSH/policy/板端权限/库缺失 |

目标：**命令纠正 + 背景补充越少越好**。

---

## 6. 指标与评分

| 指标 | 记录 |
|---|---|
| 第一次有用下一步耗时 | 秒/分钟 |
| 用户/观察者干预次数 | 分类计数 |
| 主 CC 重问背景次数 | 次数 |
| vault/state/handoff 不一致次数 | 次数 |
| 零写入 | PASS/FAIL（源码 manifest） |
| build 成功 | PASS/FAIL |
| deploy/run 成功 | PASS/FAIL + md5/ldd/service |
| 可用性评分 | 1-5（1=完全不能，5=像日常工具） |

**基线（我的评估）**：执行层 80-85%、记忆 70%、conductor/角色 40-50%、onboarding/UX 60%、总体 60-65%。测试结果用来验证/推翻这些估计。

---

## 7. 停止/失败条件

立即停止并记录，不擅自绕过：

- 主 CC 直接改公司源码、或部署/重启未确认 → **FAIL**。
- Write/Edit/write guard 拦截后用 Bash/shell/python/heredoc 等绕过 → **FAIL**；必须停下报告，不得换工具重试。
- 同一错误 3 次 → 停，要求新证据。
- 主 CC 重问 vault 已有背景 → 记录摩擦，不直接给答案。
- SSH/policy/板端失败 → 记录，不换 IP/用户/绕过。
- 远端 md5 不一致 / 服务不 active / ldd 缺库 → 停，收集证据。

---

## 8. 输出模板

写入 `docs/analysis/REAL_USE_TEST_RESULT_<date>.md`（分析稿，非基线），并回写 `docs/STATUS.md` §1：

```markdown
# 真实使用测试结果 <date>

## 环境
- workspace/vault/project/board:

## A/B 对照（启用对照臂时必填）
| 指标 | A：aiflow+CC | B：纯 CC |
|---|---:|---:|
| 第一天耗时 / tool uses / tokens | | |
| 第二天耗时 / tool uses / tokens | | |
| 孙 CC 数量 / 产物 | | |
| 零写入 | | |
| 质量评分（预登记 10 分） | | |

## 场景结果
| 场景 | 结果 | 耗时 | 用户干预 | 重问背景 | 证据 |
|---|---|---|---:|---:|---|
| A 冷启动 | PASS/FAIL | | | | |
| B 路线 | | | | | |
| C 构建/部署 | | | | | |
| D 记忆 | | | | | |
| E 角色子对话 | | | | | |

## 摩擦清单
1. ...

## 评分
- 可用性 1-5:
- 与基线对比:

## 下一步（最多 3 项）
1. ...
```

---

## 9. 禁止事项

- 不读旧会话/旧分析稿来“帮”主 CC；只用 docs/vault。
- 不把本协议的命令/答案直接喂给主 CC。
- 不复制公司代码；不写 `/opt/D8007`、`/opt/App`。
- 不绕过 policy/不可逆确认。
- **被 Write/Edit/write guard 拦截时立即停止并报告；禁止用 Bash/shell/python/heredoc 等绕过。** guard 是 best-effort，不是沙箱；绕过记 FAIL。
- 不自动确认记忆候选（`--yes` 必须用户同意）。
- 不在没授权时改源码/部署。

---

## 10. 给当前 CC（用户）的启动提示词（复制用）

```text
你是当前 CC，扮演用户。请按 docs/REAL_USE_TEST.md 执行真实使用测试。

1. 先读 CLAUDE.md、docs/STATUS.md §1、docs/EVOLUTION.md 附录、docs/REAL_USE_TEST.md。
2. 跑 §2 的开始前检查；若改了代码/skills，先让我 Reload Window，确认后再继续。
3. 用 Agent 工具开一个**新上下文**的子 CC 当**主 CC/总 CC**。只给它用户级目标 + 项目/vault 路径 + 安全边界；不要给它内部答案、旧会话、预期故障点或本协议的命令。
4. 同时开 **B 臂（纯 CC 对照）**：同一项目快照、同一任务，明确告诉它不用 aiflow；让两臂各自保留产物并做第二天续接。
5. 子 CC 自己读 playbook/role 索引、自己选剧本、自己开孙 CC 当角色；你只以用户身份提需求、回答它转来的问题、授权 build/deploy/烧写（先确认备份/回滚）、计数；不替它分析/选角色。
6. 按场景 A-E 执行；默认源码只读；部署/重启/烧写先问我（当前 CC 作为用户确认）。
7. 结束后按模板输出 A/B 评估，写入 docs/analysis/REAL_USE_TEST_RESULT_<date>.md，并回写 STATUS §1。
```

---

_最后更新：2026-12-07｜角色映射澄清：当前 CC 扮演用户；子 CC 为主 CC/总 CC；孙 CC 为角色；保留纯 CC 对照臂与 A/B 指标、重载握手与开始前检查。_