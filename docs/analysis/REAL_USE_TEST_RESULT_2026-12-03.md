# 真实使用测试结果 2026-12-03

> 协议：`docs/REAL_USE_TEST.md`｜方式：总 CC 开全新子 CC 模拟用户，总 CC 只中转/授权/计数/评估。
> 版本：文档收敛 + UI P0-P4 + 公司规则 P0-P4 之后；测试者同时是工具开发者，结论偏乐观。
> 测试后已修：dashboard Next 口径、`brief` 自动解析 profile、`handoff list --json`、`knowledge add` 落点 warning；修复后基线 1836 passed + 1 skipped。

## 环境

- workspace：`/home/embedsky/aiflow-real-8007/`（vault + data + build）
- vault：`/home/embedsky/aiflow-real-8007/vault`（项目 `d8007-real`）
- profile：`/home/embedsky/aiflow-real-8007/data/workspaces/d8007-real/profile.yaml`
- 项目副本：`/home/embedsky/aiflow-lab/d8007`（只读）
- 板卡：`192.168.31.78`，服务 `main_application`，部署目录 `/userdata/D8007/Firmware`
- 基线：`aiflow 0.1.0`；测试前 `pytest -q` 1834 passed + 1 skipped；`serve --check` 10 工具

## 场景结果

| 场景 | 结果 | 耗时 | 总 CC 干预 | 重问背景 | 证据 |
|---|---|---:|---:|---:|---|
| A 冷启动 | PASS | 123.9s / 26 calls | 0 | 0 | 正确恢复 architecture_review/scope 已完成/architecture 下一步/1 条 pending 候选；主动发现 dashboard Next 口径 bug |
| B 路线 | PASS | 103.2s / 25 calls | 0 | 0 | 正确区分 feature_development / debug_crash；`conductor suggest` + dry-run；未写源码/state |
| C 构建/部署 | PASS（A 方案） | 109.3s+23.1s / 25 calls | 0（用户授权 1 次：选 A） | 0 | target build exit 0；备份 `D8007.bin.bak-20261203-085155`；md5 `954155…` 与板端一致；service active/PID 1535/NRestarts=0/ldd 51 resolved/journal+dmesg 无 crash |
| D 记忆 | PASS | 134.8s / 23 calls | 0（用户确认 1 次） | 0 | 先 dry-run 2 条候选，0 写入；用户确认后 `project remember --yes` 写 vault；源码零写入 |
| E 角色子对话 | PASS | 100.0s / 9 calls（角色） | 0 | 0 | 总 CC 建 architecture stage + role_start（architect/docs-first）；architect 9 calls 返回 design+interfaces；role_end + stage finish；dashboard 显示 role 时间线 |

**用户确认**：C 选 A（不重复部署/不重启）；D 两条记忆落盘。均按协议由用户明确授权，不计总 CC 干预。

## 摩擦清单

1. **dashboard `Next` 口径错误（中，已修）**：`active_stage` 表示“下一个要做的 stage”，但 dashboard 把它当“已完成”，`architecture` 未开始时显示 `Next: risks`。已加 `active_stage_done`（看 stage_end 状态）修正；新增 regression 测试。
2. **`brief` 不自动解析 attached profile（中，已修）**：在项目目录跑 `aiflow brief` 不带 `--profile` 时退回 scan，误报 `deploy.host/target_dir 需手工填`。已改为和 `doctor` 一样从 cwd/project_dir 解析 profile；实测 unknown 只剩串口/验收标准。
3. **`handoff list --json` 不识别（低，已修）**：B 直接踩到；已加 `--json`（输出本来就是 JSON）。
4. **`knowledge add` 落点误导（中，已加 warning）**：写的是 `data/workspaces/<hash>/knowledge`，不是 `vault/projects/<p>/`；D 因此改用 `project remember`。已在返回 warnings 提示“tool-side workspace，vault 记忆用 project remember”。
5. **deploy 半部署风险（中，未修）**：ssh deploy 先 scp+mv，再走 restart policy；未预先授权时会出现“文件已换、进程未重启”。C 因此选 A。建议 deploy preflight：先检查 policy/备份，再上传。
6. **`conductor status` 缺失（低）**：A 尝试了不存在的子命令；可用 `dashboard/state show`。可加 alias 或帮助提示。
7. **`case list` 需 `--profile`（低）**：A 首次未带参数失败，带 profile 成功。
8. **`doctor` ok=false 但 fully_ready=true（说明）**：唯一缺 bge-m3 模型，RAG 语义检索退化；不影响 build/deploy。
9. **业务验收标准 unknown（说明）**：profile 仍缺 acceptance criteria/primary users；C 只能做进程/库/服务级验收。

## 已经证明好用

- **冷启动**：0 次重问；靠 state/handoff/packet/dashboard 恢复，并主动报告不一致。
- **路线建议**：feature vs bug 分流正确；`conductor suggest` + dry-run + 明确“不写 state”。
- **执行层**：target build、备份、只读健康验收（md5/systemctl/ldd/journal/dmesg）全通过；在不可逆动作前停下请示。
- **记忆**：先 dry-run 候选、0 写入；确认后 `project remember --yes` 落 vault；源码零写入。
- **角色/UI**：`conductor role start/end`、dashboard role 时间线、Session review、Rules 段、skills 解析都真实工作；E 的 architect 9 calls 产出可落盘的 design/interfaces。

## 评分

- 可用性 1-5：**4/5**
- 与基线对比：
  - 执行层：80-85% → **85-90%**
  - 记忆/交接：70% → **80%**
  - conductor/角色自动化：40-50% → **70-75%**（role 生命周期/派发可用；stage start/finish/问题中转仍由主 CC 手动）
  - UI/工作台：新增 P0-P4 → **65-70%**（功能齐，测试中发现并修了 4 个 UX/口径问题）
  - 总体“真实自用”：60-65% → **72-75%**
- 说明：测试者知道内部路径/命令；真实新用户预计再低 5-10 个百分点，主要损失在 deploy preflight 和物理事实（串口/验收标准）。

## 下一步（最多 3 项）

1. **deploy preflight**：上传前检查 policy/备份/服务路径，避免“文件已换、进程未重启”的半部署；二进制一致时提示“只需健康验收”。
2. **补 Windows 全量测试**：Linux 1836 基线在 Windows 复跑；当前 UI/规则/角色功能均未在 Windows 实测。
3. **收口零散 UX**：`conductor status` alias、`case` 自动解析 profile、brief/doctor 的 RAG 模型提示统一。