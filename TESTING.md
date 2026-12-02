# 测试与验收（v4）

> 层级：L2 质量｜状态：✅ 当前有效｜最后更新：2026-11-30
> 上位：`docs/WHAT_IT_IS.md`、`ARCHITECTURE.md`、`docs/BLUEPRINT.md`
> 原则：**没有测试的承诺等于没有承诺。** 每条断言必须能“违约时失败”。
> 测试数/平台状态只写 `docs/STATUS.md`，本文不重复。

---

## 1. 测试分层

- **日常快速**：`./scripts/test.sh fast`（Windows：`.\scripts\test.ps1 fast`；等价 `pytest -q -m "not slow"`）。
  - 2026-11-30 Linux：**1509 passed + 169 deselected，约 19s**。
- **全量**：`./scripts/test.sh full`（Windows：`.\scripts\test.ps1 full`；等价 `pytest -q`）；合并/发布前跑，基线见 `docs/STATUS.md`。
  - 2026-11-30 Linux：**1677 passed + 1 skipped，约 31s**。
- **契约**：`pytest -q tests/contract`。
- **单元**：`pytest -q tests/unit`。
- **aiflow 不调用任何 LLM/API**；测试中不创建真实 LLM 客户端。

### 1.1 测试规模与性能纪律（2026-11-30 复盘）

- **慢测试来源不是“测试数多”本身**，而是 I/O/进程：
  shell/bundle/install、HTTP server、hooks、hooks 安装、RAG 真实索引、全仓打包。
  这些统一标 `slow`；日常不跑，合并前跑全量。
- **Windows 慢的原因**：进程创建（CreateProcess）、Git Bash、Defender/NTFS 文件扫描，
  不是 CPU 算力。主机满载时 `test_offline_assets` 的 120s 超时是环境红灯，不是代码回归。
- **已做的优化**：
  - HTTP server 测试 `serve_forever(poll_interval=0.05)`，消除每个 server 测试约 0.5s teardown；
  - `test_offline_assets` 改为最小 fixture 仓，不再对完整仓库跑 `bundle_core.sh`；
  - doctor 用 `find_spec` 探测 RAG 依赖，不再 import torch；交叉工具链扫描加进程内缓存；
  - 清理死代码测试：`core/skill.py`（11 条）与 gate 存根（2 条）。
- **Windows 全量必须空闲主机**：先 `pytest -q --durations=50` 拿 top 慢项，再决定优化；
  主机 CPU 100% 时不要用 120s 超时判定回归。
- **新增测试纪律**：只为真实契约/真实 bug 加测试；优先扩展现有 contract；
  subprocess/HTTP/全仓打包/大文件测试必须 `@pytest.mark.slow`；不为死代码保留测试。

---

## 2. 无痕验收（红线 1）

| # | 断言 | 测试 |
|---|---|---|
| T-1.1 | `aiflow init .` 后 `git status --porcelain` 为空 | `tests/contract/test_no_trace_init.py` |
| T-1.2 | `aiflow doctor` 后 `~/.config/pip/pip.conf` mtime 未变 | `tests/contract/test_no_trace_doctor.py` |
| T-1.3 | `aiflow clean --purge --global-cache --yes` 后无 aiflow 注册、`data/` 删除 | `tests/contract/test_clean_purge.py` |
| T-1.4 | 默认 DB 路径在工具侧，不在 CWD | `tests/unit/test_default_db_path.py` |
| T-1.5 | `init` 不改公司项目 `.gitignore` | 合并入 T-1.1 |
| T-1.6 | `init` 生成的 profile.md 不含 `.aiflow/` 指引 | `tests/contract/test_no_trace_init_guidance.py` |
| T-1.7 | `measurement` 无 db 时不写 CWD `.aiflow/` | `tests/contract/test_no_trace_measurement.py` |

---

## 3. 副作用与可靠性（红线 3）

