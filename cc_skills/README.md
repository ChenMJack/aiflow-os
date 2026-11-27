# cc_skills（v4 过渡说明）

> 状态：🚧 过渡层｜最后更新：2026-11-27

当前目录是 v3 时代的 CC skills：

- `onboarding/SKILL.md`：第一次安装/注册
- `usage/SKILL.md`：公司项目日常硬规则
- `router/SKILL.md`：意图 → 角色
- `roles/{architect,developer,qa}/SKILL.md`：薄视角

## v4 方向

- **Conductor skill**：主 CC 的流程手册（见 `docs/CONDUCTOR.md`）。**Phase -1 用草稿验证；Phase 0 写 `cc_skills/conductor/SKILL.md` 并登记；Phase 1 正式验证/使用**。当前 manifest 还没有 `conductor`。
- **角色**：迁移到 `vault/roles/<name>/{role.yaml,SKILL.md}`（见 `docs/ROLES.md`）。
- **剧本**：迁移到 `vault/playbooks/`（见 `docs/PLAYBOOKS.md`）。
- 当前 `roles/*` 是 legacy：不要在这里新增角色；Phase 1 只建 4 个新角色，旧文件归档（developer 对应新 developer；architect 对应帽子/Phase 2；qa 对应 tester/Phase 3）。
- `usage`/`onboarding` 仍可作为安装/日常规则参考；v4 以 `docs/BLUEPRINT.md`、`docs/CONDUCTOR.md`、`docs/ROLES.md` 为准。
- **当前安装内容**：`onboarding`/`usage`/`router`/`architect`/`developer`/`qa`；**不含** `project-analyst`/`requirement`/`reviewer`/`conductor`。

## 安装

`aiflow setup --install-cc-skills` 按 `manifest.yaml` 安装到 `~/.claude/skills/`；opt-in、可卸载。

_不要在公司项目目录创建 `.claude/` 或 `CLAUDE.md`。_