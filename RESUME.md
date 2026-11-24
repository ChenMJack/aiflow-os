# RESUME：中断恢复点

> 层级：L2 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-24
> 用途：让下一个对话 5 分钟内知道“现在做到哪、下一步、有什么阻塞”。
> **历史**：旧轮次 → `docs/archive/ROUNDS.md`；P0/P1/P2 批次 → `docs/archive/HISTORY.md`；接手不读。
> **未来待评估**：`docs/FUTURE_BACKLOG.md`（伪需求/未定义/未来方向；到触发条件先读再问）。

---

## 当前任务

**Stage C 产品化设计基线已完成（2026-11-24），并完成文档减法**：
- 保留 2 份新设计文档：`docs/PRODUCT_MODEL.md`（四层模型/生命周期/差距/角色）、`docs/PLAYBOOK_NEW_COMPANY.md`（用户操作手册）。
- 归档合并：VISION→WHAT_IT_IS §十；OPERATING_MODEL→PLAYBOOK §2.1；PROJECT_KNOWLEDGE→EVIDENCE_AND_RAG §11；CC_SKILLS→PRODUCT_MODEL §8；旧 RESUME/PROGRESS 快照进 `docs/archive/`。
- 删除空 `aiflow/graphs/` 包。
- **本轮完成：C1（onboarding/usage/role CC skills）**：新增 `cc_skills/onboarding|usage|router|roles/{architect,developer,qa}/SKILL.md` + `cc_skills/manifest.yaml` + `tests/contract/test_cc_skills_layout.py`（11 条）。
- **下一步：C2 MCP profile 自动解析 + `aiflow setup --install-cc-skills` → C3 便携 bundle/uninstall。**
- C4 项目知识命令、C5 角色扩展、C6 RAG 离线/OCR 先不做，等 `FUTURE_BACKLOG` 触发条件。