| # | 断言 | 测试 |
|---|---|---|
| T-2.1 | `apply_patch` 中途失败，工作区回到 patch 前 | `tests/unit/test_apply_patch_rollback.py` |
| T-2.2 | 多文件 patch 第 2 个失败，第 1 个不写入 | `tests/unit/test_text_patch_atomic.py` |
| T-2.3 | `deploy_ssh` scp 中途失败，目标板旧二进制仍可执行 | `tests/unit/test_deploy_ssh_atomic.py` |
| T-2.4 | build/verify 重试计数按 `(node, reason)` 隔离 | `tests/unit/test_retry_isolation.py` |
| T-2.5 | 锁心跳续租，其他任务无法抢占 | `tests/unit/test_lock_heartbeat.py` |
| T-2.6 | 节点超时标 `failed`，不永久 `running` | `tests/unit/test_node_timeout.py` |
| T-2.7 | JLink 超时清理进程组 | `tests/unit/test_jlink_process_group.py` |
| T-2.8 | `serial_read` 超时/字节上限/reader thread | `tests/unit/test_serial_reader_thread.py` |

---

## 4. 安全与契约（红线 2）

| # | 断言 | 测试 |
|---|---|---|
| T-4.1 | gdb attach 命令注入无效 | `tests/unit/test_gdb_attach_injection.py` |
| T-4.2 | SSH `ask` 阻断执行 | `tests/unit/test_ssh_run_ask_blocked.py` |
| T-4.3 | `scp_put` 路径前缀绕过被拒 | `tests/unit/test_scp_put_prefix_bypass.py` |
| T-4.4 | deploy target_dir/service 注入被拒 | `tests/unit/test_deploy_ssh_target_dir_injection.py` |
| T-4.5 | 脱敏：内置密钥规则先扫原始文本 | `tests/unit/test_redact_alias_secret_order.py` |
| T-4.6 | policy deny/ask/allow 三档 | `tests/unit/test_policy_deny.py`、`test_policy_store.py` |
| T-4.7 | workspace 越界拒绝 | `tests/unit/test_workspace_deny.py` |
| T-4.8 | `submit_gate` 必须调用 `validate_answer` | `tests/unit/test_submit_gate_validation.py` |
| T-4.9 | `workflow requires` 启动前校验 | `tests/unit/test_workflow_requires.py` |
| T-4.10 | MCP 恰好 10 个执行工具 | `tests/contract/test_mcp_surface.py` |
| T-4.11 | 默认 MCP 不调 LLM；autonomous 需显式 mode | `tests/contract/test_evidence_mode.py` |
| T-4.12 | Profile v2 结构契约 | `tests/contract/test_profile_v2_schema.py` |
| T-4.13 | adapter capability/validate 契约 | `tests/contract/test_adapter_contract.py` |
| T-4.14 | 项目类型映射契约 | `tests/contract/test_project_type_mapping.py` |
| T-4.15 | collect bundle/evidence_id | `tests/contract/test_collect_bundle.py` |
| T-4.16 | case save/list/show/search | `tests/contract/test_case_*.py` |
| T-4.17 | knowledge/reference/brief read_first | `tests/contract/test_knowledge.py`、`test_reference.py`、`test_brief_knowledge.py` |
| T-4.18 | company 隔离/purge | `tests/contract/test_company_isolation.py` |
| T-4.19 | install/offline/uninstall/bundle | `tests/contract/test_install_*.py`、`test_uninstall.py`、`test_bundle_*.py` |
| T-4.20 | Windows 验收脚本静态检查 | `tests/contract/test_windows_acceptance.py` |

---

## 5. Phase -1 可行性验证（v4 新增）

> **Phase -1 用一次性草稿**：临时 SKILL/state/handoff 放 `/tmp`（或 `docs/analysis/feasibility-drafts/`，需 gitignore 批准）；草稿不提交；不建 `vault/`、不写正式 Phase 0 文件。Phase -1 结束提交 `docs/archive/acceptance/FEASIBILITY.md`。

