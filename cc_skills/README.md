# cc_skills（v4 过渡说明）

> 状态：🚧 过渡层｜最后更新：2026-11-27

当前目录包含 v3 遗留技能与 v4 conductor：

- `onboarding/SKILL.md`：第一次安装/注册
- `usage/SKILL.md`：公司项目日常硬规则
- `router/SKILL.md`：意图 → 角色
- `conductor/SKILL.md`：主 CC 流程手册（Phase 0 正式版）
- `roles/{architect,developer,qa}/SKILL.md`：薄视角（legacy）

## v4 方向

- **Conductor skill**：主 CC 的流程手册（见 `cc_skills/conductor/SKILL.md`；契约以 `ARCHITECTURE.md`、`docs/OPERATIONS.md` 为准）。
- **角色**：运行时角色在 `vault/roles/<name>/{role.yaml,SKILL.md}`（用法见 `docs/OPERATIONS.md` §3）。
- **剧本**：运行时剧本在 `vault/playbooks/`（用法见 `docs/OPERATIONS.md` §3）。
- 当前 `roles/*` 是 legacy：不要在这里新增角色；运行时以 `vault_seed/roles/` 为种子（developer 对应新 developer；architect 对应帽子；qa 对应 tester）。
- `usage`/`onboarding` 仍可作为安装/日常规则参考；现行契约以 `ARCHITECTURE.md`、`docs/OPERATIONS.md`、`docs/PROFILES.md` 为准。
- **当前安装内容**：`onboarding`/`usage`/`router`/`conductor`/`architect`/`developer`/`qa`；**不含** `project-analyst`/`requirement`/`reviewer`。

## 安装

`aiflow setup --install-cc-skills` 按 `manifest.yaml` 安装到 `~/.claude/skills/`；opt-in、可卸载。

_不要在公司项目目录创建 `.claude/` 或 `CLAUDE.md`。_