**本轮修改文件**：
- 新增：`cc_skills/manifest.yaml`、`cc_skills/onboarding|usage|router|roles/{architect,developer,qa}/SKILL.md`、`tests/contract/test_cc_skills_layout.py`。
- 修复：`tests/contract/test_dead_code_removed.py`（父包删除后 `find_spec` 抛 `ModuleNotFoundError`）。
- 文档同步：`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`TESTING.md`、`RESUME.md`。

## 基线

- Linux：`pytest -q` → **1180 passed + 1 skipped**（2026-11-24 C1 后复验；含新增 11 条 CC skills 契约测试）。
- Windows：`pytest -q` → **1167 passed + 3 skipped**（历史基线，本轮未复验）。
- `git status --porcelain` 为空；HEAD **`78dba7d`**，`origin/master` 已同步。
- **MCP**：运行中 server（pid 237497，2026-11-20 启动）在文档减法前启动，`aiflow serve --check` 显示 **stale=True**；新对话前先重载/重启 CC 或 `/mcp` 重连。

## 断点

- P0/P1/P2 全清零；W0-W6、Stage B 三切片、W-5.4、S1-S4、G1-G8 完成。
- Stage C **C1 已实现**（`cc_skills/` + 契约测试）；C2-C6 待实现（C2 自动解析/安装器、C3 打包/uninstall、C4 知识库、C5 扩展角色、C6 RAG 离线）。
- W2 D500 无设备；D86 只验证 build，flash/debug/serial 未验证。
- TestTool / D8013 板端均已停止。

## 环境

- **主机/VM**：Ubuntu 22.04，`192.168.31.66`（旧 `192.168.31.220`）；`/opt/App` 真实项目。
- **RK3568**：`192.168.31.172`，root 免密；`main_application.service`；gdb/gdbserver 9.2；apport core。
- **Windows**：`192.168.31.56`（DESKTOP-EHH195D）；IAR 7.3/9.2、Keil UV4 5.41、JLink V9.80；项目 `E:\Temp_MJ\D500\main\V218`、`E:\aiflow\test\wirelessLed`。
- **真实 profile**：D8013、TestTool、upper_pc_sim3、D86（工具侧 `data/workspaces/`）；D500 模板就绪，无设备。

## 未决问题

0. **IAR 版本**：D500 用 IAR 7.3；9.2 缺 `core_cmFunc.h`。`build_iar` 必须由 profile 显式指定 exe。
0.1 **core dump**：目标板 apport/`LimitCORE=infinity`；优先 `/var/crash` + gdbserver；不擅自改公司设备。
0.2 **无痕残留**：已清理；`E:\aiflow\test` 无 `.mcp.json`/`CLAUDE.md`/`settings.local.json`。
0.3 **质量债**：P0 12/12、P1 19/19、P2 20/20 清零。
0.4 **工具面/内部 DS**：MCP 10 工具；evidence 默认；W-5.4 基线已记录；G2 stale 检测；aiflow 默认不配 LLM。
0.5 **D8013 target qmake 不支持 `-sysroot`**：由 kit mkspec/QT_SYSROOT 注入（ADR-019）。
0.6 **G7**：显式空 `build.adapter` 不再默认 cmake（T-5.42）。
0.7 **G8**：无 `deploy` 段不再默认 ssh（T-5.43）。
0.8 **同步**：`origin/master` = `78dba7d`（文档减法 + handoff 修正）；VM 地址 `.66`；Windows 的 6 个提交已在 Linux 仓库。
0.9 **测试基线已修复**：`test_graphs_git_merge_shim_removed` 已捕获父包删除后的 `ModuleNotFoundError`；当前 **1180 passed + 1 skipped**。

## 下一轮操作

### 第 1 步：接手（只读）
1. `docs/WHAT_IT_IS.md`（含终局验收摘要）
2. `RESUME.md` 本文
3. `ARCHITECTURE.md` §2/§3；`CONVERSATION_RULES.md` §零/§一/§三/§四/§八
4. `docs/PRODUCT_MODEL.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/ROUTE.md`
5. `docs/FUTURE_BACKLOG.md`（有角色/知识/RAG 类需求时必读）

### 第 2 步：C2（下一轮，不改核心）
- MCP 工具按 cwd 自动解析 profile（支持父目录匹配、多候选报错）；
- `aiflow setup --install-cc-skills`（opt-in，按 `cc_skills/manifest.yaml` 安装到 `~/.claude/skills/`）；
- 安装/卸载必须可 dry-run、不覆盖用户同名技能、不写项目目录。

### 第 3 步：C3 打包
- 先离线 wheels + 本地 venv；Windows `-Offline`；
- 统一 `pack_wheels.sh`/`pack_offline.sh` 的重复；
- uninstall；不污染系统。

### 约束
- 不把角色做成 aiflow 内部 LLM 节点；不引入多 Agent。
- 不自动写知识/会话；默认 opt-in + redact。
- 不承诺零 pip；内嵌 Python 等触发条件。
- 不扩 workflow DSL；确定性调试继续走 YAML。
- 不可逆动作先确认；公司项目零写入。

## Windows 交接（摘要）

- 仓库 `E:\aiflow\aiflow-git`；`.venv\Scripts\activate`；`chcp 65001`；`PYTHONIOENCODING=utf-8`。
- 打开 CC 后读 `PLAYBOOK_NEW_COMPANY.md`；第二个对话第一句“用 aiflow 初始化这个项目”。
- 只加 profile；Python 无 build adapter 时用 `run --host` + fallback，不改核心。
- 详细历史见 `docs/archive/ROUNDS.md` 的 Windows 交接节。

## 最近两轮摘要

- **2026-11-24 C1**：新增 `cc_skills/`（onboarding/usage/router + architect/developer/qa）与 manifest/11 条契约测试；修复 graphs 删除后的过期测试断言；Linux 1180 + 1 skipped。
- **2026-11-24 文档减法**：拆分 RESUME/PROGRESS 历史；合并 VISION/OPERATING/PROJECT_KNOWLEDGE/CC_SKILLS；删空 graphs；新增 FUTURE_BACKLOG。

## 历史

- `docs/archive/ROUNDS.md`：2026-11-24 前完整 RESUME 快照。
- `docs/archive/PROGRESS_2026-11-24.md`：旧 PROGRESS 快照。
- `docs/archive/HISTORY.md`：P0/P1/P2 批次/历史轮次。
- `docs/archive/AUDIT.md`：历史审计（按编号查）。
- `docs/archive/ROADMAP.md`：长期愿景（不是当前路线）。

---

_本文件每轮对话结束前必须更新。_

_最后更新：2026-11-24｜C1 完成（cc_skills + 11 条契约测试）；下一步 C2（MCP profile 自动解析 + setup --install-cc-skills）；FUTURE_BACKLOG 已记录伪需求/未定义。_