| # | 验证 | 通过标准 | 记录 |
|---|---|---|---|
| F-1 | conductor skill | 主 CC 能加载并按步骤执行 | `docs/archive/acceptance/FEASIBILITY.md` |
| F-2 | 子 agent 独立上下文 | 只靠传入文件+prompt 工作 | 同上 |
| F-3 | 子 agent 工具访问 | 能调 CLI/MCP；不能则主 CC 代执行 | 同上 |
| F-4 | 提问中转 | 批量问、发回；不能则重开成本可接受 | 同上 |
| F-5 | patch + 权威 diff | 主 CC 应用、生成 diff、复审读 | 同上 |
| F-6 | state/handoff 恢复 | 重启主会话后继续 | 同上 |
| F-7 | `events.jsonl` | 阶段/角色/时间/产物可写入/读取；看板 Phase 2，不阻塞 | 同上 |
| F-8 | 零写入 | 项目 `git status` 干净（除授权 patch） | 同上 |

**Go/No-Go**：至少 6/8 通过；“零写入/state 恢复/patch+diff”必须通过。详见 `docs/CONDUCTOR.md` §14。

---

## 6. 角色评估（Phase 0-1）

每个角色 5 个场景：

| 维度 | 评分 |
|---|---|
| 先读 state/decisions/my-understanding | 0-2 |
| 引用证据 | 0-2 |
| 漏关键风险（反向） | 0-2 |
| 越权（反向） | 0-2 |
| 输出可执行（选项/问题/交接物） | 0-2 |
| 提问批量/相关/不过量 | 0-2 |

记录：角色版本、场景、分数、变更原因。详见 `docs/ROLES.md` §9。

---

## 7. 剧本验收（Phase 1-3）

| 剧本 | 验收 |
|---|---|
| `project_onboarding_docs` | 产出 architecture/glossary/open_questions/my-understanding；项目零写入 |
| `existing_code_onboarding` | brief/doctor/init/analyze/retrieve；profile Ready；teach-back；项目零写入 |
| `feature_development` | requirement→developer→build/run→review→git；权威 diff；复审通过；记忆归档 |
| `debug_crash` | 证据链（collect/serial/debug/logs）→假设→修复→验证→case |
| `new_project_architecture` | 架构/选型→scaffold dry-run→确认→写入→manifest/rollback |

---

## 8. 历史验收（已归档）

- 旧 W0-W6、Stage B/C、P0-P2 的断言表已归档到 `docs/archive/`。
- 当前以 `pytest -q` + 本文 §2-§7 为准。
- 旧 C3/C6 的 Windows/RAG 实测记录见 `docs/archive/PROGRESS.md`、`docs/archive/RESUME_PRE_V4.md`、`docs/PORTABLE_DISTRIBUTION.md`、`docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md`。
- 旧测试仍有效：无痕、原子性、policy、adapter、profile、case、knowledge、RAG 等。

---

## 9. 更新纪律

- 每条断言必须能“违约时失败”。
- 每条断言必须标注测试文件；没有测试文件的断言视为未实现。
- 新增承诺时先写断言，再写实现。
- 测试数/平台状态只写 `docs/STATUS.md`。
- **双平台门**：新增/修改测试必须在 Linux + Windows 分别跑；Linux 全绿不等于完成。Windows `pytest -q` 必须 0 failed（平台相关 skip 允许）；无法跑 Windows 时至少跑改动测试并在报告中标 `unverified`。详见 `docs/environment.md` §5.5。
- 旧 P/W/C 编号不再作为主线；如需引用，标“历史”。

---

## 10. v4 角色/剧本/vault 测试

> V-1~V-14 已逐步落地；V-14 为 Phase 4 P4-6 write guard。没有测试的承诺等于没有承诺。

