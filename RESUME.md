# RESUME：中断恢复点

> 层级：L2 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-24
> 用途：让下一个对话 5 分钟内知道“现在做到哪、下一步、有什么阻塞”。
> **历史**：旧轮次 → `docs/archive/ROUNDS.md`；P0/P1/P2 批次 → `docs/archive/HISTORY.md`；接手不读。
> **未来待评估**：`docs/FUTURE_BACKLOG.md`（伪需求/未定义/未来方向；到触发条件先读再问）。

---

## 当前任务

**Stage C 产品化（2026-11-24）：C1/C2 完成，下一步 C3。**
- 设计基线：`docs/PRODUCT_MODEL.md`（四层模型/生命周期/差距/角色）、`docs/PLAYBOOK_NEW_COMPANY.md`（用户操作手册）。
- **C1（已完成）**：`cc_skills/` onboarding/usage/router + architect/developer/qa + manifest + 11 条契约测试。
- **C2（已完成）**：MCP 9 个工具 `profile` 可选，按 cwd 向上解析（嵌套项目取最深，显式 profile 优先）；`aiflow setup --install-cc-skills/--uninstall-cc-skills/--dry-run/--force`；44 条契约测试。
- **下一步：C3 便携 bundle + uninstall。**
- C4 项目知识、C5 角色扩展、C6 RAG 离线/OCR 先不做，等 `FUTURE_BACKLOG` 触发条件。

**本轮修改文件（C2）**：
- 新增：`aiflow/tools/cc_skills.py`、`tests/unit/test_profile_resolve_cwd.py`、`tests/contract/test_mcp_auto_profile.py`、`tests/contract/test_setup_cc_skills.py`。
- 修改：`aiflow/core/profile.py`（向上/嵌套解析）、`aiflow/mcp_server.py`（profile 可选 + 自动解析）、`aiflow/cli.py`（setup 参数与接线）。
- 文档同步：`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/FUTURE_BACKLOG.md`、`README.md`、`CLAUDE.md`、`TESTING.md`、`RESUME.md`。

## 基线

- Linux：`pytest -q` → **1224 passed + 1 skipped**（2026-11-24 C2 后复验；C1 11 条 + C2 44 条契约测试）。
- Windows：`pytest -q` → **1167 passed + 3 skipped**（历史基线，本轮未复验）。
- `git status --porcelain`：提交后应为空；HEAD = C2 本地提交；`origin/master` = `fe37847`（C1），推送待确认。
- **MCP**：运行中 server（pid 237497，2026-11-20 启动）在文档减法前启动，`aiflow serve --check` 显示 **stale=True**；新对话前先重载/重启 CC 或 `/mcp` 重连。

## 断点

- P0/P1/P2 全清零；W0-W6、Stage B 三切片、W-5.4、S1-S4、G1-G8 完成。
- Stage C **C1/C2 已实现**；C3-C6 待实现（C3 打包/uninstall、C4 知识库、C5 扩展角色、C6 RAG 离线）。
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
0.8 **同步**：`origin/master` = `fe37847`（C1）；C2 本地提交待推送；VM 地址 `.66`；Windows 的 6 个提交已在 Linux 仓库。
0.9 **测试基线**：`test_graphs_git_merge_shim_removed` 已修复；C2 后 **1224 passed + 1 skipped**。

## 下一轮操作

### 第 1 步：接手（只读）
1. `docs/WHAT_IT_IS.md`（含终局验收摘要）
2. `RESUME.md` 本文
3. `ARCHITECTURE.md` §2/§3；`CONVERSATION_RULES.md` §零/§一/§三/§四/§八
4. `docs/PRODUCT_MODEL.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/ROUTE.md`
5. `docs/FUTURE_BACKLOG.md`（有角色/知识/RAG 类需求时必读）

### 第 2 步：C3 打包（下一轮）
- 先离线 wheels + 本地 venv；Windows `-Offline`；
- 统一 `pack_wheels.sh`/`pack_offline.sh` 的重复；
- uninstall（含 C2 的 `--uninstall-cc-skills`）；不污染系统。

### 第 3 步：C4-C6（等触发）
- 项目知识库、manager/product 角色、RAG 离线/OCR 按 `FUTURE_BACKLOG` 的触发条件再评估。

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

- **2026-11-24 C2**：MCP 9 工具 profile 可选/按 cwd 向上解析（嵌套取最深）；`setup --install-cc-skills`（manifest + sha256 + dry-run/force/uninstall + 保留 `~/.claude.json` 权限）；44 条契约测试；Linux 1224 + 1 skipped。
- **2026-11-24 C1**：新增 `cc_skills/`（onboarding/usage/router + architect/developer/qa）与 manifest/11 条契约测试；修复 graphs 删除后的过期测试断言。

## 历史

- `docs/archive/ROUNDS.md`：2026-11-24 前完整 RESUME 快照。
- `docs/archive/PROGRESS_2026-11-24.md`：旧 PROGRESS 快照。
- `docs/archive/HISTORY.md`：P0/P1/P2 批次/历史轮次。
- `docs/archive/AUDIT.md`：历史审计（按编号查）。
- `docs/archive/ROADMAP.md`：长期愿景（不是当前路线）。

---

_本文件每轮对话结束前必须更新。_

_最后更新：2026-11-24｜C1/C2 完成（CC skills + profile 自动解析 + setup 安装器）；下一步 C3（便携 bundle/uninstall）；FUTURE_BACKLOG 已记录伪需求/未定义。_