# OPERATIONS：aiflow 怎么用（按需参考）

> 层级：L2 操作参考｜状态：✅ 当前有效｜最后更新：2026-12-10
> 何时读：使用 onboard/brief/doctor/resume/build/run/deploy/state/roles/playbooks 时。
> profile 字段细节见 `docs/PROFILES.md`；边界/红线见 `ARCHITECTURE.md`；方向见 `docs/PURPOSE.md`/`docs/NOW.md`。
> 本页不重复“为什么”，只写可执行路径。

---

## 1. 接手 / 恢复

```bash
runtime/aiflow onboard <project_dir> [--name <p>] [--vault-root <v>] [--data-root <d>]
runtime/aiflow brief <project_dir>
runtime/aiflow doctor --profile <profile>
runtime/aiflow resume --project <p>
runtime/aiflow resume --project <p> --delta
runtime/aiflow brief --project <p> --delta
```

- 新项目先 `onboard`：profile + attach + seed；不要手工 `aiflow init` 或读 aiflow 源码猜命令。
- 已有项目先 `brief`/`doctor`/`resume`；继续上次用 `--delta`，只读变更/未知/建议，不重扫全仓。
- 状态文件：
  - `vault/projects/<p>/state.yaml`：项目级 phase/task/playbook/roles。
  - `vault/projects/<p>/project.state.json`：文件级 hash/已读/理解/session/next。
  - `vault/projects/<p>/knowledge/`：memory/decisions/code-map。
- 收工：`state update --project <p> --read ... --understood ... --summary ... --task ... --stage ... --next ...`；只处理变更文件。

## 2. build / run / deploy（tool-first）

```bash
runtime/aiflow build --profile <profile> --host
runtime/aiflow build --profile <profile> --target
runtime/aiflow run --profile <profile> --host|--target
runtime/aiflow deploy --profile <profile> [--preflight]
```

- **profile 是执行层唯一来源**；host/target 用 `build.host` / `build.target`。
- 版本差异：v1 profile 只支持扁平 `build`；`--host/--target` 仅 v2，v1 会报错并提示升级。
- 不传 `--host/--target` 时用扁平 `build`：v2 下优先 `build.target`，没有才用 `build.host`。
- target 字段：`adapter: qmake`、`qmake`（target Qt qmake）、`pro_file`、`spec`、`defines`、`qmake_args`、`build_dir`、`toolchain.path`、`sysroot`、`target`。
- `build_dir` 放在 `data/workspaces/...` 下，不写项目根；不建项目根 `build-*.sh`/Makefile。
- `build.target` 缺失时：`aiflow build --target` 会报 `build.target is not defined`；**停下问用户补 profile**，不手跑 qmake/make，不手改生成 Makefile。
- qmake adapter 固定 `qmake + make -jN`；不支持自定义 make 参数。Buildroot 的 `-I` 问题应通过 target qmake/spec/toolchain 解决；不要在 Makefile 后处理。`sysroot` 只用于 doctor/debug，不传给 qmake。
- build/run 证据：exit code、产物路径、`file` 架构；无证据不声称完成。

## 3. 角色 / 剧本

- 默认 lean：仅授权 lab/副本/个人项目根内，小任务主 CC 直接做（戴 developer hat）；公司/未授权项目只读分析、返回 patch。多文件/高风险/新项目才升级角色/剧本。
- 角色始终存在、按剧本缩放：简单 1 个角色（hat），复杂多个（agent/chain）；主 CC 是唯一 owner。
- 常用角色（可在 `vault_seed/roles/` 迭代）：`project-analyst`、`requirement`、`developer`、`reviewer`；architect/tester 等按需；debug 用 developer 帽子，没有独立 debugger 角色。
- 角色 = role.yaml 契约 + SKILL 检查表 + 工具白名单 + artifact；角色是工人，不自治、不投票。
- 剧本阶梯：
  - L0 `quick_change`：显式逃生，0 角色；不作为默认。
  - L1 `single_change`：1 角色 developer hat；1 文件/边界清楚。
  - L2 `small_change`：requirement + developer；2–3 文件/需求清楚。
  - L3 `feature_development`：+ reviewer；多文件/高风险。
  - 专用：`existing_code_onboarding`、`architecture_review`、`debug_crash`。
  - 以上 7 个为常用；`vault_seed/playbooks/` 共 10 个（另含 `feature_development_reviewed`、`new_project_architecture`、`project_onboarding_docs`）。
- `conductor start --intent change --playbook <name>`；非平凡任务给 2–3 个候选并用面板确认；记录 `route_choice`。
- `role start/end`、`stage start/finish`；reviewer 永远独立 agent；跳角色记 `lean_escape`。
- 角色产物：`requirement.md`、`impact.md`、`diff.patch`、`code-notes.md`、`review.md`；下一角色只读 artifact，不读聊天。

## 4. 数据 / 记忆

- `state.yaml`：项目生命周期；`project.state.json`：文件级连续性；`memory.jsonl`/handoff：结构化记忆与交接。
- `resume --delta` 只给变更/未知/建议（≤5 文件）；`state update` 只处理 git 变更。
- 决策/规范/开放问题进 `knowledge/`；不把聊天全文塞进记忆。
- `docs/schema/*.yaml` 是机器契约；改字段前先读对应 schema。

## 5. 测试 / Windows / 便携

- 测试：`scripts/test.sh fast`（日常）/ `full`（合并/发布前）；基线见 `docs/NOW.md`，必须带 fast/full 与日期。
- 便携：绿色 runtime；`vault/` 是资产，`data/` 可重建；不写系统 Python/注册表/全局 pip。
- 旧 Windows/便携/测试细节在 `docs/HISTORY/`（`WINDOWS_2026-12-09.md`、`PORTABLE_DISTRIBUTION_2026-12-09.md`、`TESTING_2026-11-30.md`），默认不读。

### 5.1 Windows 真机验收

- 脚本：`scripts/accept_windows.ps1`；隔离 `USERPROFILE`/`HOME`，覆盖 green-pure runtime → `serve --check`（10 tools）→ 可选 RAG → setup/uninstall。
- 一条命令：`git pull --ff-only` 后运行脚本；看 `RESULT: PASS`。
- 给 Windows CC 的直接提示词：运行验收脚本，按输出判定；**不要改脚本**；RAG 可选，失败不阻塞主机验收。
- 合同测试：`tests/contract/test_windows_acceptance.py`（静态检查脚本/文档关键内容）。

## 6. 命令索引

```bash
runtime/aiflow onboard <project_dir>
runtime/aiflow brief <project_dir>
runtime/aiflow doctor --profile <profile>
runtime/aiflow resume --project <p> [--delta]
runtime/aiflow build --profile <profile> --host|--target
runtime/aiflow run --profile <profile> --host|--target
runtime/aiflow deploy --profile <profile> [--preflight]
runtime/aiflow state update --project <p> ...
runtime/aiflow conductor start --intent change --playbook <name>
runtime/aiflow role list / playbook list
scripts/test.sh fast|full
```