| # | 断言 | 测试（待建） |
|---|---|---|
| V-1 | `role.yaml` schema 校验；缺字段拒绝 | `tests/contract/test_role_schema.py` |
| V-2 | `playbook.yaml` schema/节点引用/角色存在 | `tests/contract/test_playbook_schema.py` |
| V-3 | `state.yaml` schema/阶段机/未知阶段拒绝 | `tests/contract/test_state_schema.py` |
| V-4 | handoff frontmatter/质量门；缺文件不进入下一 stage | `tests/contract/test_handoff_gate.py` |
| V-5 | conductor skill 能被加载并按步骤执行 | Phase -1 F-1 人工记录 |
| V-6 | 子 agent 默认只读；零写入项目 | Phase -1 F-8 + `tests/contract/test_role_no_write.py` |
| V-7 | vault 迁移 move 不丢、可回滚、生成 MIGRATION.md | `tests/contract/test_vault_migration.py` |
| V-8 | `clean` 不删 `vault/`；`company purge` 清 data+vault | `tests/contract/test_vault_clean_purge.py` |
| V-9 | `export` 脱敏/导入校验版本 | `tests/contract/test_export_import.py` |
| V-10 | 角色 `tools` 白名单/`forbidden_actions` 生效 | `tests/contract/test_role_tools.py` |
| V-11 | `project attach` 建 `PROJECT.md`/`index.yaml`/`state.yaml`；`code_root` 只指针、不复制；文档默认只读路径 | `tests/contract/test_project_attach.py` |
| V-12 | `pack.yaml` schema/结构（Phase 0）+ 加载/requires/引用完整性（P2-6） | `tests/contract/test_pack_schema.py` / `test_pack_loader.py` |
| V-13 | career 资产 schema（competency/learning/reflections） | `docs/schema/career.schema.yaml` + `tests/contract/test_career_schema.py`（Phase 2） |
| V-14 | P4-6 write guard：子 agent 写公司根被硬拦；主 CC 放行；策略/安装/卸载可逆 | `tests/contract/test_hooks_write_guard.py`（34 条，2026-11-28） |

**完成标准**：Phase 0 = V-1~V-4 + pack 结构最小校验；Phase 1 = V-6~V-8、V-11、V-12 完整能力；V-5 由 Phase -1 人工记录；V-9/V-13 后置。**V-1~V-4 不是 Phase 0-1 一起做，而是 Phase 0 先做。**

---

## 11. Phase 4 按需能力

| # | 断言 | 测试 |
|---|---|---|
| P4-1 | `aiflow dashboard --serve` 只绑 loopback、固定只读路由、404/405、请求前后项目零写入 | `tests/contract/test_dashboard_serve.py`（10 条，2026-11-28） |
| P4-8 | 多项目索引/`/p/<name>`/Career 计数；不暴露 code_root/路径/正文；只读 | `tests/contract/test_dashboard_multi.py`（9 条，2026-11-28） |
| P4-3 | test runner 沙箱执行、RLIMIT_CORE=0、超时、test-run 归一化、输出边界、Windows 脚本类型 | `tests/contract/test_test_runner.py`（13 条，2026-11-28） |
| P4-7 | recall 跨 vault/workspace 记忆 + anchors 过滤；只读；缺项目拒绝 | `tests/contract/test_recall.py`（6 条，2026-11-28） |
| P4-2 | edit role/playbook/state：dry-run、schema、state 转移、history/rollback | `tests/contract/test_asset_edit.py`（10 条，2026-11-28） |
| P4-2 UI | edit serve：工作台/角色表单/剧本流程/项目 state/项目总览/使用指南、loopback、token、preview 不写、apply/rollback、body 上限 | `tests/contract/test_edit_server.py`（18 条，2026-11-28） |
| P4-4 | runtime 资产选择、安全解压、app 复制、launcher/manifest（含 Windows pywin32/-P）、from-runtime 全流程 | `tests/contract/test_portable_runtime.py`（8 条，含 1 条 POSIX-only skip，2026-11-28） |
| P4-9 | AES-GCM 导出/导入、审计日志、purge 二次确认 | `tests/contract/test_audit_crypto.py`（6 条，2026-11-28） |
| P4-5 | fan-out 规划：有界输入、max_agents/files、越界/二进制/大文件跳过、只读 | `tests/contract/test_fanout.py`（8 条，2026-11-28） |
| P3-11 | role eval `--label` 隔离 + `coverage` 审计 | `tests/contract/test_role_eval_labels.py`（4 条，2026-11-28） |

---

_最后更新：2026-11-28｜v4.2；V-14（P4-6 write guard）、P4-1/P4-8（看板）、P4-3（test runner）、P4-7（recall）、P4-2（edit + UI）、P4-4（runtime）、P4-9（加密/审计）、P4-5（fan-out）、P3-11（eval label）已落地；测试基线见 `docs/STATUS.md` §3。_