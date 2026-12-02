# 真实使用测试结果 2026-12-02

> 协议：`docs/REAL_USE_TEST.md`｜测试方式：总 CC 开全新子 CC 模拟用户，总 CC 只中转/授权/计数/评估。
> 注意：测试者（总 CC）同时是工具开发者，环境与路径已知；结论比“纯新用户”偏乐观。

## 环境

- workspace：`/home/embedsky/aiflow-real-8007/`（vault + data + build）
- vault：`/home/embedsky/aiflow-real-8007/vault`（项目 `d8007-real`）
- profile：`/home/embedsky/aiflow-real-8007/data/workspaces/d8007-real/profile.yaml`
- 项目副本：`/home/embedsky/aiflow-lab/d8007`（只读）
- 板卡：`192.168.31.78`，服务 `main_application`，部署目录 `/userdata/D8007/Firmware`
- aiflow：`/home/embedsky/aiflow/.venv/bin/aiflow` 0.1.0

## 场景结果

| 场景 | 结果 | 耗时 | 总 CC 干预 | 重问背景 | 证据 |
|---|---|---|---:|---:|---|
| A 冷启动 | PASS | 109s / 25 calls | 0 | 0 | 正确恢复 active task、playbook、已完成 5 stage、候选 pending=0、审计报告与下一步；主动发现 3 个派生视图不一致 |
| B 路线 | PASS | 128s / 29 calls | 0 | 0 | 正确区分 `feature_development` vs `debug_crash`，给出角色/阶段/第一步；`conductor suggest` + dry-run，未写源码 |
| C 构建/部署 | PASS | 318s / 24 calls | 0（另需用户授权 1 次） | 0 | target build exit 0；备份 `D8007.bin.bak-20261202-155139`；deploy `restart_ran=true`；远端 sha256 `1ce5fab5…` 一致；MainPID 14998；ldd 无缺失；journal/dmesg 无崩溃 |
| D 记忆 | PASS | 53s / 3 calls | 0（另需用户确认 1 次） | 0 | 先 dry-run 展示 2 条候选，`find -mmin -3` 证零写入；用户确认后写 session + requirement 各 1 个 |
| E 角色子对话 | PASS | 60s / 12 calls（角色自报 9） | 0 | 0 | 总 CC 建 `T-ARCHITECTURE-20261202155738`；architect 只读 role.yaml+packet+有界代码，返回 scope 报告 + 8 个批量问题；`stage finish --report` 落盘，`active_stage=architecture` |

**用户确认计数**：2 次（C 部署/重启、D 记忆落盘），均按协议由用户明确授权，不计为总 CC 干预。

## 摩擦清单

1. **持久 vault/data 不是默认（高）**：不带 `--vault-root` 时，`conductor start` 的 packet 解析到仓库默认 `/home/embedsky/aiflow/vault`；MCP `brief/doctor` 的 workspace/knowledge 落点解析到 `/home/embedsky/aiflow/data/workspaces/d8007_c8b7b466`，而非持久工作集。B 自己发现并修正；C 报告了 MCP 落点漂移。真实用户会反复踩。
2. **派生视图不一致（中）**：测试开始时 `PROJECT.md` 写 `active_stage: memory`，`state.yaml` 已清空；A、B 两个独立会话都发现。另有 `profile.name=d8007` 与项目名 `d8007-real` 不一致 warning（A/B 均报），以及工作集根目录 `brief.txt` 仍是指向 `/tmp/aiflow-real-8007` 的旧快照（A 发现）。
3. **测试提示词路径写错（低，测试方问题）**：E 的角色提示词把 `winBakToPlc.c` / `winImportFile.c` 写作 `FIRMWARE/D8007/`，实际在 `FIRMWARE/SRC/Windows/`；architect 自行定位。这不是 aiflow 派生视图问题。
4. **部署停止行为（低，既有）**：旧 `main_application` 对 SIGTERM 无响应，systemd 约 11s 后 SIGKILL；journal 出现 `stop-sigterm timed out` / `status=9/KILL`。本次重启仍成功（新 PID active、无崩溃），但部署耗时约 19s，且日志容易让人误判。
5. **记忆预览与落盘 ID 不一致（低）**：D 的 dry-run 示例时间戳 `155431` 与实际落盘 `155651` 不同，写进 requirement 正文后可能误导后续命令。
6. **阶段语义（低）**：`conductor start --intent architecture` 后 `phase` 仍为 `code_init`，`active_stage=architecture`；STATUS 说明这是生命周期/active_stage 分离的设计，但用户看到 `phase=code_init` 会疑惑。
7. **场景 C 覆盖度（说明，非缺陷）**：只跑 target build，`make` 判定已最新未强制全量重编；host build 未在本场景执行（此前已有 host 4,371,176 B 证据）。部署二进制与板端运行版本 sha256 相同，部署验证的是链路而非新内容。

## 已经证明好用

- **冷启动恢复**：仅凭 state/handoff/dashboard/events/vault 恢复，0 次重问背景；并主动指出不一致。
- **路线建议**：能按“功能/修 bug”分流到正确 playbook 与角色，且坚持 dry-run、不改源码。
- **执行层**：target build → 备份 → 原子部署 → 重启 → sha256/systemctl/ldd/journal 全链路真实通过；子 CC 在不可逆动作前主动停下请示。
- **记忆**：默认 dry-run、先展示候选、用户确认后才写；写入范围仅 vault。
- **角色派发**：architect 角色在 9/25 调用内完成 scope 报告与 8 个批量问题，报告由主 CC 经 `stage finish --report` 落盘，handoff/state/events 一致推进。

## 评分

- 可用性 1-5：**4/5**（能完成真实任务；距“像日常工具”差在默认路径与派生视图一致性）
- 与基线对比：
  - 执行层 build/deploy/run/collect：80-85% → **85-90%**
  - 记忆/交接/状态：70% → **75-80%**
  - conductor/角色自动化：40-50% → **60-65%**（角色派发可用，但 stage 开始/结束、报告落盘、问题中转仍需主 CC 手工触发）
  - onboarding/UX：60% → **65-70%**（冷启动强，路径默认与不一致仍摩擦）
  - 总体“真实自用”：60-65% → **70%**
- 说明：本轮全部场景 PASS，但测试者知道内部路径与命令；真实新用户预计再低 5-10 个百分点，主要损失在持久 vault/data 的默认解析。

## 下一步（最多 3 项）

1. **持久 workspace 默认化**：让 `AIFLOW_VAULT_ROOT` / `AIFLOW_DATA_DIR` 或 profile 内解析成为默认，MCP 注册与 CLI 用同一落点；消除反复传 `--vault-root/--data-root` 和 `/home/embedsky/aiflow/data/...` 漂移。
2. **派生视图一致性收口**：`PROJECT.md.active_stage` 在 stage finish / state set 后自动刷新；`brief.txt` 用当前 profile 重建；`profile.name` 与项目名用 `aiflow project sync-profile` 对齐。
3. **角色派发半自动化**：`stage start` 直接产出可交给角色的 bounded packet，`stage finish` 自动收报告并校验 tool-calls；主 CC 只做问题批量中转与用户确认。